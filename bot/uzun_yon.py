# -*- coding: utf-8 -*-
"""Long / short ayrimi: stratejiler long'da mi short'ta mi kazaniyor, bu ayrim kalici mi?
Kullanim: python bot/uzun_yon.py NPZ_KLASOR YATAY_KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_seri import temiz

MIN_N = 100
MIN_TARAF = 30
BOL = "2025-07-01"          # ilk yari / ikinci yari ayrimi
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
P_Y = np.array([YK[y] for (tf, y, c) in S]); P_TF = np.array([tf for (tf, y, c) in S])
GRUP = {"LG": "Long güçlü, short zayıf", "SG": "Short güçlü, long zayıf", "IK": "İkisi de kârlı", "IZ": "İkisi de zararlı"}


def grupla(L, Sh):
    return np.where((L > 0) & (Sh <= 0), "LG", np.where((Sh > 0) & (L <= 0), "SG", np.where((L > 0) & (Sh > 0), "IK", "IZ")))


def spear(a, b):
    if len(a) < 10:
        return None
    return round(float(pd.Series(a).rank().corr(pd.Series(b).rank())), 3)


def main(klasor, yatay, cikti):
    dosyalar = sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True))
    tum_ay = set()
    on = []
    for f in dosyalar:
        z = np.load(f)
        if "RL" not in z.files:
            continue
        tum_ay |= {str(g)[:7] for g in z["gunler"]}
        on.append(f)
    aylar = sorted(tum_ay); NA = len(aylar)
    # aylik birikim: [tanim(tam/ilk)][grup][taraf] -> toplam, sayi
    egri = {t: {g: {"L": np.zeros(NA), "S": np.zeros(NA), "n": np.zeros(NA)} for g in GRUP} for t in ("tam", "ilk")}
    sem_tab, ornek, kayit, ikisi = {}, [], [], []
    for f in on:
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        gl = [str(g) for g in z["gunler"]]
        ay = np.array([g[:7] for g in gl]); aix = np.array([aylar.index(a) for a in ay])
        ilk = np.array([g < BOL for g in gl])
        RT, RLT = z["R"], z["RL"]
        nT, nLT, wT, wLT = M[:, :, K["n"]], z["nL"], z["w"], z["wL"]
        g = json.load(open(os.path.join(yatay, f"{sym}.json")))["gun"]
        gd = {r[0]: r for r in g}
        def getiri(m):
            d = [x for x, k in zip(gl, m) if k]
            return round((gd[d[-1]][4] / gd[d[0]][1] - 1) * 100, 1) if d else None
        st = {"gun": len(gl), "hisse_tam": getiri(np.ones(len(gl), bool)), "hisse_ilk": getiri(ilk), "hisse_ikinci": getiri(~ilk), "f": {}}
        for fi in range(len(FILTRE)):
            nS = nT[:, fi] - nLT[:, fi]
            ok = np.flatnonzero((nT[:, fi] >= MIN_N) & (nLT[:, fi] >= MIN_TARAF) & (nS >= MIN_TARAF))
            if not len(ok):
                continue
            RL = RLT[ok, fi, :].astype(np.float32); RS = RT[ok, fi, :].astype(np.float32) - RL
            L, Sh = RL.sum(-1) * 100, RS.sum(-1) * 100
            L1, S1 = RL[:, ilk].sum(-1) * 100, RS[:, ilk].sum(-1) * 100
            L2, S2 = RL[:, ~ilk].sum(-1) * 100, RS[:, ~ilk].sum(-1) * 100
            gr, gr1 = grupla(L, Sh), grupla(L1, S1)
            # ikinci yarida ayrim korunuyor mu
            d1, d2 = L1 - S1, L2 - S2
            kal = {}
            for k in ("LG", "SG"):
                m = gr1 == k
                kal[k] = {"n": int(m.sum()), "ikinci_ayni_yonde_ustun": round(100 * float(np.mean((d2[m] > 0) if k == "LG" else (d2[m] < 0))), 1) if m.any() else None,
                          "ikinci_L_med": round(float(np.median(L2[m]))) if m.any() else None, "ikinci_S_med": round(float(np.median(S2[m]))) if m.any() else None}
            kazL = wLT[ok, fi] / np.maximum(nLT[ok, fi], 1); kazS = (wT[ok, fi] - wLT[ok, fi]) / np.maximum(nS[ok], 1)
            st["f"][str(fi)] = {
                "n": int(len(ok)), "grup": {k: int((gr == k).sum()) for k in GRUP},
                "L_med": round(float(np.median(L))), "S_med": round(float(np.median(Sh))),
                "L_karli": round(100 * float(np.mean(L > 0)), 1), "S_karli": round(100 * float(np.mean(Sh > 0)), 1),
                "kazL": round(100 * float(np.median(kazL)), 1), "kazS": round(100 * float(np.median(kazS)), 1),
                "kor_LS": spear(L, Sh), "kalicilik_fark": spear(d1, d2), "kalicilik_L": spear(L1, L2), "kalicilik_S": spear(S1, S2), "ilk_grup_sonra": kal}
            # aylik egriler (her filtre birlikte)
            ML = np.zeros((len(ok), NA), np.float32); MS = np.zeros_like(ML); var = np.zeros(NA, bool)
            for j in np.unique(aix):
                m = aix == j
                ML[:, j] = RL[:, m].sum(-1) * 100; MS[:, j] = RS[:, m].sum(-1) * 100; var[j] = True
            for t, gg in (("tam", gr), ("ilk", gr1)):
                for k in GRUP:
                    m = gg == k
                    if m.any():
                        E = egri[t][k]
                        E["L"][var] += ML[m][:, var].sum(0); E["S"][var] += MS[m][:, var].sum(0); E["n"][var] += m.sum()
            kayit.append(pd.DataFrame({"sym": sym, "fi": fi, "yontem": P_Y[ok], "tf": P_TF[ok], "gr": gr, "L": L, "S": Sh, "kazL": kazL, "kazS": kazS,
                                       "nL": nLT[ok, fi], "nS": nS[ok]}))
            # ikisinde de kazananlar: skor = min(call, put)
            mn = np.minimum(L, Sh)
            for j in np.flatnonzero(mn > 0)[np.argsort(-mn[mn > 0])][:40]:
                ikisi.append({"sym": sym, "f": fi, "ad": AD[ok[j]], "L": round(float(L[j])), "S": round(float(Sh[j])), "top": round(float(L[j] + Sh[j])),
                              "kazL": round(100 * float(kazL[j])), "kazS": round(100 * float(kazS[j])), "nL": int(nLT[ok[j], fi]), "nS": int(nS[ok[j]]),
                              "L1": round(float(L1[j])), "S1": round(float(S1[j])), "L2": round(float(L2[j])), "S2": round(float(S2[j]))})
            if fi in (0, 3):
                for k, skor in (("LG", L - Sh), ("SG", Sh - L)):
                    m = np.flatnonzero(gr == k)
                    for j in m[np.argsort(-skor[m])][:4]:
                        ornek.append({"grup": k, "sym": sym, "f": fi, "ad": AD[ok[j]], "L": round(float(L[j])), "S": round(float(Sh[j])),
                                      "L1": round(float(L1[j])), "S1": round(float(S1[j])), "L2": round(float(L2[j])), "S2": round(float(S2[j])),
                                      "nL": int(nLT[ok[j], fi]), "nS": int(nS[ok[j]])})
            del RL, RS, ML, MS
        sem_tab[sym] = st
        del RT, RLT
        print(sym, "tamam", flush=True)
    # egri: grup ortalamasi (strateji basina) -> birikimli
    out = {"filtreler": FILTRE, "aylar": aylar, "bol": BOL, "grup_ad": GRUP, "sembol": sem_tab, "egri": {}}
    for t in egri:
        out["egri"][t] = {}
        for k, E in egri[t].items():
            n = np.maximum(E["n"], 1)
            out["egri"][t][k] = {"L": np.round(np.cumsum(E["L"] / n), 1).tolist(), "S": np.round(np.cumsum(E["S"] / n), 1).tolist(), "n": E["n"].astype(int).tolist()}
    D = pd.concat(kayit)
    out["genel"] = {"n": int(len(D)), "grup": {k: int((D.gr == k).sum()) for k in GRUP},
                    "yontem": D.groupby("yontem").gr.value_counts(normalize=True).unstack().mul(100).round(1).to_dict("index"),
                    "tf": D.groupby("tf").gr.value_counts(normalize=True).unstack().mul(100).round(1).to_dict("index"),
                    "filtre": D.groupby("fi").gr.value_counts(normalize=True).unstack().mul(100).round(1).to_dict("index"),
                    "kaz": D.groupby("gr")[["kazL", "kazS"]].median().mul(100).round(1).to_dict("index"),
                    "islem": D.groupby("gr")[["nL", "nS"]].median().round(0).to_dict("index")}
    out["ornek"] = ornek
    out["ikisi"] = sorted(ikisi, key=lambda r: -min(r["L"], r["S"]))[:300]
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", out["genel"]["grup"])


if __name__ == "__main__":
    main(*sys.argv[1:4])
