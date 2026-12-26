# -*- coding: utf-8 -*-
"""Yeni havuzdan (havuz.json) 2'li, 3'lu, 4'lu ve 5'lilerin ilk 100 listeleri: 5 "en" x 3 sermaye. Kurallar ve olculer Ticker eklenince sayfasiyla ayni (hesap.js):
en az 1 bull 1 bear, ayni hisseden en cok 2, ikizler yan yana gelmez, hicbir ay hepsi birden zararda degil (2'lide en cok 2 ay), gereken para = kontratlar + 1,5 x en buyuk dusus.
2'li, 3'lu ve 4'lu: butun kombinasyonlar tek tek. 5'li: 1,4 trilyon kombinasyon denenemez; secilmis havuzda hepsi denenir, sonra listedeki her kombinasyonun her uyesi butun havuzla degistirilip
daha iyisi kalmayana kadar havuz buyutulur. Kullanim: python bot/izle/ara.py hepsi|saglam 100|250|0  (sonuc /tmp/ara_*.json, sayfaya yaz.py yazar)"""
import ctypes as C, json, os, subprocess, sys, time
from multiprocessing import get_context
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); CIK = os.path.join(BU, "..", "..", "docs", "izle", "veri"); KUR = 51.2; BUTCE = {"100": 100_000 / KUR, "250": 250_000 / KUR, "0": np.inf}
EN = ["kar", "istikrar", "zay", "guven", "denge"]; COK, KUTU, IKIZ = 1024, 1 << 18, .85; pt = lambda a: a.ctypes.data_as(C.c_void_p)


def lib():
    so, c = "/tmp/samurai_ara.so", os.path.join(BU, "ara.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(c): subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fno-finite-math-only", "-w", "-shared", "-fPIC", "-o", so, c], check=True)
    L = C.CDLL(so)
    for f in ("sayim", "sira", "yp", "yc", "sayilar"): getattr(L, f).restype = C.c_void_p
    L.kur.argtypes = [C.c_int] * 6 + [C.c_double] * 4 + [C.c_void_p] * 15; L.tara.argtypes = [C.c_int] * 3; return L


class Havuz:
    def __init__(self, S, gun, var):
        self.S, self.T = S, len(gun); T = self.T; ayl = sorted({g[:7] for g in gun}); self.aylar = ayl; ay = np.array([ayl.index(g[:7]) for g in gun]); self.ay = ay; n = len(S); self.n = n; NM = len(ayl); self.NM = NM
        D = np.zeros((n, T))
        for i, s in enumerate(S): np.add.at(D[i], np.array(s["g"], int), np.array(s["r"], float))
        self.D = D; self.sem_ad = sorted({s["sym"] for s in S}); self.sem = np.array([self.sem_ad.index(s["sym"]) for s in S], np.uint8); self.bul = np.array([1 - s["t"] for s in S], np.uint8)
        Z = D - D.mean(1, keepdims=True); Z /= np.sqrt((Z * Z).sum(1, keepdims=True)); R = Z @ Z.T; self.R = R; tem = np.array([s["kay"] == "temel" for s in S]); yeni = np.array([s["kay"] == "tarama" for s in S]); X = R > IKIZ; X[np.ix_(tem, tem)] = False
        ayni = (self.sem[:, None] == self.sem) & (self.bul[:, None] == self.bul) & yeni[:, None] & yeni; X |= ayni; np.fill_diagonal(X, False); self.X = np.ascontiguousarray(X, np.uint8); self.var = np.array([[int(q) for q in var[s["sym"]]] if s["kay"] == "tarama" else [1] * NM for s in S], bool)
        self.g26 = sum(g < "2026" for g in gun)

    def kur(self, ix, k):
        """ix: havuzun kullanilacak uyeleri (sirali)"""
        kon = np.array([self.S[i]["kon"][k > 2] for i in ix], float); D = self.D[ix] * kon[:, None] / 100; E = np.cumsum(D, 1); M = np.stack([np.bincount(self.ay, d, self.NM) for d in D]); los = self.var[ix] & (M < -1e-6); alv = los | ~self.var[ix]
        b = lambda A, a, z: np.array([sum(1 << j for j, v in enumerate(r[a:z]) if v) for r in A], np.int64).astype(np.uint32).view(np.int32) if A[:, a:z].shape[1] else np.zeros(len(A), np.int32)
        T = self.T; xm = (T - 1) / 2; t = np.arange(T) - xm; q = lambda a, ty=np.float64: np.ascontiguousarray(a, ty)
        return dict(n=len(ix), kon=q(kon), E=q(E), F=q(E, np.float32), M=q(M), kar=q(E[:, -1]), st=q(E @ t), se=q(E.sum(1)), G=q(E @ E.T), X=q(self.X[np.ix_(ix, ix)], np.uint8), bul=q(self.bul[ix], np.uint8), sem=q(self.sem[ix], np.uint8), Llo=b(los, 0, 32), Lhi=b(los, 32, 64), Alo=b(alv, 0, 32), Ahi=b(alv, 32, 64), sxx=float((t * t).sum()))


