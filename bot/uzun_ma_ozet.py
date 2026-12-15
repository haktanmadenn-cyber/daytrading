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
    # ---- en cok kar: ayni anda N strateji (toplam) ----
    NN = [int(x) for x in D[0]["NN"]]
    def hiz(d, k):
        X = np.zeros(d[k].shape[:-1] + (NA,), np.float32)
        X[..., [aylar.index(str(a)) for a in d["aylar"]]] = d[k]
        return X
    TN = np.stack([hiz(d, "TN") for d in D])          # (sym, A, N, grp, NA)
    CN = np.stack([hiz(d, "CN") for d in D])
    tumN = TN.sum((0, 3, 4)); secN = TN[..., sec_m].sum((0, 3, 4)); testN = TN[..., ~sec_m].sum((0, 3, 4))   # (A, N)
    ai, ni = np.unravel_index(int(np.argmax(secN)), secN.shape)
    ay_say = int((~sec_m).sum()); ay_tum = int((TN.sum((0, 1, 2, 3)) != 0).sum())
    def nsat(a_i):
        return [{"n": n, "toplam": round(float(tumN[a_i, j])), "secim": round(float(secN[a_i, j])), "test": round(float(testN[a_i, j])),
                 "islem_gunu_ay": round(float(CN[:, a_i, j].sum() / max(ay_tum, 1))), "boga": round(float(TN[:, a_i, j, 0].sum())), "ayi": round(float(TN[:, a_i, j, 1].sum())),
                 "karli_hisse": int((TN[:, a_i, j].sum((-1, -2)) > 0).sum()), "test_karli_hisse": int((TN[:, a_i, j][..., ~sec_m].sum((-1, -2)) > 0).sum())} for j, n in enumerate(NN)]
    out["N"] = {"secilen": {"ayar": list(A[ai]), "n": NN[ni], "secim": round(float(secN[ai, ni])), "test": round(float(testN[ai, ni]))},
                "secilen_egri": nsat(ai), "varsayilan_egri": nsat(vi),
                "test_en_iyi": {"ayar": list(A[int(np.unravel_index(int(np.argmax(testN)), testN.shape)[0])]), "n": NN[int(np.unravel_index(int(np.argmax(testN)), testN.shape)[1])], "test": round(float(testN.max()))},
                "sira_korelasyonu": round(float(pd.Series(secN.ravel()).rank().corr(pd.Series(testN.ravel()).rank())), 3),
                "ilk20": sorted([{"ayar": list(A[a]), "n": NN[j], "toplam": round(float(tumN[a, j])), "secim": round(float(secN[a, j])), "test": round(float(testN[a, j]))}
                                 for a in range(len(A)) for j in range(len(NN))], key=lambda r: -r["secim"])[:20],
                "aylik_secilen": [round(float(x)) for x in TN[:, ai, ni].sum((0, 1))]}
    # ---- simetri: boga tarafi ile ayi tarafinin en iyi MA'si ayni mi; rejim istatistikleri ----
    bg = TN[:, :, ni, 0].sum((0, -1)); ay = TN[:, :, ni, 1].sum((0, -1))
    REJ = np.stack([d["REJ"] for d in D])             # (sym, A, 7)
    out["simetri"] = {"en_iyi_boga_ayari": list(A[int(np.argmax(bg))]), "en_iyi_ayi_ayari": list(A[int(np.argmax(ay))]),
                      "boga_ayi_kor": round(float(pd.Series(bg).rank().corr(pd.Series(ay).rank())), 3),
                      "secilen_rejim": {s: {"boga": round(100 * float(REJ[i, ai, 0]), 1), "ayi": round(100 * float(REJ[i, ai, 1]), 1), "kararsiz": round(100 * float(REJ[i, ai, 2]), 1),
                                            "boga_seri": round(float(REJ[i, ai, 3]), 1), "ayi_seri": round(float(REJ[i, ai, 4]), 1), "gecis_yil": round(float(REJ[i, ai, 6]), 1),
                                            "boga_kar": round(float(TN[i, ai, ni, 0].sum())), "ayi_kar": round(float(TN[i, ai, ni, 1].sum()))} for i, s in enumerate(syms)},
                      "hisse_en_iyi": {s: list(A[int(np.argmax(TN[i, :, ni].sum((-1, -2))))]) for i, s in enumerate(syms)}}
    print("N secilen", out["N"]["secilen"], "test en iyi", out["N"]["test_en_iyi"], "kor", out["N"]["sira_korelasyonu"], flush=True)
    print("simetri", {k: v for k, v in out["simetri"].items() if k != "secilen_rejim"}, flush=True)
    json.dump(out, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
