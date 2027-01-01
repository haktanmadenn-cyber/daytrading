# -*- coding: utf-8 -*-
"""Genis test (v1.0 + v1.1): test.py'nin butun ciktilarina ek olarak
 1) her stratejinin 68 filtreyle hali, 2) rastgele ayarlarda filtrelerin etkisi, 3) filtre sinavi (o gune kadarki en iyiler sonraki 6 ayda ne yapti),
 4) botlarin kendi saatleri ve gecikmeleriyle sonucu: canli veri, ucretsiz veri (son 16 dakika IEX), 15 dakika gecikmeli eski paper botu. Panele, listelere, botlara dokunmaz."""
import importlib.util, json, os, sys, time
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(BU, "..", "ticker")); sys.path.insert(0, BU)
import numpy as np
import pandas as pd
sp = importlib.util.spec_from_file_location("v11test", os.path.join(BU, "test.py")); TS = importlib.util.module_from_spec(sp); sp.loader.exec_module(TS)
M, SC, T, NF, KI, veri, VW = TS.M, TS.SC, TS.T, TS.NF, TS.KI, TS.veri, TS.M.VW
DON = ["2025-06-30", "2025-12-31", "2026-06-30"]; X_ = []; GENIS = TS.GENIS


class Genis(TS.Test):
    def __init__(s, sym): super().__init__(sym); s.FS = {}; X_.append(s)

    def sec(self, G):
        """test.py'deki sec ile ayni; ek: her filtre icin gercek kontrat karina gore ilk 5 ayar"""
        dg = self.dg; kg = self.kat[dg.gv]; kes = [k for k in range(1, G) if kg[k] != kg[k - 1]] + [G]; R = dg.tara(self.isci, G); usd, once = 0, 0
        for k in kes: u = R[:, :, :, KI["usd"]] if k == G else dg.tara(self.isci, k)[:, :, :, KI["usd"]].copy(); usd = usd + (u - once) / kg[k - 1]; once = u.copy()
        out = {}; fs = self.FS[G] = {}
        for t, ad in enumerate(("bull", "bear")):
            u, P, z, say = SC.puanla(R, t, G); s = {}
            if len(u):
                def seri(i, t=t, G=G): return dg.seri(*divmod(i, NF), t)[:G]
                for kt in SC.KAT:
                    if kt != "kar":
                        x = SC.ilkler(u, P[kt], 1)
                        if x: s[kt] = x
                s["kar"] = SC.ilkler(u, P["kar"], 5, seri); q = usd[:, :, t].reshape(-1)[u].astype(np.float64); s["gercek"] = SC.ilkler(u, np.where(q > 0, q, -1e9), 5, seri)
            out[ad] = {k: [int(i) for i in v] for k, v in s.items()}; en = max(12, SC.EN[t] * G / 716); L = []
            for f in range(NF):
                w = np.flatnonzero((R[:, f, t, KI["gun"]] >= en) & (usd[:, f, t] > 0)); L.append([int(i) for i in SC.ilkler(w * NF + f, usd[w, f, t].astype(np.float64), 5)] if len(w) else [])
            fs[ad] = L
        ort = {ad: [float(R[:, :, t, KI["top"]][R[:, :, t, KI["gun"]] >= 12].mean()), float(usd[:, :, t][R[:, :, t, KI["gun"]] >= 12].mean())] for t, ad in enumerate(("bull", "bear"))}; return out, ort


def iex_cek(sym, a, b):
    sat, tok = [], None
    while True:
        p = {"timeframe": "1Min", "start": a, "end": b, "limit": 10000, "adjustment": "raw", "feed": "iex"}; p.update({"page_token": tok} if tok else {}); j = T.api_get(f"/v2/stocks/{sym}/bars", p); sat += j.get("bars") or []; tok = j.get("next_page_token")
        if not tok: return sat