def isci(a):
    """bir surecin payi: tur 1 sayim + dort liste; tur 2 dengeli"""
    H, k, but, taban, K, par, tur, sr, T, NM, ns = a; L = lib(); ust = np.sort(H["kar"])[::-1][:k].clip(0).sum()
    L.kur(H["n"], T, NM, k, K, ns, but if np.isfinite(but) else 1e308, max(taban, -1e300), H["sxx"], (KUTU - 2) / max(ust, 1), *[pt(H[x]) for x in ("E", "F", "M", "kar", "st", "se", "G", "kon", "X", "bul", "sem", "Llo", "Lhi", "Alo", "Ahi")])
    if tur == 2:
        for i, v in enumerate(sr): np.ctypeslib.as_array(C.cast(L.sira(i), C.POINTER(C.c_double)), (len(v),))[:] = v
    for p in par: L.tara(p[0], p[1], tur)
    al = lambda f, n, ty: np.ctypeslib.as_array(C.cast(f, C.POINTER(ty)), (n,)).copy(); Y = [(al(L.yp(i), L.yn(i), C.c_double), al(L.yc(i), L.yn(i), C.c_double)) if L.yn(i) else (np.zeros(0), np.zeros(0)) for i in range(5)]
    return [al(L.sayim(0), KUTU, C.c_uint64), al(L.sayim(1), KUTU, C.c_uint64), al(L.sayim(2), NM + 1, C.c_uint64)], al(L.sayilar(), 2, C.c_double), Y


def tara(Hv, ix, k, but, taban, K=3000, ref=None, isc=os.cpu_count() or 2, denge=True):
    """-> {en: [(puan, (havuz sirasi,...))]}, uygun, denenen, sayimlar. ref: dengeli siralamasinda kullanilacak sayim"""
    ix = np.sort(np.asarray(ix)); H = Hv.kur(ix, k); n = len(ix); par = [(i, -1) for i in range(n - 1)] if k < 4 else [(i, j) for i in range(n - 1) for j in range(i + 1, n)]; rng = np.random.default_rng(1); par = [par[i] for i in rng.permutation(len(par))]; m = isc * 1
    ort = lambda tur, sr: [(H, k, but, taban, K, par[q::m], tur, sr, Hv.T, Hv.NM, len(Hv.sem_ad)) for q in range(m)]
    def topla(R, i):
        p = np.concatenate([r[2][i][0] for r in R]); c = np.concatenate([r[2][i][1] for r in R]); o = np.lexsort((c, -p))[:K]; out = []
        for q in o:
            z, x = int(c[q]), []
            for _ in range(k): x.append(int(ix[z % COK])); z //= COK
            out.append((float(p[q]), tuple(sorted(x))))
        return out
    with get_context("fork").Pool(m) as pool:
        R = pool.map(isci, ort(1, None)); h = [sum(r[0][i].astype(np.float64) for r in R) for i in range(3)]; Y = {EN[i]: topla(R, i) for i in range(4)}
        if denge:
            u = ref or h; ustu = lambda v: np.cumsum(v[::-1])[::-1] - v; sr = [ustu(u[0]), ustu(u[1]), np.cumsum(u[2]) - u[2]]; Y["denge"] = topla(pool.map(isci, ort(2, sr)), 4)
    return Y, sum(r[1][0] for r in R), sum(r[1][1] for r in R), h


