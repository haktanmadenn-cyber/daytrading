# -*- coding: utf-8 -*-
"""Bir degerin gecmis verisini hazirlar: dakikalik hisse fiyati (2023 sonundan), her gunun en yakin vadeli opsiyonlarinin dakikalik fiyati (Subat 2024'ten).
Kontrat secimi panel motoruyla ayni; ek olarak haftalik vadesi olmayan degerlerde en yakin AYLIK vade aranir.
Alpaca'nin dakikada 200 istek siniri botlarla ortak: piyasa kapaliyken 165, acikken 85 istek/dk ve her ceyregin ilk 4 dakikasi canli donguye birakilir."""
import os, sys, time, math, pickle, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import numpy as np
import pandas as pd
import requests
import motor as M
import duz
from motor import T, V4, TU
from uzun_ma_opt import durum as ma_durum

NY = T.NY
BAS = date(2024, 2, 1)
ILK_YUKLEME = threading.Lock(); YEREL = threading.local()
SAYAC = {"istek": 0, "opsiyon": 0}


class Hiz:
    """botlarla ortak istek siniri: piyasa kapaliyken 165, acikken 85 istek/dk; HIZ_BOL paralel is sayisi"""
    def __init__(self):
        self.k, self.son, self.bol = threading.Lock(), 0.0, float(os.environ.get("HIZ_BOL", "1")); self.durum, self.bak = False, -1e9

    def acik(self):
        if time.monotonic() - self.bak > 600:
            self.bak = time.monotonic(); s = pd.Timestamp.now(tz=NY); dk = s.hour * 60 + s.minute; self.durum = s.weekday() < 5 and 560 <= dk < 975
            if self.durum:                                   # tatil mi? (sadece paper adresi)
                try:
                    j = requests.get("https://paper-api.alpaca.markets/v2/clock", headers=dict(T.OTURUM.headers), timeout=15).json(); self.durum = bool(j["is_open"]) or (pd.Timestamp(j["next_open"]) - pd.Timestamp.now(tz=NY)).total_seconds() < 900
                except Exception:
                    pass
        return self.durum

    def bekle(self):
        while True:
            with self.k:
                acik = self.acik()
            if not (acik and datetime.now().minute % 15 < 4):
                break
            time.sleep(5)
        with self.k:
            t = max(self.son + self.bol * 60 / (85 if acik else 165), time.monotonic()); self.son = t
        time.sleep(max(0, t - time.monotonic()))


HIZ = Hiz()


def istek(yol, params):
    if not hasattr(YEREL, "o"):
        YEREL.o = requests.Session(); YEREL.o.headers.update(T.OTURUM.headers)
    for d in range(8):
        HIZ.bekle(); SAYAC["istek"] += 1; SAYAC["opsiyon"] += "option" in yol
        try:
            r = YEREL.o.get(T.VERI_URL + yol, params=params, timeout=40)
        except requests.RequestException as e:
            print("  baglanti:", type(e).__name__, flush=True); time.sleep(3 + 2 * d); continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 + 5 * d); continue
        if r.status_code != 200:
            raise RuntimeError(f"Alpaca {r.status_code}: {r.text[:200]}")
        return r.json()
    raise RuntimeError("Alpaca'ya ulasilamadi")


def bar_cek(adlar, gun, tf="1Min"):
    """V4.bar_cek ile ayni sonuc; bir istekte 50 yerine 100 kontrat"""
    bas = datetime(gun.year, gun.month, gun.day, 12, 0, tzinfo=timezone.utc); bit = min(datetime(gun.year, gun.month, gun.day, 23, 0, tzinfo=timezone.utc), datetime.now(timezone.utc) - timedelta(minutes=16))
    top = {}; adlar = list(adlar)
    for i in range(0, len(adlar), 100):
        token = None
        while True:
            p = {"symbols": ",".join(adlar[i:i + 100]), "timeframe": tf, "limit": 10000, "start": T.zs(bas), "end": T.zs(bit)}
            if token:
                p["page_token"] = token
            j = T.api_get("/v1beta1/options/bars", p)
            for a, l in (j.get("bars") or {}).items():
                top.setdefault(a, []).extend(l)
            token = j.get("next_page_token")
            if not token:
                break
    return top


T.api_get = istek
V4.bar_cek = bar_cek

# ---------- bolunme: ham gunluk kapanis / duzeltilmis gunluk kapanis (ters ve kesirli bolunmeler dahil)
KAT = {}


def gunluk_ham(sym):
    satir, token = [], None
    while True:
        p = {"timeframe": "1Day", "start": "2023-01-01T00:00:00Z", "end": T.zs(datetime.now(timezone.utc) - timedelta(minutes=16)), "limit": 10000, "adjustment": "raw", "feed": "sip"}
        if token:
            p["page_token"] = token
        j = T.api_get(f"/v2/stocks/{sym}/bars", p); satir += j.get("bars") or []; token = j.get("next_page_token")
        if not token:
            break
    return pd.Series({pd.Timestamp(b["t"]).tz_convert(NY).strftime("%Y-%m-%d"): float(b["c"]) for b in satir})