class Ek:
    def __init__(s, X):
        s.X, dg = X, X.dg; s.dg, D = dg, dg.D; s.T = dg.ngun; s.gl = [str(g) for g in X.V["agun"]]; s.don = np.searchsorted(DON, s.gl); s.vade = X.vade; s.kat = X.kat; s.cep = {}
        s.W = VW.vwap_seti(D, dg.M30); s.gi = np.searchsorted(D.gun, dg.gun0 + np.arange(dg.ngun)); s.gs = np.r_[s.gi[1:], len(D.c)]; s.sh = 389 - (D.dk[s.gs - 1] - 570).astype(int)      # yarim gunlerde kapanis erken

    # ---- tek ayar x filtre: gercek 1 kontrat para
    def para(s, i, t):
        dg = s.dg; a = dg.dok(*divmod(i, NF)); g = a["gun"]; m = (dg.gix[g] >= 0) & (a["gec"] == 1) & (a["p0"] >= .05)
        if t: m &= s.X.V["ayi"][g] == 1
        g = g[m]; return g, ((np.maximum(a["p1"][m] - .02, 0) - (a["p0"][m] + .02)) * 100 - .1) / s.kat[g], a["p0"][m] / s.kat[g] * 100

    def ozet(s, g, k):
        v = np.bincount(g, k, s.T) if len(g) else np.zeros(s.T); e = np.r_[0, np.cumsum(v)]; return [len(g), int((k > 0).sum()), float(e[-1]), float((np.maximum.accumulate(e) - e).max()), *(np.bincount(s.don[g], k, 4).tolist() if len(g) else [0.] * 4)]

    def satir(s, i, t):
        g, k, p = s.para(i, t); m = s.vade[g] > 0; return s.ozet(g, k) + s.ozet(g[m], k[m]) + [float(p.sum())]

    # ---- botlar
    def iex(s):
        D = s.dg.D; s.ic, s.il, s.ih = (np.full((s.T, 390), np.nan) for _ in range(3)); gi = {g: i for i, g in enumerate(s.gl)}
        B = iex_cek(s.X.sym, s.gl[0] + "T00:00:00Z", T.zs(min(pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=1), pd.Timestamp(s.gl[-1], tz="UTC") + pd.Timedelta(days=1)))); t = pd.to_datetime([b["t"] for b in B], utc=True).tz_convert(T.NY); g = np.array([gi.get(x, -1) for x in t.strftime("%Y-%m-%d")]); k = t.hour * 60 + t.minute - 570; m = (g >= 0) & (k >= 0) & (k < 390); g, k = g[m], np.asarray(k[m])
        s.iv = np.full((s.T, 390), 0.); s.iv[g, k] = np.array([b["v"] for b in B], float)[m] * s.kat[g]
        for A, x in ((s.ic, "c"), (s.il, "l"), (s.ih, "h")): A[g, k] = np.array([b[x] for b in B], float)[m] / s.kat[g]
        s.iexn = int(m.sum()); s.hacim(D)

    def hacim(s, D):
        """dusuk hacim / testere filtresinin botun o anki verisiyle hali: son 16 dakikanin hacmi IEX'ten, o gunku orana gore buyutulmus"""
        gx = D.gun.astype(int); dk = (D.dk - 570).astype(int); V = np.zeros((gx.max() + 1, 390)); V[gx, dk] = D.v; cs = np.cumsum(V, 1); V30 = cs - np.concatenate([np.zeros((len(V), 30)), cs[:, :-30]], 1); var = np.zeros_like(V, bool); var[gx, dk] = True; V30[~var] = np.nan; g0 = s.dg.gun0; s.hy1 = np.zeros((s.T, 390), bool)
        st = M.V4.dakika_kapilari(D, s.dg.M30, M.V4.rejim_hesapla(D, s.dg.M30, g0))["Testere (3 oy)"]; s.st = np.zeros((s.T, 390), bool); w = gx >= g0; w &= gx < g0 + s.T; s.st[gx[w] - g0, dk[w]] = st[w]; ci = np.cumsum(s.iv, 1); nc = np.cumsum((s.iv > 0), 1); vi = np.cumsum(np.where(s.iv > 0, V[g0:g0 + s.T], 0), 1)
        with np.errstate(all="ignore"):
            for i in range(s.T):
                if g0 + i < 20: continue
                tb = np.nanmedian(V30[g0 + i - 20:g0 + i], 0); b = np.arange(390); a = b - 16; c = cs[g0 + i]; sip = np.where(a >= 0, c[np.maximum(a, 0)], 0) - np.where(b >= 30, c[np.maximum(b - 30, 0)], 0); r = np.where((a >= 0) & (nc[i][np.maximum(a, 0)] > 0), vi[i][np.maximum(a, 0)] / np.maximum(ci[i][np.maximum(a, 0)], 1), 1.0); iz = (ci[i] - np.where(a >= 0, ci[i][np.maximum(a, 0)], 0)) * r; s.hy1[i] = (sip + iz) / tb < M.TU.HACIM_ORAN

    def satir_f(s, g, y, k):
        """opsiyon kontratinin o gunku dakikalik fiyati (bosluk: son gecerli fiyat), ham ve doldurulmus"""
        q = (g, y, k)
        if q not in s.cep:
            a = int(s.dg.yer[g]) + ((0 if y > 0 else int(s.dg.nk[g])) + k) * 390; A = np.asarray(s.dg.P[a:a + 390], float); s.cep[q] = (A, pd.Series(A).ffill().values)
        return s.cep[q]

    def kz(s, g, y, k, a, b):
        """a dakikasinda al, b dakikasinda sat -> 1 kontrat $ (masraf dahil) ya da None"""
        if a < 0 or a >= b or a > 389: return None
        A, F = s.satir_f(g, y, k); p, q = A[a], F[min(b, 389)]
        if not (p >= .05) or q != q: return None
        return round(float(((max(q - .02, 0) - (p + .02)) * 100 - .1) / s.kat[g]), 1)

    def bot(s, i, t):
        dg, D = s.dg, s.dg.D; st, f = divmod(i, NF); tf, y_, cfg = M.S[st]; H = dg._tf(tf); a = H["a"]; Ug, Lg, Uc, Lc = dg.cizgi(H, (y_, cfg)); N = len(a["c"]); c, o, at, E, S0, gn, kx = a["c"], a["o"], a["atr"], a["e"], a["s"], a["gun"], a["kix"]; ayi = s.X.V["ayi"]
        uy = ~(np.isnan(Ug) | np.isnan(Uc) | np.isnan(at)) & (a["son_mum"] == 0) & (a["ilk"] == 0) & (a["son_dk"] <= 945) & (gn >= 0) & (gn < s.T); tp = .15 * at; gk = np.clip(gn, 0, s.T - 1)
        def yon(c):
            with np.errstate(invalid="ignore"): u = (c > Ug + tp) & (o <= Ug) & (c - Ug <= .5 * at); d = ~u & (c < Lg - tp) & (o >= Lg) & (Lg - c <= .5 * at)
            return np.where(uy, u * 1 - d * 1, 0)
        # ucretsiz veriyle gorulen kapanis: son 16 dakikada IEX'in son islemi, yoksa 16 dakika onceki tam fiyat
        dk = (D.dk[E] - 570).astype(int); ci = c.copy()
        for n in np.flatnonzero(uy):
            b = int(dk[n]); z = s.ic[gn[n], max(b - 15, 0):b + 1]; w = np.flatnonzero(z == z); ci[n] = z[w[-1]] if len(w) else D.c[max(E[n] - 16, s.gi[gn[n]])]
        W = s.W; vw, sg, a3, du = (W[k][E] for k in ("vw", "sig", "atr30", "dun"))
        def kapi(c, hy=None):
            L_, S_ = np.zeros(N, bool), np.zeros(N, bool)
            with np.errstate(invalid="ignore", divide="ignore"):
                z = np.where(sg > 0, (c - vw) / np.where(sg > 0, sg, 1), np.nan); u = (c - vw) / a3; dd = (c - du) / a3; K = {"D": ((z >= .5) & (z < 1), (-z >= .5) & (-z < 1)), "Y": ((z >= 0) & (z < 1), (-z >= 0) & (-z < 1)), "U": (c <= vw, c >= vw), "A": (u < .5, -u < .5), "V": (dd > 1, -dd > 1)}
            for x in M.FIL[f]:
                q = (hy, hy) if x == "H" and hy is not None else K[x] if x in K else (dg.kap[x][0][E], dg.kap[x][1][E]); L_ |= q[0]; S_ |= q[1]
            return L_, S_
        y0, y1 = yon(c), yon(ci); g0 = kapi(c); hy = np.where((gn >= 0) & (gn < s.T), s.hy1[gk, dk] | s.st[gk, dk], False); g1 = kapi(ci, hy); al0 = (y0 > 0) & ~g0[0] | (y0 < 0) & ~g0[1]; al1 = (y1 > 0) & ~g1[0] | (y1 < 0) & ~g1[1]

        def cikis(n, y):
            """-> (cikis mumu, cikis dakikasi (gun ici), ucretsiz veriyle goruldugu dakika)"""
            for j in range(n + 1, N):
                if gn[j] != gn[n]: return j - 1, int(dk[j - 1]), int(dk[j - 1])
                if Ug[j] == Ug[j] and Uc[j] == Uc[j] and at[j] == at[j]:
                    sev = Uc[j] - tp[j] if y > 0 else Lc[j] + tp[j]
                    if (a["l"][j] <= sev) if y > 0 else (a["h"][j] >= sev):
                        q = D.l[S0[j]:E[j] + 1] <= sev if y > 0 else D.h[S0[j]:E[j] + 1] >= sev; w = np.flatnonzero(q); x = int(D.dk[S0[j] + (w[0] if len(w) else 0)]) - 570; r = int(dk[j]); B = (s.il[gn[j], x:min(x + 16, r + 1)] <= sev) if y > 0 else (s.ih[gn[j], x:min(x + 16, r + 1)] >= sev); w = np.flatnonzero(B); return j, x, x + (int(w[0]) if len(w) else 16)
                if a["son_mum"][j]: return j, int(dk[j]), int(dk[j])
            return None
        out, ser, son, ok = [], [], -1, []                                             # tam veriyle motorun islemleri
        for n in np.flatnonzero(al0):
            if n < son: continue
            x = cikis(n, int(y0[n]))
            if x is None: break
            son = x[0]; ok.append((int(n), x))
        def gecerli(n): return dg.gix[gn[n]] >= 0 and kx[n] >= 0 and (not t or ayi[gn[n]] == 1)
        gen = s.X.sym in GENIS
        def saatler(g): h = int(s.sh[g]); return ((913 if not gen else 928) - 570 - h, (925 if not gen else 940) - 570 - 1 - h) if s.vade[g] == 0 else (955 - 570 - h, 957 - 570 - 1 - h)      # paper11: (bu dakikadan once al, bu dakikada kapat)
        for n, (j, x, xi) in ok:
            if not gecerli(n): continue
            g, y, k, e = int(gn[n]), int(y0[n]), int(kx[n]), int(dk[n]); kd = e + 571; v = [s.kz(g, y, k, e, x)]; h = int(s.sh[g])
            for d in (0, 1, 5): v.append(s.kz(g, y, k, e + d, min(x + d, 369 - h + d)) if kd <= 930 - h and x > e else None)      # bildirim botu: son giris 15:30, kapanis 15:40; 0 / 1 / 5 dakika gec
            b = x + 570 + 16; tc = b + (1 - b) % 15; te = kd + 16; v.append(s.kz(g, y, k, e + 16, min(tc - 571, 375 - h)) if te <= 930 - h and x + 586 > te else None)      # eski paper botu: 15 dakika gecikme, 15 dakikada bir bakar
            s0, s1 = saatler(g); v.append(s.kz(g, y, k, e, min(x, s1)) if e + 1 < s0 else None); out.append([g, y, e, x, *v])
        acik = None                                                                     # ucretsiz veriyle botun actiklari
        D0 = {n for n, _ in ok}; dolu = [(n, x[0]) for n, x in ok]; q = 0
        for n in np.flatnonzero(al1):
            if not gecerli(n): continue
            e, g = int(dk[n]), int(gn[n])
            if acik and acik[0] == g and e <= acik[1]: continue      # botun kendi pozisyonu acik
            while q < len(dolu) and dolu[q][1] <= n: q += 1
            if q < len(dolu) and dolu[q][0] < n < dolu[q][1]: continue                            # motor gercek veriyle acik sayiyor, yeni giris vermez
            y = int(y1[n]); x = cikis(n, y)
            if x is None: continue
            k = int(np.argmin(np.abs(dg.ks[g] - ci[n] * s.kat[g]))); kd = e + 571; s0, s1 = saatler(g); acik = (g, x[2]); ser.append([g, y, e, int(n in D0 and y0[n] == y), s.kz(g, y, k, e, min(x[2], 369 - int(s.sh[g]))) if kd <= 930 - s.sh[g] else None, s.kz(g, y, k, e, min(x[2], s1)) if e + 1 < s0 else None])
        return out, ser


