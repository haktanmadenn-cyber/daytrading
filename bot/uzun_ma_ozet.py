# -*- coding: utf-8 -*-
"""MA optimizasyon sonuclarini birlestir: secim donemi (<=2025-12) ile en iyiyi sec, 2026'da (gormedigi veri) test et.
Kullanim: python bot/uzun_ma_ozet.py KLASOR CIKTI.json"""
import os, sys, json, glob
import numpy as np
import pandas as pd

SEC_SON = "2025-12"
VARSAYILAN = (50, 20, 5)


def main(klasor, cikti):
    D = [np.load(f) for f in sorted(glob.glob(os.path.join(klasor, "**", "*.npz"), recursive=True))]
    A = [tuple(int(x) for x in a) for a in D[0]["A"]]
    syms = [str(d["sym"]) for d in D]
    aylar = sorted({str(a) for d in D for a in d["aylar"]}); NA = len(aylar)
    sec_m = np.array([a <= SEC_SON for a in aylar])
    def hizala(d, k):
        X = np.zeros((len(A), NA), np.float32)
        ix = [aylar.index(str(a)) for a in d["aylar"]]
        X[:, ix] = d[k]
        return X
    out = {"semboller": syms, "aylar": aylar, "sec_son": SEC_SON, "ayarlar": [list(a) for a in A], "varsayilan": list(VARSAYILAN)}
    vi = A.index(VARSAYILAN)
    for tip in ("T1", "T5"):
        X = np.stack([hizala(d, tip) for d in D])            # (sym, A, NA)
        tum = X.sum(-1); sec = X[:, :, sec_m].sum(-1); test = X[:, :, ~sec_m].sum(-1)
        rows = []
        for ai, a in enumerate(A):
            ay = X[:, ai].sum(0)
            rows.append({"ayar": list(a), "toplam": round(float(tum[:, ai].sum())), "secim": round(float(sec[:, ai].sum())), "test": round(float(test[:, ai].sum())),
                         "karli_hisse": int((tum[:, ai] > 0).sum()), "test_karli_hisse": int((test[:, ai] > 0).sum()),
                         "karli_ay": int((ay[ay != 0] > 0).sum()), "ay": int((ay != 0).sum()),
                         "kararsiz": round(100 * float(np.mean([d["KAP"][ai] for d in D])), 1),
                         "hisse": {s: round(float(tum[i, ai])) for i, s in enumerate(syms)}})
        en = int(np.argmax(sec.sum(0)))
        # hisse bazli: her hisse kendi secim donemine gore en iyi ayar -> test
        hb = {}
        for i, s in enumerate(syms):
            j = int(np.argmax(sec[i])); hb[s] = {"ayar": list(A[j]), "secim": round(float(sec[i, j])), "test": round(float(test[i, j])),
                                                  "varsayilan_test": round(float(test[i, vi])), "en_iyi_test_ayar": list(A[int(np.argmax(test[i]))])}
        rc = float(pd.Series(sec.sum(0)).rank().corr(pd.Series(test.sum(0)).rank()))
        out[tip] = {"tablo": rows, "secilen": {"ayar": list(A[en]), "secim": rows[en]["secim"], "test": rows[en]["test"]},
                    "varsayilan": rows[vi], "hisse_bazli": hb, "hisse_bazli_test_toplam": int(sum(v["test"] for v in hb.values())),
                    "sira_korelasyonu": round(rc, 3), "test_ortanca": round(float(np.median(test.sum(0)))),
                    "test_en_iyi": rows[int(np.argmax(test.sum(0)))]}
        print(tip, "secilen", A[en], rows[en]["secim"], "->", rows[en]["test"], "| varsayilan", rows[vi]["secim"], "->", rows[vi]["test"],
              "| hisse bazli test", out[tip]["hisse_bazli_test_toplam"], "| sira kor", round(rc, 3), flush=True)
    json.dump(out, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
