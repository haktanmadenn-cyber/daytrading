# -*- coding: utf-8 -*-
"""Pozisyon ekranindaki HISSE GRAFIGI icin veri: hissenin mumlari + RSI tunel cizgileri (bot ile ayni formul, ayni veri).
Sadece okur ve docs/veri/grafik/GUN.json yazar (izledigimiz stratejiler); botun geri kalan adaylarinin islemleri icin docs/veri/grafik/aday/GUN/HISSE.json.
Sinyal uretmez, emir gondermez.
Kullanim: python bot/pozisyon_grafik.py [GUN ...]   (bos: bugun; 'hepsi': canli testin basindan beri; 'gecmis': 8 Eylul'den beri; 'aday': canli testin basindan beri, yalniz izlemedigimiz adaylar)"""
import os, sys, json, time
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli, pozisyonlar as PZ

T, NY = canli.T, canli.NY
CIKTI = os.path.join(canli.CIKTI, "grafik")
SURE = 120                       # canlida aday grafiklerine en cok bu kadar saniye (kalanlar bir sonraki calismada)
VERI = {}                        # (hisse, gun) -> hazir mumlar; ayni calismada iki kez indirilmesin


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


def aday_adi(v):
    """sayfadaki strateji adlariyla ayni yazim: 'Y2 · RSI 3 · 57,5/62,5 · 30 dk'"""
    y, c, y_ = v["yontem"], v["cfg"], lambda x: f"{x:g}".replace(".", ",")
    if y == "tek":
        o = f"Tek · RSI {c[0]} · {y_(T.TEK_SEVIYE)}/{y_(100 - T.TEK_SEVIYE)}"
    elif y == "m1":
        o = f"Y1 · RSI {c[0]}/{c[1]}/{c[2]}"
    elif y == "m2":
        o = f"Y2 · RSI {c[0]} · {y_(c[1])}/{y_(c[3])}"
    else:
        o = "Y3 · " + " · ".join(f"{p}@{y_(q)}" for p, q in zip(c[:3], T.KARMA_SETLERI[c[3]]))
    return f"{o} · {v['tf']} dk"


def veri(sym, gun, bit_utc, tum=None):
    if (sym, gun) not in VERI:
        VERI[(sym, gun)] = veri_(sym, gun, bit_utc, tum)
    return VERI[(sym, gun)]


def veri_(sym, gun, bit_utc, tum):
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
    D = T.Dakika(df)
    return D, T.Mumlar(D, 30)


def sembol(sym, gun, stler, bit_utc, tum=None):
    v = veri(sym, gun, bit_utc, tum)
    if v is None:
        return None
    D, M30 = v; g0 = D.gun_no[gun]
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


def aday_yaz(gun, poz, bit_utc, TUM=None, sure=None):
    """izlemedigimiz adaylarin islemleri: hisse basina ayri dosya, sayfa yalniz tiklaninca indirir. Islemi degismeyen hisse yeniden yazilmaz."""
    ADAY = json.load(open(canli.ADAY_DOSYA, encoding="utf-8")); G = {}; t0 = time.time(); n = 0
    for r in poz:
        if r[0] == str(gun) and len(r) > 13:
            G.setdefault(r[1], []).append(r)
    kls = os.path.join(CIKTI, "aday", str(gun)); os.makedirs(kls, exist_ok=True)
    for sym, L in sorted(G.items()):
        yol = os.path.join(kls, f"{sym}.json"); acik = any(r[6] is None for r in L); imza = "|".join(sorted(f"{r[5]}-{r[6]}-{','.join(map(str, r[13]))}" for r in L))
        eski = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
        bitti = pd.Timestamp(bit_utc).tz_convert(NY).hour >= 16
        if eski.get("z") == imza and (eski.get("bitti") or not (acik or bitti)):
            continue
        if sure and time.time() - t0 > sure:
            print("aday grafikleri: sure doldu, kalanlar sonraki calismada", flush=True); break
        try:
            st = {str(a): ADAY[sym][a] for a in sorted({a for r in L for a in r[13]})}; o = sembol(sym, gun, st, bit_utc, None if TUM is None else TUM[sym])
            if not o:
                continue
            for a, s in o["st"].items():
                s["ad"] = aday_adi(st[a])
            o["z"], o["bitti"] = imza, int(bitti); json.dump(o, open(yol, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); n += 1
        except Exception as e:
            print(gun, sym, "aday grafigi yazilamadi:", type(e).__name__, e)
    print(f"aday grafigi {gun}: {n} hisse yazildi, {time.time() - t0:.0f} sn", flush=True)


def main(gunler=None):
    S = PZ.izlenenler()[0]; poz = PZ.oku("pozisyonlar.json")["poz"]
    ny = pd.Timestamp.now(tz=NY)
    T.OTURUM.headers.get("APCA-API-KEY-ID") or canli.anahtar()
    son = datetime.now(timezone.utc) - timedelta(minutes=canli.GECIKME_DK); TUM = None
    yalniz = gunler == ["aday"]
    if gunler in (["hepsi"], ["gecmis"], ["aday"]):
        gunler = sorted({r[0] for r in poz if (r[10] or len(r) > 13) and r[0] < str(ny.date()) and (gunler == ["gecmis"] or not r[12])})
        bas = datetime.fromisoformat(gunler[0]).replace(tzinfo=timezone.utc) - timedelta(days=canli.GECMIS_GUN + 1); os.makedirs(T.ONBELLEK, exist_ok=True)
        TUM = {x: T.hisse_cek(x, bas, son) for x in sorted({r[1] for r in poz if (r[10] or len(r) > 13) and r[0] in set(gunler)})}
    gunler = gunler or [str(ny.date())]
    for g in gunler:
        d = date.fromisoformat(g)
        bit = min(son, pd.Timestamp(f"{g} 16:00", tz=NY).tz_convert("UTC").to_pydatetime())
        if not yalniz:
            gunu_yaz(d, poz, S, bit, TUM)
        aday_yaz(d, poz, bit, TUM, None if TUM is not None else SURE); VERI.clear()


if __name__ == "__main__":
    main(sys.argv[1:])
