# -*- coding: utf-8 -*-
"""Hizli motorun Python tarafi: bir degerin verisinden butun strateji x filtre birlesimlerini olcer.
Kurallar panel motoruyla ayni (dogrula.py). Panele, listelere, botlara dokunmaz."""
import os, sys, ctypes as C, subprocess, itertools
from multiprocessing import get_context
KLASOR = os.path.dirname(os.path.abspath(__file__))
sys.path += [os.path.join(KLASOR, "..", "deney"), os.path.join(KLASOR, "..")]
import numpy as np
import duz
duz.kur()                                       # sinyaller bolunmeye gore duzeltilmis fiyattan, kontrat gercek fiyattan
from duz import T, V4
import tam_uzun as TU
import vwap as VW

S = TU.strateji_listesi(); L = T.cfg_listesi(); NL = len(L)
NM = 21
KOL = ["gun", "kazgun", "top", "top25", "r2", "dd", "kotuay", "zay", "usd", "usd_dd", "ilk5", "p10", "p5", "p3", "islem", "primtop", "tutma", "call", "ucuzn", "ucuzkar", "sinyal"]
KI = {k: i for i, k in enumerate(KOL)}
# filtre parcalari (kullanicinin kume tablosu): yon (yok / yon uyumu / 0,5 ATR uzak) x bolge (yok / dar / yapisik) x 14:00 x HY x dunun VWAP'i; en cok 4 parca
PARCA = {"G": "14:00 sınırı", "D": "Dar bölge", "Y": "Yapışık bölge", "U": "Yön uyumu", "A": "0,5 ATR uzak", "V": "Dünün VWAP'ı", "H": "HY"}
FIL = [tuple(x for x in (g, b, y, v, h) if x) for g in ("", "G") for b in ("", "D", "Y") for y in ("", "U", "A") for v in ("", "V") for h in ("", "H")]
FIL = sorted([f for f in FIL if len(f) <= 4], key=lambda f: (len(f), f)); NF = len(FIL)
FAD = [" + ".join(PARCA[x] for x in f) or "Filtresiz" for f in FIL]


class _Mum(C.Structure):
    _fields_ = [("N", C.c_int), ("i0", C.c_int)] + [(k, C.c_void_p) for k in ("o", "h", "l", "c", "atr", "s", "e", "son_dk", "son_mum", "ilk", "gun", "kix")]


class _Pazar(C.Structure):
    _fields_ = [(k, C.c_void_p) for k in ("dl", "dh", "dk", "yer", "nk", "P", "gecerli")]


def kutuphane():
    c, so = os.path.join(KLASOR, "motor.c"), os.path.join(os.environ.get("MOTOR_KLASOR", "/tmp"), "samurai_motor.so")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(c):
        subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", c, "-o", so + ".yeni", "-lm"], check=True); os.replace(so + ".yeni", so)
    k = C.CDLL(so); assert k.nm() == NM == len(KOL); k.igne_ayar(int(os.environ.get("IGNE", "1")))
    return k


pt = lambda a: a.ctypes.data_as(C.c_void_p)


def parca_kapilari(D, M30, gun0):
    """parca -> (Call kapali, Put kapali) dakika dizileri; tanimlar hy_karsilastir.kapilar ve vwap_karsilastir.vwap_kapilari ile ayni"""
    W = VW.vwap_seti(D, M30); c, vw, sg, at = D.c, W["vw"], W["sig"], W["atr30"]
    with np.errstate(invalid="ignore", divide="ignore"):
        z = np.where(sg > 0, (c - vw) / np.where(sg > 0, sg, 1), np.nan); u = (c - vw) / at; dd = (c - W["dun"]) / at
        gec = D.dk >= VW.SAAT_ESIK
        K = {"G": (gec, gec), "D": ((z >= .5) & (z < 1), (-z >= .5) & (-z < 1)), "Y": ((z >= 0) & (z < 1), (-z >= 0) & (-z < 1)),
             "U": (c <= vw, c >= vw), "A": (u < .5, -u < .5), "V": (dd > 1, -dd > 1)}
    hy = TU.dusuk_hacim(D) | V4.dakika_kapilari(D, M30, V4.rejim_hesapla(D, M30, gun0))["Testere (3 oy)"]
    K["H"] = (hy, hy)
    return K


