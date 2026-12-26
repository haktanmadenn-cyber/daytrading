# -*- coding: utf-8 -*-
"""Bayat fiyat sinavi. Panelin testi, sinyal aninda opsiyonun SON islem fiyatini kullanir (en cok 15 dakika eski). Az isleyen opsiyonda bu fiyat hareketten once kalmis olabilir ve kar sisirir.
Burada ayni ayarlar bir de sinyalden SONRAKI ilk islem fiyatiyla doldurulur: gercekte verilecek emre en yakin durum. Emir gondermez, panele dokunmaz."""
import json, os, sys, time
import ctypes as C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import motor as M, tk_sec as SC
from motor import KI, T
K = np.arange(390)


def matrisler(dg, ops):
    """-> giris (sonraki ilk islem, 15 dk icinde), cikis (sonraki ilk islem, yoksa gunun son bilinen fiyati), son islemin yasi (dk)"""
    Pe, Px, Y = (np.full(len(dg.P), np.nan, np.float32) for _ in range(3))
    for i, g in enumerate(dg.agun):
        t0 = pd.Timestamp(f"{g} 09:30", tz=T.NY).tz_convert("UTC").value; dep = ops.get(dg.gun0 + i, {})
        for ti, tip in enumerate("CP"):
            for ki, kk in enumerate(dg.ks[i]):
                q = dep.get((tip, float(kk)))
                if q is None or not len(q[0]): continue
                dk = np.floor_divide(np.asarray(q[0], np.int64) - t0, 60_000_000_000); f = np.asarray(q[1], np.float64); n = len(dk); y = dg.yer[i] + (ti * dg.nk[i] + ki) * 390
                a = np.searchsorted(dk, K, "right") - 1; var = a >= 0; son = np.where(var, f[np.maximum(a, 0)], np.nan); yas = np.where(var, K - dk[np.maximum(a, 0)], np.nan)
                b = np.searchsorted(dk, K + 1, "left"); ok = (b < n) & (dk[np.minimum(b, n - 1)] - K <= 15); sonra = np.where(ok, f[np.minimum(b, n - 1)], np.nan)
                Pe[y:y + 390] = sonra; Px[y:y + 390] = np.where(ok, sonra, son); Y[y:y + 390] = yas
    return Pe, Px, Y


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


def bagla(dg, P, P2):
    dg.P[:] = P; dg._P2 = np.array(P2, np.float32); dg.pz.P2 = dg._P2.ctypes.data


def ozet(o):
    return {"genel": o["genel"], "kapsama": o["kapsama"], "sinav": [{"kesim": x["kesim"], **{y: {k: v[:2] for k, v in x[y].items()} for y in ("bull", "bear")}} for x in o["sinav"]],
            "en": {y: {k: [L[0], o["strateji"][L[0]]["top"], o["strateji"][L[0]]["yil"], o["strateji"][L[0]]["dd"], o["strateji"][L[0]]["islem"]] for k, L in o["kategori"][y].items() if L} for y in ("bull", "bear")}}


def yaslar(dg, Y, ids):
    """secilen stratejilerin islemlerinde giris ve cikis fiyati kac dakika eski"""
    ge, ck = [], []
    for i in ids:
        s, f = divmod(int(i[1:]), M.NF); a = dg.dok(s, f); m = (a["gec"] == 1) & (dg.gix[a["gun"]] >= 0)
        for g, gi, yo, d0, d1 in zip(a["gun"][m], a["gi"][m], a["yon"][m], a["gdk"][m], a["cdk"][m]):
            k = dg._h[M.S[s][0]]["a"]["kix"][gi]; y = dg.yer[g] + ((0 if yo > 0 else dg.nk[g]) + k) * 390; ge.append(Y[y + dg.dk[d0]]); ck.append(Y[y + dg.dk[d1]])
    q = lambda v: [round(float(np.nanmean(v)), 2), round(float(100 * np.nanmean(np.array(v) <= 1))), round(float(100 * np.nanmean(np.array(v) >= 5)))] if v else None
    return {"giris": q(ge), "cikis": q(ck), "n": len(ge)}


def panel(dg, L):
    """paneldeki stratejilerin gun gun sonucu (her islem 100 $)"""
    out = {}
    for kod, no, kisa, t, i, top, n in L:
        v = dg.seri(*divmod(i, M.NF), int(t == "bear")); j = np.flatnonzero(v); out[kod] = [j.tolist(), [round(float(x), 1) for x in v[j]]]
    return out


def uygula(dg, ops, isci, vade=None, L=()):
    eski = dg.P.copy(); o = SC.sec(dg, isci); out = {"eski": ozet(o), "panel": {"gun": dg.gl, "eski": panel(dg, L)}}; Pe, Px, Y = matrisler(dg, ops); ids = sorted({L[0] for y in ("bull", "bear") for L in o["kategori"][y].values() if L}); out["yas"] = yaslar(dg, Y, ids)
    top = lambda i: round(float(dg.seri(*divmod(int(i[1:]), M.NF), int(i[0] == "e")).sum())); e0 = {i: top(i) for i in ids}
    bagla(dg, Pe, Px); out["ayni_ayar"] = {i: [e0[i], top(i)] for i in ids}; out["yeni"] = ozet(SC.sec(dg, isci)); out["panel"]["yeni"] = panel(dg, L)
    if vade is not None:
        J = duzelt(dg, ops, vade); bagla(dg, J, J); out["ayni_duz"] = {i: top(i) for i in ids}; out["duz"] = ozet(SC.sec(dg, isci)); out["panel"]["duz"] = panel(dg, L)
    taze = np.where(Y <= 1, eski, np.nan); bagla(dg, taze, taze); R = dg.tara(isci); out["taze"] = {}      # sadece fiyati en cok 1 dk eski islemler
    for t, ad in enumerate(("bull", "bear")):
        u, P, z, say = SC.puanla(R, t, dg.G); out["taze"][ad] = {"uygun": int(say.sum()), "karli": SC.r_(100 * len(u) / max(int(say.sum()), 1)), "ort": SC.r_(z[say][:, KI["top"]].mean()) if say.any() else None}
    bagla(dg, eski, eski); return out


if __name__ == "__main__":
    import veri
    sym = os.environ["SEMBOL"]; t0 = time.time(); V = veri.yukle(sym); dg = M.Deger(sym, V["D"], V["agun"], V["ops"], V["strik"], V["gecerli"], V["ayi"]); out = {"sym": sym, "gun": dg.G, **uygula(dg, V["ops"], int(os.environ.get("ISCI", "4")), V["vade"], json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "panel_str.json"))).get(sym, []))}
    os.makedirs("/tmp/sonuc", exist_ok=True); json.dump(out, open(f"/tmp/sonuc/{sym}.json", "w"), separators=(",", ":")); print(json.dumps({k: out[k] for k in ("yas", "taze", "ayni_ayar")}), round(time.time() - t0), "sn", flush=True)
    for k in ("eski", "yeni", "duz"): print(k, out[k]["genel"], flush=True)
