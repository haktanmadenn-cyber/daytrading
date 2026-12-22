# -*- coding: utf-8 -*-
"""AYRI LISTELER (mevcut listelere dokunmaz). 18 hisse eski tarama + 5 hisse bolunmesi duzeltilmis yeni tarama.
A: butun donem (1 Sub 2024 - 10 Ara 2026), eskisiyle ayni yontem.  B: sadece 2024-25 ile sec, 2026'da sina.  C: Haziran 2026 sonuna kadar sec, sonrasinda sina (SNDK de katilabiliyor).
Kullanim: python bot/deney/sec.py ESKI_KLASOR YENI_KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
import pandas as pd
from secim_testi import AD, FILTRE, aile, rank_az, ma_durum, OLCUT
SON = "2026-12-10"
DON = {"A": ("2024-01-01", SON), "B": ("2024-01-01", "2025-12-31"), "C": ("2024-01-01", "2026-06-30")}
G_KLASOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "uzun", "gunluk")


def npz(k):
    return {os.path.basename(f).split("_")[0]: f for f in glob.glob(os.path.join(k, "**", "*_uzun.npz"), recursive=True)}


def main(eski, yeni, cikti):
    E, Y = npz(eski), npz(yeni); dosya = {**E, **Y}; syms = sorted(dosya)
    print("yeni", sorted(Y), "toplam", len(syms), flush=True)
    TOP = {(d, r): [] for d in DON for r in ("bull", "bear")}; ozet = {}
    for si, sym in enumerate(syms):
        dj = json.load(open(os.path.join(G_KLASOR, f"{sym}.json"))); g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        for kay, f in ([("eski", E[sym])] if sym in Y else []) + [("son", dosya[sym])]:
            z = np.load(f); gl = np.array([str(x) for x in z["gunler"]]); m = gl <= SON; gl = gl[m]; R = z["R"][:, :, m]
            st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(list(gl)).fillna(2).astype(int).values
            r0 = R[:, 0].astype(np.float32) * 100; n0 = (r0 != 0).sum(1); ok = n0 >= max(20, 60 * len(gl) / 718); t0 = r0.sum(1)
            if sym in Y:
                ozet.setdefault(sym, {})[kay] = {"gun": int(len(gl)), "ilk": gl[0], "aday": int(ok.sum()), "karli": round(100 * float((t0[ok] > 0).mean()), 1) if ok.any() else None,
                                                 "ortanca": round(float(np.median(t0[ok]))) if ok.any() else None, "en_iyi": round(float(t0[ok].max())) if ok.any() else None}
            if kay == "eski":
                continue
            G = len(gl)
            for fi in range(R.shape[1]):
                r = R[:, fi].astype(np.float32) * 100
                for rj in ("bull", "bear"):
                    rm = r if rj == "bull" else np.where(st[None] == 1, r, 0)
                    for d, (_, b) in DON.items():
                        k = gl <= b; ge = gl > (b if d != "A" else "2025-12-31"); q = rm[:, k]; Gk = int(k.sum()); n = (q != 0).sum(1)
                        if Gk < 120:
                            continue
                        tut = np.flatnonzero(n >= max(20, 60 * Gk / 718))
                        if not len(tut):
                            continue
                        eq = np.cumsum(q[tut], 1, dtype=np.float64); x = np.arange(Gk) - (Gk - 1) / 2; ec = eq - eq.mean(1, keepdims=True)
                        sd = np.sqrt((ec ** 2).mean(1)) * x.std(); kor = np.where(sd > 0, (ec * x).mean(1) / np.maximum(sd, 1e-12), 0)
                        TOP[(d, rj)].append(np.c_[np.full(len(tut), si), tut, np.full(len(tut), fi), eq[:, -1], n[tut], (q[tut] > 0).sum(1) / n[tut], kor ** 2 * np.sign(eq[:, -1]), rm[tut][:, ge].sum(1), (rm[tut][:, ge] != 0).sum(1)].astype(np.float32))
            print(sym, kay, G, flush=True)
    out = {"son": SON, "ozet": ozet, "liste": {}, "siralama": {}}
    for (d, rj), L in TOP.items():
        U = np.concatenate(L); P = U[U[:, 3] > 0]
        sk = {"En kârlı": P[:, 3], "İstikrarlı artan": P[:, 6], "En çok kazanmış": P[:, 5]}; sk["Üçünde birden"] = -(rank_az(P[:, 6]) + rank_az(P[:, 5]) + rank_az(P[:, 3]))
        S = {}
        for ol in OLCUT:
            o = np.argsort(-sk[ol], kind="stable"); al = []; gor = set()
            for j in o:                                           # ayni ailenin kucuk ayar kopyalari listeyi doldurmasin
                a = (int(P[j, 0]), aile(int(P[j, 1])))
                if a in gor:
                    continue
                gor.add(a); q = P[j]
                al.append({"sym": syms[int(q[0])], "s": int(q[1]), "f": int(q[2]), "ad": AD[int(q[1])], "filtre": FILTRE[int(q[2])], "taraf": rj, "top": round(float(q[3])), "gun": int(q[4]), "kaz": round(float(q[5]), 3), "r2": round(float(q[6]), 3), "t26": round(float(q[7])), "n26": int(q[8])})
                if len(al) == 5:
                    break
            S[ol] = al
            si = syms.index("SNDK"); yer = np.flatnonzero(P[o, 0] == si); out["siralama"][f"{d}|{rj}|{ol}"] = [int(yer[0]) + 1 if len(yer) else None, int(len(P))]
        out["liste"][f"{d}|{rj}"] = S
        out.setdefault("genel", {})[f"{d}|{rj}"] = {"n": int(len(U)), "karli_n": int(len(P)), "ort26": round(float(U[:, 7].mean())), "karli_ort26": round(float(P[:, 7].mean()))}
        # SNDK'nin en iyileri (liste disinda kalsa da gorelim)
        q = P[P[:, 0] == syms.index("SNDK")]; q = q[np.argsort(-q[:, 3])]; al, gor = [], set()
        for k in q:
            a = aile(int(k[1]))
            if a not in gor:
                gor.add(a); al.append({"sym": "SNDK", "s": int(k[1]), "f": int(k[2]), "ad": AD[int(k[1])], "filtre": FILTRE[int(k[2])], "taraf": rj, "top": round(float(k[3])), "gun": int(k[4]), "kaz": round(float(k[5]), 3), "r2": round(float(k[6]), 3), "t26": round(float(k[7])), "n26": int(k[8])})
            if len(al) == 5:
                break
        out["liste"][f"{d}|{rj}"]["SNDK en iyileri"] = al
    # SNDK'nin kendi sinavi: ilk donemle sec, sonrasinda ne oldu; ayrica bolunmeden (20 Kas 2026) beri
    z = np.load(Y["SNDK"]); gl = np.array([str(x) for x in z["gunler"]]); R = z["R"].astype(np.float32) * 100; NF = R.shape[1]; R = R.reshape(-1, len(gl)); sn = []
    for kes in ("2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30", "2026-11-19"):
        a, b = gl <= kes, gl > kes; n = (R[:, a] != 0).sum(1); ok = np.flatnonzero(n >= max(20, 60 * a.sum() / 718)); t, u = R[ok][:, a].sum(1), R[ok][:, b].sum(1); o = np.argsort(-t)
        gor, ilk = set(), []
        for j in o:
            f = aile(int(ok[j] // NF))
            if f not in gor:
                gor.add(f); ilk.append(j)
            if len(ilk) == 20:
                break
        sn.append({"kesim": kes, "gun_once": int(a.sum()), "gun_sonra": int(b.sum()), "aday": int(len(ok)), "ilk20_once": round(float(t[ilk].mean())), "ilk20_sonra": round(float(u[ilk].mean())), "ilk20_karli": int((u[ilk] > 0).sum()), "hepsi_sonra": round(float(u.mean())), "hepsi_karli": round(100 * float((u > 0).mean()), 1)})
    out["sndk_sinav"] = sn; print(json.dumps(sn))
    json.dump(out, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(json.dumps(out["ozet"], ensure_ascii=False)); print(json.dumps(out["siralama"], ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:4])
