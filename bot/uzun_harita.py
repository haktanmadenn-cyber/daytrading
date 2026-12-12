# -*- coding: utf-8 -*-
"""Aylik harita: hisse x ay isi haritasi + her ay icin 'o aya kadar en karli' stratejiler ve sonrasi.
Kullanim: python bot/uzun_harita.py NPZ_KLASOR YATAY_KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_seri import temiz
from uzun_genel import rejim

MIN_N = 60
TOPN = 5
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi(); NS = len(S)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]


def main(klasor, yatay, cikti):
    dos = sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True))
    aylar = sorted({str(g)[:7] for f in dos for g in np.load(f)["gunler"]}); NA = len(aylar)
    syms, MRs, OKs = [], [], []
    isi = {}
    for f in dos:
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        gl = [str(g) for g in z["gunler"]]
        aix = np.array([aylar.index(g[:7]) for g in gl])
        mb, ma = rejim(os.path.join(yatay, f"{sym}.json"), gl)
        R = z["R"]
        MR = np.zeros((NS, R.shape[1], NA), np.float32)
        for fi in range(R.shape[1]):
            r = R[:, fi, :].astype(np.float32)
            for j in np.unique(aix):
                MR[:, fi, j] = r[:, aix == j].sum(-1) * 100
        ok = M[:, :, K["n"]] >= MIN_N
        h = []
        for j in range(NA):
            m = aix == j
            if not m.any():
                h.append(None); continue
            v = MR[ok[:, 0], 0, j]; tr = v != 0
            h.append({"karli": round(100 * float(np.mean(v[tr] > 0)), 1) if tr.any() else None,
                      "medyan": round(float(np.median(v[tr]))) if tr.any() else None,
                      "boga": round(100 * float(mb[m].mean())), "ayi": round(100 * float(ma[m].mean())), "gun": int(m.sum())})
        isi[sym] = h
        syms.append(sym); MRs.append(MR); OKs.append(ok)
        print(sym, "tamam", flush=True)

    def secimler(MRk, ad_ek):
        """MRk: (NS, NF, NA). Her ay icin o aya kadar birikimli en iyi TOPN."""
        C = np.cumsum(MRk, -1)
        tot = C[:, :, -1]
        out = []
        for j in range(NA):
            c = C[:, :, j]
            idx = np.argsort(-c.ravel())[:TOPN]
            L = []
            for k in idx:
                s, fi = np.unravel_index(k, c.shape)
                L.append({"ad": AD[s], "f": int(fi), "kadar": round(float(c[s, fi])),
                          "sonraki_ay": round(float(MRk[s, fi, j + 1])) if j + 1 < NA else None,
                          "sonrasi": round(float(tot[s, fi] - c[s, fi])),
                          "egri": np.round(C[s, fi], 0).astype(int).tolist()})
            a = MRk[:, :, j]
            ay = []
            for k in np.argsort(-a.ravel())[:TOPN]:
                s, fi = np.unravel_index(k, a.shape)
                ay.append({"ad": AD[s], "f": int(fi), "ay": round(float(a[s, fi])), "kadar": round(float(c[s, fi])),
                           "sonraki_ay": round(float(MRk[s, fi, j + 1])) if j + 1 < NA else None})
            out.append({"kadar": L, "ay": ay})
        return out

    sec = {}
    # hisseden bagimsiz: tum hisselerin toplami (yalnizca yeterli islemli hisseler)
    P = np.zeros_like(MRs[0])
    for MR, ok in zip(MRs, OKs):
        P += np.where(ok[:, :, None], MR, 0)
    sec["Tümü"] = secimler(P, "")
    for sym, MR in zip(syms, MRs):
        sec[sym] = secimler(MR, sym)
        print(sym, "secim tamam", flush=True)
    # secim yontemi ne kadar ise yaradi: her ay #1 secilip ertesi ay oynansaydi
    wf = {}
    for k, L in sec.items():
        seri = [x["kadar"][0]["sonraki_ay"] for x in L[5:-1]]      # ilk 6 ay sonrasindan itibaren
        wf[k] = {"aylik": seri, "toplam": int(np.nansum([v for v in seri if v is not None])),
                 "karli_ay": int(sum(1 for v in seri if v and v > 0)), "ay": len(seri)}
    json.dump(temiz({"aylar": aylar, "semboller": syms, "filtreler": FILTRE, "isi": isi, "secim": sec, "ileri": wf}),
              open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", {k: v["toplam"] for k, v in wf.items()})


if __name__ == "__main__":
    main(*sys.argv[1:4])