def degerle(Hv, k, C_, but):
    """kombinasyonlarin olculeri (numpy, C hesabindan bagimsiz). C_: [m, k] havuz siralari -> sozluk; uygun: kurallara ve sermayeye uyuyor"""
    kon = np.array([s["kon"][k > 2] for s in Hv.S], float); T, NM = Hv.T, Hv.NM; out = {x: [] for x in ("kar", "k26", "dd", "r2", "zay", "kotu", "hz", "gerek", "uygun")}; t = np.arange(T) - (T - 1) / 2; sxx = (t * t).sum()
    if not hasattr(Hv, "Ma"): Hv.Ma = np.stack([np.bincount(Hv.ay, d, NM) for d in Hv.D])
    for a in range(0, len(C_), 20000):
        c = C_[a:a + 20000]; m = len(c); w = kon[c] / 100; e = np.zeros((m, T)); A = np.zeros((m, NM)); los = np.zeros((m, NM), bool); hep = np.ones((m, NM), bool)
        for q in range(k):
            i = c[:, q]; e += Hv.D[i] * w[:, q, None]; M = Hv.Ma[i] * w[:, q, None]; A += M; l = Hv.var[i] & (M < -1e-6); los |= l; hep &= l | ~Hv.var[i]
        np.cumsum(e, 1, out=e); kar = e[:, -1].copy(); dd = (np.maximum.accumulate(np.maximum(e, 0), 1) - e).max(1); k26 = kar - e[:, Hv.g26 - 1]; se = e.mean(1); st = e @ t; sv = (e * e).sum(1) - T * se * se; r2 = np.where(sv > 0, st * st / (sxx * np.maximum(sv, 1e-9)), 0) * np.where(st > 0, 1, -1); hz = (los & hep).sum(1); ger = kon[c].sum(1) + 1.5 * dd
        b = Hv.bul[c].sum(1); s = np.sort(Hv.sem[c], 1); ok = (kar > 0) & (hz <= (2 if k == 2 else 0)) & (b > 0) & (b < k) & (ger <= but); ok &= (np.diff(np.sort(c, 1), axis=1) > 0).all(1)
        if k > 2: ok &= (s[:, 2:] != s[:, :-2]).all(1)
        for p in range(k):
            for q in range(p): ok &= Hv.X[c[:, p], c[:, q]] == 0
        for x, v in (("kar", kar), ("k26", k26), ("dd", dd), ("r2", r2), ("zay", (A < -1e-6).sum(1)), ("kotu", np.minimum(A.min(1), 0)), ("hz", hz), ("gerek", ger), ("uygun", ok)): out[x].append(v)
    return {x: np.concatenate(v) for x, v in out.items()}


def puan(en, Z, taban):
    az = Z["kar"] < taban - .01
    return {"kar": Z["kar"], "istikrar": np.where(az, -1e18, Z["r2"]), "zay": np.where(az, -1e18, -Z["zay"] * 1e7 + Z["kar"]), "guven": Z["kar"] / np.maximum(Z["dd"], 100)}[en]


