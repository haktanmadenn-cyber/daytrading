# -*- coding: utf-8 -*-
"""Dinamik MA testlerini birlestir. Kullanim: python bot/uzun_dinamik_ozet.py KLASOR CIKTI.json"""
import os, sys, json, glob
import numpy as np
import pandas as pd

SEC_SON = "2025-12"


def main(klasor, cikti):
    D = [np.load(f) for f in sorted(glob.glob(os.path.join(klasor, "**", "*.npz"), recursive=True))]
    P = [str(p) for p in D[0]["plan"]]; syms = [str(d["sym"]) for d in D]
    aylar = sorted({str(a) for d in D for a in d["aylar"]}); NA = len(aylar)
    def hiz(d, k):
        X = np.zeros(d[k].shape[:-1] + (NA,), np.float32)
        X[..., [aylar.index(str(a)) for a in d["aylar"]]] = d[k]
        return X
    K = np.stack([hiz(d, "kar") for d in D])     # (sym, plan, 3, NA)
    I = np.stack([hiz(d, "isl") for d in D])     # (sym, plan, NA)
    sec = np.array([a <= SEC_SON for a in aylar]); aktif = K.sum((0, 1, 2)) != 0
    rows = []
    for pi, p in enumerate(P):
        ay = K[:, pi].sum((0, 1)); cum = np.cumsum(ay); dd = float((cum - np.maximum.accumulate(np.maximum(cum, 0))).min())
        t = ay[~sec & aktif]; sm = ay[sec & aktif]
        hs = K[:, pi].sum((1, 2)); ht = K[:, pi][..., ~sec].sum((1, 2))
        gun = np.stack([d["gun"][pi] for d in D]).sum(0)
        rows.append({"plan": p.split("|")[0], "kararsiz": p.split("|")[1], "toplam": round(float(ay.sum())), "secim": round(float(sm.sum())), "test": round(float(t.sum())),
                     "test_karli_ay": int((t > 0).sum()), "test_ay": int(len(t)), "karli_ay": int((ay[aktif] > 0).sum()), "ay": int(aktif.sum()),
                     "en_derin_dusus": round(dd), "test_karli_hisse": int((ht > 0).sum()), "karli_hisse": int((hs > 0).sum()),
                     "islem_ay": round(float(I[:, pi].sum() / max(aktif.sum(), 1))),
                     "boga": round(float(K[:, pi, 0].sum())), "ayi": round(float(K[:, pi, 1].sum())), "kararsiz_kar": round(float(K[:, pi, 2].sum())),
                     "gun_pay": [round(100 * float(x / gun.sum()), 1) for x in gun],
                     "hisse_test": {s: round(float(ht[i])) for i, s in enumerate(syms)}, "hisse_toplam": {s: round(float(hs[i])) for i, s in enumerate(syms)},
                     "birikimli": [round(float(x)) for x in cum]})
    df = pd.DataFrame(rows)
    sk = df.test.rank(ascending=False) + df.test_karli_ay.rank(ascending=False) + df.en_derin_dusus.rank(ascending=False)
    df["skor_sira"] = sk.rank(method="min").astype(int)
    rows = df.sort_values("skor_sira").to_dict("records")
    sec7 = {str(d["sym"]): [list(map(int, x)) for x in d["sec7"]] for d in D}
    json.dump({"aylar": aylar, "semboller": syms, "sec_son": SEC_SON, "plan": rows, "sec7": sec7}, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for r in rows[:30]:
        print(r["skor_sira"], r["plan"], r["kararsiz"], r["toplam"], r["secim"], "->", r["test"], f'{r["test_karli_ay"]}/{r["test_ay"]}', r["en_derin_dusus"], r["test_karli_hisse"], r["islem_ay"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
