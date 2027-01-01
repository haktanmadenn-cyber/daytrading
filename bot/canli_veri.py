# -*- coding: utf-8 -*-
"""Canli veri (Algo Trader Plus) sadece BILDIRIM botlari icin: butun borsalar (SIP) + gercek opsiyon teklifi (OPRA), gecikmesiz.
Abonelik biterse ya da veri gelmezse botlar kendi eski ucretsiz yontemine doner; hangisinin kullanildigi durum dosyasina yazilir.
Anlik borsa fiyati herkese acik sayfaya yazilmaz: gizle() son 16 dakikanin fiyatlarini kayittan cikarir."""
import copy, time
import pandas as pd
NY = "America/New_York"; DURUM = {"tam": None}; GIZLI_DK = 16


def _dk(x): return x.hour * 60 + x.minute


def bugun(cek, sem, gun, simdi, bekle=18, uyu=time.sleep):
    """cek(semboller, feed, bas, bit) -> {hisse: tablo}. Mum kapanisinda (15 dakikanin katlari) son dakika henuz gelmediyse kisa sure bekler. Olmazsa None: cagiran ucretsiz yonteme doner"""
    bas = pd.Timestamp(f"{gun} 09:30", tz=NY).tz_convert("UTC"); son = simdi.floor("min"); t = 0
    while True:
        try: V = cek(sem, "sip", bas, son.tz_convert("UTC"))
        except Exception as e:
            if DURUM["tam"] is not False: print("canli veri yok, ucretsiz veriye donuldu:", str(e)[:120], flush=True)
            DURUM["tam"] = False; return None
        V = {s: b[b.index < son] for s, b in V.items() if b is not None}; V = {s: b for s, b in V.items() if len(b)}
        eksik = [s for s in sem if s not in V or V[s].index[-1] < son - pd.Timedelta(minutes=1)]
        if not eksik or _dk(simdi) % 15 or t >= bekle: break
        uyu(3); t += 3
    if not V: return None
    DURUM["tam"] = True; return V


def opra(al):
    """al(yol, p): opsiyon tekliflerini once gercek OPRA'dan ister, olmazsa eski yaklasik teklif"""
    def f(yol, p):
        if p.get("feed") == "indicative":
            try: return al(yol, {**p, "feed": "opra"})
            except RuntimeError as e: print("OPRA yok, yaklasik teklif:", str(e)[:100], flush=True)
        return al(yol, p)
    return f


def gizle(d, simdi=None):
    """-> (sayfaya yazilacak kopya, gizlenen var mi)"""
    n = simdi or time.time(); k = copy.deepcopy(d); var = False
    for p in k["acik"] + k["kapali"]:
        for t, A in (("ts0", ("p0", "h0")), ("ts1", ("p1", "h1"))):
            if p.get(t) and n - p[t] < GIZLI_DK * 60:
                var = True
                for a in A: p[a] = None
    k["veri"] = {True: "tam", False: "ucretsiz"}.get(DURUM["tam"]); return k, var
