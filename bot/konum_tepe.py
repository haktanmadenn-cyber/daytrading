# -*- coding: utf-8 -*-
"""KONUM TEPE: 2,8 yillik testte en ustteki ayarlardan birbirinin KOPYASI OLMAYANLARI cikarir (ayri dala yazar).
Her hisse x taraf x pencere x olcu icin siralamanin tepesinden baslar; gunluk sonucu daha once secilenlerden biriyle 0,85'ten
fazla ayni gideni atlar, en cok 25 tane alir ve gunluk serilerini kaydeder.
Pencereler: tamami + gecmiste secilseydi ne olurdu sinavi icin 2025-06-30, 2025-12-31 ve 2026-06-30'a kadar olanlar.
Yeni test yapmaz, uzun taramanin gun gun sonuclarini okur. Kullanim: python bot/konum_tepe.py NPZ_KLASOR GUNLUK_KLASOR CIKTI_KLASOR"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
import numpy as np
import pandas as pd
from uzun_ma_opt import durum as ma_durum

PENCERE = {"tam": "9999", "a": "2025-07-01", "b": "2026-01-01", "c": "2026-07-01"}      # bu tarihten ONCESI
OLCU = ("kar", "oran", "r2", "t", "komsu", "komsut", "enkotu", "yari")      # komsu: bir ayari farkli olan benzerleriyle ortalama kar; enkotu: o benzerlerin en kotusu; yari: en kotu yari yil
MIN_GUN, BAKILAN, ADET, ESIK = 60, 8000, 25, .85


def komsu_dizi():
    """her strateji + ayni yontemde tek ayari farkli olanlar + ayni ayarin komsu mum sureleri (tam_ozet ile ayni tanim), CSR"""
    import tam_ozet, tam_uzun
    assert [str(x) for x in tam_ozet.S] == [str(x) for x in tam_uzun.strateji_listesi()]
    K = tam_ozet.komsular(); L = [[i] + k for i, k in enumerate(K)]; ptr = np.r_[0, np.cumsum([len(x) for x in L])][:-1]
    return np.concatenate([np.array(x) for x in L]), ptr, np.array([len(x) for x in L])


def sembol(a):
    f, gunluk, cikti, (KI, KP, KN) = a
    sym = os.path.basename(f).split("_")[0]; t0 = time.time(); z = np.load(f); gl = np.array([str(x) for x in z["gunler"]]); R = z["R"]; NS, NF, G = R.shape
    dj = json.load(open(os.path.join(gunluk, f"{sym}.json"))); g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
    st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values; KIM, SERI, SKOR = [], [], []
    for ti in (0, 1):
        for pi, (pad, son) in enumerate(PENCERE.items()):
            m = np.flatnonzero(gl < son); g_ = len(m); mg = max(20, round(MIN_GUN * g_ / G)); x = np.arange(g_, dtype=np.float64); x = (x - x.mean()) / x.std(); D = {k: [] for k in ("top", "gun") + OLCU}; ya = np.array([d_[:4] + ("a" if d_[5:7] <= "06" else "b") for d_ in gl[m]]); yb = np.flatnonzero(np.r_[True, ya[1:] != ya[:-1]])
            for fi in range(NF):
                r = R[:, fi, :][:, m].astype(np.float32); r = r if ti == 0 else np.where(st[m][None, :] == 1, r, 0); eq = np.cumsum(r, 1, dtype=np.float64); top = eq[:, -1]
                dd = (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1); sd = eq.std(1); kor = np.where(sd > 0, (eq @ x) / g_ / np.maximum(sd, 1e-12), 0); s1 = r.std(1)
                t_ = np.where(s1 > 0, r.mean(1) / np.maximum(s1, 1e-9) * np.sqrt(g_), 0); D["komsu"].append(np.add.reduceat(top[KI], KP) / KN); D["komsut"].append(np.add.reduceat(t_[KI], KP) / KN); D["enkotu"].append(np.minimum.reduceat(top[KI], KP))
                D["yari"].append(np.add.reduceat(r, yb, axis=1).min(1))
                D["top"].append(top); D["gun"].append((r != 0).sum(1)); D["kar"].append(top); D["oran"].append(top / np.maximum(dd, .01)); D["r2"].append(kor ** 2 * np.sign(top)); D["t"].append(np.where(s1 > 0, r.mean(1) / np.maximum(s1, 1e-9) * np.sqrt(g_), 0))
            D = {k: np.stack(v, 1).ravel() for k, v in D.items()}; uy = (D["gun"] >= mg) & (D["top"] > 0)
            for oi, o in enumerate(OLCU):
                j = np.flatnonzero(uy); j = j[np.argsort(-D[o][j], kind="stable")][:BAKILAN]; C = np.zeros((0, g_), np.float32); sec = []
                for b in range(0, len(j), 400):
                    jj = j[b:b + 400]; X = R[jj // NF, jj % NF, :][:, m].astype(np.float32)
                    if ti:
                        X = np.where(st[m][None, :] == 1, X, 0)
                    X = X - X.mean(1, keepdims=True); X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)
                    for k in range(len(jj)):
                        if len(C) == 0 or float((C @ X[k]).max()) < ESIK:
                            C = np.vstack([C, X[k]]); sec.append((int(jj[k]), b + k))
                            if len(sec) >= ADET:
                                break
                    if len(sec) >= ADET:
                        break
                for sira, (c, ham) in enumerate(sec):
                    KIM.append((ti, pi, oi, sira, ham, c // NF, c % NF)); SKOR.append(float(D[o][c])); s_ = R[c // NF, c % NF, :].astype(np.float32); SERI.append((s_ if ti == 0 else np.where(st == 1, s_, 0)).astype(np.float16))
    KIM = np.array(KIM, np.int32); SERI = np.array(SERI, np.float16); u, ters = np.unique(KIM[:, [0, 5, 6]], axis=0, return_inverse=True); ilk = np.array([np.flatnonzero(ters == i)[0] for i in range(len(u))])
    np.savez_compressed(os.path.join(cikti, f"{sym}.npz"), kim=KIM, skor=np.array(SKOR, np.float32), hangi=ters.astype(np.int32), ayar=u, seri=SERI[ilk], gunler=gl, rejim=st)
    print(sym, "secilen", len(KIM), "tekil", len(u), f"{time.time() - t0:.0f} sn", flush=True)


if __name__ == "__main__":
    kl, gunluk, cikti = sys.argv[1:4]; os.makedirs(cikti, exist_ok=True); D = sorted(glob.glob(os.path.join(kl, "**", "*_uzun.npz"), recursive=True)); print(len(D), "sembol", flush=True)
    kd = komsu_dizi(); print("komsu ort", kd[2].mean().round(1), flush=True)
    with Pool(3) as p:
        p.map(sembol, [(f, gunluk, cikti, kd) for f in D], chunksize=1)