def kat_bul(ham, duz_c):
    r = (ham / duz_c).dropna(); g = (np.log(r).diff().abs() > 0.02).cumsum(); r = r.groupby(g).transform("median")
    def yuvarla(x):
        for y in (round(x), round(x * 2) / 2, 1 / round(1 / x) if x < 1 else 0):
            if y and abs(x / y - 1) < 0.004:
                return float(y)
        return float(x)
    return r.map(yuvarla)


def dakika_duz(df):
    sym = V4.AKTIF_SYM[0]; H = duz._Dakika(df); k = KAT[sym].reindex(sorted(set(KAT[sym].index) | {str(g) for g in H.gun_no})).ffill().bfill(); kg = np.array([k[str(H.gun_ad[i])] for i in range(len(H.gun_ad))]); kat = kg[H.gun]
    d = df.copy()
    for x in ("o", "h", "l", "c", "vw"):
        d[x] = d[x].values / kat
    d["v"] = d["v"].values * kat; D = duz._Dakika(d); D.ham, D.kat = H, kat
    duz.BOLUNME[sym] = [(str(H.gun_ad[i]), float(kg[i - 1] / kg[i])) for i in range(1, len(kg)) if kg[i] != kg[i - 1]]; return D


T.Dakika = dakika_duz


def aylik_vadeler(gun):
    """onumuzdeki iki ayligin son gunu: 3. cuma (tatilse persembe)"""
    out = []
    for k in range(3):
        y, a = gun.year + (gun.month - 1 + k) // 12, (gun.month - 1 + k) % 12 + 1; c = date(y, a, 1); c += timedelta(days=(4 - c.weekday()) % 7 + 14)
        out += [c - timedelta(days=1), c]
    return [x for x in out if gun < x <= gun + timedelta(days=50)][:4]


def ops_gun(sym, g, lo, hi, S):
    """-> (vade, depo). Once V4.ops_hisse (0-10 gun icindeki en yakin vade), yoksa en yakin aylik vade"""
    if sym in V4.GUNLUK_VADE:
        st = list(range(math.floor(lo) - 1, math.ceil(hi) + 2)); return g, {(t, float(k)): v for (t, k), v in T.opsiyon_gun_cek(sym, g, st).items()}
    dosya = os.path.join(T.ONBELLEK, f"v4_ops_{sym}_{g:%Y%m%d}.pkl"); yok = os.path.join(T.ONBELLEK, f"yok_{sym}_{g:%Y%m%d}")
    if not os.path.exists(dosya) and os.path.exists(yok):
        return None, {}
    if not (os.path.exists(dosya) and pickle.load(open(dosya, "rb")).get("aylik")):
        vade, adim, dep = V4.ops_hisse(sym, g, lo, hi, S)
        if vade is not None:
            return vade, dep
    else:
        z = pickle.load(open(dosya, "rb")); return z["vade"], z["depo"]
    ks = set()
    for a in V4.ADIMLAR:
        f = math.floor(S / a) * a; ks |= {round(f, 2), round(f + a, 2)}
    adlar = {V4.occ(sym, v, "C", k): (v, k) for v in aylik_vadeler(g) for k in ks}; var = V4.bar_cek(adlar, g, "1Hour"); bul = {}
    for a, l in var.items():
        if l and a in adlar:
            bul.setdefault(adlar[a][0], set()).add(adlar[a][1])
    if not bul:
        open(yok, "w").close(); return None, {}
    vade = min(bul); R = bul[vade]; adim = next((a for a in V4.ADIMLAR if round(math.floor(S / a) * a, 2) in R and round(math.floor(S / a) * a + a, 2) in R), 2.5 if S < 200 else 5)
    kk = np.round(np.arange(math.floor(lo / adim) * adim - 2 * adim, math.ceil(hi / adim) * adim + 2.01 * adim, adim), 2); adlar = {V4.occ(sym, vade, t, k): (t, float(k)) for k in kk for t in "CP"}; var = V4.bar_cek(adlar, g); dep = {}
    for a, key in adlar.items():
        l = var.get(a) or []
        if l:
            t = pd.to_datetime([b["t"] for b in l], utc=True).values.astype("datetime64[ns]").astype("int64"); o = np.argsort(t); dep[key] = (t[o], np.array([b["c"] for b in l], float)[o], np.array([b.get("v", 0) for b in l], float)[o])
        else:
            dep[key] = (np.array([], "int64"), np.array([]), np.array([]))
    if any(len(v[0]) for v in dep.values()):
        pickle.dump({"vade": vade, "adim": adim, "depo": dep, "aylik": True}, open(dosya, "wb"))
    return vade, dep


