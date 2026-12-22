# -*- coding: utf-8 -*-
"""Verilen stratejilerin islem islem dokumu, bolunmesi duzeltilmis fiyatla, dunku seansa kadar. Ayrica AYRI kural denemeleri:
  baz: bugunku kurallar | temas: T mumu istisnasi yok, degince cik | kapanis: degen mumun kapanisini bekle (T mumu ise cikma) | b25/b50/b100: boslukla acilan gunde ilk mum kapanisinda giris (bosluk >= gunluk ATR'nin %25/50/100'u)
  baz islemlerinin sonunda VWAP ters kesiste cikis (dk, prim).
Kullanim: python bot/deney/islem.py --sembol MSTR --liste liste.json --cikti KLASOR"""
import argparse, json, inspect
import duz
duz.kur()
import numpy as np
import pandas as pd
from datetime import date, datetime, timedelta, timezone
import gercekci as GC
from duz import T, V4
import os
TU, VW = GC.TU, GC.VW
BOS = {}
_k = inspect.getsource(V4.__dict__["simule4"].__globals__["_sim"])
_a = "        if son_mum[i] or ilk[i] or son_dk[i] > SON:\n"
assert _k.count(_a) == 1
_k = _k.replace("def simule4(", "def simule_bos(").replace(_a, """        b = BOS.get(int(A.gun[i]), 0) if ilk[i] and not son_mum[i] and not poz else 0
        if b > 0 and ci > Ug[i] + tp and ci > o[i] and not (kapL is not None and kapL[i]):
            poz = 1
        elif b < 0 and ci < Lg[i] - tp and ci < o[i] and not (kapS is not None and kapS[i]):
            poz = -1
        if b and poz:
            gi, gdk, gf, gdel, gpct = i, e_[i], ci, 0.0, 0.0
            continue
""" + _a)
_ns = dict(vars(V4)); _ns["BOS"] = BOS
exec(_k, _ns)
simule_bos = _ns["simule_bos"]
# kapanis: cikis cizgisine degen mumun KAPANISINI bekle (T mumu ise cikma), kapanis fiyatindan cik
_c = inspect.getsource(V4.__dict__["simule4"].__globals__["_sim"])
_b = "                px = min(Do[j], sev) if poz > 0 else max(Do[j], sev)\n"
assert _c.count(_b) == 1
_c = _c.replace("def simule4(", "def simule_kap(").replace(_b, "                j, px = b_, ci\n")
exec(_c, _ns)
simule_kap = _ns["simule_kap"]


