# -*- coding: utf-8 -*-
"""Boga/ayi kararindaki MA ayarlarini optimize et.
Boga: fiyat > MA_uzun ve MA_kisa son k gunde yukselmis; ayi: tersi; digeri kararsiz (kapali).
Kisa=0: egim sarti yok (sadece fiyat-MA_uzun).
Her ayar icin: her hisse kendi gecmisine gore (o aya kadar) boga ve ayi stratejisini secer, ertesi ay oynar.
Kullanim: python bot/uzun_ma_opt.py NPZ_KLASOR YATAY_KLASOR CIKTI.npz SEMBOL"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd

MIN_N = 60
ISINMA = 6
NN = [1, 3, 5, 10, 20]        # ayni anda kac strateji (toplam kar, ortalama degil)
REJ_BAS = os.environ.get("REJ_BAS", "2023-06-01")        # rejim istatistikleri (MA'lar isindiktan sonra)
UZUN = [5, 8, 10, 13, 15, 20, 30, 50, 100]
KISA = [0, 3, 5, 8, 10, 13, 20]
EGIM = [1, 3, 5]


def ayarlar():
    A = []
    for L in UZUN:
        for S in KISA:
            if S == 0:
                A.append((L, 0, 0))
            elif S < L:
                for k in EGIM:
                    A.append((L, S, k))
    return A


def durum(c, L, S, k):
    c = pd.Series(c)
    u = c.rolling(L).mean()
    if S == 0:
        b, a = c > u, c < u
    else:
        s = c.rolling(S).mean()
        b = (c > u) & (s > s.shift(k)); a = (c < u) & (s < s.shift(k))
    st = np.where(b, 0, np.where(a, 1, 2))
    st[u.isna().values] = 2
    return pd.Series(st).shift(1).fillna(2).astype(int).values     # dunku kapanista bilinen


def seriler(st):
    """ardisik ayni durum uzunluklari"""
    L = {0: [], 1: [], 2: []}; r = 1
    for i in range(1, len(st) + 1):
        if i < len(st) and st[i] == st[i - 1]:
            r += 1
        else:
            L[int(st[i - 1])].append(r); r = 1
    return L


def main(klasor, gunluk, cikti, sym):
    f = glob.glob(os.path.join(klasor, "**", f"{sym}_uzun.npz"), recursive=True)[0]
    z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
    gl = [str(g) for g in z["gunler"]]
    aylar = sorted({g[:7] for g in gl}); NA = len(aylar)
    aix = np.array([aylar.index(g[:7]) for g in gl])
    d = json.load(open(os.path.join(gunluk, f"{sym}.json")))           # bolunmeye gore duzeltilmis, 2023'ten
    g = pd.DataFrame(d["gun"], columns=d["kolon"]).set_index("tarih")
    cg = g.c.values; tg = list(g.index)
    ok = M[:, :, K["n"]] >= MIN_N
    R = z["R"]
    RF = []
    for fi in range(R.shape[1]):
        r = R[:, fi, :].astype(np.float32) * 100
        r[~ok[:, fi]] = 0
        RF.append(r)
    NZ = [(r != 0).astype(np.float32) for r in RF]
    del R
    A = ayarlar()
    T1 = np.zeros((len(A), NA), np.float32)       # ileri test, en iyi 1
    T5 = np.zeros((len(A), NA), np.float32)       # ileri test, en iyi 5 sepet (ortalama)
    TN = np.zeros((len(A), len(NN), 2, NA), np.float32)   # en iyi N birlikte (toplam), boga/ayi ayri
    CN = np.zeros((len(A), len(NN), 2, NA), np.float32)   # islem gunu sayisi
    REJ = np.zeros((len(A), 7), np.float32)      # 2023'ten: boga/ayi/kararsiz payi, ort. boga/ayi/kararsiz seri boyu, gecis sayisi/yil
    KAP = np.zeros(len(A), np.float32)            # kararsiz gun payi
    NG = np.zeros((len(A), 3), np.int32)
    t0 = time.time()
    for ai, (L, S, k) in enumerate(A):
        st_t = durum(cg, L, S, k)
        m23 = np.array([t >= REJ_BAS for t in tg])
        sr = st_t[m23]; sl = seriler(sr)
        REJ[ai] = [*(np.bincount(sr, minlength=3) / len(sr)), *[np.mean(sl[j]) if sl[j] else 0 for j in range(3)], (len(sl[0]) + len(sl[1]) + len(sl[2])) / (len(sr) / 252)]
        st = pd.Series(st_t, index=tg).reindex(gl).fillna(2).astype(int).values
        KAP[ai] = (st == 2).mean(); NG[ai] = np.bincount(st, minlength=3)
        oh = np.zeros((len(gl), 2 * NA), np.float32)
        m = st < 2
        oh[np.flatnonzero(m), st[m] * NA + aix[m]] = 1
        X = np.stack([(r @ oh).reshape(-1, 2, NA) for r in RF], 2)      # (NS, 2, NF, NA)
        XC = np.stack([(r @ oh).reshape(-1, 2, NA) for r in NZ], 2)
        for grp in (0, 1):
            Xg = X[:, grp]                                               # (NS, NF, NA)
            C = np.cumsum(Xg, -1)
            for nx in range(ISINMA, NA):
                cc = C[:, :, nx - 1].ravel()
                top = np.argpartition(-cc, 5)[:5]
                top = top[np.argsort(-cc[top])]
                if cc[top[0]] <= 0:
                    continue
                v = Xg[:, :, nx].ravel()
                T1[ai, nx] += v[top[0]]
                iyi = top[cc[top] > 0]
                T5[ai, nx] += v[iyi].mean()
                tp = np.argpartition(-cc, max(NN))[:max(NN)]
                tp = tp[np.argsort(-cc[tp])]
                vc = XC[:, grp][:, :, nx].ravel()
                for ni, n in enumerate(NN):
                    sec_ = tp[:n][cc[tp[:n]] > 0]
                    TN[ai, ni, grp, nx] = v[sec_].sum(); CN[ai, ni, grp, nx] = vc[sec_].sum()
        if ai % 20 == 0:
            print(sym, ai, len(A), round(time.time() - t0), flush=True)
    np.savez_compressed(cikti, A=np.array(A), T1=T1, T5=T5, TN=TN, CN=CN, REJ=REJ, NN=np.array(NN), KAP=KAP, NG=NG, aylar=np.array(aylar), sym=sym)
    print(sym, "bitti", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
