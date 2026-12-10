# -*- coding: utf-8 -*-
"""ARASTIRMA VERISI: gecmis gunleri canli botla ayni kodla yeniden oynatir ve her islem icin
gun sonuna kadar dakikalik yollari kaydeder (TP/SL matematigi, VWAP ters sinyal, seans analizi icin).
Kayit (islem basina): ai, filtre maskesi, giris saati, yon, strike, p0, temel net, 66 cikis, 7 VWAP olcusu,
  son (temel cikis indeksi), prim yolu (gun sonuna kadar), ters opsiyon yolu, hisse yolu, ATR, acilis boslugu.
Kullanim: python bot/arastirma.py --sembol NVDA --gun 64 --cikti ara"""
import os, sys, json, argparse, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli

T, NY, V4 = canli.T, canli.NY, canli.V4
YOL = {}          # (t0 ns, yon, strike, p0) -> yol kaydi
_orj = V4.cikis_matrisi


def _r(a, n=3):
    return [None if (v is None or not np.isfinite(v)) else round(float(v), n) for v in a]


def cikis_matrisi_kayitli(X, i, D, A, ops):
    out, yol = _orj(X, i, D, A, ops)
    try:
        dk, prim = V4.islem_yolu4(X, i, D, ops)
        g, k = X["gun"][i], float(X["strike"][i])
        ters = "P" if X["yon"][i] > 0 else "C"
        seri = ops.get(g, {}).get((ters, k))
        tp = pd.Series([T.ops_fiyat(seri, D.t[j], 5) for j in dk]).ffill().values
        anah = (int(D.t[X["gdk"][i]]), int(X["yon"][i]), round(k, 2), round(float(X["p0"][i]), 2))
        if anah not in YOL:
            YOL[anah] = {"son": int(X["cdk"][i] - X["gdk"][i]), "prim": _r(prim), "ters": _r(tp),
                         "hisse": _r(D.c[dk], 2), "atr": round(float(A.atr[X["gi"][i]]), 4)}
    except Exception as e:      # yol kaydi analiz icin; ana hesap bozulmasin
        print("yol kaydi hatasi:", e)
    return out, yol


V4.cikis_matrisi = cikis_matrisi_kayitli


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True)
    ap.add_argument("--gun", type=int, default=64)
    ap.add_argument("--cikti", default="ara")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    ADAY = json.load(open(canli.ADAY_DOSYA, encoding="utf-8"))
    bugun = pd.Timestamp.now(tz=NY).date()
    for sym in a.sembol.split(","):
        t0 = time.time()
        bit = datetime(bugun.year, bugun.month, bugun.day, 13, 0, tzinfo=timezone.utc)
        bas = bit - timedelta(days=canli.GECMIS_GUN + int(a.gun * 1.6) + 10)
        H = T.hisse_cek(sym, bas, bit)
        gunler = sorted(set(H.index.date))
        hedef = [g for g in gunler if g < bugun][-a.gun:]
        cikti = {}
        for gun in hedef:
            YOL.clear()
            gd = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
            hist = H[(H.index.date < gun) & (H.index >= pd.Timestamp(gd - timedelta(days=canli.GECMIS_GUN)).tz_convert(NY))]
            bg = H[H.index.date == gun]
            try:
                r = canli.sembol_isle(sym, ADAY[sym], gun, pd.Timestamp(f"{gun} 16:00", tz=NY), hist, bg=bg.copy())
            except Exception as e:
                print(f"{sym} {gun}: hata ({e})")
                continue
            if not r:
                continue
            onceki = hist["c"].iloc[-1] if len(hist) else np.nan
            bosluk = float(bg["o"].iloc[0] / onceki - 1) if len(bg) and np.isfinite(onceki) else None
            gun_ozet = {"acilis": float(bg["o"].iloc[0]), "kapanis": float(bg["c"].iloc[-1]),
                        "yuksek": float(bg["h"].max()), "dusuk": float(bg["l"].min()), "bosluk": bosluk, "I": []}
            ts = {str(pd.Timestamp(t, tz="UTC").tz_convert(NY))[11:16]: t for (t, _, _, _) in YOL}
            for z in r[0]["I"]:
                t_ns = ts.get(z[2])
                y = YOL.get((t_ns, z[4], round(z[5], 2), round(z[6], 2))) if t_ns is not None else None
                gun_ozet["I"].append({"ai": z[0], "m": z[1], "t0": z[2], "t1": z[3], "yon": z[4], "k": z[5], "p0": z[6],
                                      "net": z[8], "c": z[9], "v": z[10], **(y or {})})
            cikti[str(gun)] = gun_ozet
        n = sum(len(v["I"]) for v in cikti.values())
        ny_ = sum(1 for v in cikti.values() for z in v["I"] if "prim" in z)
        print(f"{sym}: {len(cikti)} gun, {n} islem, {ny_} yollu ({time.time() - t0:.0f} sn)")
        json.dump({"sym": sym, "gunler": cikti}, open(os.path.join(a.cikti, f"{sym}.json"), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