def komsular(Hv, L, en, izin, but, taban, haric=None):
    """listenin basindaki 150 kombinasyonun her uyesi butun havuzla degistirilir; 100. siradan iyi olanlar (haric: hepsi bu havuzdansa zaten denendi)"""
    if not L: return []
    L = L[:150]; esik = L[99][0] if len(L) >= 100 else -1e17; c = np.array([x for _, x in L]); q = np.repeat(c, 5 * len(izin), 0); r = np.arange(len(q)); q[r, (r // len(izin)) % 5] = izin[r % len(izin)]
    q = np.unique(np.sort(q, 1), axis=0); q = q[(np.diff(q, axis=1) > 0).all(1)]; q = q if haric is None else q[~np.isin(q, haric).all(1)]
    if not len(q): return []
    Z = degerle(Hv, 5, q, but); p = np.where(Z["uygun"], puan(en, Z, taban), -1e18); return [(float(p[j]), tuple(int(v) for v in q[j])) for j in np.flatnonzero(p > esik + 1e-9)]


def besli(Hv, but, taban, agir, izin, n0=130, sinir=265):
    """secilmis havuzda tam arama + butun havuzla tek uye degistirme, daha iyisi cikmayana kadar"""
    izin = np.asarray(izin); ix = list(agir[:n0]); tur = 0
    while True:
        tur += 1; t = time.time(); Y, u, d, h = tara(Hv, ix, 5, but, taban); ek = {}
        for en in EN[:4]:
            for _, c in komsular(Hv, Y[en], en, izin, but, taban, ix):
                for i in c:
                    if i not in ix: ek[i] = ek.get(i, 0) + 1
        print(f"      5'li tur {tur}: havuz {len(ix)}, uygun {u:.3g}, listeye girebilecek yeni uye {len(ek)}, {time.time() - t:.0f} sn", flush=True)
        if not ek or len(ix) >= sinir: break
        ix += sorted(ek, key=lambda i: -ek[i])[:sinir - len(ix)]
    for en in EN[:4]:                                         # havuza sigmayanlar tek tek listeye eklenir
        for n in range(20):
            var = {c for _, c in Y[en]}; yeni = [x for x in komsular(Hv, Y[en], en, izin, but, taban, ix) if x[1] not in var]
            if not yeni: break
            Y[en] = sorted(Y[en] + yeni, key=lambda x: (-x[0], x[1]))[:3000]; print(f"      5'li {en}: {len(yeni)} kombinasyon eklendi", flush=True)
        else: raise RuntimeError("5'li listesi kapanmadi")
    return Y, u, d, len(ix), len(ek)


def main():
    sys.path.insert(0, os.path.join(BU, "..", "ticker")); import kombi as KM; lib()      # surecler ayrilmadan once bir kez derlensin
    J = json.load(open(os.path.join(BU, "havuz.json"), encoding="utf-8")); S = J["uye"]; Hv = Havuz(S, J["gun"], J["var"]); _, (_, _, _, tab) = KM.temel_yaz(KM.Havuz(), KM.lib()); os.makedirs(CIK, exist_ok=True); say = {}; YH = {}; hv, bs = sys.argv[1], sys.argv[2]; gecici = f"/tmp/ara_{hv}_{bs}.json"
    izin = [i for i, s in enumerate(S) if hv == "hepsi" or (not s["seyrek"] and J["var"][s["sym"]].count("1") >= 30)]; print("havuz", hv, len(izin), "strateji", flush=True)      # saglam: en az 30 aylik gecmisi olan ve sik islem goren degerler
    if os.path.exists(gecici):                                 # 2'li - 4'lu zaten hesaplanmissa sadece 5'li
        z = json.load(open(gecici)); say = z["say"]; YH = {tuple(q.split("|")): {e: [(p, tuple(c)) for p, c in l] for e, l in y.items()} for q, y in z["YH"].items()}
    for k in (2, 3, 4, 5):
        for b, but in ((bs, BUTCE[bs]),):
            if k < 5 and (str(k), b) in YH: continue
            a = f"{k}|{b}"; taban = tab.get(a, tab.get(f"{k - 1}|{b}", 0.0)); t = time.time()
            if k < 5: Y, u, d, _ = tara(Hv, izin, k, but, taban); say[a] = [int(u), int(d), len(izin), 0]
            else:
                w = np.zeros(Hv.n)
                for q in (3, 4):
                    for en in EN:
                        for r, (_, c) in enumerate(YH[(str(q), b)][en][:1500]): w[list(c)] += 1 / (r + 20)
                Y, u, d, n, kalan = besli(Hv, but, taban, [int(i) for i in np.argsort(-w, kind="stable") if w[i] > 0], izin); say[a] = [int(u), int(d), n, kalan]
            YH[(str(k), b)] = Y; print(a, "taban", round(taban), "uygun", f"{say[a][0]:.4g}", "denenen", f"{say[a][1]:.4g}", {e: round(l[0][0], 3) if l else None for e, l in Y.items()}, round(time.time() - t), "sn", flush=True)
            json.dump({"YH": {"|".join(q): {e: l for e, l in y.items()} for q, y in YH.items()}, "say": say}, open(gecici, "w"))


if __name__ == "__main__":
    main()
