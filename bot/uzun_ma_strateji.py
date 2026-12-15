# -*- coding: utf-8 -*-
"""Secilen MA ayari ile her strateji tek tek: her hisse ve hisseden bagimsiz, boga ve ayi gunlerinde.
Kullanim: python bot/uzun_ma_strateji.py NPZ_KLASOR GUNLUK_KLASOR CIKTI.json UZUN KISA EGIM"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum, MIN_N
from uzun_seri import temiz

BOL = "2025-07-01"
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]


def main(klasor, gunluk, cikti, L, Sk, k):
    L, Sk, k = int(L), int(Sk), int(k)
    out = {"ayar": [L, Sk, k], "bol": BOL, "hisse": {}, "bagimsiz": {}}
    HB = {}
    for f in sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)):
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); K = {str(x): i for i, x in enumerate(z["kol"])}; M = z["M"]
        gl = [str(g) for g in z["gunler"]]
        d = json.load(open(os.path.join(gunluk, f"{sym}.json")))
        g = pd.DataFrame(d["gun"], columns=d["kolon"]).set_index("tarih")
        st = pd.Series(durum(g.c.values, L, Sk, k), index=g.index).reindex(gl).fillna(2).astype(int).values
        ilk = np.array([x < BOL for x in gl]); ay = np.array([x[:7] for x in gl]); aylar = sorted(set(ay))
        ok = M[:, :, K["n"]] >= MIN_N
        R = z["R"]
        res = {}
        for grp, ad in ((0, "boga"), (1, "ayi")):
            m = st == grp
            top = np.zeros(ok.shape, np.float32); t1 = np.zeros_like(top); t2 = np.zeros_like(top); n = np.zeros_like(top); w = np.zeros_like(top); km = np.zeros_like(top)
            for fi in range(R.shape[1]):
                r = R[:, fi, :].astype(np.float32) * 100
                rm = r[:, m]
                top[:, fi] = rm.sum(-1); t1[:, fi] = r[:, m & ilk].sum(-1); t2[:, fi] = r[:, m & ~ilk].sum(-1)
                n[:, fi] = (rm != 0).sum(-1); w[:, fi] = (rm > 0).sum(-1)
                aysum = np.stack([r[:, m & (ay == a)].sum(-1) for a in aylar], -1)
                km[:, fi] = (aysum > 0).sum(-1) / np.maximum((aysum != 0).sum(-1), 1)
            top[~ok] = -1e9
            HB.setdefault(ad, []).append((sym, np.where(ok, top, 0), np.where(ok, t1, 0), np.where(ok, t2, 0), np.where(ok, n, 0)))
            def satir(i):
                s_, fi = np.unravel_index(i, top.shape)
                return {"ad": AD[s_], "filtre": FILTRE[fi], "toplam": round(float(top[s_, fi])), "islem_gunu": int(n[s_, fi]), "kazanan_gun": int(w[s_, fi]),
                        "ilk": round(float(t1[s_, fi])), "ikinci": round(float(t2[s_, fi])), "karli_ay": round(100 * float(km[s_, fi]))}
            en = np.argsort(-top.ravel())[:15]
            # sik islem acip karli olanlar: iki donemde de karli, islem gunu en cok
            uy = np.flatnonzero(((t1 > 0) & (t2 > 0) & ok).ravel())
            sik = uy[np.argsort(-n.ravel()[uy])][:15]
            res[ad] = {"gun": int(m.sum()), "en_karli": [satir(i) for i in en], "en_sik_karli": [satir(i) for i in sik],
                       "karli_pay": round(100 * float((top[ok] > 0).mean()), 1)}
        out["hisse"][sym] = res
        print(sym, {a: (r["gun"], r["en_karli"][0]["toplam"]) for a, r in res.items()}, flush=True)
        del R
    # hisseden bagimsiz: ayni strateji tum hisselerde toplam
    for ad, L_ in HB.items():
        Tt = sum(x[1] for x in L_); T1 = sum(x[2] for x in L_); T2 = sum(x[3] for x in L_); N = sum(x[4] for x in L_)
        kh = sum((x[1] > 0).astype(int) for x in L_)
        sk = kh * 1e6 + Tt
        rows = []
        for i in np.argsort(-sk.ravel())[:20]:
            s_, fi = np.unravel_index(i, Tt.shape)
            rows.append({"ad": AD[s_], "filtre": FILTRE[fi], "karli_hisse": int(kh[s_, fi]), "toplam": round(float(Tt[s_, fi])), "ilk": round(float(T1[s_, fi])),
                         "ikinci": round(float(T2[s_, fi])), "islem_gunu": int(N[s_, fi]),
                         "hisse": {x[0]: round(float(x[1][s_, fi])) for x in L_}})
        out["bagimsiz"][ad] = rows
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:7])
