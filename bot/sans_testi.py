# -*- coding: utf-8 -*-
"""Sans testi (White Reality Check / Hansen SPA mantigi).
Soru: 'Hicbir stratejinin gercek avantaji olmasaydi, bu kadar cok strateji arasindan en iyisi yine de ne kadar kar gosterirdi?'
Her stratejinin gunluk getirisinden kendi ortalamasi cikarilir (avantaj = 0), gunler 10'lu bloklar halinde yeniden cekilir
(butun strateji ve hisseler icin ayni gunler: aralarindaki iliski korunur), en iyi stratejinin kari ve t degeri kaydedilir.
Kullanim: python bot/sans_testi.py NPZ_KLASOR GUNLUK_KLASOR BULLBEAR.json CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum as ma_durum
from uzun_seri import temiz
from tp_karsilastir import UZUN

YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
AIX = {a: i for i, a in enumerate(AD)}
B, BLOK, MIN_GUN = 1000, 10, 60


def main(klasor, gunluk, bbf, cikti):
    dosya = {os.path.basename(f).split("_")[0]: f for f in glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)}
    syms = sorted(dosya)
    tum = sorted({str(x) for f in dosya.values() for x in np.load(f)["gunler"]}); ix = {x: i for i, x in enumerate(tum)}
    G = len(tum); rng = np.random.default_rng(11)
    W = np.zeros((G, B), np.float32)
    nb = int(np.ceil(G / BLOK))
    for b in range(B):
        bas = rng.integers(0, G, nb)
        g = ((bas[:, None] + np.arange(BLOK)[None, :]) % G).ravel()[:G]
        W[:, b] = np.bincount(g, minlength=G)
    BB = [b for b in json.load(open(bbf, encoding="utf-8")) if b["filtre"] in UZUN]
    out = {"B": B, "blok": BLOK, "gun": G, "semboller": syms, "sembol": {}, "bizim": []}
    MT = {r: np.full(B, -1e18) for r in ("bull", "bear")}; MK = {r: np.full(B, -1e18) for r in ("bull", "bear")}
    # Hansen SPA: kotu stratejiler (ortalamasi eksi olanlar) kendi eksi ortalamasiyla kalir -> sans esigi duser (hosgorulu)
    HT = {r: np.full(B, -1e18) for r in ("bull", "bear")}; HK = {r: np.full(B, -1e18) for r in ("bull", "bear")}
    AKT = {"SNDK", "MSTR", "COIN", "PLTR", "MU", "AMD", "TSLA", "AVGO", "NVDA"}
    A9 = {r: np.full(B, -1e18) for r in ("bull", "bear")}
    ORT = {r: [0.0, 0.0, 0] for r in ("bull", "bear")}      # toplam kar, islem gunu, n
    ENT = {r: [] for r in ("bull", "bear")}
    say = {r: 0 for r in ("bull", "bear")}
    for sym in syms:
        z = np.load(dosya[sym]); gl = [str(x) for x in z["gunler"]]; R = z["R"]
        dj = json.load(open(os.path.join(gunluk, f"{sym}.json")))
        g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values
        w = W[[ix[x] for x in gl], :]
        out["sembol"][sym] = {}
        for rj in ("bull", "bear"):
            m = np.ones(len(gl), bool) if rj == "bull" else st == 1
            wm = w[m]                                      # sadece oynanan gunler
            mk = np.full(B, -1e18); mt = np.full(B, -1e18); hk = np.full(B, -1e18); ht = np.full(B, -1e18); en = []
            nn = 0
            for fi in range(R.shape[1]):
                x = R[:, fi, :][:, m].astype(np.float32) * 100
                n = (x != 0).sum(1); tut = np.flatnonzero(n >= MIN_GUN)
                if len(tut) == 0:
                    continue
                x = x[tut]; nn += len(tut)
                top = x.sum(1); ort = x.mean(1, keepdims=True); x0 = x - ort
                sd = np.sqrt((x0 ** 2).sum(1)) + 1e-9          # toplamin standart hatasi
                bt = x0 @ wm                                   # [N, B] avantajsiz dunya
                mk = np.maximum(mk, bt.max(0)); mt = np.maximum(mt, (bt / sd[:, None]).max(0))
                h = bt + np.minimum(ort, 0) * wm.sum(0)[None, :]
                hk = np.maximum(hk, h.max(0)); ht = np.maximum(ht, (h / sd[:, None]).max(0))
                ORT[rj][0] += float(top.sum()); ORT[rj][1] += float(n[tut].sum()); ORT[rj][2] += len(tut)
                t = top / sd
                for j in np.argsort(-t)[:5]:
                    en.append((float(t[j]), float(top[j]), int(tut[j]), fi))
                for j in np.argsort(-top)[:5]:
                    en.append((float(t[j]), float(top[j]), int(tut[j]), fi))
                for b in BB:
                    if b["sembol"] == sym and b["taraf"] == rj and FILTRE.index(UZUN[b["filtre"]]) == fi:
                        s = AIX[b["strateji"]]; k = np.flatnonzero(tut == s)
                        if len(k):
                            j = int(k[0])
                            out["bizim"].append({"no": b["no"], "sym": sym, "taraf": rj, "ad": AD[s], "filtre": FILTRE[fi], "toplam": round(float(top[j])), "t": round(float(t[j]), 2),
                                                 "tek_p": round(float((bt[j] >= top[j]).mean()), 4)})
            MT[rj] = np.maximum(MT[rj], mt); MK[rj] = np.maximum(MK[rj], mk); say[rj] += nn
            HT[rj] = np.maximum(HT[rj], ht); HK[rj] = np.maximum(HK[rj], hk)
            if sym in AKT:
                A9[rj] = np.maximum(A9[rj], ht)
            en_t = max(en, key=lambda q: q[0]); en_k = max(en, key=lambda q: q[1])
            ENT[rj] += [(q, sym) for q in en]
            out["sembol"][sym][rj] = {"n": nn, "en_iyi_kar": round(en_k[1]), "en_iyi_kar_ad": AD[en_k[2]] + " · " + FILTRE[en_k[3]], "en_iyi_t": round(en_t[0], 2), "en_iyi_t_ad": AD[en_t[2]] + " · " + FILTRE[en_t[3]],
                                      "sans_kar_medyan": round(float(np.median(mk))), "sans_kar_95": round(float(np.percentile(mk, 95))), "p_kar": round(float((mk >= en_k[1]).mean()), 4),
                                      "sans_t_medyan": round(float(np.median(mt)), 2), "sans_t_95": round(float(np.percentile(mt, 95)), 2), "p_t": round(float((mt >= en_t[0]).mean()), 4), "h_p_kar": round(float((hk >= en_k[1]).mean()), 4), "h_p_t": round(float((ht >= en_t[0]).mean()), 4)}
            out["sembol"][sym]["_mt_" + rj] = [round(float(v), 3) for v in np.percentile(mt, [5, 25, 50, 75, 90, 95, 99])]
        del R
        print(sym, out["sembol"][sym]["bull"], flush=True)
    for rj in ("bull", "bear"):
        et = max(ENT[rj], key=lambda q: q[0][0]); ek = max(ENT[rj], key=lambda q: q[0][1])
        out[rj] = {"n": say[rj], "en_iyi_kar": round(ek[0][1]), "en_iyi_kar_ad": ek[1] + " " + AD[ek[0][2]] + " · " + FILTRE[ek[0][3]], "sans_kar_medyan": round(float(np.median(MK[rj]))), "sans_kar_95": round(float(np.percentile(MK[rj], 95))),
                   "p_kar": round(float((MK[rj] >= ek[0][1]).mean()), 4), "en_iyi_t": round(et[0][0], 2), "en_iyi_t_ad": et[1] + " " + AD[et[0][2]] + " · " + FILTRE[et[0][3]],
                   "sans_t_medyan": round(float(np.median(MT[rj])), 2), "sans_t_95": round(float(np.percentile(MT[rj], 95)), 2), "p_t": round(float((MT[rj] >= et[0][0]).mean()), 4),
                   "h_kar_medyan": round(float(np.median(HK[rj]))), "h_kar_95": round(float(np.percentile(HK[rj], 95))), "h_p_kar": round(float((HK[rj] >= ek[0][1]).mean()), 4),
                   "h_t_medyan": round(float(np.median(HT[rj])), 2), "h_t_95": round(float(np.percentile(HT[rj], 95)), 2), "h_p_t": round(float((HT[rj] >= et[0][0]).mean()), 4),
                   "h9_t_medyan": round(float(np.median(A9[rj])), 2), "h9_t_95": round(float(np.percentile(A9[rj], 95)), 2), "h9_p_t": round(float((A9[rj] >= et[0][0]).mean()), 4),
                   "ort_kar": round(ORT[rj][0] / max(ORT[rj][2], 1), 1), "ort_islem_gunu": round(ORT[rj][1] / max(ORT[rj][2], 1), 1), "islem_gunu_basi": round(ORT[rj][0] / max(ORT[rj][1], 1), 2)}
        for b in out["bizim"]:
            if b["taraf"] == rj:
                b["coklu_p"] = round(float((MT[rj] >= b["t"]).mean()), 4); b["h_coklu_p"] = round(float((HT[rj] >= b["t"]).mean()), 4)
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(out["bull"], out["bear"], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
