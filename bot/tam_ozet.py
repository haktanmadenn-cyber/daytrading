# -*- coding: utf-8 -*-
"""TAM TARAMA OZETI: tam-veri dalindaki gunluk matrislerden (17.776 strateji x 5 filtre x gun)
10 gunluk donemler, gercek edge / sans ayrimi, yuruyen test, yontem x TF haritasi, VWAP etkisi.
Kullanim: python bot/tam_ozet.py VERI_KLASORU docs/tam/ozet.json"""
import os, sys, json, glob, math, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam import FILTRE, strateji_listesi

DONEM = 10
MIN_N = 20
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
NS, NF = len(S), len(FILTRE)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]


def komsular():
    """Ayni yontem: ayni TF'de tek parametresi farkli ayarlar + ayni ayarin komsu TF'leri."""
    idx = {(tf, y, tuple(cfg)): i for i, (tf, y, cfg) in enumerate(S)}
    TF = T.TF_LISTESI
    grup = collections.defaultdict(list)
    for i, (tf, y, cfg) in enumerate(S):
        grup[(tf, y, len(cfg))].append(i)
    K = [[] for _ in range(NS)]
    for (tf, y, L), ix in grup.items():
        M = np.array([S[i][2] for i in ix], float)
        for a, i in enumerate(ix):
            fark = (M != M[a]).sum(1)
            K[i] += [ix[b] for b in np.flatnonzero(fark == 1)]
    for i, (tf, y, cfg) in enumerate(S):
        k = TF.index(tf)
        for kk in (k - 1, k + 1):
            if 0 <= kk < len(TF):
                j = idx.get((TF[kk], y, tuple(cfg)))
                if j is not None:
                    K[i].append(j)
    return K


def yukle(klasor):
    """sembol -> (gunler, R, U, N, W) gun ekseninde birlestirilmis."""
    parca = collections.defaultdict(dict)
    for f in sorted(glob.glob(os.path.join(klasor, "**", "*.npz"), recursive=True)):
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f)
        for k, g in enumerate(z["gunler"]):
            parca[sym][str(g)] = (z, k)          # sonra gelen dosya ayni gunu ezer
    return parca


def sembol_yukle(gd):
    if True:
        gl = sorted(gd)
        R = np.stack([gd[g][0]["R"][:, :, gd[g][1]] for g in gl], -1)
        U = np.stack([gd[g][0]["U"][:, :, gd[g][1]] for g in gl], -1)
        N = np.stack([gd[g][0]["N"][:, :, gd[g][1]] for g in gl], -1).astype(np.int32)
        W = np.stack([gd[g][0]["W"][:, :, gd[g][1]] for g in gl], -1).astype(np.int32)
        return gl, R, U, N, W


def spearman(a, b):
    if len(a) < 20:
        return None
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    c = np.corrcoef(ra, rb)[0, 1]
    return None if not np.isfinite(c) else float(c)


