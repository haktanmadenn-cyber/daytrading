# -*- coding: utf-8 -*-
"""Hizli motor eski motorla (tunel_v4: simule4 + degerlendir4) birebir ayni mi? Uydurma veride (bir de 4'e 1 bolunme ile) islem islem karsilastirir.
Kullanim: python bot/ticker/dogrula.py [ornek sayisi]"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import motor as M
import duz
from motor import T, V4, TU, S, L, FIL, FAD, KI
from datetime import date, datetime, timedelta, timezone


def karsilastir(dg, D, ops, strik_meta, sec, tol=1e-3):
    """sec: [(s, f)]. Eski motorun gunluk serisi ile hizli motorunki."""
    hata = n = isl = 0; Hs = {}
    for s, f in sec:
        tf, y, cfg = S[s]
        if tf not in Hs:
            Mm = dg.M30 if tf == 30 else T.Mumlar(D, tf); A = T.Adimlar(D, tf, Mm, dg.M30); Hs[tf] = (A, T.Cizgiler(Mm, A), max(int(np.searchsorted(A.gun, dg.gun0)) - 1, 0))
        A, Z, i0 = Hs[tf]; U = T.cizgi_seti(Z, y, cfg); kl = np.zeros(len(D.c), bool); ks = kl.copy()
        for p in FIL[f]:
            kl |= dg.kap[p][0]; ks |= dg.kap[p][1]
        X = V4.degerlendir4(V4.simule4(A, D, *U[:6], i0, kapali=(kl[A.e], ks[A.e])), D, ops, dg.gun0, dg.ngun); v = np.zeros((2, dg.G)); sinyal = 0
        if X is not None:
            g = np.flatnonzero(X["gecerli"]); d = (X["gun"][g] - dg.gun0).astype(int); m = dg.gecerli[d] == 1; g, d = g[m], d[m]
            r = np.where(X["p0"][g] >= TU.MIN_P0, X["net"][g] / (np.maximum(X["p0"][g], TU.MIN_P0) * 100), 0) * 100
            np.add.at(v[0], dg.gix[d], r); b = dg.ayi[d] == 1; np.add.at(v[1], dg.gix[d[b]], r[b]); isl += len(g)
        for t in (0, 1):
            w = dg.seri(s, f, t); n += 1
            if not np.allclose(v[t], w, atol=tol, rtol=1e-5):
                hata += 1; print("FARK", M.ad(s), FAD[f], t, v[t].sum(), w.sum())
    return n, hata, isl


def olcu_kontrol(dg, R, sec, G=None):
    """tara() ciktisindaki olculer, serilerden bagimsiz hesapla ayni mi"""
    hata = n = 0; G = G or dg.G
    for s, f in sec:
        for t in (0, 1):
            v = dg.seri(s, f, t)[:G]; z = R[s, f, t]; q = np.cumsum(v); x = np.arange(len(v)); g1 = min(G, dg.G1); ay = np.array([x_[:7] for x_ in dg.gl[:G]])
            r2 = np.corrcoef(x, q)[0, 1] ** 2 * (1 if q[-1] > 0 and np.corrcoef(x, q)[0, 1] > 0 else -1) if q.std() > 0 else 0
            dd = (np.maximum.accumulate(np.maximum(q, 0)) - q).max(); a = pd.Series(v).groupby(ay).sum()
            b10 = [v[i:i + 10].sum() > 0 for i in range(0, len(v) // 10 * 10, 10)]
            bek = {"gun": (v != 0).sum(), "kazgun": (v > 0).sum(), "top": v.sum(), "top25": v[:g1].sum(), "r2": r2, "dd": dd, "kotuay": min(a.min(), 0), "zay": (a < 0).sum(),
                   "ilk5": np.sort(v)[::-1][:5].clip(0).sum(), "p10": np.mean(b10)}
            for k, w in bek.items():
                n += 1
                if abs(float(z[KI[k]]) - w) > 2e-2 + 1e-4 * abs(w):
                    hata += 1; print("OLCU", k, float(z[KI[k]]), w, M.ad(s), FAD[f], t)
    return n, hata


def uydurma(bol=True, gun=230):
    """uydurma hisse + opsiyon; istenirse ortada 4'e 1 bolunme"""
    sym = "UYD"; V4.DEMO_FIYAT[sym] = 180; bit = datetime(2026, 6, 30, tzinfo=timezone.utc); bas = bit - timedelta(days=int(gun * 1.45) + 150); np.random.seed(0)
    V4.hash = lambda x: 77                                            # hash() her calistirmada degismesin
    df = V4.demo_hisse4(sym, bas, bit); duz_g = df.groupby(df.index.date).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum")); duz_g.index = [str(x) for x in duz_g.index]; duz.GUNLUK[sym] = duz_g
    ham = df.copy(); gl = sorted(set(df.index.date)); kes = gl[len(gl) * 2 // 3]
    if bol:
        m = np.array([x < kes for x in df.index.date])
        for k in ("o", "h", "l", "c", "vw"): ham.loc[m, k] *= 4
        ham.loc[m, "v"] /= 4
    T.DEMO_HISSE = {sym: ham}; V4.AKTIF_SYM[0] = sym; D = T.Dakika(ham); agun = gl[-gun:]; ops, st = {}, {}
    for g in agun:
        gn = D.gun_no[g]; q = D.ham.tarih == g; lo, hi, S0 = D.ham.l[q].min(), D.ham.h[q].max(), D.ham.o[q][0]
        vade, adim, dep = V4.demo_ops4(sym, g, float(lo), float(hi), float(S0)); rnd = np.random.default_rng(gn)
        for k in list(dep):                                           # bosluklu veri: rastgele dakikalar eksik
            t, c, v = dep[k]; tut = rnd.random(len(t)) < rnd.choice([.05, .3, .9]); dep[k] = (t[tut], np.round(c[tut], 2), v[tut])
        ops[gn] = dep; ks = np.array(sorted({kk for (_, kk), v in dep.items() if len(v[0])}), float); V4.OPSMETA[(sym, gn)] = (vade, ks); st[gn] = ks
    rnd = np.random.default_rng(3); gec = rnd.random(len(agun)) > .05; ayi = rnd.random(len(agun)) < .35
    return sym, D, agun, ops, st, gec, ayi


if __name__ == "__main__":
    adet = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    for bol in (False, True):
        sym, D, agun, ops, st, gec, ayi = uydurma(bol); t0 = time.time(); dg = M.Deger(sym, D, agun, ops, st, gec, ayi); t1 = time.time(); R = dg.tara(int(os.environ.get("ISCI", "2"))); t2 = time.time()
        rnd = np.random.default_rng(9); aktif = np.argwhere(R[:, :, 0, KI["gun"]] >= 8); sec = [tuple(int(z) for z in x) for x in aktif[rnd.choice(len(aktif), adet, replace=False)]]
        print("bolunme" if bol else "duz", "| gun", dg.G, "| hazirlik", round(t1 - t0, 1), "sn, tarama", round(t2 - t1, 1), "sn | bolunme bulundu:", duz.BOLUNME.get(sym), flush=True)
        n, h, i = karsilastir(dg, D, ops, st, sec); print("  gunluk seri: kontrol", n, "fark", h, "islem", i, flush=True); n, h = olcu_kontrol(dg, R, sec[:120]); print("  olculer: kontrol", n, "fark", h, flush=True); G2 = dg.G * 2 // 3; n, h = olcu_kontrol(dg, dg.tara(2, G2), sec[:60], G2); print("  ilk", G2, "gun: kontrol", n, "fark", h, flush=True)
