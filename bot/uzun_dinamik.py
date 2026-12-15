# -*- coding: utf-8 -*-
"""Dinamik MA kurallari ileri testi (her hisse kendi gecmisinden secer, her ay).
Her plan: gunluk durum (0 boga, 1 ayi, 2 kararsiz) + gunluk guc (ayni anda kac strateji).
Kararsiz gunler: 'acik' ise rejimsiz en iyi 20 strateji calisir.
Kullanim: python bot/uzun_dinamik.py NPZ_KLASOR GUNLUK_KLASOR MAOPT_KLASOR CIKTI.npz SEMBOL"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from uzun_ma_opt import durum as durum_sabit

MIN_N = 60
ISINMA = 6
NMAX = 20
ENDEKS = ["QQQ", "SPY", "VTI"]


def oku(gunluk, sym):
    d = json.load(open(os.path.join(gunluk, f"{sym}.json")))
    return pd.DataFrame(d["gun"], columns=d["kolon"]).set_index("tarih")


def sma(c, L):
    return c.rolling(int(L)).mean()


def egim(c, yon, S=20, k=3):
    s = sma(c, S)
    return (s > s.shift(k)) if yon > 0 else (s < s.shift(k))


def kaydir(st, guc):
    """dunku kapanista bilinen -> bugun"""
    st = pd.Series(st).shift(1).fillna(2).astype(int).values
    guc = pd.Series(guc).shift(1).fillna(0).astype(int).values
    return st, guc


def sabit(c, L, S, k):
    st = durum_sabit(c.values, L, S, k)              # zaten kaydirilmis
    return st, np.where(st < 2, NMAX, 0)


def degisken_ma(c, Lt):
    """her gun farkli uzunlukta SMA"""
    Lt = np.asarray(Lt)
    out = np.full(len(c), np.nan)
    for L in np.unique(Lt[np.isfinite(Lt)]).astype(int):
        m = Lt == L
        out[m] = sma(c, L).values[m]
    return pd.Series(out, index=c.index)


def yonlu(c, ma):
    b = (c > ma) & egim(c, 1); a = (c < ma) & egim(c, -1)
    st = np.where(b, 0, np.where(a, 1, 2)); st[ma.isna().values] = 2
    return st


def k1_oylama(c):
    B = np.zeros(len(c), int); A = np.zeros(len(c), int)
    for L in (10, 20, 30, 50, 100):
        m = sma(c, L)
        B += ((c > m) & (m > m.shift(3))).values; A += ((c < m) & (m < m.shift(3))).values
    st = np.where((B >= 3) & (B > A), 0, np.where((A >= 3) & (A > B), 1, 2))
    oy = np.maximum(B, A)
    guc = np.where(st < 2, np.select([oy >= 5, oy == 4, oy == 3], [20, 10, 5], 0), 0)
    return kaydir(st, guc)


def k2_trend(c, hizli, yavas):
    dc = c.diff().abs()
    er = (c - c.shift(10)).abs() / dc.rolling(10).sum()
    Lt = np.round(yavas - er.fillna(0).values * (yavas - hizli))
    st = yonlu(c, degisken_ma(c, Lt))
    return kaydir(st, np.where(st < 2, NMAX, 0))


def k3_oynaklik(g):
    c = g.c; pc = c.shift(1)
    tr = pd.concat([g.h - g.l, (g.h - pc).abs(), (g.l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    oran = atr / atr.rolling(60).mean()
    Lt = np.clip(np.round(30 / oran.fillna(1).values), 10, 60)
    st = yonlu(c, degisken_ma(c, Lt))
    return kaydir(st, np.where(st < 2, NMAX, 0))


def k4_histerezis(c, Lg, Lc):
    mg, mc = sma(c, Lg), sma(c, Lc)
    eu, ed = egim(c, 1).values, egim(c, -1).values
    cv, gv, xv = c.values, mg.values, mc.values
    st = np.full(len(c), 2); s = 2
    for i in range(len(c)):
        if np.isnan(gv[i]) or np.isnan(xv[i]):
            st[i] = 2; continue
        if s == 0 and cv[i] < xv[i]:
            s = 2
        elif s == 1 and cv[i] > xv[i]:
            s = 2
        if s == 2:
            if cv[i] > gv[i] and eu[i]:
                s = 0
            elif cv[i] < gv[i] and ed[i]:
                s = 1
        st[i] = s
    return kaydir(st, np.where(st < 2, NMAX, 0))


def k5_yas(c, yeni_gun=5, Lk=10, Lu=30):
    mk, mu = sma(c, Lk).values, sma(c, Lu).values
    eu, ed = egim(c, 1).values, egim(c, -1).values
    cv = c.values
    st = np.full(len(c), 2); s, yas = 2, 0
    for i in range(len(c)):
        m = mk[i] if yas < yeni_gun else mu[i]
        if np.isnan(m) or np.isnan(mu[i]):
            yeni = 2
        else:
            yeni = 0 if (cv[i] > m and eu[i]) else 1 if (cv[i] < m and ed[i]) else 2
        if yeni != s:
            s, yas = yeni, 0
        else:
            yas += 1
        st[i] = s
    return kaydir(st, np.where(st < 2, NMAX, 0))


def k6_piyasa(c, ce, ters_guc):
    """hisse 30/20/3; endeks ayni kural. ayni yon -> 20; ters -> hissenin yonu ters_guc; hisse kararsiz -> endeks yonu"""
    sh = durum_sabit(c.values, 30, 20, 3)
    se = pd.Series(durum_sabit(ce.values, 30, 20, 3), index=ce.index).reindex(c.index).fillna(2).astype(int).values
    st = np.where(sh < 2, sh, se if ters_guc == NMAX else 2)
    guc = np.where(st == 2, 0, np.where((sh < 2) & (se < 2) & (sh != se), ters_guc, NMAX))
    return st, guc                                      # durum_sabit zaten kaydirilmis


def main(klasor, gunluk, maopt, cikti, sym):
    f = glob.glob(os.path.join(klasor, "**", f"{sym}_uzun.npz"), recursive=True)[0]
    z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
    gl = [str(g) for g in z["gunler"]]
    aylar = sorted({g[:7] for g in gl}); NA = len(aylar)
    aix = np.array([aylar.index(g[:7]) for g in gl])
    ok = M[:, :, K["n"]] >= MIN_N
    R = z["R"]; NF = R.shape[1]
    RF, NZ = [], []
    for fi in range(NF):
        r = R[:, fi, :].astype(np.float32) * 100
        r[~ok[:, fi]] = 0
        RF.append(r); NZ.append((r != 0).astype(np.float32))
    del R
    NS = RF[0].shape[0]
    ohA = np.zeros((len(gl), NA), np.float32); ohA[np.arange(len(gl)), aix] = 1
    TUM = np.stack([r @ ohA for r in RF], 1)           # (NS, NF, NA) tum gunler
    g = oku(gunluk, sym)
    E = {e: oku(gunluk, e).c for e in ENDEKS if os.path.exists(os.path.join(gunluk, f"{e}.json"))}
    c = g.c

    planlar = {}
    def ekle(ad, st, guc):
        planlar[ad] = (pd.Series(st, index=g.index).reindex(gl).fillna(2).astype(int).values,
                       pd.Series(guc, index=g.index).reindex(gl).fillna(0).astype(int).values)
    st, gu = sabit(c, 50, 20, 5); ekle("Sabit MA 50/20/5", st, gu)
    st, gu = sabit(c, 30, 20, 3); ekle("Sabit MA 30/20/3", st, gu)
    ekle("1 · Oylama 10/20/30/50/100", *k1_oylama(c))
    ekle("2 · Trend hızı MA 20↔35", *k2_trend(c, 20, 35))
    ekle("2 · Trend hızı MA 12↔25", *k2_trend(c, 12, 25))
    ekle("3 · Oynaklık MA 30÷ATR oranı", *k3_oynaklik(g))
    for a, b in ((20, 50), (30, 50), (30, 100), (20, 100)):
        ekle(f"4 · Histerezis giriş {a} / çıkış {b}", *k4_histerezis(c, a, b))
    ekle("5 · Trend yaşı: ilk 5 gün MA 10, sonra MA 30", *k5_yas(c))
    for e, ce in E.items():
        ekle(f"6 · Piyasa {e} (ters yönde hisse, kararsızda endeks)", *k6_piyasa(c, ce, NMAX))
        ekle(f"6 · Piyasa {e} (ters yönde 5 strateji)", *k6_piyasa(c, ce, 5))
    # 7: hisseye ozel kayan MA (son 12 ay, ma_opt sonuclarindan, ayni anda 20)
    mo = glob.glob(os.path.join(maopt, "**", f"{sym}.npz"), recursive=True)
    if mo:
        q = np.load(mo[0]); A = [tuple(int(x) for x in a) for a in q["A"]]; NN = [int(x) for x in q["NN"]]
        qa = [str(a) for a in q["aylar"]]; T20 = q["TN"][:, NN.index(20)].sum(1)     # (A, NA)
        st7 = np.full(len(gl), 2); gu7 = np.zeros(len(gl), int); sec7 = []
        durumlar = {}
        for j, ay in enumerate(aylar):
            jj = qa.index(ay)
            skor = T20[:, max(0, jj - 12):jj].sum(-1)
            ai = int(np.argmax(skor)) if jj > 0 and skor.max() > 0 else A.index((30, 20, 3))
            sec7.append(list(A[ai]))
            if ai not in durumlar:
                durumlar[ai] = pd.Series(durum_sabit(c.values, *A[ai]), index=g.index).reindex(gl).fillna(2).astype(int).values
            m = aix == j
            st7[m] = durumlar[ai][m]; gu7[m] = np.where(durumlar[ai][m] < 2, NMAX, 0)
        planlar["7 · Hisseye özel MA (son 12 ay)"] = (st7, gu7)
    else:
        sec7 = []

    # ---- motor ----
    def topN(C, nx):
        cc = C[:, :, :nx].sum(-1).ravel()
        t = np.argpartition(-cc, NMAX)[:NMAX]
        t = t[np.argsort(-cc[t])]
        return t[cc[t] > 0]

    out = {}
    t0 = time.time()
    for ad, (st, gu) in planlar.items():
        for acik in (False, True):
            oh = np.zeros((len(gl), 2 * NA), np.float32)
            m = st < 2
            oh[np.flatnonzero(m), st[m] * NA + aix[m]] = 1
            X = np.stack([(r @ oh).reshape(NS, 2, NA) for r in RF], 2)     # (NS, 2, NF, NA)
            kar = np.zeros((3, NA), np.float32); isl = np.zeros(NA, np.float32)
            for nx in range(ISINMA, NA):
                gun = np.flatnonzero(aix == nx)
                for grp in (0, 1, 2):
                    if grp < 2:
                        dg = gun[(st[gun] == grp) & (gu[gun] > 0)]
                        n_d = gu[dg]
                    else:
                        if not acik:
                            continue
                        dg = gun[st[gun] == 2]
                        n_d = np.full(len(dg), NMAX)
                    if not len(dg):
                        continue
                    t = topN(X[:, grp] if grp < 2 else TUM, nx)
                    if not len(t):
                        continue
                    s_, fi_ = np.unravel_index(t, (NS, NF))
                    V = np.stack([RF[fi_[i]][s_[i], dg] for i in range(len(t))]); W = np.stack([NZ[fi_[i]][s_[i], dg] for i in range(len(t))])
                    Vc = np.cumsum(V, 0); Wc = np.cumsum(W, 0)
                    k = np.minimum(n_d, len(t)) - 1
                    kar[grp, nx] += Vc[k, np.arange(len(dg))].sum(); isl[nx] += Wc[k, np.arange(len(dg))].sum()
            out[f"{ad}|{'acik' if acik else 'kapali'}"] = (kar, isl, np.bincount(st, minlength=3))
        print(sym, ad, round(time.time() - t0), flush=True)
    keys = list(out)
    np.savez_compressed(cikti, plan=np.array(keys), kar=np.stack([out[k][0] for k in keys]), isl=np.stack([out[k][1] for k in keys]),
                        gun=np.stack([out[k][2] for k in keys]), aylar=np.array(aylar), sym=sym, sec7=np.array(sec7 if sec7 else [[0, 0, 0]]))
    print(sym, "bitti", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:6])