def main(klasor, cikti):
    V = yukle(klasor)
    K = komsular()
    semb = sorted(V)
    luck_sembol = math.sqrt(2 * math.log(NS))
    sonuc = {"semboller": semb, "filtreler": FILTRE, "donem": DONEM, "min_n": MIN_N, "strateji_sayisi": NS,
             "sans_t_sembol": round(luck_sembol, 2), "sembol": {}, "kalici": {}, "yuruyen": {}, "harita": {}, "vwap": {}, "liste": []}
    YON = np.array([y for (_, y, _) in S]); TFA = np.array([tf for (tf, _, _) in S])
    harita_t = {f: collections.defaultdict(list) for f in range(NF)}
    kal = {f: [] for f in range(NF)}
    yur = {f: collections.defaultdict(lambda: [0.0, 0.0, 0]) for f in range(NF)}
    for sym in semb:
        gl, R, U, N, W = sembol_yukle(V[sym])
        G = len(gl)
        nb = math.ceil(G / DONEM)
        B = np.stack([R[:, :, b * DONEM:(b + 1) * DONEM].sum(-1) for b in range(nb)], -1)        # NS x NF x nb
        BN = np.stack([N[:, :, b * DONEM:(b + 1) * DONEM].sum(-1) for b in range(nb)], -1)
        n = N.sum(-1); top = R.sum(-1); usd = U.sum(-1); kaz = np.where(n > 0, W.sum(-1) / np.maximum(n, 1), np.nan)
        ort = R.mean(-1); sd = R.std(-1)
        t = np.where(sd > 0, ort / np.maximum(sd, 1e-12) * math.sqrt(G), 0.0)
        aktif = (BN > 0)
        dk = np.where(aktif.sum(-1) > 0, ((B > 0) & aktif).sum(-1) / np.maximum(aktif.sum(-1), 1), np.nan)
        srt = np.sort(R, -1)
        top2 = srt[:, :, -2:].sum(-1)
        eq = np.cumsum(R, -1)
        dd = (np.maximum.accumulate(np.concatenate([np.zeros(eq.shape[:2] + (1,)), eq], -1), -1) - np.concatenate([np.zeros(eq.shape[:2] + (1,)), eq], -1)).max(-1)
        # komsu ortalama t (her filtre icin)
        kt = np.zeros_like(t)
        for i in range(NS):
            if K[i]:
                kt[i] = t[K[i]].mean(0)
        yeter = n >= MIN_N
        sinif = np.full((NS, NF), "az işlem", dtype=object)
        edge = yeter & (t >= 2.5) & (dk >= 0.7) & (kt >= 1.0) & (top2 < 0.6 * np.maximum(top, 1e-9))
        sansli = yeter & (top > 0) & ~edge & ((kt < 0.5) | (top2 >= 0.6 * np.maximum(top, 1e-9)) | (dk < 0.5))
        sinif[yeter] = "belirsiz"
        sinif[yeter & (top <= 0)] = "zararlı"
        sinif[sansli] = "şanslı"
        sinif[edge] = "edge adayı"
        sonuc["sembol"][sym] = {"gun": G, "ilk": gl[0], "son": gl[-1], "donem": nb, "f": [{
            "karli_pct": round(float(100 * np.mean(top[yeter[:, f], f] > 0)), 1) if yeter[:, f].any() else None,
            "yeter": int(yeter[:, f].sum()), "edge": int(edge[:, f].sum()), "sansli": int(sansli[:, f].sum()),
            "zararli": int((yeter[:, f] & (top[:, f] <= 0)).sum()),
            "medyan": round(float(np.median(top[yeter[:, f], f]) * 100), 1) if yeter[:, f].any() else None,
            "en_t": round(float(t[:, f].max()), 2)} for f in range(NF)]}
        for f in range(NF):
            ok = yeter[:, f]
            # kalicilik: ardisik tam donemler arasi sira korelasyonu
            for b in range(nb - 1):
                if (b + 2) * DONEM > G:
                    break
                c = spearman(B[ok, f, b], B[ok, f, b + 1])
                if c is not None:
                    kal[f].append((sym, b + 1, c))
            # yuruyen test: onceki 3 donemde en iyi 10 -> sonraki donem
            for b in range(3, nb):
                gec = B[:, f, b - 3:b].sum(-1); gn = BN[:, f, b - 3:b].sum(-1)
                aday = np.flatnonzero(gn >= 5)
                if len(aday) < 30:
                    continue
                sec = aday[np.argsort(gec[aday])[::-1][:10]]
                hepsi = aday
                yur[f][b + 1][0] += float(B[sec, f, b].mean()) * 100
                yur[f][b + 1][1] += float(B[hepsi, f, b].mean()) * 100
                yur[f][b + 1][2] += 1
            # yontem x TF haritasi
            for y in YK:
                for tf in T.TF_LISTESI:
                    m = ok & (YON == y) & (TFA == tf)
                    if m.any():
                        harita_t[f][(y, tf)].append((float(np.mean(top[m, f] > 0)), float(np.median(top[m, f]) * 100), int(m.sum())))
            # liste: sembol basina filtre basina en iyi 60 (t'ye gore)
            sira = np.flatnonzero(ok)
            sira = sira[np.argsort(t[sira, f])[::-1][:60]]
            for i in sira:
                sonuc["liste"].append([sym, int(i), f, int(n[i, f]), round(float(top[i, f] * 100)), round(float(usd[i, f])),
                                       None if not np.isfinite(kaz[i, f]) else round(float(kaz[i, f] * 100)),
                                       round(float(t[i, f]), 2), round(float(kt[i, f]), 2), round(float(dk[i, f] * 100)) if np.isfinite(dk[i, f]) else None,
                                       round(float(top2[i, f] * 100)), round(float(dd[i, f] * 100)), sinif[i, f],
                                       [round(float(x * 100)) for x in B[i, f]]])
        # VWAP etkisi (Yok'a gore), en az MIN_N islemli Yok stratejileri
        ok0 = yeter[:, 0]
        sonuc["vwap"][sym] = [{"iyilesen": round(float(100 * np.mean(top[ok0, f] > top[ok0, 0])), 1),
                               "medyan_fark": round(float(np.median(top[ok0, f] - top[ok0, 0]) * 100), 1)} if ok0.any() else None for f in range(NF)]
    # birlestir
    for f in range(NF):
        L = kal[f]
        sonuc["kalici"][f] = {"ort": round(float(np.mean([c for *_, c in L])), 3) if L else None,
                              "detay": [[s, b, round(c, 3)] for s, b, c in L]}
        sonuc["yuruyen"][f] = [{"donem": b, "secilen": round(v[0] / v[2], 1), "ortalama": round(v[1] / v[2], 1), "sembol": v[2]}
                               for b, v in sorted(yur[f].items())]
        sonuc["harita"][f] = {f"{y}|{tf}": [round(float(np.mean([a for a, _, _ in v])) * 100, 1), round(float(np.median([b for _, b, _ in v])), 1)]
                              for (y, tf), v in harita_t[f].items()}
    sonuc["adlar"] = AD
    sonuc["tf"] = T.TF_LISTESI
    sonuc["yontem"] = YK
    os.makedirs(os.path.dirname(cikti), exist_ok=True)
    json.dump(sonuc, open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"ozet yazildi: {cikti} · {len(semb)} sembol · liste {len(sonuc['liste'])}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
