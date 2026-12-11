# -*- coding: utf-8 -*-
"""Sembol etkisini cikararak teknik karsilastirma: her sembolde stratejileri kendi icinde yuzdelik siraya koy,
sonra stratejiyi / teknik gruplarini semboller arasi ortalama yuzdelikle degerlendir.
Kullanim: python bot/uzun_teknik.py KLASOR docs/uzun/teknik.json"""
import os, sys, json, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi

MIN_N = 100
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi(); NS = len(S)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]


def main(klasor, cikti):
    dos = sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True))
    NF = len(FILTRE)
    pct = np.full((len(dos), NS, NF), np.nan, np.float32)      # sembol ici yuzdelik (toplam kar)
    pct_kaz = np.full_like(pct, np.nan); top = np.full_like(pct, np.nan); kaz = np.full_like(pct, np.nan)
    disi = np.full_like(pct, np.nan); dk10 = np.full_like(pct, np.nan); rr = np.full_like(pct, np.nan)
    yil = collections.defaultdict(lambda: np.full((len(dos), NS, NF), np.nan, np.float32))
    for si, f in enumerate(dos):
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        for fi in range(NF):
            ok = M[:, fi, K["n"]] >= MIN_N
            if ok.sum() < 30:
                continue
            t = M[:, fi, K["top"]]
            r = np.argsort(np.argsort(t[ok])) / (ok.sum() - 1)
            pct[si, ok, fi] = r
            top[si, ok, fi] = t[ok]; kaz[si, ok, fi] = M[ok, fi, K["kaz"]]; rr[si, ok, fi] = M[ok, fi, K["rr"]]
            disi[si, ok, fi] = z["ornek_disi"][ok, fi]
            nb = M[ok, fi, K["nb10"]]; dk10[si, ok, fi] = np.where(nb > 0, M[ok, fi, K["karli10"]] / np.maximum(nb, 1), np.nan)
            for k in z.files:
                if k.startswith("yil"):
                    yil[k][si, ok, fi] = z[k][ok, fi]
    out = {"filtreler": FILTRE, "sembol_sayisi": len(dos), "strateji": {}, "grup": {}}
    YON = np.array([y for (_, y, _) in S]); TFA = np.array([tf for (tf, _, _) in S])
    for fi in range(NF):
        P = pct[:, :, fi]; kac = np.sum(~np.isnan(P), 0)
        ort = np.nanmean(np.where(np.isnan(P), np.nan, P), 0)
        karli_sem = np.nansum(top[:, :, fi] > 0, 0)
        ust = np.nansum(P >= 0.75, 0)
        sira = [i for i in np.argsort(-np.nan_to_num(ort, nan=-1)) if kac[i] >= 12][:40]
        L = []
        for i in sira:
            yy = {k[3:]: round(float(np.nansum(v[:, i, fi]) * 100)) for k, v in sorted(yil.items())}
            L.append({"ad": AD[i], "sembol": int(kac[i]), "ort_yuzdelik": round(float(ort[i]) * 100, 1), "ust_ceyrek": int(ust[i]),
                      "karli_sembol": int(karli_sem[i]), "kaz": round(float(np.nanmedian(kaz[:, i, fi])) * 100, 1),
                      "rr": round(float(np.nanmedian(rr[:, i, fi])), 2), "karli10": round(float(np.nanmedian(dk10[:, i, fi])) * 100),
                      "top_toplam": round(float(np.nansum(top[:, i, fi])) * 100), "disi_toplam": round(float(np.nansum(disi[:, i, fi])) * 100), "yil": yy})
        out["strateji"][str(fi)] = L
        # teknik gruplari
        g = {}
        def ekle(ad, maske):
            m = maske & (kac >= 12)
            if m.sum() < 5:
                return
            g[ad] = {"n": int(m.sum()), "ort_yuzdelik": round(float(np.nanmean(ort[m])) * 100, 1),
                     "karli_sembol_pay": round(float(np.nanmean(karli_sem[m] / np.maximum(kac[m], 1))) * 100, 1),
                     "kaz": round(float(np.nanmean(np.nanmedian(kaz[:, m, fi], 0))) * 100, 1)}
        for y in YK:
            ekle(f"yöntem: {YK[y]}", YON == y)
        for tf in T.TF_LISTESI:
            ekle(f"zaman dilimi: {tf} dk", TFA == tf)
        ILK = np.array([cfg[0] for (_, _, cfg) in S])
        for a, b in ((2, 3), (3, 5), (5, 8), (8, 15), (15, 51)):
            ekle(f"ilk RSI periyodu: {a}–{b - 1}", (ILK >= a) & (ILK < b))
        m2 = YON == "m2"
        for lv in sorted({cfg[3] for (_, y, cfg) in S if y == "m2"}):
            ekle(f"Y2 onay seviyesi: {lv}", m2 & np.array([y == "m2" and cfg[3] == lv for (_, y, cfg) in S]))
        for lv in sorted({cfg[2] for (_, y, cfg) in S if y == "m2"}):
            ekle(f"Y2 aday seviyesi: {lv}", m2 & np.array([y == "m2" and cfg[2] == lv for (_, y, cfg) in S]))
        out["grup"][str(fi)] = g
    json.dump(out, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("teknik ozeti yazildi")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
