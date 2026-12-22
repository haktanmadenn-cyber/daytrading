# -*- coding: utf-8 -*-
"""Secim yontemimizin durust sinavi.
Listeleri nasil sectiysek aynen oyle sec (En karli / Istikrarli / En basarili / Dengeli, ilk 5'ler; bull her gun, bear MA 30/20/3 ayi gunleri),
ama SADECE o tarihe kadarki veriyle; sonra gorulmemis donemde ne olduguna bak.
Kesim tarihleri: her ceyrek sonu. Ayrica secilenlerden 4-5'li kombinasyonlar (hicbir ay hepsi birden zararda degil kurali).
Kullanim: python bot/secim_testi.py NPZ_KLASOR GUNLUK_KLASOR CIKTI.json"""
import os, sys, json, glob, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum as ma_durum
from uzun_seri import temiz

YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
KESIM = ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
TAM_GUN, MIN_GUN = 718, 60
SIRALAR = [5, 20, 100, 1000]
OLCUT = ["En kârlı", "İstikrarlı artan", "En çok kazanmış", "Üçünde birden"]
REJ = ["bull", "bear"]


def aile(s):
    tf, y, cfg = S[s]
    c = tuple(cfg)
    rsi = c[:1] if y in ("tek", "m2") else (c[:3] if y == "m3" else c)
    return (y, tf, rsi)


def rank_az(x):                      # buyuk deger = 1. sira (ortalama sira gerekmiyor)
    o = np.argsort(-x, kind="stable"); r = np.empty(len(x)); r[o] = np.arange(1, len(x) + 1)
    return r