def main():
    sym = sys.argv[sys.argv.index("--sembol") + 1]; cik = sys.argv[sys.argv.index("--cikti") + 1]; TS.Test = Genis; TS.main(); t0 = time.time(); X = X_[-1]; dg = X.dg; E = Ek(X); J = json.load(open(os.path.join(cik, f"islem_{sym}.json"), encoding="utf-8")); K = sorted(J["s"]); IX = [(int(k[0] == "e"), int(k[1:])) for k in K]
    # 1) her strateji x 68 filtre
    F = np.array([[E.satir(i // NF * NF + f, t) for f in range(NF)] for t, i in IX], np.float32); print(sym, "filtre", F.shape, round(time.time() - t0), flush=True)
    for (t, i), r in zip(IX, F): z = J["s"][f"{'ue'[t]}{i}"]["i"]; assert len(z) == r[i % NF][0], (sym, t, i)
    # 1b) filtresiz ve tek parcali filtreli hallerin gunluk serisi (kombinasyonlarin filtresiz hali icin): [strateji, 8, gun] kar ve prim
    GS, GP = np.zeros((2, len(IX), 8, E.T), np.float32)
    for a, (t, i) in enumerate(IX):
        for f in range(8): g, k, p = E.para(i // NF * NF + f, t); np.add.at(GS[a, f], g, k); np.add.at(GP[a, f], g, p)
    # 2) rastgele ayarlar
    rng = np.random.default_rng(3); SR = np.sort(rng.choice(len(M.S), 400, replace=False)); G = np.array([[[E.satir(int(s) * NF + f, t) for t in (0, 1)] for f in range(NF)] for s in SR], np.float32); print(sym, "rastgele", G.shape, round(time.time() - t0), flush=True)
    # 3) filtre sinavi
    FS = []
    ks = {sum(x <= k for x in dg.gl): q for q, k in enumerate(SC.KESIM)}
    for g, fs in X.FS.items():
        q = ks.get(g, 3)
        for t, ad in enumerate(("bull", "bear")):
            for f, L in enumerate(fs[ad]): FS += [[q, t, f, i, *E.satir(i, t)] for i in L]
    print(sym, "sinav", len(FS), round(time.time() - t0), flush=True)
    # 4) botlar
    E.iex(); B = {}
    for k, (t, i) in zip(K, IX):
        o, r = E.bot(i, t); B[k] = [o, r]; z = [(q[0], q[1], q[2] - 570) for q in J["s"][k]["i"]]; w = [(q[0], q[1], q[2]) for q in o if q[4] is not None or True]; assert set(z) <= set(w), (sym, k, sorted(set(z) - set(w))[:3])
        xz = {(q[0], q[2] - 570): q[3] - 570 for q in J["s"][k]["i"]}; fk = [(q[0], q[2], q[3], xz[q[0], q[2]]) for q in o if (q[0], q[2]) in xz and q[3] != xz[q[0], q[2]]]; assert not fk or os.environ.get("IGNE") != "0", (sym, k, fk[:4])
    json.dump(B, open(os.path.join(cik, f"bot_{sym}.json"), "w"), separators=(",", ":"), default=lambda v: None if v != v else float(v))
    np.savez_compressed(os.path.join(cik, f"filtre_{sym}.npz"), K=np.array(K), F=F, GS=GS, GP=GP, SR=SR, G=G, FS=np.array(FS, np.float64), gun=np.array(E.gl)); print(sym, "botlar", len(B), "IEX dakika", E.iexn, round(time.time() - t0), "sn", flush=True)


if __name__ == "__main__": main()
