# -*- coding: utf-8 -*-
"""UZUN TARAMA OZETI: sembol npz'lerinden donem sampiyonlari, seriler, en karlilar, karli/zararli istatistiksel farklar,
orneklem disi test, aylik gelir ve sermaye egrileri. Kullanim: python bot/uzun_ozet.py KLASOR docs/uzun/ozet.json"""
import os, sys, json, glob, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam_uzun import FILTRE, PERIYOT, strateji_listesi

MIN_N = 100                      # ~2,8 yilda en az 100 islem
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
NS = len(S)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
YON = np.array([y for (_, y, _) in S]); TFA = np.array([tf for (tf, _, _) in S]); ILK = np.array([cfg[0] for (_, _, cfg) in S])
YILDIZ = [("GOOGL", 0, "Y2 · RSI 4 · Aday 52.5 · Onay 60 · 30 dk"), ("GOOGL", 0, "Y2 · RSI 4 · Aday 50 · Onay 60 · 30 dk"),
          ("COIN", 0, "Y1 · Aday 3 · Radar 5 · Onay 7 · 30 dk"), ("TSM", 3, "Y2 · RSI 3 · Aday 57.5 · Onay 70 · 30 dk"),
          ("TSM", 3, "Y2 · RSI 3 · Aday 55 · Onay 70 · 30 dk"), ("TSM", 2, "Y2 · RSI 3 · Aday 55 · Onay 70 · 30 dk")]
ADIX = {a: i for i, a in enumerate(AD)}


def rank(a):
    o = np.argsort(a, kind="mergesort"); r = np.empty(len(a)); r[o] = np.arange(len(a))
    # esitlere ortalama sira
    sa = a[o]; i = 0
    while i < len(sa):
        j = i
        while j + 1 < len(sa) and sa[j + 1] == sa[i]:
            j += 1
        if j > i:
            r[o[i:j + 1]] = (i + j) / 2
        i = j + 1
    return r


def mann_whitney(a, b):
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) < 10 or len(b) < 10:
        return None
    r = rank(np.r_[a, b]); ra = r[:len(a)].sum() - len(a) * (len(a) - 1) / 2
    U = ra; mu = len(a) * len(b) / 2; sd = math.sqrt(len(a) * len(b) * (len(a) + len(b) + 1) / 12)
    z = (U - mu) / sd
    cliff = 2 * U / (len(a) * len(b)) - 1
    return {"z": round(float(z), 1), "delta": round(float(cliff), 2), "med_karli": round(float(np.median(a)), 2), "med_zararli": round(float(np.median(b)), 2)}


def spearman(a, b):
    if len(a) < 30:
        return None
    c = np.corrcoef(rank(a), rank(b))[0, 1]
    return None if not np.isfinite(c) else round(float(c), 3)


