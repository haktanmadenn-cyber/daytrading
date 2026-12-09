# -*- coding: utf-8 -*-
"""
RSI-ABAH TUNEL v3  -  ADAY -> RADAR -> ONAY YONTEM YARISI  (SPY / QQQ + 0DTE opsiyon)
====================================================================================
Ana soru: Asagidaki yontemlerden hangisi en karli ve en guvenilir?
  Tek katman : RSI(p) 55/45 tuneli (karsilastirma icin)
  Yontem 1   : 3 farkli periyot (hizli=aday, orta=radar, yavas=onay), 55/45 seviyesi
  Yontem 2   : tek periyot, 3 seviye cizgisi (aday / radar / onay)
  Yontem 3   : karma - 3 periyot, her katman farkli seviyede
Giris : mum kapanisi tum katmanlarin disinda + taze kirilim (mum tunel icinde acildi)
        + kovalama siniri + gunun ilk mumunda giris yok
Cikis : fiyat ADAY cizgisine degerse (fitil tamponu + T-mum filtresi ile), gun sonu
Calistirmak icin: BASLAT.bat
"""

# =====================================================================
#  AYARLAR
# =====================================================================
SEMBOLLER = ["SPY", "QQQ"]
TF_LISTESI = [30, 45, 60, 90, 120, 180, 240, 390]   # dakika, 390 = gunluk
GUN_SAYISI = 90                  # analiz edilen takvim gunu
P13 = [3, 5, 7, 9, 11, 14, 18, 21, 25, 30, 35, 40, 50]      # yontem 1 ve 3 periyotlari
PERIYOT_M2 = list(range(2, 51))                             # yontem 2 ve tek katman periyotlari
SEVIYELER = [50, 52.5, 55, 57.5, 60, 62.5, 65, 70]          # yontem 2 seviyeleri (long tarafi)
KARMA_SETLERI = [(52.5, 55, 57.5), (52.5, 55, 60), (50, 55, 60)]   # yontem 3 (aday, radar, onay)
TEK_SEVIYE = 55
TAMPON = 0.15                    # A filtresi: fitil tamponu (ATR katsayisi)
TMUM = True                      # B filtresi: T-mum fitili cikis yaptirmaz
KOVALAMA = 0.5                   # kapanis giris cizgisinden en fazla bu kadar ATR uzakta olabilir
SON_GIRIS_SAATI = "15:45"
YARIM_SPREAD = 0.01
KAYMA = 0.01
KOMISYON = 0.05                  # opsiyon: $ / kontrat / taraf
PERP_KOMISYON = 0.05             # perp: % / taraf (Binance taker), giris ve cikista ayri
PERP_NOMINAL = 1000              # perp: islem basina pozisyon buyuklugu ($, kaldiracsiz)
PERP_KALDIRAC = 1                # perp kasa testinde kaldirac
MODLAR = ["perp", "opsiyon"]     # perp = SPY/QQQ long/short, opsiyon = Call/Put alimi
KASA = 1000
KASA_GUN = 10
KASA_RISK = 0.20                 # her islemde kasanin %20'si
MAX_KONTRAT = 200
MIN_ISLEM = 20
WF_EGITIM, WF_TEST = 30, 10      # dönen test: 30 gun sec, 10 gun dene
MACD_AYARLARI = [(3, 10, 16), (5, 13, 8), (8, 17, 9), (12, 26, 9), (19, 39, 9), (24, 52, 18)]
GRAFIK_GUN = 8
ANAHTAR_DOSYASI = ""
DEMO = False
# =====================================================================

import os, sys, json, math, time, glob, pickle, webbrowser, itertools, warnings
warnings.filterwarnings("ignore")
from datetime import datetime, timedelta, timezone
try:
    import numpy as np
    import pandas as pd
    import requests
except ImportError as e:
    print("Eksik paket:", e, "- BASLAT.bat ile calistir.")
    input("Enter...")
    sys.exit(1)

KLASOR = os.path.dirname(os.path.abspath(__file__))
ONBELLEK = os.path.join(KLASOR, "veri_onbellek")
RAPOR = os.path.join(KLASOR, "tunel_v3_raporu.html")
NY = "America/New_York"
VERI_URL = "https://data.alpaca.markets"
FAIZ = 0.04
MALIYET = YARIM_SPREAD + KAYMA
SON_GIRIS = int(SON_GIRIS_SAATI[:2]) * 60 + int(SON_GIRIS_SAATI[3:])
DK_NS = 60_000_000_000
MOD = "perp"
YONTEM_AD = {"tek": "Tek katman (55/45)", "m1": "Yöntem 1 · 3 periyot", "m2": "Yöntem 2 · 3 seviye", "m3": "Yöntem 3 · Karma"}