class Deger:
    """Bir degerin hesaba hazir hali. ops: gun_no -> {(tip, strike): (t, fiyat, hacim)}; strikelar: gun_no -> dizi"""
    def __init__(self, sym, D, agun, ops, strikelar, gecerli, ayi, bol="2025-12-31"):
        self.sym, self.D, self.agun, self.k = sym, D, agun, kutuphane()
        self.gun0, self.ngun = D.gun_no[agun[0]], len(agun); kat = getattr(D, "kat", np.ones(len(D.c)))
        self.gecerli = np.asarray(gecerli, np.uint8); self.ayi = np.asarray(ayi, np.uint8)
        gv = np.flatnonzero(self.gecerli); self.gix = np.full(self.ngun, -1, np.int32); self.gix[gv] = np.arange(len(gv)); self.gv = gv
        self.gl = [str(agun[i]) for i in gv]; self.G, self.G1 = len(gv), sum(x <= bol for x in self.gl)
        ay = sorted({x[:7] for x in self.gl}); self.aylar = ay; self.ay = np.array([ay.index(x[:7]) for x in self.gl], np.int32)
        # opsiyon fiyat matrisi
        self.nk = np.array([len(strikelar.get(self.gun0 + i, [])) for i in range(self.ngun)], np.int32); self.ks = [np.asarray(strikelar.get(self.gun0 + i, []), float) for i in range(self.ngun)]
        self.yer = np.r_[0, np.cumsum(self.nk[:-1].astype(np.int64) * 2 * 390)].astype(np.int64); self.P = np.full(int(self.nk.astype(np.int64).sum()) * 2 * 390 + 1, np.nan, np.float32)
        ilk_t = {}
        for g, i in D.gun_no.items():
            ilk_t[i] = None
        import pandas as pd
        for i, g in enumerate(agun):
            t0 = pd.Timestamp(f"{g} 09:30", tz=T.NY).tz_convert("UTC").value; dep = ops.get(self.gun0 + i, {})
            for ti, tip in enumerate("CP"):
                for ki, kk in enumerate(self.ks[i]):
                    q = dep.get((tip, float(kk)))
                    if q is None or not len(q[0]):
                        continue
                    dk = np.floor_divide(np.asarray(q[0], np.int64) - t0, 60_000_000_000).astype(np.int32); f = np.asarray(q[1], np.float32); y = self.yer[i] + (ti * self.nk[i] + ki) * 390
                    self.k.doldur(len(dk), pt(dk), pt(f), self.P[y:].ctypes.data_as(C.c_void_p))
        self.dl, self.dh, self.dk = np.ascontiguousarray(D.l, float), np.ascontiguousarray(D.h, float), (D.dk - 570).astype(np.int32)
        self.pz = _Pazar(*[pt(a) for a in (self.dl, self.dh, self.dk, self.yer, self.nk, self.P, self.gecerli)])
        self.kat = kat; self.M30 = T.Mumlar(D, 30); self.kap = parca_kapilari(D, self.M30, self.gun0)

    def tf(self, tf):
        D = self.D; M = self.M30 if tf == 30 else T.Mumlar(D, tf); A = T.Adimlar(D, tf, M, self.M30); Z = T.Cizgiler(M, A); N = A.N
        i0 = max(int(np.searchsorted(A.gun, self.gun0)) - 1, 0); g = (A.gun - self.gun0).astype(np.int32); kix = np.full(N, -1, np.int32); ham = np.asarray(A.c, float) * self.kat[A.e]
        for i in range(i0, N):
            if 0 <= g[i] < self.ngun and self.nk[g[i]]:
                kix[i] = int(np.argmin(np.abs(self.ks[g[i]] - ham[i])))
        a = {k: np.ascontiguousarray(getattr(A, k), t) for k, t in (("o", float), ("h", float), ("l", float), ("c", float), ("atr", float), ("s", np.int32), ("e", np.int32), ("son_dk", np.int32), ("son_mum", np.uint8), ("ilk", np.uint8))}
        a["gun"], a["kix"] = g, kix; m = _Mum(N, i0, *[a[k].ctypes.data for k in ("o", "h", "l", "c", "atr", "s", "e", "son_dk", "son_mum", "ilk", "gun", "kix")])
        kL, kS = np.zeros((NF, N), np.uint8), np.zeros((NF, N), np.uint8)
        for f, p in enumerate(FIL):
            for x in p:
                kL[f] |= self.kap[x][0][A.e].astype(np.uint8); kS[f] |= self.kap[x][1][A.e].astype(np.uint8)
        return {"tf": tf, "A": A, "Z": Z, "m": m, "a": a, "kL": kL, "kS": kS}

    def cizgi(self, H, cfg):
        U = T.cizgi_seti(H["Z"], *cfg); return [np.ascontiguousarray(x, float) for x in U[:4]]

    def tara_tf(self, tf, G=None):
        G = G or self.G; H = self._tf(tf); M = np.zeros((NL, NF, 2, NM), np.float32)
        for q, cfg in enumerate(L):
            U = self.cizgi(H, cfg)
            r = self.k.tara(C.byref(H["m"]), C.byref(self.pz), *[pt(x) for x in U], NF, pt(H["kL"]), pt(H["kS"]), G, min(G, self.G1), pt(self.gix), pt(self.ayi), pt(self.ay), len(self.aylar), pt(M[q]))
            assert r >= 0, "aday sayisi siniri"
        return M

    def tara(self, isci=4, G=None):
        """-> [NS, NF, 2 (bull, bear), NM]; G verilirse sadece ilk G gecerli gun"""
        global _DEG; _DEG = self
        for t in T.TF_LISTESI:
            self._tf(t)                                   # cizgiler bir kez hesaplanir, cocuk surecler kopyalamadan gorur
        if isci <= 1:
            return np.concatenate([self.tara_tf(t, G) for t in T.TF_LISTESI])
        with get_context("fork").Pool(isci) as p:
            return np.concatenate(p.starmap(_tf_is, [(t, G) for t in T.TF_LISTESI], chunksize=1))

    def dok(self, s, f):
        """tek strateji x filtre: islem listesi (dict dizileri)"""
        tf, y, cfg = S[s]; H = self._tf(tf); U = self.cizgi(H, (y, cfg)); E = 6000
        a = dict(gi=np.zeros(E, np.int32), ci=np.zeros(E, np.int32), yon=np.zeros(E, np.int8), gdk=np.zeros(E, np.int32), cdk=np.zeros(E, np.int32), gun=np.zeros(E, np.int32), p0=np.zeros(E), p1=np.zeros(E), r=np.zeros(E), gec=np.zeros(E, np.uint8), al=np.zeros(E, np.uint8))
        n = self.k.dok(C.byref(H["m"]), C.byref(self.pz), *[pt(x) for x in U], H["kL"][f].ctypes.data_as(C.c_void_p), H["kS"][f].ctypes.data_as(C.c_void_p), E, *[pt(a[k]) for k in ("gi", "ci", "yon", "gdk", "cdk", "gun", "p0", "p1", "r", "gec", "al")])
        a = {k: v[:max(n, 0)] for k, v in a.items()}; m = (a["al"] == 1) & (a["gun"] >= 0); return {k: v[m] for k, v in a.items()}

    def _tf(self, tf):
        if not hasattr(self, "_h"):
            self._h = {}
        if tf not in self._h:
            self._h[tf] = self.tf(tf)
        return self._h[tf]

    def seri(self, s, f, taraf):
        """gecerli gunlerin serisi (100 $'lik islem)"""
        a = self.dok(s, f); v = np.zeros(self.G); d = self.gix[a["gun"]]; m = (a["gec"] == 1) & (d >= 0)
        if taraf:
            m &= self.ayi[a["gun"]] == 1
        np.add.at(v, d[m], a["r"][m]); return v


def _tf_is(t, G):
    return _DEG.tara_tf(t, G)


def ad(s):
    tf, y, cfg = S[s]; return f"{V4.YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk"