def dakikalar(sym, bas, bit):
    """T.hisse_cek ile ayni tablo, dort parca halinde paralel iner"""
    kes = [bas + (bit - bas) * k / 6 for k in range(7)]; kes = [kes[0]] + [datetime(x.year, x.month, x.day, 4, tzinfo=timezone.utc) for x in kes[1:-1]] + [kes[-1]]

    def parca(k):
        a, b = kes[k], kes[k + 1] - timedelta(seconds=1 if k < 5 else 0); satir, token, feed = [], None, "sip"
        while True:
            p = {"timeframe": "1Min", "start": T.zs(a), "end": T.zs(b), "limit": 10000, "adjustment": "raw", "feed": feed}
            if token:
                p["page_token"] = token
            j = T.api_get(f"/v2/stocks/{sym}/bars", p); satir += j.get("bars") or []; token = j.get("next_page_token")
            if not token:
                return satir
    with ThreadPoolExecutor(6) as ex:
        satir = [x for l in ex.map(parca, range(6)) for x in l]
    if not satir:
        return None
    df = pd.DataFrame(satir); df["t"] = pd.to_datetime(df["t"], utc=True)
    for k in ("v", "n", "vw"):
        if k not in df:
            df[k] = 0.0
    df = df.drop_duplicates("t").set_index("t").sort_index()[["o", "h", "l", "c", "v", "n", "vw"]].astype(float); df.index = df.index.tz_convert(NY); dk = df.index.hour * 60 + df.index.minute
    return df[(dk >= 570) & (dk < 960)].copy()


def yukle(sym, son=None, durum=lambda *a: None, once=None):
    """-> dict(D, agun, ops, strik, vade, kal, ayi, gunluk). son: bu tarihten sonrasini alma (sinama icin). once(sym, [(gun, alt, ust, acilis)]): opsiyonlardan once calisir (toplu indirme)"""
    t0 = time.time(); os.makedirs(T.ONBELLEK, exist_ok=True); TU.canli.anahtar()
    V4.AKTIF_SYM[0] = sym; G = duz.gunluk(sym); KAT[sym] = kat_bul(gunluk_ham(sym), G.c); bit = datetime.now(timezone.utc) - timedelta(minutes=20); bugun = pd.Timestamp.now(tz=NY).date(); son = son or bugun - timedelta(days=1)
    durum("Hisse fiyatları iniyor"); df = dakikalar(sym, datetime(BAS.year, BAS.month, BAS.day, tzinfo=timezone.utc) - timedelta(days=150), bit)
    if df is None or not len(df):
        raise ValueError("fiyat yok")
    df = df[df.index.date <= son]; D = T.Dakika(df); agun = [g for g in sorted(D.gun_no) if g >= BAS]
    if len(agun) < 60:
        raise ValueError(f"sadece {len(agun)} günlük geçmiş var")
    print(sym, len(agun), "gun", agun[0], agun[-1], "| bolunme", duz.BOLUNME.get(sym), "| hisse", round(time.time() - t0), "sn", flush=True)
    H = D.ham; sir = {g: np.flatnonzero(H.gun == D.gun_no[g]) for g in agun}; ops, strik, vade, bit_ = {}, {}, {}, [0]
    if once: once(sym, [(g, float(H.l[sir[g]].min()), float(H.h[sir[g]].max()), float(H.o[sir[g][0]])) for g in agun])

    def gun_is(g):
        ix = sir[g]
        for d in range(3):
            try:
                v, dep = ops_gun(sym, g, float(H.l[ix].min()), float(H.h[ix].max()), float(H.o[ix[0]])); break
            except Exception as e:
                v, dep = None, {}
                if d == 2:
                    print("  ", g, "opsiyon alinamadi", str(e)[:120], flush=True)
        bit_[0] += 1
        if bit_[0] % 60 == 0:
            print(f"   {bit_[0]}/{len(agun)} gun, {SAYAC['istek']} istek, {time.time() - t0:.0f} sn", flush=True); durum(f"Opsiyon fiyatları iniyor: {100 * bit_[0] // len(agun)}%")
        return g, v, dep
    with ThreadPoolExecutor(int(os.environ.get("KOL", "6"))) as ex:
        # once 25 gune bak: hic opsiyon yoksa bosuna 700 gun ugrasma
        orn = agun[:: max(1, len(agun) // 25)]; ilk = list(ex.map(gun_is, orn)); dolu = sum(any(len(x[0]) for x in d.values()) for _, _, d in ilk)
        if dolu < 3:
            raise ValueError("opsiyon işlemi yok denecek kadar az")
        kalan = [g for g in agun if g not in set(orn)]; hepsi = ilk + list(ex.map(gun_is, kalan))
    for g, v, dep in hepsi:
        gn = D.gun_no[g]; ops[gn] = dep; ks = np.array(sorted({k for (_, k), x in dep.items() if len(x[0])}), float); strik[gn] = ks; vade[g] = v; V4.OPSMETA[(sym, gn)] = (v, ks)
    kal = TU.gun_kalitesi(ops, agun, D); ayi = pd.Series(ma_durum(G.c.values, 30, 20, 3), index=G.index).reindex([str(g) for g in agun]).fillna(2).astype(int).values == 1
    print(sym, "gecerli gun", sum(kal[g][0] for g in agun), "/", len(agun), "| toplam istek", SAYAC["istek"], "|", round(time.time() - t0), "sn", flush=True)
    return {"sym": sym, "D": D, "agun": agun, "ops": ops, "strik": strik, "vade": vade, "kal": kal, "gecerli": np.array([kal[g][0] for g in agun]), "ayi": ayi, "gunluk": G}
