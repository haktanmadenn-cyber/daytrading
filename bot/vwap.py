# -*- coding: utf-8 -*-
"""VWAP olculeri, VWAP filtreleri ve VWAP cikis kurali (canli bot + gecmis doldurma)."""
import numpy as np

VWAP_FILTRELER = ["VWAP uyumlu (Call üstte, Put altta)", "VWAP'tan 1,5 ATR'den uzaksa girme", "Bugün VWAP'ı ≥4 kez kestiyse girme"]
VWAP_CIKIS = "VWAP ters kesişimde çık"
VWAP_OLCU = ["uyum", "uzak_atr", "egim_atr", "bant_z", "kesis", "cift_kirilim", "dun_atr"]
UZAK_ESIK = 1.5
KESIS_ESIK = 4


def vwap_seti(D, M30):
    """Dakika bazli: vwap, sigma, kesisme sayisi, 30 dk ATR, dunun son vwap'i."""
    n = len(D.c)
    yeni = np.r_[True, D.gun[1:] != D.gun[:-1]]
    bas = np.flatnonzero(yeni)
    son = np.r_[bas[1:] - 1, n - 1]
    uz = son - bas + 1
    p = (D.h + D.l + D.c) / 3
    vw = D.vwap
    cv, cpp = np.cumsum(D.v), np.cumsum(D.v * p * p)
    b_v = np.repeat(np.r_[0, cv[son[:-1]]], uz)
    b_pp = np.repeat(np.r_[0, cpp[son[:-1]]], uz)
    hv = np.maximum(cv - b_v, 1e-9)
    sig = np.sqrt(np.maximum((cpp - b_pp) / hv - vw * vw, 0))
    # kesisme: gunun ilk 5 dakikasi sayilmaz
    s = np.sign(D.c - vw)
    s[D.dk < 575] = 0
    kes = np.zeros(n, int)
    for b, e in zip(bas, son):
        ss = s[b:e + 1]
        nz = ss != 0
        idx = np.flatnonzero(nz)
        deg = np.zeros(len(ss), int)
        if len(idx) > 1:
            ch = idx[1:][ss[idx[1:]] != ss[idx[:-1]]]
            deg[ch] = 1
        kes[b:e + 1] = np.cumsum(deg)
    j = np.searchsorted(M30.e, np.arange(n), side="right") - 1
    atr30 = np.where(j >= 0, M30.atr[np.maximum(j, 0)], np.nan)
    dun = np.full(n, np.nan)
    for k in range(1, len(bas)):
        dun[bas[k]:son[k] + 1] = vw[son[k - 1]]
    e30 = np.full(n, np.nan)
    for b, e in zip(bas, son):
        if e - b >= 30:
            e30[b + 30:e + 1] = vw[b + 30:e + 1] - vw[b:e + 1 - 30]
    return {"vw": vw, "sig": sig, "kes": kes, "atr30": atr30, "dun": dun, "e30": e30}


def olcu(W, D, A, gi, g, yon):
    """Bir islemin girisindeki VWAP olculeri (yon'e gore isaretli)."""
    at = A.atr[gi]
    c, vw = D.c[g], W["vw"][g]
    s_ = A.s[gi]
    r = lambda x: None if x is None or not np.isfinite(x) else round(float(x), 3)
    return [int(yon * (c - vw) > 0),
            r(yon * (c - vw) / at) if at else None,
            r(yon * W["e30"][g] / at) if at else None,
            r(yon * (c - vw) / W["sig"][g]) if W["sig"][g] > 0 else None,
            int(W["kes"][g]),
            int(yon * (D.o[s_] - W["vw"][s_]) <= 0 and yon * (c - vw) > 0),
            r(yon * (c - W["dun"][g]) / at) if at else None]


def kapilar(W, D):
    """VWAP filtreleri: ad -> (long kapali, short kapali) dakika dizileri."""
    c, vw, at = D.c, W["vw"], np.nan_to_num(W["atr30"], nan=np.inf)
    uz = (c - vw) / at
    kes = W["kes"] >= KESIS_ESIK
    return {VWAP_FILTRELER[0]: (c <= vw, c >= vw),
            VWAP_FILTRELER[1]: (uz > UZAK_ESIK, -uz > UZAK_ESIK),
            VWAP_FILTRELER[2]: (kes, kes)}


def cikis(W, D, dk, yol, yon, p0, temel, net_v):
    """Fiyat VWAP'i islem yonunun tersine kesince (o dakikanin primiyle) cik."""
    temel = round(float(temel), 1)
    if yol is None or len(yol) == 0:
        return temel
    s = yon * (D.c[dk[:len(yol)]] - W["vw"][dk[:len(yol)]])
    ust = s[0] > 0
    for k in range(1, len(s)):
        if s[k] > 0:
            ust = True
        elif ust and s[k] < 0:
            return round(float(net_v(p0, yol[k])), 1)
    return temel