def main(klasor, gunluk, cikti):
    dosya = {os.path.basename(f).split("_")[0]: f for f in glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)}
    syms = sorted(dosya)
    TOP = {(k, r): [] for k in KESIM for r in REJ}
    meta = {}
    for si, sym in enumerate(syms):
        z = np.load(dosya[sym]); gl = np.array([str(x) for x in z["gunler"]]); R = z["R"]
        dj = json.load(open(os.path.join(gunluk, f"{sym}.json")))
        g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(list(gl)).fillna(2).astype(int).values
        meta[sym] = (gl, st)
        for fi in range(R.shape[1]):
            r = R[:, fi, :].astype(np.float32) * 100
            for ri, rj in enumerate(REJ):
                rm = r if ri == 0 else np.where(st[None, :] == 1, r, 0)
                eqt = np.cumsum(rm, 1, dtype=np.float64)
                nz = rm != 0; ps = rm > 0
                for k in KESIM:
                    G = int((gl <= k).sum())
                    if G < 120:
                        continue
                    son = int((gl <= str((pd.Timestamp(k) + pd.offsets.QuarterEnd(1)).date())).sum())
                    n = nz[:, :G].sum(1)
                    tut = np.flatnonzero(n >= max(20, MIN_GUN * G / TAM_GUN))
                    if len(tut) == 0:
                        continue
                    eq = eqt[tut, :G]; top = eq[:, -1]
                    x = np.arange(G, dtype=np.float64); xc = x - x.mean()
                    ec = eq - eq.mean(1, keepdims=True); sd = np.sqrt((ec ** 2).mean(1)) * xc.std()
                    kor = np.where(sd > 0, (ec * xc[None, :]).mean(1) / np.maximum(sd, 1e-12), 0)
                    TOP[(k, rj)].append(np.c_[np.full(len(tut), si), tut, np.full(len(tut), fi), top, n[tut], ps[tut, :G].sum(1) / np.maximum(n[tut], 1),
                                              kor ** 2 * np.sign(top), eqt[tut, son - 1] - top, nz[tut, G:son].sum(1), eqt[tut, -1] - top, nz[tut, G:].sum(1)].astype(np.float32))
        del R
        print(sym, flush=True)
    out = {"kesimler": KESIM, "semboller": syms, "sonuc": {}}
    gerek = {}
    for k in KESIM:
        out["sonuc"][k] = {}
        for rj in REJ:
            if not TOP[(k, rj)]:
                continue
            U = np.concatenate(TOP[(k, rj)])
            top, kaz, r2, qt, sonra = U[:, 3], U[:, 5], U[:, 6], U[:, 7], U[:, 9]
            P = U[top > 0]
            skor = {"En kârlı": P[:, 3], "İstikrarlı artan": P[:, 6], "En çok kazanmış": P[:, 5]}
            skor["Üçünde birden"] = -(rank_az(P[:, 6]) + rank_az(P[:, 5]) + rank_az(P[:, 3]))
            d = {"tum_n": int(len(U)), "tum_ceyrek_ort": float(qt.mean()), "tum_sonra_ort": float(sonra.mean()), "tum_sonra_karli": float((sonra > 0).mean()),
                 "gecmis_karli_n": int(len(P)), "gecmis_karli_ceyrek_ort": float(P[:, 7].mean()), "gecmis_karli_sonra_ort": float(P[:, 9].mean()), "gecmis_karli_sonra_karli": float((P[:, 9] > 0).mean()), "liste": {}}
            for ol in OLCUT:
                o = np.argsort(-skor[ol], kind="stable")
                e = {}
                for N in SIRALAR:
                    q = P[o[:N]]
                    e[str(N)] = {"gecmis_ort": float(q[:, 3].mean()), "ceyrek_ort": float(q[:, 7].mean()), "sonra_ort": float(q[:, 9].mean()), "ceyrek_karli": float((q[:, 7] > 0).mean()),
                                 "sonra_karli": float((q[:, 9] > 0).mean()), "ceyrek_gun": float(q[:, 8].mean()), "sonra_gun": float(q[:, 10].mean())}
                sat = []
                for q in P[o[:5]]:
                    a = (syms[int(q[0])], int(q[1]), int(q[2]))
                    gerek.setdefault(a[0], set()).add((a[1], a[2]))
                    sat.append({"sym": a[0], "s": a[1], "f": a[2], "ad": AD[a[1]], "filtre": FILTRE[a[2]], "gecmis": round(float(q[3])), "kaz": round(float(q[5]), 3), "r2": round(float(q[6]), 3),
                                "ceyrek": round(float(q[7])), "sonra": round(float(q[9])), "sonra_gun": int(q[10])})
                e["ilk5"] = sat
                d["liste"][ol] = e
            out["sonuc"][k][rj] = d
    # ikinci gecis: secilenlerin gunluk serileri
    tum_gun = sorted({x for gl, _ in meta.values() for x in gl}); ix = {x: i for i, x in enumerate(tum_gun)}
    SER = {}
    for sym, lst in gerek.items():
        z = np.load(dosya[sym]); R = z["R"]; gl, st = meta[sym]; yer = np.array([ix[x] for x in gl])
        for (s, f) in lst:
            r = R[s, f, :].astype(np.float64) * 100
            v = np.zeros(len(tum_gun)); v[yer] = r; SER[(sym, s, f, "bull")] = v
            v = np.zeros(len(tum_gun)); v[yer] = np.where(st == 1, r, 0); SER[(sym, s, f, "bear")] = v
        del R
    tg = np.array(tum_gun); ay = np.array([x[:7] for x in tum_gun]); aylar = sorted(set(ay))
    aix = np.array([aylar.index(x) for x in ay])
    for k in KESIM:
        if len(out["sonuc"][k]) < 2:
            continue
        U = []
        for rj in REJ:
            gor = set()
            for ol in OLCUT:
                for q in out["sonuc"][k][rj]["liste"][ol]["ilk5"]:
                    an = (q["sym"], aile(q["s"]))
                    if an not in gor:                       # ayni strateji ailesinden bir tane
                        gor.add(an); U.append((rj, q["sym"], q["s"], q["f"]))
        tr = tg <= k; son = str((pd.Timestamp(k) + pd.offsets.QuarterEnd(1)).date())
        ce = (tg > k) & (tg <= son); so = tg > k
        V = np.stack([SER[(sym, s, f, rj)] for (rj, sym, s, f) in U])
        AY = np.stack([np.bincount(aix[tr], weights=v[tr], minlength=len(aylar)) for v in V])
        trm = np.unique(aix[tr]); AY = AY[:, trm]
        KO = []
        for n in (3, 4, 5):
            for c in itertools.combinations(range(len(U)), n):
                rs = {U[i][0] for i in c}
                if len(rs) < 2:
                    continue
                A = AY[list(c)]
                if (A < 0).all(0).any():                    # bir ay hepsi birden zararda: ele
                    continue
                e = np.cumsum(V[list(c)][:, tr].sum(0)); dd = float((e - np.maximum.accumulate(np.maximum(e, 0))).min())
                KO.append((n, c, float(e[-1]), dd))
        res = {"secilen": [{"rejim": rj, "sym": sym, "ad": AD[s], "filtre": FILTRE[f], "gecmis": round(float(V[i][tr].sum())), "ceyrek": round(float(V[i][ce].sum())), "sonra": round(float(V[i][so].sum()))} for i, (rj, sym, s, f) in enumerate(U)],
               "kombi_n": len(KO)}
        for ad, key in (("kar", lambda q: -q[2]), ("kar_dusus", lambda q: -q[2] / max(-q[3], 1))):
            sat = []
            for (n, c, kar, dd) in sorted(KO, key=key)[:10]:
                v = V[list(c)].sum(0); e = np.cumsum(v[so]); 
                sat.append({"n": n, "uyeler": [f"{U[i][0]} {U[i][1]} {AD[U[i][2]]}" for i in c], "gecmis": round(kar), "gecmis_dd": round(dd), "ceyrek": round(float(v[ce].sum())), "sonra": round(float(v[so].sum())),
                            "sonra_dd": round(float((e - np.maximum.accumulate(np.maximum(e, 0))).min())) if len(e) else 0,
                            "sonra_hepsi_zarar_ay": int((np.stack([np.bincount(aix[so], weights=V[i][so], minlength=len(aylar)) for i in c])[:, np.unique(aix[so])] < 0).all(0).sum())})
            res[ad] = sat
        res["tum_kombi_sonra_ort"] = round(float(np.mean([V[list(c)][:, so].sum() for (_, c, _, _) in KO[:: max(1, len(KO) // 2000)]]))) if KO else None
        out["sonuc"][k]["kombi"] = res
        print(k, len(U), "strateji", len(KO), "kombinasyon", flush=True)
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:4])
