# -*- coding: utf-8 -*-
"""Strateji x trend kurali kombinasyonlarini birlestir. Kullanim: python bot/uzun_strateji_ma_ozet.py KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_seri import temiz

YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
GAD = ["Genel (en iyi kural, MA yok dahil)", "Bull sniper (sadece boğa günleri)", "Bear sniper (sadece ayı günleri)"]
SEC_AY, TEST_AY = 23, 12


def main(klasor, cikti):
    D = [np.load(f) for f in sorted(glob.glob(os.path.join(klasor, "**", "*.npz"), recursive=True))]
    kural = [str(k) for k in D[0]["kural"]]
    out = {"kural_sayisi": len(kural), "gruplar": {}}
    def df(gi):
        P = []
        for d in D:
            E = d[f"E{gi}"]
            P.append(pd.DataFrame(E, columns=["f", "s", "j", "sec", "test", "sec0", "test0", "kaz", "kaz0", "n", "n0"]).assign(sym=str(d["sym"])))
        X = pd.concat(P, ignore_index=True)
        X["iki"] = np.minimum(X.sec / SEC_AY, X.test / TEST_AY) * 12       # iki donemde de aylik ortalama, yilliga cevrilmis
        return X
    def satir(r):
        return {"sym": r.sym, "ad": AD[int(r.s)], "filtre": FILTRE[int(r.f)], "kural": kural[int(r.j)], "secim": round(float(r.sec)), "test": round(float(r.test)),
                "maysiz_secim": round(float(r.sec0)), "maysiz_test": round(float(r.test0)), "kaz": round(100 * float(r.kaz), 1), "kaz0": round(100 * float(r.kaz0), 1),
                "islem_gunu": int(r.n), "iki_donem_yillik": round(float(r.iki))}
    for gi, ad in enumerate(GAD):
        X = df(gi)
        V = X[(X.sec > 0)]
        top_sec = V.nlargest(15, "sec"); top_iki = V.nlargest(15, "iki")
        fark = V[V.j != 0]
        g = {"aday": int(len(V)),
             "secime_gore_en_iyi": [satir(r) for r in top_sec.itertuples()],
             "iki_donemde_en_iyi": [satir(r) for r in top_iki.itertuples()],
             "kural_sikligi_ilk100": pd.Series([kural[int(j)] for j in V.nlargest(100, "iki").j]).value_counts().head(10).to_dict(),
             "test_ortalama": round(float(V.test.mean()), 1), "test_karli_pay": round(100 * float((V.test > 0).mean()), 1),
             "ilk1yuzde_test_karli_pay": round(100 * float((V.nlargest(max(len(V) // 100, 1), "sec").test > 0).mean()), 1),
             "ilk1yuzde_test_ort": round(float(V.nlargest(max(len(V) // 100, 1), "sec").test.mean()), 1)}
        if gi == 0:
            g["ma_testte_maysizi_gecme_payi"] = round(100 * float((fark.test > fark.test0).mean()), 1) if len(fark) else None
            g["ma_secilen_pay"] = round(100 * float(len(fark) / max(len(V), 1)), 1)
            W = V[(V.n >= 100) & (V.n0 >= 100) & (V.test > 0)].copy(); W["artis"] = W.kaz - W.kaz0
            g["kazanma_orani_en_cok_artan"] = [satir(r) | {"artis": round(100 * float(r.artis), 1)} for r in W.nlargest(15, "artis").itertuples()]
            g["en_yuksek_kazanma_orani"] = [satir(r) for r in W.nlargest(15, "kaz").itertuples()]
        out["gruplar"][ad] = g
        print(ad, g["aday"], g.get("ma_testte_maysizi_gecme_payi"), g["ilk1yuzde_test_karli_pay"], g["ilk1yuzde_test_ort"], flush=True)
    # toplamda en iyi kombinasyonlar (tum donem, iyimser)
    H = pd.concat([pd.DataFrame(d["H"], columns=["f", "s", "j", "sec", "test", "kaz", "n", "sec0", "test0", "kaz0"]).assign(sym=str(d["sym"])) for d in D], ignore_index=True)
    H["top"] = H.sec + H.test
    H = H.sort_values("top", ascending=False).drop_duplicates(["sym", "s", "f"]).head(20)
    out["toplamda_en_iyi"] = [{"sym": r.sym, "ad": AD[int(r.s)], "filtre": FILTRE[int(r.f)], "kural": kural[int(r.j)], "toplam": round(float(r.top)),
                               "secim": round(float(r.sec)), "test": round(float(r.test)), "maysiz_toplam": round(float(r.sec0 + r.test0)), "kaz": round(100 * float(r.kaz), 1),
                               "kaz0": round(100 * float(r.kaz0), 1), "islem_gunu": int(r.n)} for r in H.itertuples()]
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
