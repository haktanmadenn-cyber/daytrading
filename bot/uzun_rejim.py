# -*- coding: utf-8 -*-
"""Boga / ayi gunlerine gore strateji basarisi. Gun sinifi (gunun acilis->kapanis degisimi, sonradan bakisla):
boga >= +ESIK, ayi <= -ESIK. Her strateji x filtre icin boga ve ayi gunlerindeki toplam/ortalama getiri.
Kullanim: python bot/uzun_rejim.py KLASOR YATAY_KLASOR docs/uzun/rejim.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi

ESIK = 0.5
MIN_N = 100
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi(); NS = len(S)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]


def main(klasor, yatay, cikti):
    out = {"esik": ESIK, "filtreler": FILTRE, "sembol": {}, "en_iyi": {}, "aapl": {}}
    havuz = {fi: [] for fi in range(len(FILTRE))}
    for f in sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)):
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        yj = os.path.join(yatay, f"{sym}.json")
        if not os.path.exists(yj):
            continue
        oc = {r[0]: (r[1], r[4]) for r in json.load(open(yj))["gun"]}
        gl = [str(g) for g in z["gunler"]]
        deg = np.array([(oc[g][1] / oc[g][0] - 1) * 100 if g in oc else 0.0 for g in gl])
        boga, ayi = deg >= ESIK, deg <= -ESIK
        R = z["R"].astype(np.float32)
        Rb = R[:, :, boga].sum(-1); Ra = R[:, :, ayi].sum(-1)
        nb, na = int(boga.sum()), int(ayi.sum())
        sem = {"gun": len(gl), "boga_gun": nb, "ayi_gun": na, "f": []}
        for fi in range(len(FILTRE)):
            ok = M[:, fi, K["n"]] >= MIN_N
            if not ok.any():
                sem["f"].append(None); continue
            b = Rb[ok, fi] / max(nb, 1) * 100; a = Ra[ok, fi] / max(na, 1) * 100     # gun basina $ (100 $/islem)
            sem["f"].append({"yeter": int(ok.sum()), "boga_karli": round(float(np.mean(b > 0)) * 100, 1), "ayi_karli": round(float(np.mean(a > 0)) * 100, 1),
                             "ikisi_karli": round(float(np.mean((b > 0) & (a > 0))) * 100, 1),
                             "boga_medyan": round(float(np.median(Rb[ok, fi]) * 100)), "ayi_medyan": round(float(np.median(Ra[ok, fi]) * 100)),
                             "toplam_medyan": round(float(np.median(M[ok, fi, K["top"]]) * 100)), "karli_pct": round(float(np.mean(M[ok, fi, K["top"]] > 0)) * 100, 1)})
            ix = np.flatnonzero(ok)
            skor = np.minimum(b, a)
            for j in np.argsort(-skor)[:15]:
                i = ix[j]
                havuz[fi].append({"sym": sym, "ad": AD[i], "n": int(M[i, fi, K["n"]]), "kaz": round(float(M[i, fi, K["kaz"]]) * 100), "rr": round(float(M[i, fi, K["rr"]]), 2),
                                  "boga": round(float(Rb[i, fi]) * 100), "ayi": round(float(Ra[i, fi]) * 100), "boga_gun": round(float(b[j]), 2), "ayi_gun": round(float(a[j]), 2),
                                  "top": round(float(M[i, fi, K["top"]]) * 100), "disi": round(float(z["ornek_disi"][i, fi]) * 100), "skor": round(float(skor[j]), 2)})
            if sym == "AAPL":
                t = M[ok, fi, K["top"]]
                out["aapl"][str(fi)] = {"en_karli": [{"ad": AD[ix[j]], "n": int(M[ix[j], fi, K["n"]]), "top": round(float(t[j]) * 100), "kaz": round(float(M[ix[j], fi, K["kaz"]]) * 100),
                                                      "rr": round(float(M[ix[j], fi, K["rr"]]), 2), "boga": round(float(Rb[ix[j], fi]) * 100), "ayi": round(float(Ra[ix[j], fi]) * 100),
                                                      "disi": round(float(z["ornek_disi"][ix[j], fi]) * 100), "karli10": f"{int(M[ix[j], fi, K['karli10']])}/{int(M[ix[j], fi, K['nb10']])}"}
                                                     for j in np.argsort(-t)[:10]]}
        out["sembol"][sym] = sem
        print(sym, "tamam", flush=True)
    for fi, L in havuz.items():
        out["en_iyi"][str(fi)] = sorted(L, key=lambda r: -r["skor"])[:30]
    json.dump(out, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