def main(klasor, cikti):
    dosyalar = sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True))
    out = {"filtreler": FILTRE, "periyot": PERIYOT, "min_n": MIN_N, "sembol": {}, "kalite": {}, "sampiyon": {}, "seri": {},
           "karli_en": {}, "istatistik": {}, "kategori": {}, "yil_kalicilik": {}, "ornek_disi": {}, "aylik": {}, "yildiz": []}
    semb = [os.path.basename(f).split("_")[0] for f in dosyalar]
    aylar = sorted({str(a) for f in dosyalar for a in np.load(f)["aylar"]})
    yillar = sorted({k for f in dosyalar for k in np.load(f).files if k.startswith("yil")})
    out["aylar"] = aylar; out["semboller"] = semb
    kol = None
    H = {fi: collections.defaultdict(list) for fi in range(len(FILTRE))}     # filtre -> alan -> parcalar
    for si, (sym, f) in enumerate(zip(semb, dosyalar)):
        z = np.load(f)
        kol = [str(k) for k in z["kol"]]; K = {k: i for i, k in enumerate(kol)}
        M = z["M"]; G = len(z["gunler"]); ay_ad = len(z["aylar"])
        kal = json.loads(str(z["kalite"]))
        out["kalite"][sym] = {"gun": len(kal), "gecerli": int(sum(1 for k in kal if k[1])),
                              "disari": [[k[0], k[2]] for k in kal if not k[1]], "hy_pay": round(float(z["hy_pay"]) * 100, 1),
                              "ilk": str(z["gunler"][0]) if G else None, "son": str(z["gunler"][-1]) if G else None}
        ay_map = np.array([aylar.index(str(a)) for a in z["aylar"]])
        ozet_f = []
        for fi in range(len(FILTRE)):
            m = M[:, fi, :]
            ok = m[:, K["n"]] >= MIN_N
            top = m[:, K["top"]]
            ozet_f.append({"yeter": int(ok.sum()), "karli_pct": round(float(100 * np.mean(top[ok] > 0)), 1) if ok.any() else None,
                           "medyan": round(float(np.median(top[ok]) * 100)) if ok.any() else None,
                           "en_iyi": round(float(top[ok].max() * 100)) if ok.any() else None})
            ix = np.flatnonzero(ok)
            h = H[fi]
            h["sym"].append(np.full(len(ix), si, np.int16)); h["s"].append(ix.astype(np.int32)); h["M"].append(m[ix])
            h["disi"].append(z["ornek_disi"][ix, fi]); h["ici"].append(z["ornek_ici"][ix, fi]); h["usd"].append(z["usd"][ix, fi])
            h["ay_islem"].append(m[ix, K["n"]] / max(ay_ad, 1))
            for y in yillar:
                h[y].append(z[y][ix, fi] if y in z.files else np.full(len(ix), np.nan, np.float32))
            AUf = np.zeros((len(ix), len(aylar)), np.float32); AUf[:, ay_map] = z["AU"][ix, fi, :]
            h["AU"].append(AUf)
            yk = [y for y in yillar if y in z.files]
            for a, b in zip(yk, yk[1:]):
                c = spearman(z[a][ok, fi], z[b][ok, fi])
                if c is not None:
                    out["yil_kalicilik"].setdefault(str(fi), []).append([sym, a[3:] + "→" + b[3:], c])
        out["sembol"][sym] = ozet_f
        for no, (ys, yf, ya) in enumerate(YILDIZ, 1):
            if ys != sym or ya not in ADIX:
                continue
            s = ADIX[ya]; m = M[s, yf, :]
            eq = np.cumsum(z["R"][s, yf, :].astype(np.float32)) * 100
            out["yildiz"].append({"no": no, "sym": sym, "ad": ya, "f": yf, **{k: round(float(m[i]), 3) for k, i in K.items()},
                                  "disi": round(float(z["ornek_disi"][s, yf]) * 100), "ici": round(float(z["ornek_ici"][s, yf]) * 100),
                                  "usd": round(float(z["usd"][s, yf])),
                                  "aylik": {str(z["aylar"][j]): round(float(z["AU"][s, yf, j])) for j in range(ay_ad)},
                                  "egri": [[str(z["gunler"][i]), round(float(eq[i]))] for i in range(0, G, 5)]})
    out["yildiz"].sort(key=lambda z: z["no"])
    K = {k: i for i, k in enumerate(kol)}
    for fi in range(len(FILTRE)):
        h = {k: np.concatenate(v) for k, v in H[fi].items()}
        if not len(h["s"]):
            continue
        M = h["M"]; col = lambda k: M[:, K[k]]
        def satir(i, P):
            nb = col(f"nb{P}")[i]
            return {"sym": semb[h["sym"][i]], "ad": AD[h["s"][i]], "n": int(col("n")[i]), "kaz": round(float(col("kaz")[i]) * 100),
                    "rr": None if not np.isfinite(col("rr")[i]) else round(float(col("rr")[i]), 2), "top": round(float(col("top")[i]) * 100),
                    "usd": round(float(h["usd"][i])), "t": round(float(col("t")[i]), 2), "karli": int(col(f"karli{P}")[i]), "nb": int(nb),
                    "med": round(float(col(f"med{P}")[i]) * 100), "seri": int(col(f"seri{P}")[i]), "kotu": round(float(col(f"kotu{P}")[i]) * 100),
                    "disi": round(float(h["disi"][i]) * 100), "ici": round(float(h["ici"][i]) * 100), "dd": round(float(col("dd")[i]) * 100),
                    "yil": {y[3:]: (None if not np.isfinite(h[y][i]) else round(float(h[y][i]) * 100)) for y in yillar},
                    "aylik": [round(float(x)) for x in h["AU"][i]]}
        for P in PERIYOT:
            nb = col(f"nb{P}"); oran = np.where(nb > 0, col(f"karli{P}") / np.maximum(nb, 1), 0)
            sira = np.lexsort((-col(f"med{P}"), -oran))[:25]
            out["sampiyon"].setdefault(str(fi), {})[str(P)] = [satir(i, P) for i in sira]
            sira2 = np.lexsort((-col(f"med{P}"), -col(f"seri{P}")))[:25]
            v, c = np.unique(col(f"seri{P}").astype(int), return_counts=True)
            out["seri"].setdefault(str(fi), {})[str(P)] = {"en": [satir(i, P) for i in sira2], "dagilim": [[int(a), int(b)] for a, b in zip(v, c)]}
        out["karli_en"][str(fi)] = [satir(i, 10) for i in np.argsort(-col("top"))[:40]]
        ici, disi = h["ici"], h["disi"]
        sec = np.argsort(-ici)[:50]
        out["ornek_disi"][str(fi)] = {"secilen_disi_ort": round(float(disi[sec].mean() * 100)), "hepsi_disi_ort": round(float(disi.mean() * 100)),
                                      "secilen_disi_karli": round(float(100 * np.mean(disi[sec] > 0))), "hepsi_disi_karli": round(float(100 * np.mean(disi > 0))),
                                      "kalicilik": spearman(ici, disi)}
        karli = col("top") > 0
        st = {}
        for k, a in (("kaz", col("kaz")), ("rr", col("rr")), ("hold", col("hold")), ("giris", col("giris")), ("prim", col("prim")),
                     ("ay_islem", h["ay_islem"]), ("ilk_rsi", ILK[h["s"]].astype(float))):
            r = mann_whitney(a[karli], a[~karli])
            if r:
                st[k] = r
        out["istatistik"][str(fi)] = st
        kat = {}
        for ad, etiket in (("yontem", np.array([YK[y] for y in YON[h["s"]]])), ("tf", np.array([f"{t} dk" for t in TFA[h["s"]]])),
                           ("sembol", np.array([semb[i] for i in h["sym"]]))):
            kat[ad] = sorted([[str(k), int((etiket == k).sum()), round(float(100 * karli[etiket == k].mean()), 1)] for k in np.unique(etiket)], key=lambda x: -x[2])
        out["kategori"][str(fi)] = kat
        en10 = [ADIX[r["ad"]] for r in out["sampiyon"][str(fi)]["10"][:10]]
        sira = np.lexsort((-col("med10"), -np.where(col("nb10") > 0, col("karli10") / np.maximum(col("nb10"), 1), 0)))[:10]
        out["aylik"][str(fi)] = [round(float(x)) for x in h["AU"][sira].sum(0)]
    json.dump(out, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("uzun ozet yazildi:", cikti, len(semb), "sembol")


if __name__ == "__main__":
    os.makedirs(os.path.dirname(sys.argv[2]), exist_ok=True)
    main(sys.argv[1], sys.argv[2])
