# -*- coding: utf-8 -*-
"""Hisseden bagimsiz basari: ayni strateji ayari kac hissede kazandi (iki donemde de)?
Kullanim: python bot/uzun_genel.py NPZ_KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_seri import temiz

MIN_N = 60
BOL = "2025-07-01"
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]


def main(klasor, cikti):
    syms, TOP, T1, T2, OK, PR, NN, KZ, TL, TS = [], [], [], [], [], [], [], [], [], []
    for f in sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)):
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        gl = np.array([str(g) for g in z["gunler"]]); ilk = gl < BOL
        R = z["R"]
        t = np.zeros(M.shape[:2], np.float32); t1 = np.zeros_like(t); t2 = np.zeros_like(t)
        tl = np.zeros_like(t)
        for fi in range(M.shape[1]):
            r = R[:, fi, :].astype(np.float32)
            t[:, fi] = r.sum(-1) * 100; t1[:, fi] = r[:, ilk].sum(-1) * 100; t2[:, fi] = r[:, ~ilk].sum(-1) * 100
            if "RL" in z.files:
                tl[:, fi] = z["RL"][:, fi, :].astype(np.float32).sum(-1) * 100
        syms.append(sym); TOP.append(t); T1.append(t1); T2.append(t2); OK.append(M[:, :, K["n"]] >= MIN_N)
        PR.append(M[:, :, K["prim"]]); NN.append(M[:, :, K["n"]]); KZ.append(M[:, :, K["kaz"]]); TL.append(tl); TS.append(t - tl)
        print(sym, "tamam", flush=True)
    TOP, T1, T2, OK, PR, NN, KZ, TL, TS = map(np.stack, (TOP, T1, T2, OK, PR, NN, KZ, TL, TS))
    ilk_bos = np.array([np.all(T1[i] == 0) for i in range(len(syms))])      # SNDK: ilk donem verisi yok
    nv = OK.sum(0)
    karli = (OK & (TOP > 0)).sum(0)
    ikisi = (OK & (T1 > 0) & (T2 > 0)).sum(0)
    T2v = np.where(OK, T2, np.nan); TOPv = np.where(OK, TOP, np.nan)
    med = np.nanmedian(TOPv, 0); med2 = np.nanmedian(T2v, 0); enk = np.nanmin(TOPv, 0); top = np.nansum(TOPv, 0)
    sec = nv >= 7
    skor = np.where(sec, karli * 1000 + ikisi * 100 + np.clip(med, -99, 99) / 100, -1e9)
    L = []
    for idx in np.argsort(-skor.ravel())[:60]:
        s, fi = np.unravel_index(idx, skor.shape)
        if skor[s, fi] < 0:
            break
        L.append({"ad": AD[s], "f": int(fi), "filtre": FILTRE[fi], "gecerli": int(nv[s, fi]), "karli": int(karli[s, fi]), "ikisi": int(ikisi[s, fi]),
                  "medyan": round(float(med[s, fi])), "medyan_ikinci": round(float(med2[s, fi])), "en_kotu": round(float(enk[s, fi])), "toplam": round(float(top[s, fi])),
                  "prim": round(float(np.nanmedian(np.where(OK[:, s, fi], PR[:, s, fi], np.nan)))),
                  "islem_ay": round(float(np.nanmedian(np.where(OK[:, s, fi], NN[:, s, fi], np.nan))) / 34, 1),
                  "kaz": round(100 * float(np.nanmedian(np.where(OK[:, s, fi], KZ[:, s, fi], np.nan)))),
                  "call": round(float(np.nansum(np.where(OK[:, s, fi], TL[:, s, fi], np.nan)))), "put": round(float(np.nansum(np.where(OK[:, s, fi], TS[:, s, fi], np.nan)))),
                  "sembol": {syms[i]: round(float(TOP[i, s, fi])) for i in range(len(syms)) if OK[i, s, fi]}})
    dag = {str(k): int((sec & (karli == k)).sum()) for k in range(0, len(syms) + 1)}
    json.dump(temiz({"semboller": syms, "bol": BOL, "dagilim_karli_sembol": dag, "liste": L}), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", dag)


if __name__ == "__main__":
    main(*sys.argv[1:3])
