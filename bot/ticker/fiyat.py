# -*- coding: utf-8 -*-
"""DUZELTILMIS OPSIYON FIYATI. Testin eski kurali sinyal aninda opsiyonun son islem fiyatini aliyordu (en cok 15 dakika eski). Az isleyen opsiyonda o fiyat hisse yurumeden once kaliyor:
test gercekte bulunamayacak ucuz fiyattan almis, pahali fiyattan satmis sayiliyor ve kar sisiyordu. Hicbir avantaji olmayan uydurma hissede eski kural ayarlarin %67'sini karli gosterdi, dogrusu %9-14.
Burada son islem fiyati, o andan sinyale kadar hissenin oynadigi kadar tasinir (zimni oynaklik sabit, Black-Scholes). Ayni islemler kalir, sadece fiyatlari sinyal anina gelir. Panel, listeler ve botlar bu dosyayi kullanmaz."""
import numpy as np
import pandas as pd
from motor import T
K = np.arange(390)
N_ = lambda x: 0.5 * (1 + _erf(x / 1.4142135623730951))


def _erf(x):                                     # Abramowitz-Stegun 7.1.26 (hata < 1.5e-7)
    s = np.sign(x); x = np.abs(x); t = 1 / (1 + 0.3275911 * x); return s * (1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * np.exp(-x * x))


def bs(S, X, tt, iv, call):
    v = np.maximum(iv * np.sqrt(tt), 1e-9); d1 = np.log(S / X) / v + v / 2; d2 = d1 - v; return np.where(call, S * N_(d1) - X * N_(d2), X * N_(-d2) - S * N_(-d1))


def duzelt(dg, ops, vade):
    """son islem fiyati, o andan sinyale kadar hissenin oynadigi kadar duzeltilir (zimni oynaklik sabit). Ayni islemler, sadece fiyat bugune getirilir."""
    P = np.full(len(dg.P), np.nan, np.float32); D = dg.D
    for i, g in enumerate(dg.agun):
        t0 = pd.Timestamp(f"{g} 09:30", tz=T.NY).tz_convert("UTC").value; dep = ops.get(dg.gun0 + i, {}); q0 = np.flatnonzero(D.gun == dg.gun0 + i)
        if not len(q0) or not vade.get(g): continue
        S = np.full(390, np.nan); S[(D.dk[q0] - 570).astype(int)] = D.c[q0] * dg.kat[q0]; S = pd.Series(S).ffill().bfill().values
        kal = (pd.Timestamp(f"{vade[g]} 16:00", tz=T.NY).tz_convert("UTC").value - t0) / 60e9; tt = np.maximum(kal - K, 1) / 525600; A, B, X, F, C_, Y = [], [], [], [], [], []
        for ti, tip in enumerate("CP"):
            for ki, kk in enumerate(dg.ks[i]):
                q = dep.get((tip, float(kk)))
                if q is None or not len(q[0]): continue
                dk = np.floor_divide(np.asarray(q[0], np.int64) - t0, 60_000_000_000); f = np.asarray(q[1], np.float64); m = (dk >= 0) & (dk < 390)
                if not m.any(): continue
                dk, f = dk[m].astype(int), f[m]; a = np.searchsorted(dk, K, "right") - 1; k = K[(a >= 0) & (K - dk[np.maximum(a, 0)] <= 15)]; a = a[k]
                A.append(dk[a]); B.append(k); F.append(f[a]); X.append(np.full(len(k), float(kk))); C_.append(np.full(len(k), tip == "C")); Y.append(dg.yer[i] + (ti * dg.nk[i] + ki) * 390 + k)
        if not A: continue
        A, B, X, F, C_, Y = (np.concatenate(z) for z in (A, B, X, F, C_, Y)); lo, hi = np.full(len(A), .02), np.full(len(A), 9.)
        for _ in range(26):
            o = (lo + hi) / 2; b = bs(S[A], X, tt[A], o, C_) < F; lo = np.where(b, o, lo); hi = np.where(b, hi, o)
        iv = (lo + hi) / 2; fark = bs(S[B], X, tt[B], iv, C_) - bs(S[A], X, tt[A], iv, C_); P[Y] = np.where(A == B, F, np.maximum(F + fark, .01))
    return P


def uygula(dg, ops, vade):
    """motorun fiyat matrisini yerinde degistirir"""
    dg.P[:] = duzelt(dg, ops, vade)