def bosluklar(sym, D, esik):
    G = duz.gunluk(sym); pc = G.c.shift(1); tr = pd.concat([G.h - G.l, (G.h - pc).abs(), (G.l - pc).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean().shift(1); g = (G.o - pc) / atr; out = {}
    for d, ix in D.gun_no.items():
        v = g.get(str(d), np.nan)
        if np.isfinite(v) and abs(v) >= esik:
            out[ix] = 1 if v > 0 else -1
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sembol", required=True); ap.add_argument("--liste", required=True); ap.add_argument("--cikti", required=True); a = ap.parse_args(); sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True); TU.canli.anahtar()
    LI = [x for x in json.load(open(a.liste, encoding="utf-8")) if x["sym"] == sym]
    bas = date(2024, 2, 1); bit = datetime.now(timezone.utc) - timedelta(minutes=20); bugun = pd.Timestamp.now(tz=GC.NY)
    V4.AKTIF_SYM[0] = sym
    D = T.Dakika(T.hisse_cek(sym, datetime(2024, 2, 1, tzinfo=timezone.utc) - timedelta(days=150), bit))
    agun = [g for g in sorted(D.gun_no) if g >= bas and (g < bugun.date() or bugun.hour * 60 + bugun.minute >= 980)]
    gun0, ngun = D.gun_no[agun[0]], len(agun); ops = V4.opsiyon_gunleri(sym, D, agun); kal = TU.gun_kalitesi(ops, agun, D); gl = [str(g) for g in agun]
    G = duz.gunluk(sym); rejim = pd.Series(GC.ma_durum(G.c.values, 30, 20, 3), index=G.index).reindex(gl).fillna(2).astype(int).tolist()
    M30 = T.Mumlar(D, 30); taban, _ = TU.kapilar(D, M30, gun0); VK = GC.vwap_kapilari(D, M30); W = VW.vwap_seti(D, M30)
    ESIK = {"b25": .25, "b50": .5, "b100": 1.0}; BO = {k: bosluklar(sym, D, e) for k, e in ESIK.items()}
    TM = {}; out = []
    for x in LI:
        tf, y, cfg = GC.S[x["s"]]
        if tf not in TM:
            M = M30 if tf == 30 else T.Mumlar(D, tf); A = T.Adimlar(D, tf, M, M30); TM[tf] = (A, T.Cizgiler(M, A), max(int(np.searchsorted(A.gun, gun0)) - 1, 0))
        A, C, i0 = TM[tf]; L = T.cizgi_seti(C, y, cfg)[:6]; kp, vk = taban[x["f"]], VK[x.get("vi", 0)]
        if kp is None and vk is None:
            kap = None
        else:
            z = np.zeros(len(D.c), bool); kL, kS = kp or (z, z)
            if vk is not None:
                kL, kS = kL | vk[0], kS | vk[1]
            kap = (kL[A.e], kS[A.e])
        r = {}
        for v in ("baz", "temas", "kapanis", "b25", "b50", "b100"):
            if v in BO:
                BOS.clear(); BOS.update(BO[v]); isl = duz.hamla(simule_bos(A, D, *L, i0, kapali=kap), D)
            elif v == "kapanis":
                isl = duz.hamla(simule_kap(A, D, *L, i0, kapali=kap), D)
            else:
                T.TMUM, eski = (T.TMUM if v == "baz" else False), T.TMUM; isl = V4.simule4(A, D, *L, i0, kapali=kap); T.TMUM = eski
            X = V4.degerlendir4(isl, D, ops, gun0, ngun); sat = []
            for k in (np.flatnonzero(X["gecerli"]) if X is not None else []):
                d = int(X["gun"][k] - gun0)
                if d < 0 or d >= ngun or not kal[agun[d]][0] or X["p0"][k] < TU.MIN_P0:
                    continue
                g0, g1, p0 = int(X["gdk"][k]), int(X["cdk"][k]), float(X["p0"][k])
                q = [d, int(X["yon"][k]), int(D.dk[g0]), int(D.dk[g1]), round(float(X["strike"][k]), 2), round(p0, 3), round(float(X["p1"][k]), 3), round(float(X["gf"][k]), 2), round(float(X["cf"][k]), 2)]
                if v == "baz":                                   # VWAP'i ters kesince cik (temel cikistan once olursa)
                    s = X["yon"][k] * (D.c[g0:g1 + 1] - W["vw"][g0:g1 + 1]); ust = np.maximum.accumulate(s > 0); j = np.flatnonzero(ust & (s < 0)); vd, vp = None, None
                    if len(j):
                        seri = ops.get(X["gun"][k], {}).get(("C" if X["yon"][k] > 0 else "P", float(X["strike"][k]))); vp = T.ops_fiyat(seri, D.t[g0 + j[0]]); vd = int(D.dk[g0 + j[0]])
                        vp = None if not np.isfinite(vp) else round(float(vp), 3); vd = None if vp is None else vd
                    q += [vd, vp]
                sat.append(q)
            r[v] = sat
        out.append({**{k: x[k] for k in x if k in ("id", "s", "f", "vi", "taraf")}, "isl": r}); print(sym, x["id"], {k: len(v) for k, v in r.items()}, flush=True)
    json.dump({"sym": sym, "gunler": gl, "rejim": rejim, "gecerli": [int(kal[g][0]) for g in agun], "bolunme": duz.BOLUNME.get(sym), "bosluk": [BO["b25"].get(D.gun_no[g], 0) for g in agun], "strateji": out}, open(os.path.join(a.cikti, f"{sym}.json"), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
