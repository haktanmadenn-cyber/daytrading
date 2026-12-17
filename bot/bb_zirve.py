# -*- coding: utf-8 -*-
"""Bull/Bear canli listesindeki stratejilerin backtest zirveleri.
Her strateji: zirve kar + tarihi, bugunku kar, zirveden uzaklik, en buyuk dusus, en iyi gun / ay.
Kullanim: python bot/bb_zirve.py NPZ_KLASOR GUNLUK_KLASOR CIKTI.json"""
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
CANLI = {"Yok": "Yok", "14:00'ten sonra girme": "14:00 sonrası girme",
         "VWAP 0,5–1σ arasında girme (dar ölü bölge, saat sınırı yok)": "VWAP 0,5–1σ'da girme",
         "14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge)": "14:00 + VWAP 0,5–1σ",
         "14:00 sonrası + VWAP'a yapışık girme (ikisi)": "14:00 + VWAP 0–1σ",
         "Düşük hacim / testere (HY)": "Düşük hacim + aşırı yatay kapalı",
         "14:00 + VWAP 0,5–1σ + HY": "14:00 + VWAP 0,5–1σ + düşük hacim/yatay kapalı"}


def main(klasor, gunluk, cikti):
    BB = json.load(open(os.path.join(os.path.dirname(cikti), "..", "veri", "bullbear.json"), encoding="utf-8"))
    dosya = {os.path.basename(f).split("_")[0]: f for f in glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)}
    out = []
    GS = {"tarih": {}, "seri": {}}
    for sym in sorted({b["sembol"] for b in BB}):
        z = np.load(dosya[sym]); gl = [str(x) for x in z["gunler"]]; R = z["R"]
        dj = json.load(open(os.path.join(gunluk, f"{sym}.json")))
        g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values
        GS["tarih"][sym] = gl
        for b in [b for b in BB if b["sembol"] == sym]:
            r = R[AD[b["strateji"]], FILTRE.index(CANLI[b["filtre"]]), :].astype(np.float64) * 100
            if b["taraf"] == "bear":
                r = np.where(st == 1, r, 0)
            GS["seri"][str(b["no"])] = [round(float(v), 1) for v in r]
            eq = np.cumsum(r)
            iz = int(np.argmax(eq)); tepe = np.maximum.accumulate(eq); dd = eq - tepe; idd = int(np.argmin(dd))
            idd0 = int(np.argmax(eq[:idd + 1])) if idd > 0 else 0
            ay = pd.Series(r, index=[x[:7] for x in gl]).groupby(level=0).sum()
            gu = int(np.argmax(r))
            # zirveden sonra kac islem gunu gecti
            sonra = int((r[iz + 1:] != 0).sum())
            out.append({"no": b["no"], "taraf": b["taraf"], "liste": b["liste"], "sembol": sym, "strateji": b["strateji"], "filtre": b["filtre"],
                        "zirve": round(float(eq[iz]), 0), "zirve_tarih": gl[iz], "son": round(float(eq[-1]), 0), "son_tarih": gl[-1],
                        "zirveden": round(float(eq[-1] - eq[iz]), 0), "zirve_sonrasi_islem_gunu": sonra,
                        "max_dusus": round(float(dd[idd]), 0), "dusus_bas": gl[idd0], "dusus_dip": gl[idd],
                        "en_iyi_gun": round(float(r[gu]), 0), "en_iyi_gun_tarih": gl[gu],
                        "en_iyi_ay": round(float(ay.max()), 0), "en_iyi_ay_tarih": str(ay.idxmax()),
                        "hafta": [[gl[i], round(float(eq[i]), 0)] for i in range(0, len(gl), 5)] + [[gl[-1], round(float(eq[-1]), 0)]]})
        print(sym, flush=True)
    out.sort(key=lambda x: x["no"])
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(temiz(GS), open(os.path.join(os.path.dirname(cikti), "bb_gunluk.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:4])
