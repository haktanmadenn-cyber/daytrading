# -*- coding: utf-8 -*-
"""Bir hissenin 2,8 yillik en yakin vadeli opsiyon fiyatlarini TOPLU indirir (gun gun yerine vade vade): istek sayisi yaklasik 4'te 1.
Secim kurallari V4.ops_hisse ile ayni: o gun islem gormus en yakin vade, acilis fiyatinin iki yaninda da islem goren en ince adim. Fark: gunun fiyat araliginin 2 adim disi inmez (motor kullanmiyor).
Sonuc ayni depo dosyalarina yazilir (v4_ops_SYM_GUN.pkl); eksik kalan gunleri normal yol tamamlar."""
import math, os, pickle, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import numpy as np
import pandas as pd
import veri
from motor import T, V4

EL, D1 = V4.ADIMLAR, timedelta(days=1)


def cek(adlar, a, b, tf):
    """a..b gunleri arasinda (dahil) butun kontratlarin barlari; sayfa sayfa"""
    top, token, adlar = {}, None, list(adlar); bit = min(datetime(b.year, b.month, b.day, 23, tzinfo=timezone.utc), datetime.now(timezone.utc) - timedelta(minutes=16))
    while True:
        p = {"symbols": ",".join(adlar), "timeframe": tf, "limit": 10000, "start": T.zs(datetime(a.year, a.month, a.day, 0 if tf == "1Day" else 12, tzinfo=timezone.utc)), "end": T.zs(bit)}
        if token: p["page_token"] = token
        j = T.api_get("/v1beta1/options/bars", p)
        for s, l in (j.get("bars") or {}).items(): top.setdefault(s, []).extend(l)
        token = j.get("next_page_token")
        if not token: return top


def iki_yan(S, adimlar=EL):
    o = set()
    for a in adimlar: f = math.floor(S / a) * a; o |= {round(f, 2), round(f + a, 2)}
    return o


def grupla(L, n=100):
    """[(sira, ad)] -> 100'luk istekler, sirali (yakin tarihler ayni istekte kalsin)"""
    return [L[i:i + n] for i in range(0, len(L), n)]


def hazirla(sym, bilgi, kol=6, yaz=print):
    """bilgi: [(gun, alt, ust, acilis)] ham fiyat. -> yazilan gun sayisi"""
    t0 = time.time(); dosya = lambda g: os.path.join(T.ONBELLEK, f"v4_ops_{sym}_{g:%Y%m%d}.pkl"); B = {g: (lo, hi, S) for g, lo, hi, S in bilgi if not os.path.exists(dosya(g))}
    if sym in V4.GUNLUK_VADE or len(B) < 40: return 0
    gl = sorted(B); ex = ThreadPoolExecutor(kol)
    # 1) hangi hafta ici gunlerde vade var? her aday vade icin 4 kullanim fiyati, gunluk bar
    def fiyat_at(e):
        i = np.searchsorted(gl, e, "right") - 1; return B[gl[max(i, 0)]][2]
    aday = [gl[0] + k * D1 for k in range((gl[-1] - gl[0]).days + 11)]; aday = [e for e in aday if e.weekday() < 5]; L = []
    for e in aday:
        S = fiyat_at(e); ana = [5, 10] if S >= 150 else [2.5, 5] if S >= 60 else [1, 5] if S >= 20 else [.5, 1]; L += [(e, V4.occ(sym, e, "C", k)) for k in sorted(iki_yan(S, ana))]
    def var_mi(G): return cek([a for _, a in G], G[0][0] - 6 * D1, G[-1][0], "1Day")
    VAR = set(); ad = {a: e for e, a in L}
    for r in ex.map(var_mi, grupla(L)): VAR |= {ad[a] for a, l in r.items() if l}
    vl = sorted(VAR); yaz(sym, "vade sayisi", len(vl), "istek", veri.SAYAC["istek"], flush=True)
    if len(vl) < 20: return 0
    # 2) her gune en yakin vade (10 gun icinde) ve adim: acilisin iki yani
    yv = {}
    for g in gl:
        i = np.searchsorted(vl, g)
        if i < len(vl) and (vl[i] - g).days <= 10: yv[g] = vl[i]
    L = sorted({(e, V4.occ(sym, e, "C", k)) for g, e in yv.items() for k in iki_yan(B[g][2])}); ilkg = {}
    for g, e in yv.items(): ilkg[e] = min(ilkg.get(e, g), g)
    def kim(G): return cek([a for _, a in G], min(ilkg[e] for e, _ in G), G[-1][0], "1Day")
    gor = {}                                                             # (kontrat, gun) islem gordu mu
    for r in ex.map(kim, grupla(L)):
        for a, l in r.items():
            for b in l: gor.setdefault(a, set()).add(pd.Timestamp(b["t"]).tz_convert(T.NY).date())
    gr = {}
    for g, e in yv.items():
        lo, hi, S = B[g]; R = {k for k in iki_yan(S) if g in gor.get(V4.occ(sym, e, "C", k), ())}
        if not R: continue
        adim = next((a for a in EL if round(math.floor(S / a) * a, 2) in R and round(math.floor(S / a) * a + a, 2) in R), EL[-1])
        ks = np.round(np.arange(math.floor(lo / adim) * adim, math.ceil(hi / adim) * adim + .01 * adim, adim), 2); gr.setdefault(e, {})[g] = (adim, [float(k) for k in ks])
    yaz(sym, "vade ve adim bulundu", sum(map(len, gr.values())), "/", len(gl), "gun, istek", veri.SAYAC["istek"], flush=True)
    # 3) dakikalik fiyatlar: ayni vadenin gunleri tek istekte
    def indir(e):
        Q = gr[e]; kl = sorted({k for _, ks in Q.values() for k in ks}); adlar = {V4.occ(sym, e, t, k): (t, k) for k in kl for t in "CP"}; top = {}
        for G in grupla(list(adlar)): top.update(cek(G, min(Q), max(Q), "1Min"))
        F = {}
        for a, l in top.items():
            if a not in adlar or not l: continue
            t = pd.to_datetime([b["t"] for b in l], utc=True); ns = t.values.astype("datetime64[ns]").astype("int64"); gn = np.array(t.tz_convert(T.NY).date); c = np.array([b["c"] for b in l], float); v = np.array([b.get("v", 0) for b in l], float)
            for g in Q:
                m = np.flatnonzero(gn == g); m = m[np.argsort(ns[m])]
                if len(m): F[(g, adlar[a])] = (ns[m], c[m], v[m])
        n = 0; bos = (np.array([], "int64"), np.array([]), np.array([]))
        for g, (adim, ks) in Q.items():
            dep = {(t, k): F.get((g, (t, k)), bos) for k in ks for t in "CP"}
            if any(len(x[0]) for x in dep.values()): pickle.dump({"vade": e, "adim": adim, "depo": dep}, open(dosya(g), "wb")); n += 1
        return n
    n = sum(ex.map(indir, sorted(gr))); ex.shutdown(); yaz(sym, "toplu inen gun", n, "/", len(gl), "istek", veri.SAYAC["istek"], round(time.time() - t0), "sn", flush=True); return n
