# -*- coding: utf-8 -*-
"""Bull ve bear listesindeki stratejiler yatay/testere gunlerinde ne yapiyor?
Kullanim: python bot/uzun_testere.py NPZ_KLASOR GUNLUK YATAY ETIKET.json MA_LISTE.json CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum as ma_durum
from uzun_seri import temiz

YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = {f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk": i for i, (tf, y, cfg) in enumerate(S)}
KAT = ["Gün içi testere (dedektör, günün yarısı+)", "Düşük hacim (günün yarısı+)", "Günlük grafikte yatay (20 gün trend verimi < 0,15)",
       "MA 30'a göre kararsız", "Senin işaretlediğin yatay bölgeler", "Hiçbiri (normal gün)"]


def main(klasor, gunluk, yatay, etiket, maliste, cikti):
    L = json.load(open(maliste))["liste"]
    sec = {"bull": L["Her gün (MA öncesi)"], "bear": L["MA 30 · sadece ayı"]}
    E = json.load(open(etiket))
    istek = {}
    for taraf, grup in sec.items():
        for ln, rows in grup.items():
            if ln.startswith("_") or ln.startswith("Kazanma") or ln.startswith("En yüksek"):
                continue
            for r in rows:
                istek.setdefault(r["sym"], set()).add((AD[r["ad"]], FILTRE.index(r["filtre"]), taraf, ln))
    dos = {os.path.basename(f).split("_")[0]: f for f in glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)}
    out = []
    for sym, ks in sorted(istek.items()):
        z = np.load(dos[sym]); gl = [str(x) for x in z["gunler"]]; R = z["R"]
        y = json.load(open(os.path.join(yatay, f"{sym}.json"))); Y = pd.DataFrame(y["gun"], columns=y["kolon"]).set_index("tarih").reindex(gl)
        dj = json.load(open(os.path.join(gunluk, f"{sym}.json"))); g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        c = g.c; er = ((c - c.shift(20)).abs() / c.diff().abs().rolling(20).sum()).shift(1)
        st = pd.Series(ma_durum(c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values
        isaret = np.zeros(len(gl), bool)
        for a, b in E.get(sym, []):
            isaret |= np.array([a <= x <= b for x in gl])
        k = [Y.testere3.fillna(0).values >= 0.5, Y.dusuk_hacim.fillna(0).values >= 0.5, (er.reindex(gl).values < 0.15), st == 2, isaret]
        k.append(~np.any(k, 0))
        for (s_, f_, taraf, ln) in sorted(ks):
            r = R[s_, f_, :].astype(np.float32) * 100
            if taraf == "bear":
                r = np.where(st == 1, r, 0)
            row = {"sym": sym, "taraf": taraf, "liste": ln, "ad": [a for a, i in AD.items() if i == s_][0], "filtre": FILTRE[f_], "toplam": round(float(r.sum())), "kat": []}
            for m in k:
                t = r[m]; n = int((t != 0).sum())
                row["kat"].append({"gun": int(m.sum()), "islem_gunu": n, "kar": round(float(t.sum())), "gun_basi": round(float(t.sum() / max(n, 1)), 1),
                                   "karli_gun": round(100 * float((t > 0).sum() / max(n, 1)), 1)})
            out.append(row)
        print(sym, len(ks), flush=True)
    json.dump(temiz({"kategori": KAT, "satir": out}), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:7])
