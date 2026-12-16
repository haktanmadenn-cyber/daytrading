# -*- coding: utf-8 -*-
"""MA oncesi / sonrasi listeleri: tum hisseler x tum stratejiler x filtreler.
Senaryolar: her gun, MA 30/20/3 (boga+ayi), sadece boga, sadece ayi.
Listeler: istikrarli artan (R2), en cok kazanmis (karli islem gunu payi), en karli (toplam), ucunde birden.
Kullanim: python bot/uzun_ma_liste.py NPZ_KLASOR GUNLUK_KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum as ma_durum
from uzun_seri import temiz

MIN_GUN = 60
SEC_SON = "2025-12"
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
SEN = ["Her gün (MA öncesi)", "MA 30 · boğa+ayı", "MA 30 · sadece boğa", "MA 30 · sadece ayı"]


def main(klasor, gunluk, cikti):
    parca = []
    for f in sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)):
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); gl = [str(x) for x in z["gunler"]]; R = z["R"]
        dj = json.load(open(os.path.join(gunluk, f"{sym}.json")))
        g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values
        sec = np.array([x[:7] <= SEC_SON for x in gl])
        maske = [np.ones(len(gl), bool), st < 2, st == 0, st == 1]
        x = np.arange(len(gl), dtype=np.float64); xc = x - x.mean()
        for fi in range(R.shape[1]):
            r = R[:, fi, :].astype(np.float32) * 100
            d = {"sym": np.full(r.shape[0], sym), "s": np.arange(r.shape[0]), "f": np.full(r.shape[0], fi)}
            for si, m in enumerate(maske):
                rm = np.where(m[None, :], r, 0)
                eq = np.cumsum(rm, 1, dtype=np.float64)
                ec = eq - eq.mean(1, keepdims=True)
                sd = np.sqrt((ec ** 2).mean(1)) * xc.std()
                kor = np.where(sd > 0, (ec * xc[None, :]).mean(1) / np.maximum(sd, 1e-12), 0)
                n = (rm != 0).sum(1)
                d[f"top{si}"] = rm.sum(1); d[f"sec{si}"] = rm[:, sec].sum(1); d[f"test{si}"] = rm[:, ~sec].sum(1)
                d[f"n{si}"] = n; d[f"kaz{si}"] = np.where(n > 0, (rm > 0).sum(1) / np.maximum(n, 1), 0)
                d[f"r2{si}"] = kor ** 2 * np.sign(d[f"top{si}"])
            D = pd.DataFrame(d)
            tut = (D.n0 >= MIN_GUN) & ((D.top0 > 0) | (D.top1 > 0) | (D.top2 > 0) | (D.top3 > 0))
            D = D[tut]
            for c in D.columns:
                if D[c].dtype == np.float64:
                    D[c] = D[c].astype(np.float32)
            parca.append(D)
        print(sym, flush=True)
        del R
    U = pd.concat(parca, ignore_index=True)
    out = {"senaryo": SEN, "sec_son": SEC_SON, "liste": {}}
    for si, sn in enumerate(SEN):
        V = U[(U[f"n{si}"] >= MIN_GUN) & (U[f"top{si}"] > 0)].copy()
        V["uc"] = V[f"r2{si}"].rank(ascending=False) + V[f"kaz{si}"].rank(ascending=False) + V[f"top{si}"].rank(ascending=False)
        L = {"İstikrarlı artan": V.nlargest(5, f"r2{si}"), "En çok kazanmış": V.nlargest(5, f"kaz{si}"),
             "En kârlı": V.nlargest(5, f"top{si}"), "Üçünde birden": V.nsmallest(5, "uc")}
        out["liste"][sn] = {}
        for ln, D in L.items():
            rows = []
            for r in D.itertuples():
                rows.append({"sym": r.sym, "ad": AD[r.s], "filtre": FILTRE[r.f],
                             **{f"{k}{j}": round(float(getattr(r, f"{k}{j}")), 3 if k in ("r2", "kaz") else 0) for j in range(4) for k in ("top", "sec", "test", "n", "kaz", "r2")}})
            out["liste"][sn][ln] = rows
        out["liste"][sn]["_aday"] = int(len(V))
        if si > 0:
            # MA'nin kazanma oranini en cok artirdiklari (once/sonra en az MIN_GUN islem gunu, sonra karli)
            W = V[(V.n0 >= MIN_GUN)].copy()
            W["artis"] = W[f"kaz{si}"] - W.kaz0
            rows = []
            for r in W.nlargest(10, "artis").itertuples():
                rows.append({"sym": r.sym, "ad": AD[r.s], "filtre": FILTRE[r.f], "artis": round(float(r.artis), 3),
                             **{f"{k}{j}": round(float(getattr(r, f"{k}{j}")), 3 if k in ("r2", "kaz") else 0) for j in range(4) for k in ("top", "sec", "test", "n", "kaz", "r2")}})
            out["liste"][sn]["Kazanma oranı en çok artan"] = rows
            # en yuksek kazanma orani (MA sonrasi), en az 100 islem gunu
            rows = []
            for r in V[V[f"n{si}"] >= 100].nlargest(10, f"kaz{si}").itertuples():
                rows.append({"sym": r.sym, "ad": AD[r.s], "filtre": FILTRE[r.f], "artis": round(float(getattr(r, f"kaz{si}") - r.kaz0), 3),
                             **{f"{k}{j}": round(float(getattr(r, f"{k}{j}")), 3 if k in ("r2", "kaz") else 0) for j in range(4) for k in ("top", "sec", "test", "n", "kaz", "r2")}})
            out["liste"][sn]["En yüksek kazanma oranı (100+ işlem günü)"] = rows
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
