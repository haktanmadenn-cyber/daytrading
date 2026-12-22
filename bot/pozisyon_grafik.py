# -*- coding: utf-8 -*-
"""Pozisyon ekranindaki HISSE GRAFIGI icin veri: hissenin mumlari + RSI tunel cizgileri (bot ile ayni formul, ayni veri).
Sadece okur ve docs/veri/grafik/GUN.json yazar. Sinyal uretmez, emir gondermez.
Kullanim: python bot/pozisyon_grafik.py [GUN ...]   (bos: bugun; 'hepsi': canli testin basindan beri; 'gecmis': 8 Eylul'den beri)"""
import os, sys, json
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli, pozisyonlar as PZ

T, NY = canli.T, canli.NY
CIKTI = os.path.join(canli.CIKTI, "grafik")
ONCE = 390                       # onceki seanstan gosterilecek dakika (tam gun)


def f(x, b=2):
    return None if x is None or not np.isfinite(x) else round(float(x), b)


def seviyeler(y, cfg):
    """aday (cikis) RSI periyodu ve seviyesi, onay (giris) periyodu ve seviyesi"""
    if y == "m2":
        return cfg[0], cfg[1], cfg[0], cfg[3]
    if y == "m3":
        a, _, o = T.KARMA_SETLERI[cfg[3]]
        return cfg[0], a, cfg[2], o
    return cfg[0], T.TEK_SEVIYE, cfg[0 if y == "tek" else 2], T.TEK_SEVIYE


def sembol(sym, gun, stler, bit_utc, tum=None):
    bit_hist = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
    if tum is not None:                                     # gecmis doldurma: butun donem bir kez cekildi, ayni pencere kesiliyor
        df = tum[(tum.index >= pd.Timestamp(bit_hist - timedelta(days=canli.GECMIS_GUN))) & (tum.index.date <= gun)]
        if not len(df) or df.index[-1].date() != gun:
            return None
    else:
        hist = T.hisse_cek(sym, bit_hist - timedelta(days=canli.GECMIS_GUN), bit_hist)
        bg = canli.bugun_cek(sym, gun, bit_utc)
        if bg is None or bg.empty:
            return None
        df = pd.concat([hist[hist.index.date < gun], bg]); df = df[~df.index.duplicated(keep="last")]
    D = T.Dakika(df); g0 = D.gun_no[gun]; M30 = T.Mumlar(D, 30)
    m = D.gun == g0
    out = {"dk": [int(D.dk[m][0]), [f(x) for x in D.c[m]]] if (np.diff(D.dk[m]) == 1).all() else [[int(a), f(b)] for a, b in zip(D.dk[m], D.c[m])], "tf": {}, "st": {}}
    for tf in sorted({s["tf"] for s in stler.values()}):
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30); C = T.Cizgiler(M, A)
        ix = np.flatnonzero((A.gun == g0) | (A.gun == g0 - 1))
        out["tf"][str(tf)] = [[int(A.gun[i] == g0), int(A.bas_dk[i]), f(A.o[i]), f(A.h[i]), f(A.l[i]), f(A.c[i])] for i in ix]
        for no, s in stler.items():
            if s["tf"] != tf:
                continue
            Ug, Lg, Uc, Lc = T.cizgi_seti(C, s["yontem"], tuple(s["cfg"]))[:4]
            p = s["cfg"][0]
            P, AG, AL = (x[A.ebeveyn] for x in T.rsi_durum(M.c, p)[:3])     # o adimdaki RSI (mum henuz bitmemisse o anki deger)
            ag, al = (AG * (p - 1) + np.maximum(A.c - P, 0)) / p, (AL * (p - 1) + np.maximum(P - A.c, 0)) / p
            R = 100 - 100 / (1 + ag / np.maximum(al, 1e-12))
            out["st"][str(no)] = {"tf": tf, "sv": list(seviyeler(s["yontem"], s["cfg"])), "c": [[f(Ug[i]), f(Uc[i]), f(Lc[i]), f(Lg[i]), f(R[i], 1)] for i in ix]}
    return out


def gunu_yaz(gun, poz, S, bit_utc, TUM=None):
    ADAY = json.load(open(canli.ADAY_DOSYA, encoding="utf-8")); G = {}
    for r in poz:
        if r[0] == str(gun) and r[10]:
            G.setdefault(r[1], set()).update(r[10])
    out = {}
    for sym, nolar in sorted(G.items()):
        try:
            r = sembol(sym, gun, {n: ADAY[sym][S[n]["aday"]] for n in nolar}, bit_utc, None if TUM is None else TUM[sym])
            if r:
                out[sym] = r
        except Exception as e:
            print(gun, sym, "grafik yazilamadi:", e)
    if out:
        os.makedirs(CIKTI, exist_ok=True)
        yol = os.path.join(CIKTI, f"{gun}.json")
        json.dump(out, open(yol, "w"), separators=(",", ":"))
        print(f"grafik {gun}: {len(out)} hisse, {os.path.getsize(yol) // 1024} KB", flush=True)


def main(gunler=None):
    S = PZ.izlenenler()[0]; poz = PZ.oku("pozisyonlar.json")["poz"]
    ny = pd.Timestamp.now(tz=NY)
    T.OTURUM.headers.get("APCA-API-KEY-ID") or canli.anahtar()
    son = datetime.now(timezone.utc) - timedelta(minutes=canli.GECIKME_DK); TUM = None
    if gunler in (["hepsi"], ["gecmis"]):
        gunler = sorted({r[0] for r in poz if r[10] and r[0] < str(ny.date()) and (gunler == ["gecmis"] or not r[12])})
        bas = datetime.fromisoformat(gunler[0]).replace(tzinfo=timezone.utc) - timedelta(days=canli.GECMIS_GUN + 1); os.makedirs(T.ONBELLEK, exist_ok=True)
        TUM = {x: T.hisse_cek(x, bas, son) for x in sorted({r[1] for r in poz if r[10] and r[0] in set(gunler)})}
    gunler = gunler or [str(ny.date())]
    for g in gunler:
        d = date.fromisoformat(g)
        gunu_yaz(d, poz, S, min(son, pd.Timestamp(f"{g} 16:00", tz=NY).tz_convert("UTC").to_pydatetime()), TUM)


if __name__ == "__main__":
    main(sys.argv[1:])
