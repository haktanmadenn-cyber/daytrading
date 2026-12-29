# -*- coding: utf-8 -*-
"""SAMURAI v1.1 kombinasyonlari: once KAR. "Biri kaybederken digeri kazansin" sarti yok, "hepsi zararda ay" yasagi yok. Kalan kurallar: ikizler (gunluk iliski > 0,85) yan yana gelmez, ayni hisseden en cok 2, para yetmeli.
Listeler: kar = butcenin tamamiyla (kac takim aliniyorsa) kar; kayip = kari o butcedeki en iyinin en az yarisi olanlar icinde, kaybedilen her 1 $ icin kazanilan."""
import ctypes as ct, itertools, json, os, subprocess, sys, tempfile, time
import numpy as np
from havuz import Havuz, gerek, F, KUR, KESIM, BU
BUT = {"100": 100000 / KUR, "250": 250000 / KUR, "0": 0.0}; IKIZ = .85; YD = np.dtype([("s", "f4"), ("b", "i4"), ("m", "i4")])


def derle():
    so = os.path.join(tempfile.gettempdir(), "v11_ara.so"); kay = os.path.join(BU, "ara.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(kay): subprocess.run(["gcc", "-O3", "-march=native", "-fopenmp", "-shared", "-fPIC", "-o", so + ".y", kay, "-lm"], check=True); os.replace(so + ".y", so)
    return ct.CDLL(so)


def hiza(a, n):
    a = np.ascontiguousarray(np.pad(a, ((0, 0), (0, n - a.shape[1]))), np.float32); b = np.empty(a.nbytes + 32, np.uint8); o = (-b.ctypes.data) % 32; c = np.frombuffer(b.data, np.float32, a.size, o).reshape(a.shape); c[:] = a; return c


class Arama:
    """P, C: gun x strateji; his: hisse adi; yeni: 0/1"""
    def __init__(self, P, C, his, yeni, P2=None, C2=None):
        self.L = derle(); self.T, self.n0 = P.shape; n = self.n = (self.n0 + 31) // 32 * 32; self.P0, self.C0 = P, C; self.P, self.C = hiza(P, n), hiza(C, n); self.P2, self.C2 = (hiza(P2, n), hiza(C2, n)) if P2 is not None else (None, None); self.kar = np.r_[P.sum(0), np.full(n - self.n0, -1e12)].astype(float)
        ad = {s: i for i, s in enumerate(sorted(set(his)))}; self.his = np.r_[[ad[s] for s in his], np.arange(n - self.n0) + 10 ** 6].astype(np.int32); self.yeni = np.r_[np.array(yeni, np.uint8), np.zeros(n - self.n0, np.uint8)].astype(np.uint8)
        with np.errstate(all="ignore"): K = np.nan_to_num(np.corrcoef(P.T)); self.yas = np.zeros((n, n), np.uint8); self.yas[: self.n0, : self.n0] = K > IKIZ; np.fill_diagonal(self.yas, 1)

    def genislet(self, tab, sirali, but, taban, K, enaz=0):
        tab = np.ascontiguousarray(tab, np.int32); nb = len(but); ys = np.zeros((nb * 3, K), YD); yn = np.zeros(nb * 3, np.int32); say = np.zeros(1); b, t = np.array(but, float), np.array(taban, float); p = lambda a, c: a.ctypes.data_as(ct.POINTER(c))
        self.L.genislet(self.n, self.T, p(self.P, ct.c_float), p(self.C, ct.c_float), *((p(self.P2, ct.c_float), p(self.C2, ct.c_float)) if self.P2 is not None else (None, None)), p(self.kar, ct.c_double), p(self.yas, ct.c_uint8), p(self.his, ct.c_int32), p(self.yeni, ct.c_uint8), int(enaz), ct.c_long(len(tab)), p(tab, ct.c_int32), tab.shape[1], int(sirali), ct.c_float(F), nb, p(b, ct.c_double), p(t, ct.c_double), K, ys.ctypes.data_as(ct.c_void_p), p(yn, ct.c_int32), p(say, ct.c_double)); o = []
        for i in range(nb * 3): y = ys[i][: yn[i]]; y = y[np.argsort(-y["s"], kind="stable")]; o.append((np.sort(np.c_[tab[y["b"]], y["m"]], 1), y["s"].astype(float)))
        return o, say[0]

    def ara(self, but=(BUT["100"], BUT["250"], 0.0), K=6000, gen=40000, kmax=5, enaz=0, tabanlar=None, yaz=None, tam=1000):
        """-> {k: {butce sirasi: {'kar': [(uyeler, puan)], 'kayip': [...]}}}. tam: bu kadar stratejiye kadar 3'luler eksiksiz denenir"""
        out, on = {}, None; nb = len(but); tek = np.arange(self.n0)[:, None]; YOK = [1e300] * nb
        for k in range(2, kmax + 1):
            t0 = time.time(); tab, sir = (tek, 1) if k == 2 else (on, k == 3 and self.n0 <= tam)
            q, s1 = self.genislet(tab, sir, but, YOK, max(K * (1 if sir else k), gen)); esas = [q[3 * b] for b in range(nb)]; en = [e[1][0] if len(e[1]) else 0 for e in esas]
            if enaz: q2, _ = self.genislet(tab, sir, but, YOK, K * (1 if sir else k), 1); esas = [q2[3 * b] for b in range(nb)]; en = [e[1][0] if len(e[1]) else 0 for e in esas]
            w, s2 = self.genislet(tab, sir, but, [max(.5 * e, 1e-6) for e in en], max(K * (1 if sir else k), gen), enaz); out[k] = {}
            for b in range(nb): out[k][b] = {"kar": tekil(*esas[b])[:K], "kayip": tekil(*w[3 * b + 1])[:K]}
            if k < kmax:                                              # sonraki boyun tabanlari: her butcede kar, kar (tam sayisiz) ve kayip yiginlarinin basi
                if k == 2 and self.n0 <= tam: A = np.array(list(itertools.combinations(range(self.n0), 2)), np.int32); on = A[self.yas[A[:, 0], A[:, 1]] == 0]
                else:
                    Z = [q[3 * b + j][0][:gen * k] for b in range(nb) for j in (0, 2)] + [w[3 * b + 1][0][:gen * k] for b in range(nb)]; on = np.unique(np.concatenate([np.unique(z, axis=0) if len(z) else np.zeros((0, k), int) for z in Z]), axis=0)
            if yaz: yaz(k, "taban", len(tab), "denenen", int(s1 + s2), "sn", round(time.time() - t0))
        return out


def tekil(U, S):
    g, o = set(), []
    for u, s in zip(U, S):
        t = tuple(int(i) for i in u)
        if t not in g: g.add(t); o.append((t, float(s)))
    return o


def ayikla(L, k, yas, n=100):
    """birbirinin neredeyse aynisi olan kombinasyonlardan yalniz en iyisi kalir: uyelerinin k-1'i (2'lide ikisi de) ortak ya da ikiz olanlar tekrar sayilir. yas: ikiz matrisi (kendisi dahil)"""
    o, kap, esik = [], np.zeros((n, yas.shape[0]), bool), max(2, k - 1)
    for u, s in L:
        u_ = list(u)
        if o and (kap[:len(o)][:, u_].sum(1) >= esik).any(): continue
        kap[len(o)] = yas[u_].any(0); o.append((u, s))
        if len(o) >= n: break
    return o