def yaz(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------------
#  ANAHTAR + API
# ---------------------------------------------------------------------
def anahtarlari_oku():
    dosyalar = [ANAHTAR_DOSYASI] if ANAHTAR_DOSYASI else glob.glob(os.path.join(KLASOR, "*.txt"))
    for yol in dosyalar:
        if not yol or not os.path.exists(yol):
            continue
        try:
            metin = open(yol, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        parca = []
        for s in metin.replace(",", "\n").replace(";", "\n").splitlines():
            s = s.strip().strip('"').strip("'")
            for a in ("=", ":"):
                if a in s:
                    s = s.split(a, 1)[1].strip().strip('"').strip("'")
            if s and " " not in s:
                parca.append(s)
        key = next((p for p in parca if p[:2] in ("PK", "AK") and 16 <= len(p) <= 30), None)
        sec = next((p for p in parca if p != key and len(p) >= 30 and p.isalnum()), None)
        if key and sec:
            yaz(f"Anahtar dosyasi: {os.path.basename(yol)}")
            return key, sec
    return None, None


OTURUM = requests.Session()


def api_get(yol, params):
    for d in range(6):
        try:
            r = OTURUM.get(VERI_URL + yol, params=params, timeout=30)
        except requests.RequestException as e:
            yaz("  baglanti hatasi:", e)
            time.sleep(3 + 2 * d)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(5 + 5 * d)
            continue
        if r.status_code != 200:
            raise RuntimeError(f"Alpaca {r.status_code}: {r.text[:200]}")
        time.sleep(0.31)
        return r.json()
    raise RuntimeError("Alpaca'ya ulasilamadi")


def zs(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------
#  VERI
# ---------------------------------------------------------------------
def hisse_cek(sembol, bas, bit):
    dosya = os.path.join(ONBELLEK, f"v3_hisse_{sembol}_{bas:%Y%m%d}_{bit:%Y%m%d%H}.pkl")
    if os.path.exists(dosya):
        return pickle.load(open(dosya, "rb"))
    satir, token, feed = [], None, "sip"
    while True:
        p = {"timeframe": "1Min", "start": zs(bas), "end": zs(bit), "limit": 10000, "adjustment": "raw", "feed": feed}
        if token:
            p["page_token"] = token
        try:
            j = api_get(f"/v2/stocks/{sembol}/bars", p)
        except RuntimeError as e:
            if feed == "sip" and ("403" in str(e) or "subscription" in str(e).lower()):
                yaz("  SIP izin vermedi, IEX'e geciliyor")
                feed, satir, token = "iex", [], None
                continue
            raise
        satir += j.get("bars") or []
        token = j.get("next_page_token")
        yaz(f"  {sembol}: {len(satir)} dakika mumu")
        if not token:
            break
    df = pd.DataFrame(satir)
    df["t"] = pd.to_datetime(df["t"], utc=True)
    for k in ("v", "n", "vw"):
        if k not in df:
            df[k] = 0.0
    df = df.set_index("t")[["o", "h", "l", "c", "v", "n", "vw"]].astype(float)
    df.index = df.index.tz_convert(NY)
    dk = df.index.hour * 60 + df.index.minute
    df = df[(dk >= 570) & (dk < 960)].copy()
    pickle.dump(df, open(dosya, "wb"))
    return df


def kontrat_adi(sembol, gun, tip, strike):
    return f"{sembol}{gun:%y%m%d}{tip}{int(round(strike * 1000)):08d}"


def opsiyon_gun_cek(sembol, gun, strikelar):
    dosya = os.path.join(ONBELLEK, f"v3_ops_{sembol}_{gun:%Y%m%d}.pkl")
    depo = pickle.load(open(dosya, "rb")) if os.path.exists(dosya) else {}
    eksik = [(t, k) for k in strikelar for t in "CP" if (t, k) not in depo]
    if eksik:
        bas = datetime(gun.year, gun.month, gun.day, 12, 0, tzinfo=timezone.utc)
        bit = datetime(gun.year, gun.month, gun.day, 23, 0, tzinfo=timezone.utc)
        bit = min(bit, datetime.now(timezone.utc) - timedelta(minutes=16))  # ucretsiz plan: son 15 dk istenemez (OPRA hatasi)
        for i in range(0, len(eksik), 50):
            grup = eksik[i:i + 50]
            adlar = {kontrat_adi(sembol, gun, t, k): (t, k) for t, k in grup}
            top = {a: [] for a in adlar}
            token = None
            while True:
                p = {"symbols": ",".join(adlar), "timeframe": "1Min", "limit": 10000, "start": zs(bas), "end": zs(bit)}
                if token:
                    p["page_token"] = token
                j = api_get("/v1beta1/options/bars", p)
                for a, l in (j.get("bars") or {}).items():
                    top.setdefault(a, []).extend(l)
                token = j.get("next_page_token")
                if not token:
                    break
            for a, l in top.items():
                if a not in adlar:
                    continue
                if l:
                    t = pd.to_datetime([b["t"] for b in l], utc=True).values.astype("datetime64[ns]").astype("int64")
                    c = np.array([b["c"] for b in l], float)
                    v = np.array([b.get("v", 0) for b in l], float)
                    o = np.argsort(t)
                    depo[adlar[a]] = (t[o], c[o], v[o])
                else:
                    depo[adlar[a]] = (np.array([], "int64"), np.array([]), np.array([]))
        pickle.dump(depo, open(dosya, "wb"))
    return depo


# ---------------------------------------------------------------------
#  DEMO
# ---------------------------------------------------------------------
DEMO_HISSE = {}


def demo_hisse(sembol, bas, bit):
    rnd = np.random.default_rng(7 if sembol == "SPY" else 11)
    f = 600.0 if sembol == "SPY" else 520.0
    par = []
    for g in pd.bdate_range(bas.date(), bit.date()):
        idx = pd.date_range(f"{g:%Y-%m-%d} 09:30", periods=390, freq="1min", tz=NY)
        r = rnd.normal(rnd.normal(0, 0.00002), 0.0004, 390)
        c = f * np.exp(np.cumsum(r))
        o = np.r_[f * (1 + rnd.normal(0, 0.002)), c[:-1]]
        h = np.maximum(o, c) * (1 + np.abs(rnd.normal(0, 0.0002, 390)))
        l = np.minimum(o, c) * (1 - np.abs(rnd.normal(0, 0.0002, 390)))
        v = rnd.gamma(2, 50000, 390) * (1 + 5 * np.abs(r) / 0.0004)
        par.append(pd.DataFrame({"o": o, "h": h, "l": l, "c": c, "v": v, "n": v / 80, "vw": (h + l + c) / 3}, index=idx))
        f = c[-1]
    return pd.concat(par)


def demo_opsiyon(sembol, gun, strikelar):
    df = DEMO_HISSE[sembol]
    g = df[df.index.date == gun]
    t = g.index.tz_convert("UTC").tz_localize(None).values.astype("datetime64[ns]").astype("int64")
    kap = g.index[-1] + pd.Timedelta(minutes=1)
    T = np.maximum((kap - g.index).total_seconds().values / 60, 1) / 525600
    rnd = np.random.default_rng(int(gun.strftime("%d")))
    depo = {}
    for k in strikelar:
        for tip in "CP":
            f = [bs_fiyat(s, k, tt, 0.25, tip) for s, tt in zip(g["c"].values, T)]
            depo[(tip, k)] = (t, np.round(np.maximum(f, 0.01), 2), rnd.gamma(1.5, 200, len(t)) * np.exp(-abs(k - g["c"].iloc[0]) / 3))
    return depo


# ---------------------------------------------------------------------
#  BLACK-SCHOLES
# ---------------------------------------------------------------------
def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_fiyat(S, K, T, iv, tip):
    if T <= 0 or iv <= 0:
        return max(S - K, 0) if tip == "C" else max(K - S, 0)
    d1 = (math.log(S / K) + (FAIZ + iv * iv / 2) * T) / (iv * math.sqrt(T))
    d2 = d1 - iv * math.sqrt(T)
    if tip == "C":
        return S * ncdf(d1) - K * math.exp(-FAIZ * T) * ncdf(d2)
    return K * math.exp(-FAIZ * T) * ncdf(-d2) - S * ncdf(-d1)


def bs_gamma(S, K, T, iv):
    if T <= 0 or iv <= 0:
        return 0.0
    d1 = (math.log(S / K) + (FAIZ + iv * iv / 2) * T) / (iv * math.sqrt(T))
    return math.exp(-d1 * d1 / 2) / math.sqrt(2 * math.pi) / (S * iv * math.sqrt(T))


def iv_bul(fiyat, S, K, T, tip):
    ic = max(S - K, 0) if tip == "C" else max(K - S, 0)
    if fiyat <= ic + 1e-4 or T <= 0 or bs_fiyat(S, K, T, 8.0, tip) < fiyat:
        return None
    a, b = 0.01, 8.0
    for _ in range(45):
        m = (a + b) / 2
        if bs_fiyat(S, K, T, m, tip) > fiyat:
            b = m
        else:
            a = m
    return (a + b) / 2


# ---------------------------------------------------------------------
#  DAKIKA / MUM / ADIM YAPILARI
# ---------------------------------------------------------------------
class Dakika:
    def __init__(self, df):
        self.o, self.h, self.l, self.c = (df[k].values for k in "ohlc")
        self.v, self.n = df["v"].values, df["n"].values
        vw = df["vw"].values
        vw = np.where(vw > 0, vw, (self.h + self.l + self.c) / 3)
        self.t = df.index.tz_convert("UTC").tz_localize(None).values.astype("datetime64[ns]").astype("int64")
        self.tarih = np.array(df.index.date)
        gl = sorted(set(self.tarih))
        self.gun_no = {g: i for i, g in enumerate(gl)}
        self.gun_ad = {i: g for g, i in self.gun_no.items()}
        self.gun = np.array([self.gun_no[g] for g in self.tarih])
        self.dk = (df.index.hour * 60 + df.index.minute).values
        yeni = np.r_[True, self.gun[1:] != self.gun[:-1]]
        bas = np.flatnonzero(yeni)
        son = np.r_[bas[1:] - 1, len(df) - 1]
        self.gun_kapanis_t = {self.gun[i]: self.t[i] + DK_NS for i in son}
        # VWAP (gun ici kumulatif)
        pv = vw * self.v
        cpv, cv = np.cumsum(pv), np.cumsum(self.v)
        b_pv = np.repeat(np.r_[0, cpv[son[:-1]]], son - bas + 1)
        b_v = np.repeat(np.r_[0, cv[son[:-1]]], son - bas + 1)
        self.vwap = np.where(cv - b_v > 0, (cpv - b_pv) / np.maximum(cv - b_v, 1e-9), self.c)
        # gunluk ozet
        self.gun_acilis = {self.gun[b]: self.o[b] for b in bas}
        self.gun_kap = {self.gun[e]: self.c[e] for e in son}
        self.gun_yuksek = {self.gun[b]: self.h[b:e + 1].max() for b, e in zip(bas, son)}
        self.gun_dusuk = {self.gun[b]: self.l[b:e + 1].min() for b, e in zip(bas, son)}


class Mumlar:
    def __init__(self, D, tf):
        self.anahtar_tum = D.gun * 1000 + (D.dk - 570) // tf
        s = np.flatnonzero(np.r_[True, self.anahtar_tum[1:] != self.anahtar_tum[:-1]])
        e = np.r_[s[1:] - 1, len(D.c) - 1]
        self.s, self.e = s, e
        self.anahtar = self.anahtar_tum[s]
        self.o, self.c = D.o[s], D.c[e]
        self.h = np.maximum.reduceat(D.h, s)
        self.l = np.minimum.reduceat(D.l, s)
        self.v = np.add.reduceat(D.v, s)
        self.n = np.add.reduceat(D.n, s)
        self.gun = D.gun[s]
        self.son_mum = np.r_[self.gun[1:] != self.gun[:-1], True]
        self.ilk = np.r_[True, self.gun[1:] != self.gun[:-1]]
        self.son_dk = D.dk[e]
        self.bas_dk = D.dk[s]
        self.tf = tf
        self.atr = atr_hesapla(self.h, self.l, self.c)


def atr_hesapla(h, l, c, n=14):
    onceki = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(np.abs(h - onceki), np.abs(l - onceki)))
    atr = np.full(len(tr), np.nan)
    if len(tr) <= n:
        return atr
    a = tr[:n].mean()
    for i in range(n, len(tr)):
        atr[i] = a
        a = (a * (n - 1) + tr[i]) / n
    return atr


class Adimlar:
    """Islem kontrol adimlari. TF <= 180: TF mumlari. TF 240 / gunluk: 30 dk mumlar, seviyeler ust TF mumundan."""
    def __init__(self, D, tf, M, M30):
        self.tf = tf
        if tf <= 180:
            A = M
            self.ebeveyn = np.arange(len(M.c))
        else:
            A = M30
            anahtar = D.gun[A.s] * 1000 + (D.dk[A.s] - 570) // tf
            self.ebeveyn = np.searchsorted(M.anahtar, anahtar)
        for k in ("o", "h", "l", "c", "v", "n", "s", "e", "gun", "son_mum", "ilk", "son_dk", "bas_dk"):
            setattr(self, k, getattr(A, k))
        self.atr = M.atr[self.ebeveyn]
        self.N = len(self.c)
        self.L = {k: getattr(self, k).tolist() for k in ("o", "h", "l", "c", "s", "e", "son_mum", "ilk", "son_dk", "atr")}


def rsi_durum(c, n):
    """Her mum icin, mumdan ONCEKI durum: onceki kapanis, ort. kazanc, ort. kayip. + mum sonrasi RSI."""
    N = len(c)
    P, AG, AL, R = (np.full(N, np.nan) for _ in range(4))
    if N <= n + 1:
        return P, AG, AL, R
    d = np.diff(c[:n + 1])
    ag, al = float(np.mean(np.maximum(d, 0))), float(np.mean(np.maximum(-d, 0)))
    k = n - 1
    cl = c.tolist()
    Pl, AGl, ALl, Rl = P.tolist(), AG.tolist(), AL.tolist(), R.tolist()
    for i in range(n + 1, N):
        Pl[i], AGl[i], ALl[i] = cl[i - 1], ag, al
        dd = cl[i] - cl[i - 1]
        if dd > 0:
            ag = (ag * k + dd) / n; al = al * k / n
        else:
            ag = ag * k / n; al = (al * k - dd) / n
        Rl[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return np.array(Pl), np.array(AGl), np.array(ALl), np.array(Rl)


def seviye(durum, n, R):
    P, AG, AL = durum[:3]
    RS = R / (100 - R)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = (n - 1) * (RS * AL - AG)
        return np.where(x >= 0, P + x, P + (n - 1) * (AL - AG / RS))


class Cizgiler:
    """(periyot, seviye) -> adim dizisi uzerinde long cizgisi (U) ve short cizgisi (L)."""
    def __init__(self, M, A):
        self.M, self.A = M, A
        self.durum = {}
        self.cache = {}

    def U(self, p, R):
        k = (p, R)
        if k not in self.cache:
            if p not in self.durum:
                self.durum[p] = rsi_durum(self.M.c, p)
            d = self.durum[p]
            self.cache[k] = (seviye(d, p, R)[self.A.ebeveyn], seviye(d, p, 100 - R)[self.A.ebeveyn])
        return self.cache[k]


# ---------------------------------------------------------------------
#  SIMULASYON
# ---------------------------------------------------------------------
def simule(A, D, Ug, Lg, Uc, Lc, Ua, La, i0):
    o, h, l, c = A.L["o"], A.L["h"], A.L["l"], A.L["c"]
    s_, e_ = A.L["s"], A.L["e"]
    son_mum, ilk, son_dk, atr = A.L["son_mum"], A.L["ilk"], A.L["son_dk"], A.L["atr"]
    Ug, Lg, Uc, Lc, Ua, La = (x.tolist() for x in (Ug, Lg, Uc, Lc, Ua, La))
    Dt, Do, Dh, Dl = D.t, D.o, D.h, D.l
    out = []
    poz = 0
    gi = gdk = 0
    gf = gdel = gpct = 0.0
    ls = ss = -1
    lsc = ssc = 0.0
    for i in range(i0, A.N):
        ug, uc = Ug[i], Uc[i]
        at = atr[i]
        if ug != ug or uc != uc or at != at:
            if poz and son_mum[i]:
                out.append((poz, gi, i, gdk, e_[i], gf, c[i], 1, gdel, gpct)); poz = 0
            continue
        tp = TAMPON * at
        ci = c[i]
        if ilk[i]:
            ls = ss = -1
        if poz:
            if poz > 0:
                sev = uc - tp
                deg = l[i] <= sev
                if deg and TMUM:
                    rng = h[i] - l[i]
                    if rng > 0 and abs(ci - o[i]) <= 0.3 * rng and min(o[i], ci) - l[i] >= 0.6 * rng and ci > sev:
                        deg = False
            else:
                sev = Lc[i] + tp
                deg = h[i] >= sev
                if deg and TMUM:
                    rng = h[i] - l[i]
                    if rng > 0 and abs(ci - o[i]) <= 0.3 * rng and h[i] - max(o[i], ci) >= 0.6 * rng and ci < sev:
                        deg = False
            if deg:
                a_, b_ = s_[i], e_[i]
                if a_ == b_:
                    j = a_
                elif poz > 0:
                    j = a_ + int(np.argmax(Dl[a_:b_ + 1] <= sev))
                else:
                    j = a_ + int(np.argmax(Dh[a_:b_ + 1] >= sev))
                px = min(Do[j], sev) if poz > 0 else max(Do[j], sev)
                out.append((poz, gi, i, gdk, j, gf, px, 0, gdel, gpct)); poz = 0
            if poz and son_mum[i]:
                out.append((poz, gi, i, gdk, e_[i], gf, ci, 1, gdel, gpct)); poz = 0
        if ci > Ua[i]:
            if ls < 0:
                ls, lsc = i, ci
        else:
            ls = -1
        if ci < La[i]:
            if ss < 0:
                ss, ssc = i, ci
        else:
            ss = -1
        if not poz and not son_mum[i] and not ilk[i] and son_dk[i] <= SON_GIRIS:
            g = Ug[i]
            if ci > g + tp and o[i] <= g and ci - g <= KOVALAMA * at:
                poz = 1
                gdel = (Dt[e_[i]] - Dt[e_[ls]]) / DK_NS if ls >= 0 else 0.0
                gpct = (ci / lsc - 1) * 100 if ls >= 0 else 0.0
            else:
                g = Lg[i]
                if ci < g - tp and o[i] >= g and g - ci <= KOVALAMA * at:
                    poz = -1
                    gdel = (Dt[e_[i]] - Dt[e_[ss]]) / DK_NS if ss >= 0 else 0.0
                    gpct = (1 - ci / ssc) * 100 if ss >= 0 else 0.0
            if poz:
                gi, gdk, gf = i, e_[i], ci
    return out


# ---------------------------------------------------------------------
#  OPSIYON DEGERLENDIRME
# ---------------------------------------------------------------------
def ops_fiyat(seri, t_ns, tol=15):
    if seri is None or len(seri[0]) == 0:
        return np.nan
    tt, cc = seri[0], seri[1]
    i = int(np.searchsorted(tt, t_ns, side="right")) - 1
    if i < 0 or t_ns - tt[i] > tol * DK_NS:
        return np.nan
    return float(cc[i])


def degerlendir(islem, D, ops, gun0, ngun, yarim_spread=YARIM_SPREAD, mod=None, kom=None):
    """islem listesi -> diziler + gunluk net vektoru."""
    mod = mod or MOD
    if not islem:
        return None
    a = np.array(islem, float)
    gdk = a[:, 3].astype(int)
    gun = D.gun[gdk]
    m = gun >= gun0
    if not m.any():
        return None
    a, gdk, gun = a[m], gdk[m], gun[m]
    yon = a[:, 0].astype(int)
    cdk = a[:, 4].astype(int)
    gf, cf = a[:, 5], a[:, 6]
    t0, t1 = D.t[gdk], D.t[cdk]
    strike = np.round(gf).astype(int)
    if mod == "perp":
        p0 = np.full(len(a), np.nan); p1 = np.full(len(a), np.nan)
        gec = np.ones(len(a), bool)
        k = (PERP_KOMISYON if kom is None else kom) / 100
        net = (yon * (cf / gf - 1) - 2 * k) * PERP_NOMINAL
    else:
        p0 = np.empty(len(a)); p1 = np.empty(len(a))
        for i in range(len(a)):
            seri = ops.get(gun[i], {}).get(("C" if yon[i] > 0 else "P", int(strike[i])))
            p0[i] = ops_fiyat(seri, t0[i]); p1[i] = ops_fiyat(seri, t1[i])
        gec = ~np.isnan(p0) & ~np.isnan(p1) & (p0 > 0)
        mal = yarim_spread + KAYMA
        net = np.where(gec, (np.maximum(p1 - mal, 0) - (p0 + mal)) * 100 - 2 * KOMISYON, 0.0)
    gi = gun - gun0
    gn = np.bincount(gi, weights=net, minlength=ngun)[:ngun]
    gs = np.bincount(gi[gec], minlength=ngun)[:ngun]
    return dict(yon=yon, gi=a[:, 1].astype(int), ci=a[:, 2].astype(int), gdk=gdk, cdk=cdk, gun=gun, gf=gf, cf=cf,
                gun_sonu=a[:, 7].astype(bool), gec_dk=a[:, 8], gec_pct=a[:, 9], p0=p0, p1=p1, strike=strike,
                net=np.where(gec, net, np.nan), gecerli=gec, sure=(t1 - t0) / 60e9, gn=gn, gs=gs,
                hisse=yon * (cf / gf - 1) * 100)


def metrik(X, ngun, test0):
    if X is None or X["gecerli"].sum() == 0:
        return None
    g = X["gecerli"]
    net = X["net"][g]
    egri = np.cumsum(net)
    kaz, kay = net[net > 0].sum(), -net[net < 0].sum()
    tg = X["gun"][g]
    test = (X["gun"][g] - X["gun"].min() * 0) >= test0
    return {
        "n": int(g.sum()), "gunluk": float(g.sum() / ngun), "net_gun": float(net.sum() / ngun),
        "kazanma": float(100 * np.mean(net > 0)), "pf": float(min(kaz / kay, 9.99)) if kay > 0 else (9.99 if kaz > 0 else 0.0),
        "maxdd": float(np.max(np.maximum.accumulate(np.r_[0, egri]) - np.r_[0, egri])),
        "egitim_gun": float(X["gn"][:test0].sum() / max(test0, 1)), "test_gun": float(X["gn"][test0:].sum() / max(ngun - test0, 1)),
        "sure": float(np.mean(X["sure"][g])), "gec_dk": float(np.mean(X["gec_dk"][g])), "gec_pct": float(np.mean(X["gec_pct"][g])),
        "call_net": float(net[X["yon"][g] > 0].sum()), "put_net": float(net[X["yon"][g] < 0].sum()),
    }


def kasa_testi(X, ngun, gun0):
    g = np.flatnonzero(X["gecerli"])
    if len(g) == 0:
        return None
    blok = (X["gun"][g] - gun0) // KASA_GUN
    if MOD == "perp":
        r = X["net"][g] / PERP_NOMINAL
        sonuc = []
        for b in range(ngun // KASA_GUN):
            para = float(KASA)
            for x in r[blok == b]:
                para = max(para * (1 + PERP_KALDIRAC * x), 0.0)
            sonuc.append(round(para, 0))
        return sonuc
    al = (X["p0"][g] + MALIYET) * 100 + KOMISYON
    sat = np.maximum(X["p1"][g] - MALIYET, 0) * 100 - KOMISYON
    sonuc = []
    for b in range(ngun // KASA_GUN):
        para = float(KASA)
        for a, s in zip(al[blok == b], sat[blok == b]):
            adet = min(int(para * KASA_RISK // a), MAX_KONTRAT)
            if adet > 0:
                para += adet * (s - a)
        sonuc.append(round(para, 0))
    return sonuc


# ---------------------------------------------------------------------
#  KONFIGURASYONLAR
# ---------------------------------------------------------------------
def cizgi_seti(C, yontem, cfg):
    """-> (Ug, Lg, Uc, Lc, Ua, La, katmanlar[(U,L)x3])"""
    if yontem == "tek":
        p, = cfg
        U, L = C.U(p, TEK_SEVIYE)
        kat = [(U, L)] * 3
    elif yontem == "m1":
        kat = [C.U(p, TEK_SEVIYE) for p in cfg]
    elif yontem == "m2":
        p, a, r, o = cfg
        kat = [C.U(p, a), C.U(p, r), C.U(p, o)]
    else:
        p1, p2, p3, si = cfg
        a, r, o = KARMA_SETLERI[si]
        kat = [C.U(p1, a), C.U(p2, r), C.U(p3, o)]
    Ug = np.fmax(np.fmax(kat[0][0], kat[1][0]), kat[2][0])
    Lg = np.fmin(np.fmin(kat[0][1], kat[1][1]), kat[2][1])
    nanm = np.isnan(kat[0][0]) | np.isnan(kat[1][0]) | np.isnan(kat[2][0])
    Ug = np.where(nanm, np.nan, Ug); Lg = np.where(nanm, np.nan, Lg)
    return Ug, Lg, kat[0][0], kat[0][1], kat[0][0], kat[0][1], kat


def cfg_listesi():
    L = [("tek", (p,)) for p in PERIYOT_M2]
    L += [("m1", t) for t in itertools.combinations(P13, 3)]
    for p in PERIYOT_M2:
        for i, a in enumerate(SEVIYELER):
            for j in range(i + 2, len(SEVIYELER)):
                o = SEVIYELER[j]
                r = SEVIYELER[(i + j) // 2]
                L.append(("m2", (p, a, r, o)))
    L += [("m3", t + (si,)) for t in itertools.combinations(P13, 3) for si in range(len(KARMA_SETLERI))]
    return L


def cfg_ad(yontem, cfg):
    if yontem == "tek":
        return f"RSI {cfg[0]} · 55/45"
    if yontem == "m1":
        return f"Aday {cfg[0]} · Radar {cfg[1]} · Onay {cfg[2]}"
    if yontem == "m2":
        return f"RSI {cfg[0]} · Aday {cfg[1]:g} · Onay {cfg[3]:g}"
    a, r, o = KARMA_SETLERI[cfg[3]]
    return f"{cfg[0]}@{a:g} · {cfg[1]}@{r:g} · {cfg[2]}@{o:g}"


# ---------------------------------------------------------------------
#  YARDIMCI ANALIZLER
# ---------------------------------------------------------------------
def ema(x, n):
    a = 2 / (n + 1)
    out = np.empty(len(x))
    m = x[0]
    for i, v in enumerate(x.tolist()):
        m = m + a * (v - m)
        out[i] = m
    return out


def macd_hist(c, f, s, g):
    m = ema(c, f) - ema(c, s)
    return m - ema(m, g), m


def auc(skor, etiket):
    ok = ~np.isnan(skor)
    skor, etiket = skor[ok], etiket[ok]
    npoz, nneg = etiket.sum(), (~etiket).sum()
    if npoz < 5 or nneg < 5:
        return np.nan
    r = pd.Series(skor).rank().values
    return float((r[etiket].mean() - (npoz + 1) / 2) / nneg)


def tertil(x):
    ok = ~np.isnan(x)
    if ok.sum() < 6:
        return np.full(len(x), -1)
    q1, q2 = np.nanquantile(x, [1 / 3, 2 / 3])
    return np.where(~ok, -1, np.where(x <= q1, 0, np.where(x <= q2, 1, 2)))


def grup_ozet(maske, X):
    g = X["gecerli"] & maske
    if g.sum() == 0:
        return {"n": 0}
    net = X["net"][g]
    return {"n": int(g.sum()), "kazanma": round(float(100 * np.mean(net > 0)), 1), "ort": round(float(net.mean()), 1),
            "toplam": round(float(net.sum()), 0)}


def yol_hesapla(X, A, k_max=20):
    """Giris sonrasi k adim: (kapanis - giris) / ATR * yon. Ayni gun disinda NaN."""
    Y = np.full((len(X["yon"]), k_max + 1), np.nan)
    for t in range(len(X["yon"])):
        i0 = X["gi"][t]
        at = A.atr[i0]
        if not at or np.isnan(at):
            continue
        for k in range(k_max + 1):
            i = i0 + k
            if i >= A.N or A.gun[i] != A.gun[i0]:
                break
            Y[t, k] = (A.c[i] - X["gf"][t]) / at * X["yon"][t]
    return Y


def gex_yaklasik(X, D, ops):
    """Hacim bazli yaklasik GEX (OI yerine gun ici kumulatif hacim). >0 pozitif gamma."""
    out = np.full(len(X["yon"]), np.nan)
    for t in range(len(X["yon"])):
        gun = X["gun"][t]
        zincir = ops.get(gun, {})
        if not zincir:
            continue
        t0 = D.t[X["gdk"][t]]
        S = D.c[X["gdk"][t]]
        T = max((D.gun_kapanis_t[gun] - t0) / DK_NS, 1) / 525600
        atm = int(round(S))
        iv = None
        s = zincir.get(("C", atm))
        if s is not None:
            p = ops_fiyat(s, t0)
            if not np.isnan(p):
                iv = iv_bul(p, S, atm, T, "C")
        if not iv:
            continue
        top = 0.0
        for (tip, K), seri in zincir.items():
            if len(seri[0]) == 0:
                continue
            hac = seri[2][seri[0] <= t0].sum()
            if hac <= 0:
                continue
            gm = bs_gamma(S, K, T, iv) * hac * 100 * S * S * 0.01
            top += gm if tip == "C" else -gm
        out[t] = top
    return out


def detay(sembol, yontem, cfg, tf, D, ops, M, A, C, gun0, ngun, test0, M_macd):
    i0 = int(np.searchsorted(A.gun, gun0) - 1) if gun0 > 0 else 0
    Ug, Lg, Uc, Lc, Ua, La, kat = cizgi_seti(C, yontem, cfg)
    X = degerlendir(simule(A, D, Ug, Lg, Uc, Lc, Ua, La, max(i0, 0)), D, ops, gun0, ngun)
    if X is None:
        return None
    r = {"yontem": yontem, "ad": YONTEM_AD[yontem], "cfg": cfg_ad(yontem, cfg), "tf": tf, "m": metrik(X, ngun, test0)}
    g = X["gecerli"]
    gunler = [str(D.gun_ad[gun0 + k]) for k in range(ngun)]
    r["egri"] = {"x": gunler, "y": np.round(np.cumsum(X["gn"]), 1).tolist()}
    r["kasa"] = kasa_testi(X, ngun, gun0)
    # rejim
    rej = {}
    for k in range(ngun):
        gid = gun0 + k
        if gid not in D.gun_acilis:
            continue
        deg = (D.gun_kap[gid] / D.gun_acilis[gid] - 1) * 100
        ad = "yükselen" if deg > 0.5 else ("düşen" if deg < -0.5 else "yatay")
        rej.setdefault(ad, []).append(X["gn"][k])
    r["rejim"] = {k: {"gun": len(v), "ort": round(float(np.mean(v)), 1), "toplam": round(float(np.sum(v)), 0)} for k, v in rej.items()}
    # spread hassasiyeti
    r["spread"] = {}
    isl_ = simule(A, D, Ug, Lg, Uc, Lc, Ua, La, max(i0, 0))
    if MOD == "perp":
        for k_ in (0.02, 0.05, 0.10):
            Xs = degerlendir(isl_, D, ops, gun0, ngun, kom=k_)
            r["spread"][f"komisyon %{k_:.2f}"] = round(float(Xs["gn"].sum() / ngun), 1) if Xs else None
    else:
        for sp in (0.01, 0.02, 0.05):
            Xs = degerlendir(isl_, D, ops, gun0, ngun, yarim_spread=sp)
            r["spread"][f"spread ±{sp:.2f}$"] = round(float(Xs["gn"].sum() / ngun), 1) if Xs else None
    # cikis radar katmaninda
    Xr = degerlendir(simule(A, D, Ug, Lg, kat[1][0], kat[1][1], Ua, La, max(i0, 0)), D, ops, gun0, ngun)
    r["cikis_radar"] = metrik(Xr, ngun, test0)
    # katman katkisi
    kk = []
    if yontem != "tek":
        secenek = [("Sadece aday", kat[0][0], kat[0][1]),
                   ("Aday + radar", np.fmax(kat[0][0], kat[1][0]), np.fmin(kat[0][1], kat[1][1])),
                   ("Aday + radar + onay", Ug, Lg)]
        for ad, u, l in secenek:
            Xk = degerlendir(simule(A, D, u, l, Uc, Lc, Ua, La, max(i0, 0)), D, ops, gun0, ngun)
            mm = metrik(Xk, ngun, test0) or {}
            kk.append({"ad": ad, **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in mm.items()}})
    r["katman"] = kk
    # MACD
    mac = []
    for f, s_, gg in MACD_AYARLARI:
        hist, _ = macd_hist(M.c, f, s_, gg)
        e = A.ebeveyn[X["gi"]]
        idx = e if A.tf <= 180 else np.maximum(e - 1, 0)
        at = M.atr[idx]
        hy = X["yon"] * hist[idx] / at
        egim = X["yon"] * (hist[idx] - hist[np.maximum(idx - 1, 0)]) / at
        onay = (hy > 0) & (egim > 0)
        a_, b_ = grup_ozet(onay, X), grup_ozet(~onay, X)
        mac.append({"ayar": f"{f}-{s_}-{gg}", "onay": a_, "ret": b_,
                    "fark": round(a_.get("ort", 0) - b_.get("ort", 0), 1) if a_["n"] and b_["n"] else None})
    r["macd"] = mac
    # egim / hacim / islem sayisi (ilk k mum)
    v_ort = pd.Series(A.v).rolling(20, min_periods=5).mean().shift(1).values
    n_ort = pd.Series(A.n).rolling(20, min_periods=5).mean().shift(1).values
    eg = {}
    yol = yol_hesapla(X, A)
    gruplar = {"Tümü": np.ones(len(X["yon"]), bool), "Call": X["yon"] > 0, "Put": X["yon"] < 0}
    for k in (2, 3, 4, 5):
        egim = np.full(len(X["yon"]), np.nan); hac = np.full(len(X["yon"]), np.nan); isl = np.full(len(X["yon"]), np.nan)
        for t in range(len(X["yon"])):
            i0_ = X["gi"][t]
            if i0_ + k - 1 >= A.N or A.gun[i0_ + k - 1] != A.gun[i0_] or np.isnan(A.atr[i0_]):
                continue
            yv = A.c[i0_:i0_ + k]
            egim[t] = np.polyfit(np.arange(k), yv, 1)[0] / A.atr[i0_] * X["yon"][t]
            hac[t] = A.v[i0_:i0_ + k].mean() / v_ort[i0_] if v_ort[i0_] else np.nan
            isl[t] = A.n[i0_:i0_ + k].mean() / n_ort[i0_] if n_ort[i0_] else np.nan
        satir = []
        for ad, x in (("Eğim", egim), ("Hacim", hac), ("İşlem sayısı", isl)):
            tt = tertil(x)
            for b, bad in enumerate(("düşük", "orta", "yüksek")):
                m = tt == b
                oz = grup_ozet(m, X)
                if oz["n"]:
                    oz["sure"] = round(float(np.nanmean(X["ci"][m] - X["gi"][m])), 1)
                    oz["mfe"] = round(float(np.nanmean(np.nanmax(yol[m], axis=1))), 2)
                    oz["aralik"] = f"{np.nanmin(x[m]):.2f} – {np.nanmax(x[m]):.2f}"
                satir.append({"olcu": ad, "grup": bad, **oz})
                gruplar[f"{ad} (ilk {k}) {bad}"] = m
        eg[str(k)] = satir
    r["egim"] = eg
    # GEX yaklasik
    gx = gex_yaklasik(X, D, ops)
    r["gex"] = {"pozitif": grup_ozet(gx > 0, X), "negatif": grup_ozet(gx < 0, X), "veri": int(np.sum(~np.isnan(gx)))}
    gruplar["GEX pozitif"] = gx > 0
    gruplar["GEX negatif"] = gx < 0
    hist12, _ = macd_hist(M.c, 12, 26, 9)
    e = A.ebeveyn[X["gi"]]
    idx = e if A.tf <= 180 else np.maximum(e - 1, 0)
    hy = X["yon"] * hist12[idx]
    gruplar["MACD 12-26-9 onaylı"] = hy > 0
    gruplar["MACD 12-26-9 ters"] = hy <= 0
    # ortalama yollar
    r["yol"] = {}
    for ad, m in gruplar.items():
        m = m & g
        if m.sum() >= 3:
            r["yol"][ad] = {"y": [None if np.isnan(v) else round(float(v), 3) for v in np.nanmean(yol[m], axis=0)], "n": int(m.sum())}
    # gun grafikleri
    graf = {}
    for gid in sorted(set(X["gun"].tolist()))[-GRAFIK_GUN:]:
        mm = np.flatnonzero(A.gun == gid)
        et = [f"{d // 60:02d}:{d % 60:02d}" for d in A.bas_dk[mm]]
        rr = lambda v: [None if np.isnan(x) else round(float(x), 2) for x in v]
        d = {"t": et, "o": rr(A.o[mm]), "h": rr(A.h[mm]), "l": rr(A.l[mm]), "c": rr(A.c[mm]),
             "Ua": rr(Ua[mm]), "Ug": rr(Ug[mm]), "La": rr(La[mm]), "Lg": rr(Lg[mm]), "islem": []}
        konum = {int(i): k for k, i in enumerate(mm)}
        for t in np.flatnonzero(X["gun"] == gid):
            gi_, ci_ = konum.get(int(X["gi"][t])), konum.get(int(X["ci"][t]))
            if gi_ is None or ci_ is None:
                continue
            tip = "C" if X["yon"][t] > 0 else "P"
            seri = ops.get(gid, {}).get((tip, int(X["strike"][t])))
            ox, oy = [], []
            for k in range(max(0, gi_ - 2), min(len(mm), ci_ + 3)):
                v = ops_fiyat(seri, D.t[A.e[mm[k]]], 40)
                if not np.isnan(v):
                    ox.append(et[k]); oy.append(round(v, 2))
            d["islem"].append({"yon": int(X["yon"][t]), "kontrat": kontrat_adi(sembol, D.gun_ad[gid], tip, X["strike"][t]),
                               "gx": et[gi_], "gf": round(float(X["gf"][t]), 2), "cx": et[ci_], "cf": round(float(X["cf"][t]), 2),
                               "p0": None if np.isnan(X["p0"][t]) else round(float(X["p0"][t]), 2),
                               "p1": None if np.isnan(X["p1"][t]) else round(float(X["p1"][t]), 2),
                               "net": None if np.isnan(X["net"][t]) else round(float(X["net"][t]), 0),
                               "gec": round(float(X["gec_dk"][t]), 0), "sebep": "gün sonu" if X["gun_sonu"][t] else "aday çizgisi",
                               "ox": ox, "oy": oy})
        graf[str(D.gun_ad[gid])] = d
    r["grafik"] = graf
    r["_X"] = X
    return r


def fitil_radari(A, D, Ug, Lg, gun0, X_kazanan):
    """Eklenti: bir sonraki mumun manipulasyon fitili / cizgide doji olacagini onceden gormek."""
    N = A.N
    o, h, l, c, v, n, at = A.o, A.h, A.l, A.c, A.v, A.n, A.atr
    rng = h - l
    govde = np.abs(c - o)
    uz = np.fmin(np.abs(c - Ug), np.abs(c - Lg))
    fitil = ((h >= Ug) & (c < Ug)) | ((l <= Lg) & (c > Lg))
    doji = (govde <= 0.3 * rng) & (uz <= 0.3 * at)
    v_ort = pd.Series(v).rolling(20, min_periods=5).mean().values
    n_ort = pd.Series(n).rolling(20, min_periods=5).mean().values
    hist, _ = macd_hist(c, 12, 26, 9)
    vw = D.vwap[A.e]
    fitil_say = pd.Series(fitil.astype(float)).rolling(5, min_periods=1).sum().values
    onceki_hl = np.full(N, np.nan)
    for i in range(N):
        gp = A.gun[i] - 1
        if gp in D.gun_yuksek:
            onceki_hl[i] = min(abs(c[i] - D.gun_yuksek[gp]), abs(c[i] - D.gun_dusuk[gp]))
    oz = {
        "Hacim oranı": v / v_ort,
        "İşlem sayısı oranı": n / n_ort,
        "İşlem başı hacim": (v / np.maximum(n, 1)) / (v_ort / np.maximum(n_ort, 1)),
        "Gövde oranı": govde / np.where(rng > 0, rng, np.nan),
        "Mum aralığı / ATR": rng / at,
        "Çizgiye uzaklık (ATR)": np.fmin(np.abs(c - np.r_[Ug[1:], np.nan]), np.abs(c - np.r_[Lg[1:], np.nan])) / at,
        "Son 3 mum eğimi (ATR)": np.abs(c - np.r_[np.full(3, np.nan), c[:-3]]) / at,
        "MACD hist eğimi": np.abs(hist - np.r_[np.nan, hist[:-1]]) / at,
        "Son 5 mumda fitil": fitil_say,
        "VWAP uzaklığı (ATR)": np.abs(c - vw) / at,
        "Önceki gün H/L uzaklığı": onceki_hl / at,
        "Saat": A.bas_dk.astype(float),
    }
    # i-1 degerleri, i olayi
    bolge = np.r_[False, (uz[:-1] <= 1.5 * at[:-1])] & (A.gun >= gun0) & ~np.isnan(at)
    idx = np.flatnonzero(bolge)
    idx = idx[idx >= 1]
    olaylar = {"Manipülasyon fitili": fitil[idx], "Çizgide doji": doji[idx], "İkisinden biri": (fitil | doji)[idx]}
    sonuc = {"n": int(len(idx)), "oran": {k: round(float(100 * v_.mean()), 1) for k, v_ in olaylar.items()}, "guc": [], "dilim": {}}
    for ad, x in oz.items():
        xv = x[idx - 1]
        satir = {"ozellik": ad}
        for oad, y in olaylar.items():
            a = auc(xv, y)
            satir[oad] = None if np.isnan(a) else round(abs(a - 0.5) * 200, 1)
            satir[oad + "_yon"] = None if np.isnan(a) else ("yüksekse risk" if a > 0.5 else "düşükse risk")
        sonuc["guc"].append(satir)
        ok = ~np.isnan(xv)
        if ok.sum() > 50:
            q = np.nanquantile(xv, [0.2, 0.4, 0.6, 0.8])
            b = np.digitize(xv, q)
            sonuc["dilim"][ad] = {"sinirlar": [round(float(z), 3) for z in q],
                                  "olay": {oad: [round(float(100 * y[ok & (b == k)].mean()), 1) if (ok & (b == k)).sum() else None for k in range(5)]
                                           for oad, y in olaylar.items()}}
    sonuc["guc"].sort(key=lambda s: -(s["İkisinden biri"] or 0))
    # radar kurali: en guclu ozelligin en riskli dilimi -> kazanan islemlerde atla
    if sonuc["guc"] and X_kazanan is not None:
        en = sonuc["guc"][0]["ozellik"]
        d = sonuc["dilim"].get(en)
        if d:
            riskli = int(np.nanargmax([z if z is not None else -1 for z in d["olay"]["İkisinden biri"]]))
            xv_g = oz[en][np.maximum(X_kazanan["gi"] - 1, 0)]
            b = np.digitize(xv_g, d["sinirlar"])
            atla = b == riskli
            g = X_kazanan["gecerli"]
            sonuc["kural"] = {"ozellik": en, "dilim": riskli + 1, "atlanan": int((atla & g).sum()),
                              "once": round(float(np.nansum(X_kazanan["net"][g])), 0),
                              "sonra": round(float(np.nansum(X_kazanan["net"][g & ~atla])), 0),
                              "atlanan_net": round(float(np.nansum(X_kazanan["net"][g & atla])), 0)}
    return sonuc


# ---------------------------------------------------------------------
#  ANA AKIS
# ---------------------------------------------------------------------
def r2(x, n=2):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), n)


def analiz(sym, sonuc, GN, GS, yapi, D, ops, gun0, ngun, test0):
    GN, GS = np.array(GN), np.array(GS)
    yontem_d = np.array([s[0] for s in sonuc])
    n_d = np.array([s[3]["n"] for s in sonuc])
    ng_d = np.array([s[3]["net_gun"] for s in sonuc])
    eg_d = np.array([s[3]["egitim_gun"] for s in sonuc])
    ts_d = np.array([s[3]["test_gun"] for s in sonuc])
    yeter = n_d >= MIN_ISLEM
    skor = np.where(yeter, np.minimum(eg_d, ts_d), -1e18)

    # ---- yontem karsilastirmasi ----
    kars, kazananlar, wf_egri = [], {}, {}
    for y in YONTEM_AD:
        m = (yontem_d == y) & yeter
        if not m.any():
            continue
        idx = np.flatnonzero(m)
        ust = np.sort(ng_d[idx])[::-1]
        k10 = max(1, len(ust) // 10)
        en = idx[np.argmax(skor[idx])]
        # walk-forward
        oos = np.zeros(ngun); secimler = []
        for st in range(WF_EGITIM, ngun, WF_TEST):
            tr = slice(st - WF_EGITIM, st); te = slice(st, min(st + WF_TEST, ngun))
            say = GS[idx][:, tr].sum(1)
            ok = say >= max(5, MIN_ISLEM * WF_EGITIM // ngun)
            if not ok.any():
                continue
            kz = GN[idx][:, tr].sum(1)
            sec = idx[np.flatnonzero(ok)[np.argmax(kz[ok])]]
            oos[te] = GN[sec, te]
            secimler.append(f"{sonuc[sec][2]} dk · {cfg_ad(y, sonuc[sec][1])}")
        wf_gun = max(ngun - WF_EGITIM, 1)
        kars.append({"yontem": y, "ad": YONTEM_AD[y], "deneme": int(m.sum()), "karli_pct": round(float(100 * np.mean(ng_d[idx] > 0)), 1),
                     "en_iyi": cfg_ad(y, sonuc[en][1]), "en_iyi_tf": sonuc[en][2], "en_iyi_net": r2(ng_d[en], 1),
                     "en_iyi_test": r2(ts_d[en], 1), "ust10": r2(float(ust[:k10].mean()), 1), "medyan": r2(float(np.median(ng_d[idx])), 1),
                     "wf_gun": r2(float(oos[WF_EGITIM:].sum() / wf_gun), 1), "wf_secim": secimler})
        wf_egri[y] = np.round(np.cumsum(oos), 1).tolist()
        kazananlar[y] = en
    if not kazananlar:
        return None
    sampiyon = max(kars, key=lambda k: (k["wf_gun"] if k["wf_gun"] is not None else -1e9))["yontem"]

    # ---- isi haritasi verileri ----
    hm = {}
    for i, (y, cfg, tf, mm) in enumerate(sonuc):
        if not yeter[i]:
            continue
        if y == "tek":
            hm.setdefault("tek", {}).setdefault(tf, {})[cfg[0]] = [r2(mm["net_gun"], 1), r2(mm["test_gun"], 1), mm["n"]]
        elif y == "m1":
            k = f"{cfg[0]}-{cfg[2]}"
            d = hm.setdefault("m1", {}).setdefault(tf, {})
            if k not in d or d[k][0] < mm["net_gun"]:
                d[k] = [r2(mm["net_gun"], 1), r2(mm["test_gun"], 1), mm["n"], cfg[1]]
        elif y == "m2":
            k = f"{cfg[0]}|{cfg[1]:g}-{cfg[3]:g}"
            hm.setdefault("m2", {}).setdefault(tf, {})[k] = [r2(mm["net_gun"], 1), r2(mm["test_gun"], 1), mm["n"]]
        else:
            k = f"{cfg[3]}|{cfg[0]}-{cfg[2]}"
            d = hm.setdefault("m3", {}).setdefault(tf, {})
            if k not in d or d[k][0] < mm["net_gun"]:
                d[k] = [r2(mm["net_gun"], 1), r2(mm["test_gun"], 1), mm["n"], cfg[1]]

    # ---- en iyi 5 (her yontem) sermaye egrileri ----
    gunler = [str(D.gun_ad[gun0 + k]) for k in range(ngun)]
    egriler = {}
    for y in YONTEM_AD:
        idx = np.flatnonzero((yontem_d == y) & yeter)
        for j in idx[np.argsort(skor[idx])[::-1][:5]]:
            egriler[f"{YONTEM_AD[y]} · {sonuc[j][2]} dk · {cfg_ad(y, sonuc[j][1])}"] = {
                "y": np.round(np.cumsum(GN[j]), 1).tolist(), "yontem": y}
    for y, e in wf_egri.items():
        egriler[f"{YONTEM_AD[y]} · DÖNEN TEST (canlıya en yakın)"] = {"y": e, "yontem": y, "wf": True}

    # ---- detaylar ----
    yaz(f"[{sym}] kazananlar detayli inceleniyor...")
    detaylar = {}
    for y, j in kazananlar.items():
        yy, cfg, tf, _ = sonuc[j]
        M, A, C = yapi[tf]
        d = detay(sym, yy, cfg, tf, D, ops, M, A, C, gun0, ngun, test0, M)
        if d:
            detaylar[y] = d
    # fitil radari: sampiyonun TF ve giris cizgileri
    sj = kazananlar[sampiyon]
    yy, cfg, tf, _ = sonuc[sj]
    M, A, C = yapi[tf]
    Ug, Lg, *_ = cizgi_seti(C, yy, cfg)
    radar = fitil_radari(A, D, Ug, Lg, gun0, detaylar.get(sampiyon, {}).get("_X"))
    radar["baglam"] = f"{YONTEM_AD[yy]} · {tf} dk · {cfg_ad(yy, cfg)}"
    for d in detaylar.values():
        d.pop("_X", None)
    # otomatik yorumlar
    yorum = yorumlar(kars, detaylar, sampiyon, radar)
    return {"kars": kars, "sampiyon": sampiyon, "hm": hm, "gunler": gunler, "egriler": egriler,
            "detay": detaylar, "radar": radar, "yorum": yorum,
            "donem": f"{gunler[0]} → {gunler[-1]} ({ngun} işlem günü)"}

def main():
    os.makedirs(ONBELLEK, exist_ok=True)
    yaz("=" * 66)
    yaz(" RSI-ABAH TUNEL v3  |  ADAY -> RADAR -> ONAY YONTEM YARISI")
    yaz("=" * 66)
    if not DEMO:
        key, sec = anahtarlari_oku()
        if not key:
            yaz("Alpaca anahtari bulunamadi! .txt dosyani bu klasore koy.")
            input("Enter...")
            return
        OTURUM.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    bas = bit - timedelta(days=GUN_SAYISI + 110)          # gunluk RSI 50 icin isinma
    analiz_bas = (bit - timedelta(days=GUN_SAYISI)).date()
    CFG = cfg_listesi()
    yaz(f"Sembol basina {len(CFG)} kombinasyon x {len(TF_LISTESI)} TF = {len(CFG) * len(TF_LISTESI)} test")

    veri = {"semboller": SEMBOLLER, "tf": TF_LISTESI, "yontem_ad": YONTEM_AD, "P13": P13, "PM2": PERIYOT_M2,
            "seviyeler": SEVIYELER, "karma": KARMA_SETLERI, "mod": {m: {} for m in MODLAR},
            "birim": {"perp": f"$ ({PERP_NOMINAL}$ pozisyon, kaldıraçsız)", "opsiyon": "$ (1 kontrat)"},
            "mod_ad": {"perp": f"📈 Perp long/short (komisyon %{PERP_KOMISYON}/taraf)", "opsiyon": f"🎟️ Opsiyon Call/Put ({KOMISYON}$/kontrat)"}}
    for sym in SEMBOLLER:
        yaz(f"\n[{sym}] veri cekiliyor...")
        df = demo_hisse(sym, bas, bit) if DEMO else hisse_cek(sym, bas, bit)
        if DEMO:
            DEMO_HISSE[sym] = df
        D = Dakika(df)
        agun = [g for g in D.gun_no if g >= analiz_bas]
        gun0 = D.gun_no[min(agun)]
        ngun = len(agun)
        test0 = int(ngun * 0.67)
        ops = {}
        yaz(f"[{sym}] opsiyon verisi ({ngun} gun)...")
        for k, g in enumerate(sorted(agun)):
            m = D.tarih == g
            st = list(range(math.floor(D.l[m].min()) - 1, math.ceil(D.h[m].max()) + 2))
            try:
                ops[D.gun_no[g]] = demo_opsiyon(sym, g, st) if DEMO else opsiyon_gun_cek(sym, g, st)
            except Exception as e:
                yaz(f"   {g}: opsiyon alinamadi ({e})")
                ops[D.gun_no[g]] = {}
            if (k + 1) % 10 == 0 or k + 1 == ngun:
                yaz(f"   {k + 1}/{ngun} gun")

        M30 = Mumlar(D, 30)
        M30 = Mumlar(D, 30)
        sonuc = {m: [] for m in MODLAR}   # (yontem, cfg, tf, metrik)
        GN = {m: [] for m in MODLAR}; GS = {m: [] for m in MODLAR}
        yapi = {}
        bas_s = time.time()
        for tf in TF_LISTESI:
            M = M30 if tf == 30 else Mumlar(D, tf)
            A = Adimlar(D, tf, M, M30)
            C = Cizgiler(M, A)
            yapi[tf] = (M, A, C)
            i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
            for yontem, cfg in CFG:
                Ug, Lg, Uc, Lc, Ua, La, _ = cizgi_seti(C, yontem, cfg)
                isl = simule(A, D, Ug, Lg, Uc, Lc, Ua, La, i0)
                for mod in MODLAR:
                    X = degerlendir(isl, D, ops, gun0, ngun, mod=mod)
                    mm = metrik(X, ngun, test0)
                    if mm is None:
                        continue
                    sonuc[mod].append((yontem, cfg, tf, mm))
                    GN[mod].append(X["gn"].astype(np.float32)); GS[mod].append(X["gs"].astype(np.int16))
            yaz(f"   {tf:>3} dk tamam ({time.time() - bas_s:.0f} sn)")
        global MOD
        for mod in MODLAR:
            MOD = mod
            yaz(f"[{sym}] {mod} analizi...")
            r = analiz(sym, sonuc[mod], GN[mod], GS[mod], yapi, D, ops, gun0, ngun, test0)
            if r:
                veri["mod"][mod][sym] = r

    bilgi = (f"Dönem: son {GUN_SAYISI} gün · TF 30 dk → günlük · Taze kırılım + kovalama ≤{KOVALAMA} ATR + ilk mum yok · "
             f"Çıkış: aday çizgisi (tampon {TAMPON} ATR + T-mum) · Gün sonu kapanış · "
             f"Perp: {PERP_NOMINAL}$ pozisyon, %{PERP_KOMISYON} komisyon/taraf · Opsiyon: 0DTE ATM, ±{MALIYET:.2f}$ + {KOMISYON}$/kontrat" + (" · ⚠️ DEMO VERİ" if DEMO else ""))
    html = RAPOR_SABLONU.replace("__BILGI__", bilgi).replace("__VERI__", json.dumps(veri, ensure_ascii=False, default=lambda x: r2(x, 4) if isinstance(x, (float, np.floating)) else (int(x) if isinstance(x, np.integer) else str(x))))
    open(RAPOR, "w", encoding="utf-8").write(html)
    yaz(f"\nRapor hazir: {RAPOR}")
    webbrowser.open("file:///" + RAPOR.replace("\\", "/"))


def yorumlar(kars, det, sampiyon, radar):
    Y = []
    k = {x["yontem"]: x for x in kars}
    s = k[sampiyon]
    Y.append(("🏆", f"Dönen testte (canlıya en yakın) kazanan: <b>{s['ad']}</b> ({s['wf_gun']:+.1f} $/gün)."))
    for y, x in k.items():
        if y == sampiyon:
            continue
        Y.append(("⚖️", f"{x['ad']}: dönen test {x['wf_gun']:+.1f} $/gün · en iyi %10 ort. {x['ust10']:+.1f} · kârlı ayar oranı %{x['karli_pct']:.0f}."))
    d = det.get(sampiyon)
    if d:
        if d["katman"]:
            kk = [z for z in d["katman"] if z.get("net_gun") is not None]
            if kk:
                en = max(kk, key=lambda z: z["net_gun"])
                Y.append(("🧱", f"Katman katkısı: en iyi sonuç <b>{en['ad']}</b> ({en['net_gun']:+.1f} $/gün). " +
                          ("Radar ve onay kâr katıyor." if en["ad"].endswith("onay") else "Fazla katman geç girmeye yol açıyor, sadeleştirmek denenebilir.")))
        m = d["m"]
        Y.append(("⏱️", f"Aday sinyalinden işleme ortalama gecikme {m['gec_dk']:.0f} dk, fiyat bu sürede %{m['gec_pct']:.2f} gitmiş."))
        rj = d["rejim"]
        if rj:
            Y.append(("🌦️", "Rejime göre $/gün: " + " · ".join(f"{a} {b['ort']:+.1f} ({b['gun']} gün)" for a, b in rj.items()) +
                      ". Her rejimde artıdaysa yöntem sağlam."))
        Y.append(("↕️", f"Long (Call) toplam {m['call_net']:+.0f}$, Short (Put) toplam {m['put_net']:+.0f}$."))
        sp = d["spread"]
        Y.append(("💸", "Maliyet hassasiyeti ($/gün): " + " · ".join(f"{a} → {b}" for a, b in sp.items()) + "."))
        mac = [z for z in d["macd"] if z["fark"] is not None]
        if mac:
            en = max(mac, key=lambda z: z["fark"])
            Y.append(("📈", f"MACD: en ayırt edici ayar <b>{en['ayar']}</b>. Trendi onayladığında işlem başı {en['onay'].get('ort', 0):+.1f}$, onaylamadığında {en['ret'].get('ort', 0):+.1f}$."))
        e3 = d["egim"].get("3", [])
        yuk = next((z for z in e3 if z["olcu"] == "Eğim" and z["grup"] == "yüksek"), None)
        dus = next((z for z in e3 if z["olcu"] == "Eğim" and z["grup"] == "düşük"), None)
        if yuk and dus and yuk.get("n") and dus.get("n"):
            Y.append(("📐", f"İlk 3 mum eğimi yüksekse işlem başı {yuk['ort']:+.1f}$ (kazanma %{yuk['kazanma']:.0f}), düşükse {dus['ort']:+.1f}$ (%{dus['kazanma']:.0f})."))
        gx = d["gex"]
        if gx["pozitif"].get("n") and gx["negatif"].get("n"):
            Y.append(("🧲", f"Yaklaşık GEX: negatif gammada işlem başı {gx['negatif']['ort']:+.1f}$, pozitif gammada {gx['pozitif']['ort']:+.1f}$ (hacim bazlı tahmin)."))
    if radar.get("guc"):
        en = radar["guc"][0]
        Y.append(("🪡", f"Fitil/doji radarı: en güçlü öncü değer <b>{en['ozellik']}</b> (güç {en['İkisinden biri']}/100, {en['İkisinden biri_yon']})."))
        kr = radar.get("kural")
        if kr:
            Y.append(("🚦", f"Radar riskli dilimde girişleri atlasaydık: {kr['atlanan']} işlem atlanır, toplam {kr['once']:+.0f}$ → {kr['sonra']:+.0f}$."))
    return Y


RAPOR_SABLONU = r"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8">
<title>RSI-ABAH Tünel v3 · Aday → Radar → Onay</title>
<script src="https://cdn.jsdelivr.net/npm/plotly.js-dist-min@2.35.2/plotly.min.js"></script>
<style>
body{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f5f6fb;color:#1d2330}
.ust{background:linear-gradient(90deg,#1f3c88,#6a1b9a);color:#fff;padding:16px 26px}
.ust h1{margin:0;font-size:23px}.ust div{opacity:.85;font-size:12.5px;margin-top:4px}
.bar{display:flex;gap:6px;padding:10px 26px 0;background:#fff;border-bottom:1px solid #dde;position:sticky;top:0;z-index:5;flex-wrap:wrap;align-items:flex-end}
.bar button{border:0;background:#eef1fb;padding:8px 14px;border-radius:8px 8px 0 0;font-size:14px;cursor:pointer;font-weight:600;color:#1f3c88}
.bar button.aktif{background:#1f3c88;color:#fff}.bar .sym{margin-right:14px;padding-bottom:6px}
.bar .sym button{border-radius:8px;padding:6px 14px}
.icerik{padding:6px 26px 40px}
h2{margin-top:26px;color:#1f3c88;border-left:6px solid #6a1b9a;padding-left:10px}
h3{color:#444;font-size:15px;margin:16px 0 6px}
.kartlar{display:flex;gap:14px;flex-wrap:wrap;margin-top:14px}
.kart{background:#fff;border-radius:10px;padding:12px 16px;box-shadow:0 1px 4px #0002;min-width:220px}
.kart .b{font-size:12px;color:#666}.kart .d{font-size:20px;font-weight:800;color:#1f3c88;margin-top:2px}.kart .a{font-size:12px;color:#444}
.kart.altin{border:2px solid #f2b705}
.ht{border-collapse:collapse;background:#fff;font-size:13px;box-shadow:0 1px 3px #0002}
.ht th{background:#1f3c88;color:#fff;padding:7px 9px;font-weight:600}
.ht td{padding:6px 9px;text-align:center;border:1px solid #e3e6ee}.ht td.sol{text-align:left}
.ht tr.vurgu td{background:#fff6d6;font-weight:700}
.panel{background:#fff;border-radius:8px;box-shadow:0 1px 3px #0002;margin-top:10px}
.secim{background:#fff;padding:8px 12px;border-radius:8px;box-shadow:0 1px 3px #0002;display:inline-flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:6px}
select{padding:5px 8px;font-size:14px}
.yorum{background:#fff;border-radius:10px;box-shadow:0 1px 3px #0002;padding:6px 14px;margin-top:10px}
.yorum div{padding:7px 0;border-bottom:1px dashed #e3e6ee;font-size:14px}.yorum div:last-child{border:0}
.not{font-size:12px;color:#666;margin-top:6px}
.yesil{color:#0a8a3a;font-weight:700}.kirmizi{color:#c62828;font-weight:700}
.iki{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.liste{background:#fff;border-radius:8px;box-shadow:0 1px 3px #0002;padding:8px 12px;max-height:520px;overflow:auto;font-size:13px}
.liste label{display:block;padding:2px 0;cursor:pointer}.liste .gb{font-weight:700;color:#6a1b9a;margin-top:8px}
.yan{display:grid;grid-template-columns:360px 1fr;gap:12px;margin-top:10px}
</style></head><body>
<div class="ust"><h1>🏁 RSI-ABAH Tünel v3 · Aday → Radar → Onay Yöntem Yarışı</h1><div>__BILGI__</div></div>
<div class="bar" id="bar"></div>
<div class="icerik" id="icerik"></div>
<script>
const V=__VERI__;
const $=id=>document.getElementById(id);
const f=(v,d=1,s='')=>v==null||isNaN(v)?'-':(+v).toFixed(d)+s;
const sg=(v,d=1,s='')=>v==null||isNaN(v)?'-':((v>=0?'+':'')+(+v).toFixed(d)+s);
const rs=v=>v==null?'':(v>=0?'yesil':'kirmizi');
const tfAd=t=>t==390?'Günlük':(t>=60?(t/60)+' sa':t+' dk');
const RENK=[[0,'#c62828'],[0.5,'#fff8e1'],[1,'#1b8a3a']];
const YR={tek:'#888780',m1:'#1f77b4',m2:'#d62728',m3:'#2ca02c'};
const SAYFALAR=['🏆 Sonuç','🗺️ Yöntem haritaları','📊 Üst üste karşılaştırma','🔬 Kazanan detayı','🌱 Trend doğumu','🪡 Fitil radarı','📖 Sözlük'];
let mod='perp',sym=Object.keys(V.mod.perp)[0]||Object.keys(V.mod.opsiyon)[0],sayfa=SAYFALAR[0];
const S=()=>V.mod[mod][sym];
const B=()=>V.birim[mod];

function bar(){
 let h='<div class="sym">'+Object.keys(V.mod).map(m=>`<button class="${m==mod?'aktif':''}" onclick="mod='${m}';if(!V.mod[mod][sym])sym=Object.keys(V.mod[mod])[0];bar();goster()">${V.mod_ad[m]}</button>`).join(' ')+'</div><div class="sym">'+Object.keys(V.mod[mod]).map(s=>`<button class="${s==sym?'aktif':''}" onclick="sym='${s}';bar();goster()">${s}</button>`).join(' ')+'</div>';
 h+=SAYFALAR.map(p=>`<button class="${p==sayfa?'aktif':''}" onclick="sayfa='${p}';bar();goster()">${p}</button>`).join('');
 $('bar').innerHTML=h;
}
function goster(){
 ({'🏆 Sonuç':sonuc,'🗺️ Yöntem haritaları':haritalar,'📊 Üst üste karşılaştırma':karsilastirma,'🔬 Kazanan detayı':detaySayfa,
   '🌱 Trend doğumu':trendSayfa,'🪡 Fitil radarı':radarSayfa,'📖 Sözlük':sozluk})[sayfa]();
 window.scrollTo(0,0);
}
const ozetSatir=o=>o&&o.n?`${o.n} işlem · kazanma %${f(o.kazanma,0)} · işlem başı ${sg(o.ort)}$`:'-';

function sonuc(){
 const s=S(),K=s.kars,sp=K.find(k=>k.yontem==s.sampiyon),d=s.detay[s.sampiyon]||{};
 let h=`<div class="kartlar"><div class="kart altin"><div class="b">🏆 Kazanan yöntem (dönen test)</div><div class="d">${sp.ad}</div><div class="a">${sg(sp.wf_gun)} $/gün canlıya en yakın test · ${s.donem}<br>Birim: ${B()}</div></div>
  <div class="kart"><div class="b">⭐ Kazananın en iyi ayarı</div><div class="d" style="font-size:16px">${sp.en_iyi}</div><div class="a">${tfAd(sp.en_iyi_tf)} · ${sg(sp.en_iyi_net)} $/gün · test ${sg(sp.en_iyi_test)}</div></div>
  <div class="kart"><div class="b">💵 Kasa 1000$ · 10 günlük bloklar</div><div class="d" style="font-size:16px">${(d.kasa||[]).map(x=>x+'$').join(' · ')||'-'}</div><div class="a">Her blok 1000$ ile başlar</div></div></div>`;
 h+=`<h2>💡 Yorumlar</h2><div class="yorum">${s.yorum.map(y=>`<div>${y[0]} ${y[1]}</div>`).join('')}</div>`;
 h+=`<h2>⚖️ Yöntem karşılaştırması</h2><table class="ht"><tr><th>Yöntem</th><th>Yeterli işlemli ayar</th><th>Kârlı ayar %</th><th>Medyan $/gün</th><th>En iyi %10 ort.</th><th>En iyi ayar</th><th>TF</th><th>$/gün</th><th>Test $/gün</th><th>🎯 Dönen test $/gün</th></tr>`+
  K.map(k=>`<tr class="${k.yontem==s.sampiyon?'vurgu':''}"><td class="sol">${k.ad}</td><td>${k.deneme}</td><td>${f(k.karli_pct,0)}%</td><td class="${rs(k.medyan)}">${sg(k.medyan)}</td><td class="${rs(k.ust10)}">${sg(k.ust10)}</td><td class="sol">${k.en_iyi}</td><td>${tfAd(k.en_iyi_tf)}</td><td>${sg(k.en_iyi_net)}</td><td class="${rs(k.en_iyi_test)}">${sg(k.en_iyi_test)}</td><td class="${rs(k.wf_gun)}"><b>${sg(k.wf_gun)}</b></td></tr>`).join('')+'</table>'+
  `<div class="not">Adil yarış: çok ayar deneyen yöntem şans eseri yüksek "en iyi" bulabilir. O yüzden asıl hakem <b>dönen test</b> (30 gün ayar seç → sonraki 10 gün dene → kaydır) ve <b>en iyi %10 ortalaması</b>.</div>
  <div id="g1" class="panel" style="height:380px"></div>
  <h3>Dönen testte her dönem seçilen ayarlar</h3><table class="ht"><tr><th>Yöntem</th><th>Seçimler (dönem sırasıyla)</th></tr>${K.map(k=>`<tr><td class="sol">${k.ad}</td><td class="sol">${k.wf_secim.join(' → ')||'-'}</td></tr>`).join('')}</table>`;
 $('icerik').innerHTML=h;
 Plotly.newPlot('g1',['wf_gun','ust10','medyan'].map((m,i)=>({type:'bar',name:['Dönen test','En iyi %10','Medyan'][i],x:K.map(k=>k.ad),y:K.map(k=>k[m])})),
  {barmode:'group',margin:{t:30,l:50,r:10,b:60},title:{text:'$/gün · '+B(),font:{size:13}}},{responsive:true});
}

function isi(div,z,x,y,baslik,metin){
 const duz=z.flat().filter(v=>v!=null);const m=duz.length?Math.max(...duz.map(Math.abs)):1;
 Plotly.newPlot(div,[{type:'heatmap',z,x,y,colorscale:RENK,zmin:-m,zmax:m,text:metin,hoverinfo:'text',xgap:1,ygap:1}],
  {margin:{t:30,l:70,r:10,b:70},title:{text:baslik,font:{size:13}},xaxis:{type:'category'},yaxis:{type:'category'}},{responsive:true});
}
function haritalar(){
 const s=S();
 $('icerik').innerHTML=`<h2>🗺️ Yöntem haritaları</h2><div class="secim">Yöntem <select id="hy">${Object.keys(s.hm).map(y=>`<option value="${y}">${V.yontem_ad[y]}</option>`).join('')}</select>
  TF <select id="ht">${V.tf.map(t=>`<option value="${t}">${tfAd(t)}</option>`).join('')}</select>
  Ölçü <select id="hm"><option value="0">Net $/gün</option><option value="1">Test dönemi $/gün</option><option value="2">İşlem sayısı</option></select>
  <span id="hk"></span></div><div id="hg" class="panel" style="height:720px"></div><div class="not" id="hn"></div>`;
 const ciz=()=>{
  const y=$('hy').value,t=$('ht').value,mi=+$('hm').value,d=(s.hm[y]||{})[t]||{};$('hk').innerHTML='';
  if(y=='tek'){const p=V.PM2.filter(p=>d[p]);Plotly.newPlot('hg',[{type:'bar',x:p,y:p.map(q=>d[q][mi]),marker:{color:p.map(q=>d[q][mi]>=0?'#1b8a3a':'#c62828')}}],
    {margin:{t:30,l:50,r:10,b:50},xaxis:{title:'RSI periyodu'},title:{text:'Tek katman 55/45',font:{size:13}}},{responsive:true});$('hn').textContent='Karşılaştırma için klasik tek tünel.';return;}
  if(y=='m1'||y=='m3'){
   let set='';if(y=='m3'){$('hk').innerHTML=`Seviye seti <select id="hs">${V.karma.map((k,i)=>`<option value="${i}">${k.join(' / ')}</option>`).join('')}</select>`;}
   const si=y=='m3'?($('hs')?$('hs').value:'0'):null;if($('hs'))$('hs').onchange=ciz;
   const P=V.P13,z=P.map(sl=>P.map(fa=>{const k=(si!=null?si+'|':'')+fa+'-'+sl;return d[k]?d[k][mi]:null;}));
   const m=P.map(sl=>P.map(fa=>{const k=(si!=null?si+'|':'')+fa+'-'+sl;return d[k]?`Aday ${fa} · Radar ${d[k][3]} · Onay ${sl}<br>Net ${d[k][0]} $/gün · Test ${d[k][1]} · ${d[k][2]} işlem`:'';}));
   isi('hg',z,P.map(String),P.map(String),'x: aday (hızlı) periyot · y: onay (yavaş) periyot · hücre: en iyi radar periyoduyla',m);
   $('hn').textContent='Her hücre, o aday-onay çifti için en iyi sonucu veren radar periyodunu kullanır (üstüne gelince görünür).';
  }else{
   const cift=[...new Set(Object.keys(d).map(k=>k.split('|')[1]))].sort((a,b)=>parseFloat(a)-parseFloat(b)||parseFloat(a.split('-')[1])-parseFloat(b.split('-')[1]));
   const P=V.PM2,z=P.map(p=>cift.map(c=>d[p+'|'+c]?d[p+'|'+c][mi]:null)),m=P.map(p=>cift.map(c=>d[p+'|'+c]?`RSI ${p} · Aday ${c.split('-')[0]} → Onay ${c.split('-')[1]}<br>Net ${d[p+'|'+c][0]} · Test ${d[p+'|'+c][1]} · ${d[p+'|'+c][2]} işlem`:''));
   isi('hg',z,cift.map(c=>c.replace('-',' → ')),P.map(String),'x: aday → onay seviyesi (long; short tarafı aynası) · y: RSI periyodu',m);
   $('hn').textContent='Tek periyotta giriş onay çizgisinde, çıkış aday çizgisinde olduğu için radar çizgisi sonucu değiştirmez. Radarın etkisi "Kazanan detayı"ndaki radar-çıkış testinde görülür.';
  }};
 ['hy','ht','hm'].forEach(i=>$(i).onchange=ciz);ciz();
}

function karsilastirma(){
 const s=S(),E=s.egriler,d=s.detay;
 let h=`<h2>📊 Sermaye eğrileri üst üste</h2><div class="yan"><div class="liste" id="el">`;
 Object.keys(V.yontem_ad).forEach(y=>{const ad=Object.keys(E).filter(k=>E[k].yontem==y);if(!ad.length)return;
  h+=`<div class="gb">${V.yontem_ad[y]}</div>`+ad.map((k,i)=>`<label><input type="checkbox" value="${k}" ${(E[k].wf||i==0)?'checked':''}> ${k.replace(V.yontem_ad[y]+' · ','')}</label>`).join('');});
 h+=`</div><div id="eg" class="panel" style="height:520px;margin-top:0"></div></div>
  <h2>🧭 Girişten sonraki ortalama fiyat yolu (ATR, yön dahil)</h2><div class="secim">Yöntem <select id="yy">${Object.keys(d).map(y=>`<option value="${y}">${V.yontem_ad[y]} · ${d[y].cfg}</option>`).join('')}</select></div>
  <div class="yan"><div class="liste" id="yl"></div><div id="yg" class="panel" style="height:520px;margin-top:0"></div></div>
  <div class="not">0 = giriş mumu kapanışı. Çizgi yükseliyorsa fiyat işlem yönünde gidiyor. Grupları seçip üst üste karşılaştır.</div>`;
 $('icerik').innerHTML=h;
 const cizE=()=>{const sec=[...document.querySelectorAll('#el input:checked')].map(i=>i.value);
  Plotly.newPlot('eg',sec.map(k=>({x:s.gunler,y:E[k].y,name:k.length>60?k.slice(0,60)+'…':k,mode:'lines',line:{color:YR[E[k].yontem],width:E[k].wf?3.5:1.5,dash:E[k].wf?'solid':'dot'}})),
   {margin:{t:20,l:55,r:10,b:40},yaxis:{title:'Kümülatif net '+B()},legend:{orientation:'h',y:-0.15,font:{size:10}}},{responsive:true});};
 document.querySelectorAll('#el input').forEach(i=>i.onchange=cizE);cizE();
 const yolL=()=>{const Y=d[$('yy').value].yol;$('yl').innerHTML=Object.keys(Y).map((k,i)=>`<label><input type="checkbox" value="${k}" ${['Tümü','Eğim (ilk 3) yüksek','Eğim (ilk 3) düşük'].includes(k)?'checked':''}> ${k} <span class="not">(${Y[k].n})</span></label>`).join('');
  document.querySelectorAll('#yl input').forEach(i=>i.onchange=cizY);cizY();};
 const cizY=()=>{const Y=d[$('yy').value].yol;const sec=[...document.querySelectorAll('#yl input:checked')].map(i=>i.value);
  Plotly.newPlot('yg',sec.map(k=>({y:Y[k].y,x:Y[k].y.map((_,i)=>i),name:k+' ('+Y[k].n+')',mode:'lines+markers',marker:{size:4}})),
   {margin:{t:20,l:55,r:10,b:45},xaxis:{title:'Girişten sonraki mum'},yaxis:{title:'Ortalama hareket (ATR)',zeroline:true},legend:{orientation:'h',y:-0.2}},{responsive:true});};
 $('yy').onchange=yolL;yolL();
}

function detaySayfa(){
 const s=S(),D=s.detay;
 $('icerik').innerHTML=`<h2>🔬 Yöntem kazananlarının detayı</h2><div class="secim">Yöntem <select id="dy">${Object.keys(D).map(y=>`<option value="${y}" ${y==s.sampiyon?'selected':''}>${V.yontem_ad[y]} · ${tfAd(D[y].tf)} · ${D[y].cfg}</option>`).join('')}</select></div><div id="dd"></div>`;
 const ciz=()=>{const d=D[$('dy').value],m=d.m,r=d.cikis_radar||{};
  const satir=[['İşlem','n',0],['Günde işlem','gunluk',2],['Net $/gün','net_gun',1],['Kazanma %','kazanma',0],['Kâr faktörü','pf',2],['En büyük düşüş $','maxdd',0],
   ['Eğitim $/gün','egitim_gun',1],['Test $/gün','test_gun',1],['Ort. süre dk','sure',0],['Aday→işlem gecikme dk','gec_dk',0],['Gecikmede kaçan hareket %','gec_pct',2],['Long / Call toplam $','call_net',0],['Short / Put toplam $','put_net',0]];
  let h=`<div class="iki"><div><h3>Ölçüler · çıkış aday çizgisinde vs radar çizgisinde</h3><table class="ht"><tr><th>Ölçü</th><th>Çıkış: aday</th><th>Çıkış: radar</th></tr>${satir.map(([a,k,n])=>`<tr><td class="sol">${a}</td><td>${f(m[k],n)}</td><td>${f(r[k],n)}</td></tr>`).join('')}</table></div>
   <div><h3>🧱 Katman katkısı</h3>${d.katman.length?`<table class="ht"><tr><th>Giriş</th><th>İşlem</th><th>$/gün</th><th>Test</th><th>Kazanma</th><th>Gecikme dk</th></tr>${d.katman.map(k=>`<tr><td class="sol">${k.ad}</td><td>${k.n??'-'}</td><td class="${rs(k.net_gun)}">${sg(k.net_gun)}</td><td>${sg(k.test_gun)}</td><td>${f(k.kazanma,0)}%</td><td>${f(k.gec_dk,0)}</td></tr>`).join('')}</table>`:'<div class="not">Tek katmanda yok.</div>'}
   <h3>🌦️ Piyasa rejimine göre</h3><table class="ht"><tr><th>Gün tipi</th><th>Gün</th><th>$/gün</th><th>Toplam</th></tr>${Object.entries(d.rejim).map(([a,b])=>`<tr><td>${a}</td><td>${b.gun}</td><td class="${rs(b.ort)}">${sg(b.ort)}</td><td>${sg(b.toplam,0)}</td></tr>`).join('')}</table>
   <h3>💸 Maliyet hassasiyeti ($/gün)</h3><table class="ht"><tr>${Object.keys(d.spread).map(k=>`<th>${k}</th>`).join('')}</tr><tr>${Object.values(d.spread).map(v=>`<td class="${rs(v)}">${sg(v)}</td>`).join('')}</tr></table>
   <h3>💵 Kasa testi (1000$, 10 günlük bloklar · perp: tam kasa · opsiyon: %20 risk)</h3><div>${(d.kasa||[]).map(x=>`<span class="${x>=1000?'yesil':'kirmizi'}">${x}$</span>`).join(' · ')}</div></div></div>
   <div id="de" class="panel" style="height:320px"></div>
   <h3>📈 Gün grafiği · çizgiler ve aynı anda opsiyon primi</h3><div class="secim">Gün <select id="dg">${Object.keys(d.grafik).sort().reverse().map(g=>`<option>${g}</option>`).join('')}</select>
   <span class="not">Kesikli = aday (çıkış) · düz = onay (giriş) · mavi long, mor short</span></div><div id="dgg" class="panel" style="height:700px"></div><div id="dl" class="liste" style="max-height:300px"></div>`;
  $('dd').innerHTML=h;
  Plotly.newPlot('de',[{x:d.egri.x,y:d.egri.y,mode:'lines',fill:'tozeroy',line:{color:'#1f3c88'}}],{margin:{t:30,l:55,r:10,b:40},title:{text:'Sermaye eğrisi · '+B(),font:{size:13}}},{responsive:true});
  const gc=()=>{const g=d.grafik[$('dg').value];if(!g)return;
   const tr=[{type:'candlestick',x:g.t,open:g.o,high:g.h,low:g.l,close:g.c,name:'Fiyat',increasing:{line:{color:'#26a69a'}},decreasing:{line:{color:'#ef5350'}}},
    {x:g.t,y:g.Ug,name:'Onay long',line:{color:'#2962ff',width:2,shape:'hv'}},{x:g.t,y:g.Ua,name:'Aday long',line:{color:'#2962ff',width:1.5,dash:'dash',shape:'hv'}},
    {x:g.t,y:g.Lg,name:'Onay short',line:{color:'#9c27b0',width:2,shape:'hv'}},{x:g.t,y:g.La,name:'Aday short',line:{color:'#9c27b0',width:1.5,dash:'dash',shape:'hv'}}];
   g.islem.forEach(k=>{const c=k.yon>0?'#0a8a3a':'#c62828';
    tr.push({x:[k.gx],y:[k.gf],mode:'markers',showlegend:false,marker:{size:13,color:c,symbol:k.yon>0?'triangle-up':'triangle-down',line:{width:1,color:'#000'}},hovertext:(k.yon>0?'CALL ':'PUT ')+k.kontrat,hoverinfo:'text'});
    tr.push({x:[k.cx],y:[k.cf],mode:'markers',showlegend:false,marker:{size:10,color:'#333',symbol:'x'},hovertext:k.sebep+' · net '+k.net+'$',hoverinfo:'text'});
    if(k.ox.length)tr.push({x:k.ox,y:k.oy,yaxis:'y2',mode:'lines+markers',showlegend:false,line:{color:c},marker:{size:4}});});
   Plotly.newPlot('dgg',tr,{margin:{t:30,l:60,r:10,b:40},xaxis:{rangeslider:{visible:false},type:'category',categoryorder:'array',categoryarray:g.t,anchor:'y2'},
    yaxis:{domain:[0.4,1],title:'Fiyat'},yaxis2:{domain:[0,0.34],title:'Prim $',anchor:'x'},legend:{orientation:'h',y:1.08}},{responsive:true});
   $('dl').innerHTML='<table class="ht"><tr><th>Yön</th><th>Kontrat</th><th>Giriş</th><th>Çıkış</th><th>Prim</th><th>Net $</th><th>Aday→giriş dk</th><th>Sebep</th></tr>'+
    g.islem.map(k=>`<tr><td>${k.yon>0?'🟢 CALL':'🔴 PUT'}</td><td>${k.kontrat}</td><td>${k.gx}</td><td>${k.cx}</td><td>${k.p0??'-'} → ${k.p1??'-'}</td><td class="${rs(k.net)}">${k.net??'-'}</td><td>${k.gec}</td><td>${k.sebep}</td></tr>`).join('')+'</table>';};
  $('dg').onchange=gc;gc();};
 $('dy').onchange=ciz;ciz();
}

function trendSayfa(){
 const s=S(),D=s.detay;
 $('icerik').innerHTML=`<h2>🌱 Yeni trend doğarken: MACD · ilk mumların eğimi · hacim · GEX</h2><div class="secim">Yöntem <select id="ty">${Object.keys(D).map(y=>`<option value="${y}" ${y==s.sampiyon?'selected':''}>${V.yontem_ad[y]} · ${tfAd(D[y].tf)}</option>`).join('')}</select></div><div id="td"></div>`;
 const ciz=()=>{const d=D[$('ty').value];
  let h=`<h3>📈 MACD ayarları · trendi onaylıyor mu? (histogram işlem yönünde ve artıyor)</h3><div class="iki"><table class="ht"><tr><th>Ayar</th><th>Onaylı</th><th>Onaysız</th><th>Fark $/işlem</th></tr>${d.macd.map(m=>`<tr><td>${m.ayar}</td><td class="sol">${ozetSatir(m.onay)}</td><td class="sol">${ozetSatir(m.ret)}</td><td class="${rs(m.fark)}"><b>${sg(m.fark)}</b></td></tr>`).join('')}</table><div id="tm" class="panel" style="height:300px;margin-top:0"></div></div>
   <h3>📐 Tünelden çıkan ilk k mum: eğim, hacim, işlem sayısı</h3><div class="secim">İlk <select id="tk"><option>2</option><option selected>3</option><option>4</option><option>5</option></select> mum
   <span class="not">Eğim = doğru eğimi / ATR (işlem yönünde) · Hacim ve işlem sayısı = son 20 mum ortalamasına oranı · Süre = çıkışa kadar mum · MFE = en fazla lehine hareket (ATR)</span></div><div id="te"></div>
   <h3>🧲 Yaklaşık GEX rejimi (hacim bazlı)</h3><table class="ht"><tr><th>Rejim</th><th>Sonuç</th></tr><tr><td>🔴 Negatif gamma (trend)</td><td class="sol">${ozetSatir(d.gex.negatif)}</td></tr><tr><td>🟢 Pozitif gamma (sıkışma)</td><td class="sol">${ozetSatir(d.gex.pozitif)}</td></tr></table>
   <div class="not">Alpaca geçmiş açık pozisyon (OI) vermediği için OI yerine gün içi opsiyon hacmi kullanıldı. Kesin GEX gerçek zamanlı botta hesaplanacak. ${d.gex.veri} işlemde hesaplanabildi.</div>`;
  $('td').innerHTML=h;
  Plotly.newPlot('tm',[{type:'bar',x:d.macd.map(m=>m.ayar),y:d.macd.map(m=>m.fark),marker:{color:d.macd.map(m=>(m.fark||0)>=0?'#1b8a3a':'#c62828')}}],{margin:{t:30,l:50,r:10,b:40},title:{text:'Onaylı − onaysız ($/işlem)',font:{size:13}}},{responsive:true});
  const eg=()=>{const T=d.egim[$('tk').value];$('te').innerHTML=`<table class="ht"><tr><th>Ölçü</th><th>Grup</th><th>Aralık</th><th>İşlem</th><th>Kazanma</th><th>$/işlem</th><th>Trend süresi (mum)</th><th>MFE (ATR)</th></tr>`+
   T.map(r=>`<tr><td>${r.olcu}</td><td>${r.grup}</td><td>${r.aralik||'-'}</td><td>${r.n}</td><td>${f(r.kazanma,0)}%</td><td class="${rs(r.ort)}">${sg(r.ort)}</td><td>${f(r.sure,1)}</td><td>${f(r.mfe,2)}</td></tr>`).join('')+'</table>';};
  $('tk').onchange=eg;eg();};
 $('ty').onchange=ciz;ciz();
}

function radarSayfa(){
 const R=S().radar;const ol=Object.keys(R.oran);
 let h=`<h2>🪡 Fitil ve doji radarı (eklenti)</h2><div class="not">Bağlam: ${R.baglam} · Çizgiye yakın ${R.n} mum incelendi · Değerler <b>bir önceki mumdan</b> ölçüldü.</div>
  <div class="kartlar">${ol.map(o=>`<div class="kart"><div class="b">${o} oranı</div><div class="d">%${R.oran[o]}</div></div>`).join('')}</div>
  <h3>Önceden görme gücü (0 = yazı tura, 100 = kusursuz)</h3><div id="rg" class="panel" style="height:420px"></div>
  <table class="ht"><tr><th>Değer</th>${ol.map(o=>`<th>${o}</th>`).join('')}<th>Yön</th></tr>${R.guc.map(g=>`<tr><td class="sol">${g.ozellik}</td>${ol.map(o=>`<td>${g[o]??'-'}</td>`).join('')}<td>${g['İkisinden biri_yon']||'-'}</td></tr>`).join('')}</table>
  <h3>Dilimlere göre olay olasılığı</h3><div class="secim">Değer <select id="rs">${Object.keys(R.dilim).map(k=>`<option>${k}</option>`).join('')}</select></div><div id="rd" class="panel" style="height:360px"></div>`;
 if(R.kural)h+=`<h3>🚦 Radar kuralı denemesi</h3><div class="yorum"><div>En güçlü değer <b>${R.kural.ozellik}</b>, riskli dilim ${R.kural.dilim}/5. Kazanan yöntemde bu dilimdeki girişler atlansaydı: ${R.kural.atlanan} işlem atlanır (bunların toplamı ${sg(R.kural.atlanan_net,0)}$), toplam net ${sg(R.kural.once,0)}$ → <b>${sg(R.kural.sonra,0)}$</b>.</div></div>`;
 $('icerik').innerHTML=h;
 Plotly.newPlot('rg',ol.map(o=>({type:'bar',orientation:'h',name:o,y:R.guc.map(g=>g.ozellik),x:R.guc.map(g=>g[o])})),{barmode:'group',margin:{t:20,l:190,r:10,b:40},yaxis:{autorange:'reversed'},legend:{orientation:'h'}},{responsive:true});
 const dc=()=>{const d=R.dilim[$('rs').value];const x=['1 (en düşük)','2','3','4','5 (en yüksek)'];
  Plotly.newPlot('rd',ol.map(o=>({x,y:d.olay[o],name:o,mode:'lines+markers'})),{margin:{t:20,l:50,r:10,b:60},yaxis:{title:'Olay olasılığı %'},xaxis:{title:'Dilim · sınırlar: '+d.sinirlar.join(' / ')}},{responsive:true});};
 $('rs').onchange=dc;dc();
}

function sozluk(){
 const T=[['Aday / Radar / Onay','Üç katman. Giriş için mum kapanışı üç katmanın da dışında olmalı. Çıkış aday (en dış) çizgisine değince.'],
  ['Yöntem 1 · 3 periyot','Üç farklı RSI periyodu (hızlı / orta / yavaş), hepsi 55/45 seviyesinde. '+V.P13.join(', ')+' periyotlarından 286 üçlü.'],
  ['Yöntem 2 · 3 seviye','Tek RSI periyodu, üç seviye çizgisi (ör. 52,5 / 55 / 60; short tarafı 47,5 / 45 / 40). Seviyeler: '+V.seviyeler.join(', ')],
  ['Yöntem 3 · Karma','Üç periyot, her katman farklı seviyede. Setler: '+V.karma.map(k=>k.join('/')).join(' · ')],
  ['Taze kırılım','Sinyal mumu giriş çizgisinin içinde açılmış olmalı. Gap ile dışarıda açılan mumda giriş yok.'],
  ['Kovalama sınırı','Kapanış giriş çizgisinden en fazla 0,5 ATR uzakta olmalı. Çok uzaktan geç girişi engeller.'],
  ['İlk mum','Günün ilk mumunda giriş yok (açılış ve premarket etkisi).'],
  ['Günlük ve 4 saat','Çizgiler o mumun başında bellidir. Giriş 30 dk kapanışlarıyla kontrol edilir (0DTE ile uyumlu).'],
  ['Dönen test','30 günde en iyi ayar seçilir, sonraki 10 günde denenir, pencere kaydırılır. Canlıya en yakın ve en dürüst test.'],
  ['En iyi %10 ortalaması','Bir yöntemin en iyi ayarlarının ortalaması. Tek şanslı ayarı değil, yöntemin genel gücünü gösterir.'],
  ['Katman katkısı','Sadece aday · aday+radar · üçü ile ayrı ayrı test. Fazla katman kâr mı katıyor, yoksa sadece geç mi giriyor?'],
  ['Gecikme','Aday çizgisi geçildiği andan işleme girilene kadar geçen süre ve fiyatın bu arada gittiği mesafe.'],
  ['Filtreler','A: fitil tamponu (0,15 ATR) · B: T-mum fitili çıkış yaptırmaz. Tüm yöntemlerde açık.'],
  ['MACD onayı','Giriş anında MACD histogramı işlem yönünde ve önceki muma göre artıyor.'],
  ['Eğim','İlk k mumun kapanışlarına çizilen doğrunun eğimi / ATR (işlem yönünde).'],
  ['MFE','İşlem boyunca lehine en fazla hareket (ATR).'],
  ['GEX (yaklaşık)','Gamma × gün içi opsiyon hacmi (call +, put −). Negatif = dealer trendi büyütür, pozitif = sıkıştırır.'],
  ['Önceden görme gücü','|AUC − 0,5| × 200. 0 = tahmin gücü yok, 100 = kusursuz.'],
  ['Perp','Sinyal yönünde SPY/QQQ long veya short. Pozisyon 1000$ (kaldıraçsız), giriş ve çıkışta %0,05 komisyon. Kaldıraç kullanırsan sonuç kaldıraç katı kadar büyür.'],['Opsiyon','Long sinyalde 0DTE ATM Call, short sinyalde Put alınır. Alış/satışta ±0,02$ + kontrat başı 0,05$ komisyon. 1 kontrat = 100 hisse.']];
 $('icerik').innerHTML=`<h2>📖 Sözlük</h2><table class="ht" style="max-width:1150px">${T.map(t=>`<tr><td class="sol"><b>${t[0]}</b></td><td class="sol">${t[1]}</td></tr>`).join('')}</table><p class="not">Geçmiş veride yapılan bir testtir, gelecekteki sonucu garanti etmez.</p>`;
}
bar();goster();
</script></body></html>
"""

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        yaz("\nHata olustu. Bu pencerenin ekran goruntusunu Claude'a gonder.")
    if os.name == "nt":
        input("\nKapatmak icin Enter...")
