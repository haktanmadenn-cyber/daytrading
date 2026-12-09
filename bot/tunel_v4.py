# -*- coding: utf-8 -*-
"""
RSI-ABAH TUNEL v4  -  HISSE + ETF  ·  KARTEZYEN YARIS (strateji x cikis x filtre x gun-stop x lot)
=================================================================================================
Asama 1 · Giris yarisi   : her sembolde Tek / Y1 / Y2 / Y3 yontemlerinin TUM ayarlari x TUM TF'ler (v3 cekirdegi)
Asama 2 · Kartezyen      : her yontemin en iyi adaylari x giris filtreleri x cikis kurallari x gun-stop x lot
Asama 3 · Detay          : her sembolun sampiyonu icin X/Y haritasi, 10 gunluk donemler, kacirilan sinyaller,
                           prim seviyesi, bilanco/haber gunu, testere & yatay radar teshisi, MACD/egim/GEX/rejim
Olculer : toplam · buyuk 2 islem haric · duzgunluk (R2) · max dusus · karli 10-gunluk donem · kazanma · saglam skor
Opsiyon : SPY/QQQ 0DTE ATM · hisse/ETF en yakin vade ATM (vade ve strike araligi otomatik bulunur)
Calistirmak icin: BASLAT_v4.bat   (tunel_v3.py ayni klasorde olmali; tunel_v31.py varsa saniye anatomisi de yapilir)
"""

# =====================================================================
#  AYARLAR
# =====================================================================
SEMBOLLER = ["QQQ", "SPY", "NVDA", "TSLA", "AAPL", "AMZN", "META", "MSFT", "GOOGL",
             "AMD", "PLTR", "COIN", "MSTR", "SNDK", "TSM", "UNG", "GLD", "SLV", "FCX"]
GUNLUK_VADE = ["SPY", "QQQ"]          # her gun vadesi olanlar (0DTE)
GUN_SAYISI = 90
ADAY_SAYISI = 3                       # kartezyene giden aday: her yontemden en iyi N
MIN_ISLEM = 15                        # bir ayarin/kombinasyonun sayilmasi icin en az islem
DONEM_GUN = 10                        # duzenlilik donemi (islem gunu)
LOT_HEDEF = 100                       # "prime gore lot": islem basina ~100$ prim
# Testere dedektoru (30 dk mumlarla, sadece YENI islemi durdurur)
ER_N, ER_ESIK = 8, 0.30
CHOP_N, CHOP_ESIK = 14, 61.8
ADX_N, ADX_ESIK = 14, 20
GECIS_N, GECIS_ESIK = 10, 4
# Gecmis yatay bolge radari
RADAR_TOL = [0.1, 0.2, 0.3]           # kutu kenarina eklenen sapma payi (ATR)
RADAR_GUN = [5, 10]                   # geriye bakis (gun)
# Bilanco / haber gunu: acilis boslugu ve ilk 30 dk hacmi
BOSLUK_ESIK = 3.0                     # % (ve sembolun normal boslugunun 3 kati)
HACIM_ESIK = 2.5                      # ilk 30 dk hacmi / medyan
# X/Y kaba izgara (kartezyen) ve tam izgara (sampiyon haritasi)
XY_KABA_X = [20, 30, 40, 50, 60, 70, 85, 100, 130, 160, 200]
XY_KABA_Y = [-20, 0, 20, 40, 60]
XY_TAM_X = list(range(5, 305, 5))
XY_TAM_Y = list(range(-50, 305, 5))
GERI_ESIK = 0.3                       # geri cekilme olayi esigi (ATR)
ANATOMI = True                        # saniye anatomisi (tunel_v31.py gerekir; ilk calismada uzun surer)
MAX_ANATOMI_ISLEM = 30
DEMO = False
# =====================================================================

import os, sys, json, math, time, pickle, webbrowser, warnings
warnings.filterwarnings("ignore")
from datetime import datetime, timedelta, timezone, date
KLASOR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KLASOR)
try:
    import numpy as np
    import pandas as pd
    import tunel_v3 as T
except ImportError as e:
    print("Eksik:", e, "- tunel_v3.py bu klasorde olmali, BASLAT_v4.bat ile calistir.")
    input("Enter...")
    sys.exit(1)
V31 = None
if ANATOMI:
    try:
        import tunel_v31 as V31
    except Exception:
        V31 = None

T.DEMO = DEMO
if V31 is not None:
    V31.DEMO = DEMO
T.MOD = "opsiyon"
T.MIN_ISLEM = MIN_ISLEM
RAPOR = os.path.join(KLASOR, "tunel_v4_raporu.html")
yaz = T.yaz
DK_NS = T.DK_NS
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
OPSMETA = {}      # (sym, gun_no) -> (vade, strikes ndarray)


def strat_ad(sym, y, cfg, tf):
    return f"{sym} {YK[y]} {'/'.join(f'{c:g}' for c in cfg)} · {tf}dk"


# ---------------------------------------------------------------------
#  OPSIYON: VADE + STRIKE ADIMI BULMA
# ---------------------------------------------------------------------
ADIMLAR = [0.5, 1, 2.5, 5, 10]


def occ(sym, vade, tip, k):
    return f"{sym}{vade:%y%m%d}{tip}{int(round(k * 1000)):08d}"


def bar_cek(adlar, gun, tf="1Min"):
    bas = datetime(gun.year, gun.month, gun.day, 12, 0, tzinfo=timezone.utc)
    bit = datetime(gun.year, gun.month, gun.day, 23, 0, tzinfo=timezone.utc)
    bit = min(bit, datetime.now(timezone.utc) - timedelta(minutes=16))  # ucretsiz plan: son 15 dk istenemez (OPRA hatasi)
    top = {}
    adlar = list(adlar)
    for i in range(0, len(adlar), 50):
        grup, token = adlar[i:i + 50], None
        while True:
            p = {"symbols": ",".join(grup), "timeframe": tf, "limit": 10000, "start": T.zs(bas), "end": T.zs(bit)}
            if token:
                p["page_token"] = token
            j = T.api_get("/v1beta1/options/bars", p)
            for a, l in (j.get("bars") or {}).items():
                top.setdefault(a, []).extend(l)
            token = j.get("next_page_token")
            if not token:
                break
    return top


def vade_ve_adim(sym, gun, S):
    adaylar = [gun + timedelta(days=k) for k in range(0, 11) if (gun + timedelta(days=k)).weekday() < 5][:7]
    ks = set()
    for a in ADIMLAR:
        f = math.floor(S / a) * a
        ks |= {round(f, 2), round(f + a, 2)}
    adlar = {occ(sym, v, "C", k): (v, k) for v in adaylar for k in ks}
    var = bar_cek(adlar, gun, "1Hour")
    bulunan = {}
    for a, l in var.items():
        if l and a in adlar:
            v, k = adlar[a]
            bulunan.setdefault(v, set()).add(k)
    if not bulunan:
        return None, None
    vade = min(bulunan)
    R = bulunan[vade]
    for a in ADIMLAR:
        f = round(math.floor(S / a) * a, 2)
        if f in R and round(f + a, 2) in R:
            return vade, a
    return vade, ADIMLAR[-1]


UYARI = {}


def ops_hisse(sym, gun, lo, hi, S):
    dosya = os.path.join(T.ONBELLEK, f"v4_ops_{sym}_{gun:%Y%m%d}.pkl")
    if os.path.exists(dosya):
        z = pickle.load(open(dosya, "rb"))
        if z.get("vade") is not None and any(len(v[0]) for v in z["depo"].values()):
            return z["vade"], z["adim"], z["depo"]
    vade, adim = vade_ve_adim(sym, gun, S)
    if vade is None:
        if not UYARI.get(sym):
            UYARI[sym] = True
            yaz(f"   {gun}: vade bulunamadi (ornek denenen kontrat: {occ(sym, gun + timedelta(days=(4 - gun.weekday()) % 7), 'C', round(S))})")
        return None, None, {}
    ks = np.round(np.arange(math.floor(lo / adim) * adim - 2 * adim, math.ceil(hi / adim) * adim + 2.01 * adim, adim), 2)
    adlar = {occ(sym, vade, t, k): (t, float(k)) for k in ks for t in "CP"}
    var = bar_cek(adlar, gun)
    depo = {}
    for a, key in adlar.items():
        l = var.get(a) or []
        if l:
            t = pd.to_datetime([b["t"] for b in l], utc=True).values.astype("datetime64[ns]").astype("int64")
            o = np.argsort(t)
            depo[key] = (t[o], np.array([b["c"] for b in l], float)[o], np.array([b.get("v", 0) for b in l], float)[o])
        else:
            depo[key] = (np.array([], "int64"), np.array([]), np.array([]))
    if any(len(v[0]) for v in depo.values()):
        pickle.dump({"vade": vade, "adim": adim, "depo": depo}, open(dosya, "wb"))
    return vade, adim, depo


# ---- DEMO ----
DEMO_FIYAT = {"QQQ": 520, "SPY": 600, "NVDA": 180, "TSLA": 350, "AAPL": 230, "AMZN": 220, "META": 700, "MSFT": 500,
              "GOOGL": 250, "AMD": 160, "PLTR": 150, "COIN": 300, "MSTR": 350, "SNDK": 60, "TSM": 240, "UNG": 15,
              "GLD": 330, "SLV": 35, "FCX": 45}


def demo_hisse4(sym, bas, bit):
    rnd = np.random.default_rng(abs(hash(sym)) % 9973)
    f = float(DEMO_FIYAT.get(sym, 100))
    sig = 0.0004 if sym in ("SPY", "QQQ", "GLD") else 0.0009
    par = []
    for g in pd.bdate_range(bas.date(), bit.date()):
        idx = pd.date_range(f"{g:%Y-%m-%d} 09:30", periods=390, freq="1min", tz=T.NY)
        trend = rnd.normal(0, sig * 0.15)
        r = rnd.normal(trend, sig, 390)
        c = f * np.exp(np.cumsum(r))
        bos = rnd.normal(0, 0.003) + (rnd.choice([0, 0.06, -0.06], p=[0.97, 0.015, 0.015]) if sym not in GUNLUK_VADE else 0)
        o = np.r_[f * (1 + bos), c[:-1]]
        c = c * (1 + bos)
        o[1:] = c[:-1]
        h = np.maximum(o, c) * (1 + np.abs(rnd.normal(0, sig / 2, 390)))
        l = np.minimum(o, c) * (1 - np.abs(rnd.normal(0, sig / 2, 390)))
        v = rnd.gamma(2, 50000, 390) * (1 + 5 * np.abs(r) / sig) * (4 if abs(bos) > 0.03 else 1)
        par.append(pd.DataFrame({"o": o, "h": h, "l": l, "c": c, "v": v, "n": v / 80, "vw": (h + l + c) / 3}, index=idx))
        f = c[-1]
    return pd.concat(par)


def demo_ops4(sym, gun, lo, hi, S):
    df = T.DEMO_HISSE[sym]
    g = df[df.index.date == gun]
    if sym in GUNLUK_VADE:
        vade, adim = gun, 1.0
    else:
        vade = gun + timedelta(days=(4 - gun.weekday()) % 7)
        adim = 0.5 if S < 30 else (1.0 if S < 250 else (2.5 if S < 600 else 5.0))
    t = g.index.tz_convert("UTC").tz_localize(None).values.astype("datetime64[ns]").astype("int64")
    kap = pd.Timestamp(f"{vade:%Y-%m-%d} 16:00", tz=T.NY)
    Tt = np.maximum((kap - g.index).total_seconds().values / 60, 1) / 525600
    iv = 0.2 if sym in ("SPY", "QQQ", "GLD") else 0.45
    rnd = np.random.default_rng(int(gun.strftime("%d")) + len(sym))
    ks = np.round(np.arange(math.floor(lo / adim) * adim - 2 * adim, math.ceil(hi / adim) * adim + 2.01 * adim, adim), 2)
    depo = {}
    for k in ks:
        for tip in "CP":
            f = [T.bs_fiyat(s, float(k), tt, iv, tip) for s, tt in zip(g["c"].values, Tt)]
            depo[(tip, float(k))] = (t, np.round(np.maximum(f, 0.01), 2), rnd.gamma(1.5, 200, len(t)))
    return vade, adim, depo


def opsiyon_gunleri(sym, D, agun):
    ops = {}
    for k, g in enumerate(agun):
        m = D.tarih == g
        lo, hi, S = float(D.l[m].min()), float(D.h[m].max()), float(D.o[m][0])
        gn = D.gun_no[g]
        try:
            if DEMO:
                vade, adim, depo = demo_ops4(sym, g, lo, hi, S)
            elif sym in GUNLUK_VADE:
                st = list(range(math.floor(lo) - 1, math.ceil(hi) + 2))
                depo = {(t, float(kk)): v for (t, kk), v in T.opsiyon_gun_cek(sym, g, st).items()}
                vade = g
            else:
                vade, adim, depo = ops_hisse(sym, g, lo, hi, S)
        except Exception as e:
            yaz(f"   {g}: opsiyon alinamadi ({e})")
            vade, depo = None, {}
        ops[gn] = depo
        ks = np.array(sorted({kk for (_, kk), v in depo.items() if len(v[0])}), float)
        OPSMETA[(sym, gn)] = (vade, ks)
        if (k + 1) % 10 == 0 or k + 1 == len(agun):
            yaz(f"   {k + 1}/{len(agun)} gun")
    return ops


# ---------------------------------------------------------------------
#  DEGERLENDIRME (T.degerlendir yerine: en yakin gercek strike)
# ---------------------------------------------------------------------
AKTIF_SYM = [None]


def degerlendir4(islem, D, ops, gun0, ngun, yarim_spread=T.YARIM_SPREAD, mod=None, kom=None):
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
    strike = np.full(len(a), np.nan)
    p0 = np.full(len(a), np.nan); p1 = np.full(len(a), np.nan)
    for i in range(len(a)):
        meta = OPSMETA.get((AKTIF_SYM[0], gun[i]))
        if meta is None or len(meta[1]) == 0:
            continue
        ks = meta[1]
        k = float(ks[np.argmin(np.abs(ks - gf[i]))])
        strike[i] = k
        seri = ops.get(gun[i], {}).get(("C" if yon[i] > 0 else "P", k))
        p0[i] = T.ops_fiyat(seri, t0[i]); p1[i] = T.ops_fiyat(seri, t1[i])
    gec = ~np.isnan(p0) & ~np.isnan(p1) & (p0 > 0)
    mal = yarim_spread + T.KAYMA
    net = np.where(gec, (np.maximum(p1 - mal, 0) - (p0 + mal)) * 100 - 2 * T.KOMISYON, 0.0)
    gi = gun - gun0
    gn = np.bincount(gi, weights=net, minlength=ngun)[:ngun]
    gs = np.bincount(gi[gec], minlength=ngun)[:ngun]
    return dict(yon=yon, gi=a[:, 1].astype(int), ci=a[:, 2].astype(int), gdk=gdk, cdk=cdk, gun=gun, gf=gf, cf=cf,
                gun_sonu=a[:, 7].astype(bool), gec_dk=a[:, 8], gec_pct=a[:, 9], p0=p0, p1=p1,
                strike=np.where(np.isnan(strike), 0, strike), net=np.where(gec, net, np.nan), gecerli=gec,
                sure=(t1 - t0) / 60e9, gn=gn, gs=gs, hisse=yon * (cf / gf - 1) * 100)


def gex4(X, D, ops):
    out = np.full(len(X["yon"]), np.nan)
    for t in range(len(X["yon"])):
        gun = X["gun"][t]
        zincir = ops.get(gun, {})
        meta = OPSMETA.get((AKTIF_SYM[0], gun))
        if not zincir or meta is None or meta[0] is None or len(meta[1]) == 0:
            continue
        t0 = D.t[X["gdk"][t]]; S = D.c[X["gdk"][t]]
        kap = pd.Timestamp(f"{meta[0]:%Y-%m-%d} 16:00", tz=T.NY).tz_convert("UTC").value
        Tt = max((kap - t0) / DK_NS, 1) / 525600
        atm = float(meta[1][np.argmin(np.abs(meta[1] - S))])
        s = zincir.get(("C", atm))
        iv = None
        if s is not None:
            p = T.ops_fiyat(s, t0)
            if not np.isnan(p):
                iv = T.iv_bul(p, S, atm, Tt, "C")
        if not iv:
            continue
        top = 0.0
        for (tip, K), seri in zincir.items():
            if len(seri[0]) == 0:
                continue
            hac = seri[2][seri[0] <= t0].sum()
            if hac > 0:
                gm = T.bs_gamma(S, K, Tt, iv) * hac * 100 * S * S * 0.01
                top += gm if tip == "C" else -gm
        out[t] = top
    return out


T.degerlendir = degerlendir4
T.gex_yaklasik = gex4


# ---------------------------------------------------------------------
#  SIMULASYON (T.simule + giris kapisi + kacirilan sinyal kaydi)
# ---------------------------------------------------------------------
def simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=None, log=None, acik=None):
    o, h, l, c = A.L["o"], A.L["h"], A.L["l"], A.L["c"]
    s_, e_ = A.L["s"], A.L["e"]
    son_mum, ilk, son_dk, atr = A.L["son_mum"], A.L["ilk"], A.L["son_dk"], A.L["atr"]
    Ug, Lg, Uc, Lc, Ua, La = (x.tolist() for x in (Ug, Lg, Uc, Lc, Ua, La))
    if isinstance(kapali, tuple):               # (long kapali, short kapali)
        kapL, kapS = kapali[0].tolist(), kapali[1].tolist()
    elif kapali is not None:
        kapL = kapS = kapali.tolist()
    else:
        kapL = kapS = None
    Dt, Do, Dh, Dl = D.t, D.o, D.h, D.l
    TAMPON, TMUM, KOV, SON = T.TAMPON, T.TMUM, T.KOVALAMA, T.SON_GIRIS
    out = []
    poz = 0
    gi = gdk = 0
    gf = gdel = gpct = 0.0
    ls = ss = -1
    lsc = ssc = 0.0
    onceki_ham = 0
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
            onceki_ham = 0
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
        ham = 1 if ci > Ug[i] + tp else (-1 if ci < Lg[i] - tp else 0)
        yeni = ham != 0 and ham != onceki_ham
        onceki_ham = ham
        if log is not None and not yeni:
            ham = 0
        if poz:
            if log is not None and ham:
                log.append((i, ham, "zaten pozisyonda"))
            continue
        if son_mum[i] or ilk[i] or son_dk[i] > SON:
            if log is not None and ham:
                log.append((i, ham, "ilk mum" if ilk[i] else ("son mum" if son_mum[i] else "son giriş saati")))
            continue
        kL = kapL is not None and kapL[i]
        kS = kapS is not None and kapS[i]
        if kL and kS:
            if log is not None and ham:
                log.append((i, ham, "filtre (yatay)"))
            continue
        g = Ug[i]
        if not kL and ci > g + tp and o[i] <= g and ci - g <= KOV * at:
            poz = 1
            gdel = (Dt[e_[i]] - Dt[e_[ls]]) / DK_NS if ls >= 0 else 0.0
            gpct = (ci / lsc - 1) * 100 if ls >= 0 else 0.0
        else:
            g = Lg[i]
            if not kS and ci < g - tp and o[i] >= g and g - ci <= KOV * at:
                poz = -1
                gdel = (Dt[e_[i]] - Dt[e_[ss]]) / DK_NS if ss >= 0 else 0.0
                gpct = (1 - ci / ssc) * 100 if ss >= 0 else 0.0
        if poz:
            gi, gdk, gf = i, e_[i], ci
        elif log is not None and ham and ((ham > 0 and kL) or (ham < 0 and kS)):
            log.append((i, ham, "filtre (VWAP)"))
        elif log is not None and ham:
            g = Ug[i] if ham > 0 else Lg[i]
            taze = (o[i] <= g) if ham > 0 else (o[i] >= g)
            log.append((i, ham, "kovalama (çizgiden uzak)" if taze else "taze kırılım değil"))
    if acik is not None and poz:
        acik.append((poz, gi, gdk, gf))
    return out


# ---------------------------------------------------------------------
#  TESTERE DEDEKTORU + GECMIS YATAY RADAR + BILANCO GUNU
# ---------------------------------------------------------------------
def adx(h, l, c, n):
    up, dn = np.r_[0, np.diff(h)], -np.r_[0, np.diff(l)]
    pdm = np.where((up > dn) & (up > 0), up, 0.0); mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    rm = lambda x: pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().values
    atr = rm(tr)
    pdi, mdi = 100 * rm(pdm) / np.maximum(atr, 1e-9), 100 * rm(mdm) / np.maximum(atr, 1e-9)
    dx = 100 * abs(pdi - mdi) / np.maximum(pdi + mdi, 1e-9)
    return rm(dx)


def deger_alani(D, gid):
    m = D.gun == gid
    p, v = D.c[m], D.v[m]
    if len(p) < 10 or v.sum() <= 0:
        return None
    bins = np.linspace(p.min(), p.max() + 1e-9, 31)
    hv, _ = np.histogram(p, bins, weights=v)
    poc = int(np.argmax(hv)); a = b = poc; top = hv[poc]
    while top < 0.7 * hv.sum():
        sol = hv[a - 1] if a > 0 else -1; sag = hv[b + 1] if b < len(hv) - 1 else -1
        if sag >= sol:
            b += 1; top += sag
        else:
            a -= 1; top += sol
    return bins[a], bins[b + 1]


def rejim_hesapla(D, M30, gun0):
    """30 dk mum bazli: oy sayisi, testere durumu (K=2,3), yatay kutular, bilanco gunu."""
    c, h, l, v, gun = M30.c, M30.h, M30.l, M30.v, M30.gun
    N = len(c)
    d = np.abs(np.diff(c, prepend=c[0]))
    er = np.abs(c - np.r_[np.full(ER_N, np.nan), c[:-ER_N]]) / pd.Series(d).rolling(ER_N).sum().values
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    chop = 100 * np.log10(pd.Series(tr).rolling(CHOP_N).sum().values /
                          np.maximum(pd.Series(h).rolling(CHOP_N).max().values - pd.Series(l).rolling(CHOP_N).min().values, 1e-9)) / np.log10(CHOP_N)
    ax = adx(h, l, c, ADX_N)
    e20 = pd.Series(c).ewm(span=20, adjust=False).mean().values
    sg = np.sign(c - e20)
    gec = pd.Series(np.r_[0, (sg[1:] != sg[:-1]).astype(float)]).rolling(GECIS_N).sum().values
    # ilk saat (IB) ve dunun deger alani
    ib = np.zeros(N, bool); va_ic = np.zeros(N, bool)
    va = {}
    for gid in sorted(set(gun.tolist())):
        idx = np.flatnonzero(gun == gid)
        va[gid] = deger_alani(D, gid)
        if len(idx) >= 3:
            ibh, ibl = h[idx[:2]].max(), l[idx[:2]].min()
            hm, lm = np.maximum.accumulate(h[idx]), np.minimum.accumulate(l[idx])
            for k in range(2, len(idx)):
                ib[idx[k]] = hm[k] <= ibh and lm[k] >= ibl
        onceki = va.get(gid - 1)
        if onceki:
            va_ic[idx] = (c[idx] >= onceki[0]) & (c[idx] <= onceki[1])
    oy = (np.nan_to_num(er, nan=1) < ER_ESIK).astype(int) + (np.nan_to_num(chop) > CHOP_ESIK) + (ax < ADX_ESIK) + \
         (np.nan_to_num(gec) >= GECIS_ESIK) + ib + va_ic
    v20 = pd.Series(v).rolling(20, min_periods=5).mean().shift(1).values

    def durum(K):
        st = np.zeros(N, bool); kutu = []
        yatay, ard, bh, bl, bas = False, 0, 0, 0, 0
        for i in range(N):
            if M30.ilk[i]:
                if yatay:
                    kutu.append((gun[i - 1], bas, i - 1, bl, bh))
                yatay, ard = False, 0
            if yatay:
                kop = (c[i] > bh or c[i] < bl) and v[i] > 1.2 * np.nan_to_num(v20[i], nan=v[i])
                if kop or oy[i] < K - 1:
                    kutu.append((gun[i], bas, i, bl, bh)); yatay, ard = False, 0
                else:
                    bh, bl = max(bh, h[i]), min(bl, l[i])
            else:
                ard = ard + 1 if oy[i] >= K else 0
                if ard >= 2:
                    yatay, bas = True, i
                    j0 = max(i - 5, 0)
                    while gun[j0] != gun[i]:
                        j0 += 1
                    bh, bl = h[j0:i + 1].max(), l[j0:i + 1].min()
            st[i] = yatay
        if yatay:
            kutu.append((gun[N - 1], bas, N - 1, bl, bh))
        return st, kutu
    st2, kutu2 = durum(2)
    st3, _ = durum(3)
    # kutular: testere kutulari + gunluk deger alanlari (gun sonunda olusur)
    kutular = [(g, M30.e[j1], lo, hi) for g, j0, j1, lo, hi in kutu2]
    for gid, x in va.items():
        if x:
            son = np.flatnonzero(gun == gid)[-1]
            kutular.append((gid, M30.e[son], x[0], x[1]))
    # bilanco / haber gunu
    gunler = sorted(set(D.gun.tolist()))
    bosluk = {}
    for gid in gunler:
        if gid - 1 in D.gun_kap:
            bosluk[gid] = abs(D.gun_acilis[gid] / D.gun_kap[gid - 1] - 1) * 100
    med_b = np.median(list(bosluk.values())) if bosluk else 0
    ilk30 = {gid: D.v[(D.gun == gid)][:30].sum() for gid in gunler}
    med_v = np.median(list(ilk30.values())) if ilk30 else 1
    bilanco = {gid for gid in gunler if bosluk.get(gid, 0) >= max(BOSLUK_ESIK, 3 * med_b) and ilk30[gid] >= HACIM_ESIK * med_v}
    return {"oy": oy, "st2": st2, "st3": st3, "kutular": kutular, "bilanco": bilanco, "n_kutu": len(kutu2)}


def dakika_kapilari(D, M30, R):
    """Dakika bazli kapali dizileri: filtre adi -> bool[dakika]"""
    nD = len(D.c)
    j = np.searchsorted(M30.e, np.arange(nD), side="right") - 1
    ok = j >= 0
    jj = np.maximum(j, 0)
    K = {"Yok": np.zeros(nD, bool),
         "Testere (2 oy)": ok & R["st2"][jj],
         "Testere (3 oy)": ok & R["st3"][jj]}
    atr = M30.atr[jj]
    kutu = R["kutular"]
    kg = np.array([k[0] for k in kutu]) if kutu else np.array([])
    ke = np.array([k[1] for k in kutu]) if kutu else np.array([])
    klo = np.array([k[2] for k in kutu]) if kutu else np.array([])
    khi = np.array([k[3] for k in kutu]) if kutu else np.array([])
    for gun_ in RADAR_GUN:
        for tol in RADAR_TOL:
            if gun_ != RADAR_GUN[0] and tol != 0.2:
                continue
            ic = np.zeros(nD, bool)
            for b in range(len(kutu)):
                m = (D.gun >= kg[b]) & (D.gun <= kg[b] + gun_) & (np.arange(nD) > ke[b])
                if not m.any():
                    continue
                t = tol * np.nan_to_num(atr, nan=0)
                ic |= m & (D.c >= klo[b] - t) & (D.c <= khi[b] + t)
            K[f"Yatay radar ±{tol} ATR · {gun_} gün"] = ic
    K["Testere (2) + radar ±0.2 · 5 gün"] = K["Testere (2 oy)"] | K.get(f"Yatay radar ±0.2 ATR · {RADAR_GUN[0]} gün", np.zeros(nD, bool))
    return K


FILTRELER_GUN = ["Bilanço/haber günü hariç"]


# ---------------------------------------------------------------------
#  CIKIS KURALLARI (dakikalik gercek prim yolu)
# ---------------------------------------------------------------------
def cikis_listesi():
    L = ["Temel (aday çizgisi)", "Erken çıkış (zayıf 2. mum)", "Yarı kâr %50", "İz süren %25", "İz süren %40",
         "İlk geri çekilmede çık", "Geri çekilme kuralı (hacimli)", "Erken çıkış + iz süren %25"]
    XY = []
    for x in XY_KABA_X:
        for y in XY_KABA_Y:
            if y < x:
                L.append(f"%{x} görünce stop %{y}"); XY.append((x / 100, y / 100))
        L.append(f"%{x}'te kâr al"); XY.append((x / 100, x / 100))
    return L, XY


CIKIS, XY_KABA = cikis_listesi()
NB = 8   # XY'den onceki kural sayisi


def net_v(p0, p1):
    return (np.maximum(p1 - T.MALIYET, 0) - (p0 + T.MALIYET)) * 100 - 2 * T.KOMISYON


def islem_yolu4(X, i, D, ops):
    g, gun = X["gdk"][i], X["gun"][i]
    son = g
    while son + 1 < len(D.c) and D.gun[son + 1] == gun:
        son += 1
    dk = np.arange(g, son + 1)
    seri = ops.get(gun, {}).get(("C" if X["yon"][i] > 0 else "P", float(X["strike"][i])))
    prim = np.array([T.ops_fiyat(seri, D.t[j], 5) for j in dk])
    prim = pd.Series(prim).ffill().values
    return dk, prim


def xy_sonuc(p0, yol, temel, xy):
    R = np.full(len(xy), temel, float)
    if len(yol) == 0:
        return R
    tepe = np.maximum.accumulate(yol)
    for n_, (x, y) in enumerate(xy):
        sev = p0 * (1 + x)
        k1 = int(np.searchsorted(tepe, sev, side="left"))
        if k1 >= len(yol):
            continue
        if abs(x - y) < 1e-9:
            R[n_] = net_v(p0, sev); continue
        sonra = yol[k1:]
        st = p0 * (1 + y)
        k2 = np.flatnonzero(sonra <= st)
        if len(k2):
            R[n_] = net_v(p0, sonra[k2[0]])
    return R


def cikis_matrisi(X, i, D, A, ops):
    """Bir islem icin tum cikis kurallarinin sonucu + yol (detay icin)."""
    dk, prim = islem_yolu4(X, i, D, ops)
    p0, yon = float(X["p0"][i]), int(X["yon"][i])
    temel = float(X["net"][i])
    son = int(X["cdk"][i] - X["gdk"][i])
    out = np.full(len(CIKIS), temel)
    if son >= len(dk) or p0 <= 0:
        return out, None
    yol = prim[:son + 1].copy()
    yol[np.isnan(yol)] = p0
    atr = A.atr[X["gi"][i]]

    def iz(x):
        zirve = p0
        for k in range(len(yol)):
            zirve = max(zirve, yol[k])
            if zirve >= p0 * 1.2 and yol[k] <= zirve * (1 - x):
                return net_v(p0, yol[k]), k
        return temel, len(yol)
    # erken cikis
    gi = X["gi"][i]
    erken = None
    if gi + 1 < A.N and A.gun[gi + 1] == A.gun[gi] and X["ci"][i] > gi + 1:
        if yon * (A.c[gi + 1] - A.c[gi]) < 0:
            k = A.e[gi + 1] - X["gdk"][i]
            if 0 <= k < len(yol):
                erken = (net_v(p0, yol[k]), k)
    out[1] = erken[0] if erken else temel
    h50 = np.flatnonzero(yol >= p0 * 1.5)
    out[2] = 0.5 * net_v(p0, yol[h50[0]]) + 0.5 * temel if len(h50) else temel
    i25, i40 = iz(0.25), iz(0.40)
    out[3], out[4] = i25[0], i40[0]
    # geri cekilme
    o_an = geri = None
    if atr and not np.isnan(atr):
        hc = D.c[dk[:son + 1]]
        fav = yon * (hc - X["gf"][i]) / atr
        zirve, zk = 0.0, 0
        for k in range(1, len(fav)):
            if fav[k] > zirve:
                zirve, zk = fav[k], k
            if zirve >= GERI_ESIK and zirve - fav[k] >= GERI_ESIK:
                o_an = (net_v(p0, yol[k]), k)
                j0, jz, jk = dk[0], dk[zk], dk[k]
                tr_v = D.v[j0:jz + 1].mean(); gr_v = D.v[jz:jk + 1].mean()
                s5 = hc[max(0, k - 4):k + 1]
                eg = yon * np.polyfit(np.arange(len(s5)), s5, 1)[0] / atr if len(s5) >= 2 else 0
                if gr_v / max(tr_v, 1e-9) > 1.0 and eg < 0:
                    geri = o_an
                break
    out[5] = o_an[0] if o_an else temel
    out[6] = geri[0] if geri else temel
    sec = erken if erken and erken[1] <= i25[1] else (i25 if i25[1] < len(yol) else erken)
    out[7] = sec[0] if sec else temel
    out[NB:] = xy_sonuc(p0, yol, temel, XY_KABA)
    return out, yol


# ---------------------------------------------------------------------
#  OLCULER (kolon bazli, vektorel)
# ---------------------------------------------------------------------
def olcu_matris(R, W, gunidx, ngun, test0):
    """R,W: [n, C] (sonuc, dahil mi). gunidx: [n] islem gunu (0..ngun-1)."""
    Rw = np.where(W, R, 0.0)
    n = W.sum(0)
    top = Rw.sum(0)
    srt = np.sort(np.where(W, R, -1e9), 0)
    t2 = np.where(srt[-2:] > -1e8, srt[-2:], 0).sum(0)
    top2siz = top - t2
    G = np.zeros((ngun, R.shape[1]))
    np.add.at(G, gunidx, Rw)
    eg = np.cumsum(G, 0)
    zirve = np.maximum.accumulate(np.vstack([np.zeros((1, R.shape[1])), np.cumsum(Rw, 0)]), 0)
    maxdd = (zirve - np.vstack([np.zeros((1, R.shape[1])), np.cumsum(Rw, 0)])).max(0)
    t = np.arange(ngun, dtype=float)[:, None]
    tm, em = t.mean(), eg.mean(0)
    cov = ((t - tm) * (eg - em)).sum(0)
    ve = ((eg - em) ** 2).sum(0)
    r2 = np.where(ve > 0, cov ** 2 / (((t - tm) ** 2).sum() * ve + 1e-12), 0) * np.sign(cov) * 100
    nd = (ngun + DONEM_GUN - 1) // DONEM_GUN
    P = np.add.reduceat(G, np.arange(0, ngun, DONEM_GUN), 0)[:nd]
    donem = (P > 0).mean(0) * 100
    kaz = np.where(n > 0, ((R > 0) & W).sum(0) / np.maximum(n, 1) * 100, 0)
    eg_g = G[:test0].sum(0) / max(test0, 1); ts_g = G[test0:].sum(0) / max(ngun - test0, 1)
    return {"n": n, "toplam": top, "top2siz": top2siz, "r2": r2, "maxdd": maxdd, "donem": donem, "kazanma": kaz,
            "egitim": eg_g, "test": ts_g, "saglam": np.minimum(eg_g, ts_g), "donem_seri": P}


def gun_stop(R, gunidx):
    """Gunun ilk kaybinda dur: [n, C] dahil maskesi."""
    W = np.ones(R.shape, bool)
    dur = np.zeros(R.shape[1], bool)
    onceki = None
    for k in range(R.shape[0]):
        if gunidx[k] != onceki:
            dur[:] = False; onceki = gunidx[k]
        W[k] = ~dur
        dur |= (R[k] <= 0) & W[k]
    return W


# ---------------------------------------------------------------------
#  ASAMA 1: GIRIS YARISI
# ---------------------------------------------------------------------
def giris_yarisi(sym, D, ops, gun0, ngun, test0):
    CFG = T.cfg_listesi()
    M30 = T.Mumlar(D, 30)
    yapi, sonuc, GN, GS = {}, [], [], []
    bas = time.time()
    for tf in T.TF_LISTESI:
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30)
        C = T.Cizgiler(M, A)
        yapi[tf] = (M, A, C)
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        for y, cfg in CFG:
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, y, cfg)
            X = degerlendir4(simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0), D, ops, gun0, ngun)
            mm = T.metrik(X, ngun, test0)
            if mm is None:
                continue
            sonuc.append((y, cfg, tf, mm)); GN.append(X["gn"].astype(np.float32)); GS.append(X["gs"].astype(np.int16))
        yaz(f"   {tf:>3} dk tamam ({time.time() - bas:.0f} sn)")
    return M30, yapi, sonuc, np.array(GN), np.array(GS)


def yontem_ozeti(sonuc, GN, GS, ngun):
    y_d = np.array([s[0] for s in sonuc]); n_d = np.array([s[3]["n"] for s in sonuc])
    ng = np.array([s[3]["net_gun"] for s in sonuc]); eg = np.array([s[3]["egitim_gun"] for s in sonuc])
    ts = np.array([s[3]["test_gun"] for s in sonuc])
    yeter = n_d >= MIN_ISLEM
    skor = np.where(yeter, np.minimum(eg, ts), -1e18)
    kars, adaylar = [], []
    for y in T.YONTEM_AD:
        idx = np.flatnonzero((y_d == y) & yeter)
        if not len(idx):
            continue
        ust = np.sort(ng[idx])[::-1]
        k10 = max(1, len(ust) // 10)
        oos = np.zeros(ngun); secim = []
        for st in range(T.WF_EGITIM, ngun, T.WF_TEST):
            tr = slice(st - T.WF_EGITIM, st); te = slice(st, min(st + T.WF_TEST, ngun))
            say = GS[idx][:, tr].sum(1)
            ok = say >= max(3, MIN_ISLEM * T.WF_EGITIM // ngun)
            if not ok.any():
                continue
            j = idx[np.flatnonzero(ok)[np.argmax(GN[idx][:, tr].sum(1)[ok])]]
            oos[te] = GN[j, te]; secim.append(f"{sonuc[j][2]}dk {T.cfg_ad(y, sonuc[j][1])}")
        sira = idx[np.argsort(skor[idx])[::-1]]
        adaylar += [int(j) for j in sira[:ADAY_SAYISI]]
        en = sira[0]
        kars.append({"yontem": y, "ad": T.YONTEM_AD[y], "deneme": int(len(idx)), "karli_pct": round(float(100 * np.mean(ng[idx] > 0)), 1),
                     "en_iyi": f"{sonuc[en][2]} dk · {T.cfg_ad(y, sonuc[en][1])}", "en_iyi_net": round(float(ng[en]), 1),
                     "en_iyi_test": round(float(ts[en]), 1), "ust10": round(float(ust[:k10].mean()), 1),
                     "medyan": round(float(np.median(ng[idx])), 1),
                     "wf_gun": round(float(oos[T.WF_EGITIM:].sum() / max(ngun - T.WF_EGITIM, 1)), 1), "wf_secim": secim[-4:],
                     "ilk10": [{"ad": f"{sonuc[j][2]} dk · {T.cfg_ad(y, sonuc[j][1])}", "net": round(float(ng[j]), 1),
                                "test": round(float(ts[j]), 1), "n": int(n_d[j])} for j in sira[:10]]})
    return kars, adaylar


# ---------------------------------------------------------------------
#  ASAMA 2: KARTEZYEN
# ---------------------------------------------------------------------
def kartezyen(sym, D, ops, gun0, ngun, test0, M30, yapi, sonuc, adaylar, KAP, Rj):
    satirlar = []          # her kombinasyon bir satir (liste)
    on_bellek = {}         # (aday, gdk, yon, cdk) -> cikis vektoru
    paket = {}             # (aday, filtre) -> (X, Rmat, gunidx)
    filtreler = list(KAP.keys()) + FILTRELER_GUN
    for a_i, j in enumerate(adaylar):
        y, cfg, tf, _ = sonuc[j]
        M, A, C = yapi[tf]
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, y, cfg)
        for f in filtreler:
            if f in KAP:
                X = degerlendir4(simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=KAP[f][A.e]), D, ops, gun0, ngun)
            else:
                X = paket.get((a_i, "Yok"), (None,))[0]
            if X is None or X["gecerli"].sum() == 0:
                continue
            g = np.flatnonzero(X["gecerli"])
            if f == "Bilanço/haber günü hariç":
                g = np.array([k for k in g if X["gun"][k] not in Rj["bilanco"]], int)
            if len(g) == 0:
                continue
            Rm = np.zeros((len(g), len(CIKIS)))
            for r, k in enumerate(g):
                anahtar = (a_i, int(X["gdk"][k]), int(X["yon"][k]), int(X["cdk"][k]))
                if anahtar not in on_bellek:
                    on_bellek[anahtar] = cikis_matrisi(X, k, D, A, ops)[0]
                Rm[r] = on_bellek[anahtar]
            gunidx = X["gun"][g] - gun0
            paket[(a_i, f)] = (X, Rm, gunidx, g)
            lot = (LOT_HEDEF / (X["p0"][g] * 100))[:, None]
            for ds in (False, True):
                W = gun_stop(Rm, gunidx) if ds else np.ones(Rm.shape, bool)
                for lt in (False, True):
                    O = olcu_matris(Rm * lot if lt else Rm, W, gunidx, ngun, test0)
                    for c_ in range(len(CIKIS)):
                        satirlar.append([sym, y, T.cfg_ad(y, cfg), tf, f, CIKIS[c_], ds, lt, a_i, c_] +
                                        [float(O[k][c_]) for k in ("n", "toplam", "top2siz", "r2", "maxdd", "donem", "kazanma", "egitim", "test", "saglam")])
    return satirlar, paket


KOL = ["sym", "yontem", "ayar", "tf", "filtre", "cikis", "gunstop", "lot", "aday", "ci",
       "n", "toplam", "top2siz", "r2", "maxdd", "donem", "kazanma", "egitim", "test", "saglam"]


def dengeli(df):
    ok = (df["n"] >= MIN_ISLEM)
    r = lambda s, asc=True: s.rank(pct=True, ascending=asc)
    sk = (r(df["top2siz"]) + r(df["r2"]) + r(df["donem"]) + r(df["saglam"]) + r(df["maxdd"], False)) / 5
    return np.where(ok, sk * 100, -1)


# ---------------------------------------------------------------------
#  ASAMA 3: SAMPIYON DETAYI
# ---------------------------------------------------------------------
def sampiyon_detay(sym, D, ops, gun0, ngun, test0, M30, yapi, sonuc, adaylar, KAP, Rj, paket, sat):
    a_i, f, c_, ds, lt = int(sat["aday"]), sat["filtre"], int(sat["ci"]), bool(sat["gunstop"]), bool(sat["lot"])
    j = adaylar[a_i]
    y, cfg, tf, _ = sonuc[j]
    M, A, C = yapi[tf]
    X, Rm, gunidx, g = paket[(a_i, f)]
    lot = (LOT_HEDEF / (X["p0"][g] * 100)) if lt else np.ones(len(g))
    W = gun_stop(Rm, gunidx)[:, c_] if ds else np.ones(len(g), bool)
    sec = np.where(W, Rm[:, c_] * lot, 0.0)
    tem = Rm[:, 0]
    gunler = [str(D.gun_ad[gun0 + k]) for k in range(ngun)]
    zaman = [str(pd.Timestamp(D.t[X["gdk"][k]], tz="UTC").tz_convert(T.NY))[:16] for k in g]
    r = {"ad": strat_ad(sym, y, cfg, tf), "filtre": f, "cikis": CIKIS[c_], "gunstop": ds, "lot": lt,
         "egri": {"x": zaman, "temel": np.round(np.cumsum(tem), 1).tolist(), "secili": np.round(np.cumsum(sec), 1).tolist()}}
    nd = (ngun + DONEM_GUN - 1) // DONEM_GUN
    pt = np.zeros(nd); ps = np.zeros(nd)
    np.add.at(pt, gunidx // DONEM_GUN, tem); np.add.at(ps, gunidx // DONEM_GUN, sec)
    r["donem"] = {"ad": [f"{gunler[k][5:]} → {gunler[min(k + DONEM_GUN, ngun) - 1][5:]}" for k in range(0, ngun, DONEM_GUN)],
                  "temel": np.round(pt, 0).tolist(), "secili": np.round(ps, 0).tolist()}
    # X/Y tam harita (filtre dahil, gun-stop/lot olmadan)
    xy = [(x / 100, yy / 100) for x in XY_TAM_X for yy in XY_TAM_Y if yy <= x]
    Rxy = np.zeros((len(g), len(xy)))
    for r_, k in enumerate(g):
        _, yol = cikis_matrisi(X, k, D, A, ops)
        Rxy[r_] = xy_sonuc(float(X["p0"][k]), yol, float(X["net"][k]), xy) if yol is not None else float(X["net"][k])
    O = olcu_matris(Rxy, np.ones(Rxy.shape, bool), gunidx, ngun, test0)
    harita = {}
    for m in ("toplam", "top2siz", "r2", "donem", "maxdd"):
        H = [[None] * len(XY_TAM_Y) for _ in XY_TAM_X]
        for n_, (x, yy) in enumerate(xy):
            H[XY_TAM_X.index(round(x * 100))][XY_TAM_Y.index(round(yy * 100))] = round(float(O[m][n_]), 1)
        harita[m] = H
    O0 = olcu_matris(tem[:, None], np.ones((len(g), 1), bool), gunidx, ngun, test0)
    r["xy"] = {"X": XY_TAM_X, "Y": XY_TAM_Y, "harita": harita, "temel": {m: round(float(O0[m][0]), 1) for m in harita}}
    # prim seviyesi (prim / hisse fiyati) tertilleri
    rel = X["p0"][g] / X["gf"][g] * 100
    q = np.nanquantile(rel, [1 / 3, 2 / 3]) if len(rel) >= 6 else [np.inf, np.inf]
    b = np.digitize(rel, q)
    r["prim"] = [{"grup": ad, "aralik": f"%{rel[b == k].min():.2f}–{rel[b == k].max():.2f}" if (b == k).any() else "—",
                  "n": int((b == k).sum()), "temel": round(float(tem[b == k].sum()), 0), "secili": round(float(sec[b == k].sum()), 0),
                  "kazanma": round(float(100 * np.mean(tem[b == k] > 0)), 0) if (b == k).any() else None}
                 for k, ad in enumerate(("ucuz", "orta", "pahalı"))]
    # bilanco/haber gunu dahil-haric
    bm = np.array([X["gun"][k] in Rj["bilanco"] for k in g])
    r["bilanco"] = {"gun_sayisi": len([gg for gg in Rj["bilanco"] if gg >= gun0]),
                    "dahil": round(float(tem.sum()), 0), "haric": round(float(tem[~bm].sum()), 0),
                    "o_gunlerde": round(float(tem[bm].sum()), 0), "islem": int(bm.sum()),
                    "gunler": [str(D.gun_ad[gg]) for gg in sorted(Rj["bilanco"]) if gg >= gun0]}
    # filtre teshisi (Yok'a gore)
    Ug, Lg, Uc, Lc, Ua, La, kat = T.cizgi_seti(C, y, cfg)
    X0 = paket.get((a_i, "Yok"))
    tes = []
    if X0:
        base = {(int(X0[0]["gdk"][k]), int(X0[0]["yon"][k])): float(X0[1][r_, 0]) for r_, k in enumerate(X0[3])}
        for ff in list(KAP.keys())[1:] + FILTRELER_GUN:
            P = paket.get((a_i, ff))
            if not P:
                continue
            kal = {(int(P[0]["gdk"][k]), int(P[0]["yon"][k])) for k in P[3]}
            eng = [v for kk, v in base.items() if kk not in kal]
            yeni = [float(P[1][r_, 0]) for r_, k in enumerate(P[3]) if (int(P[0]["gdk"][k]), int(P[0]["yon"][k])) not in base]
            tes.append({"filtre": ff, "engellenen": len(eng), "dogru": sum(1 for v in eng if v <= 0), "yanlis": sum(1 for v in eng if v > 0),
                        "kacan_kar": round(sum(v for v in eng if v > 0), 0), "onlenen_zarar": round(-sum(v for v in eng if v <= 0), 0),
                        "yeni_islem": len(yeni), "yeni_net": round(sum(yeni), 0), "sonuc": round(float(P[1][:, 0].sum()), 0),
                        "kapali_pct": round(float(100 * KAP[ff][D.gun >= gun0].mean()), 1) if ff in KAP else None})
    r["filtre_teshis"] = tes
    # kacirilan sinyaller (filtre yok, temel)
    log = []
    i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
    simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=KAP[f][A.e] if f in KAP else None, log=log)
    say = {}
    son = []
    for i, ham, neden in log:
        if A.gun[i] < gun0:
            continue
        say[neden] = say.get(neden, 0) + 1
        son.append({"t": str(pd.Timestamp(D.t[A.e[i]], tz="UTC").tz_convert(T.NY))[:16], "yon": "Call" if ham > 0 else "Put",
                    "neden": neden, "fiyat": round(float(A.c[i]), 2)})
    r["kacan"] = {"sayim": dict(sorted(say.items(), key=lambda z: -z[1])), "son": son[-40:]}
    # v3 detay analizleri (MACD, egim, GEX, rejim, katman, spread)
    try:
        d = T.detay(sym, y, cfg, tf, D, ops, M, A, C, gun0, ngun, test0, M)
        if d:
            d.pop("_X", None)
            d["grafik"] = dict(list(d.get("grafik", {}).items())[-4:])
            r["v3"] = d
    except Exception as e:
        yaz(f"   v3 detay atlandi ({e})")
    # anatomi
    if V31 is not None and ANATOMI:
        try:
            mats, ets = [], []
            for k in list(g)[-MAX_ANATOMI_ISLEM:]:
                meta = OPSMETA.get((sym, X["gun"][k]))
                if not meta or meta[0] is None:
                    continue
                kont = occ(sym, meta[0], "C" if X["yon"][k] > 0 else "P", float(X["strike"][k]))
                oz = V31.anatomi_ozellik(sym, kont, int(D.t[X["gdk"][k]]), int(X["yon"][k]), float(A.atr[X["gi"][k]]))
                if oz is not None:
                    mats.append(oz); ets.append(float(X["net"][k]) > 0)
            if len(ets) >= 10 and 3 <= sum(ets) <= len(ets) - 3:
                r["anatomi"] = V31.anatomi_analizi(mats, ets)
                r["anatomi_ad"] = V31.OZ_AD
        except Exception as e:
            yaz(f"   anatomi atlandi ({e})")
    return r


# ---------------------------------------------------------------------
#  ETKI ANALIZI
# ---------------------------------------------------------------------
def etki(df):
    out = {}
    temel_mask = (df["cikis"] == CIKIS[0])
    anahtar = ["sym", "aday", "filtre", "gunstop", "lot"]
    base = df[temel_mask].set_index(anahtar)[["toplam", "top2siz", "r2", "donem"]]
    j = df.join(base, on=anahtar, rsuffix="_b")
    for olcu in ("toplam", "top2siz", "r2", "donem"):
        j[f"d_{olcu}"] = j[olcu] - j[f"{olcu}_b"]
    cik = []
    for c, g in j.groupby("cikis", sort=False):
        cik.append({"ad": c, **{f"{o}": round(float(g[f"d_{o}"].mean()), 1) for o in ("toplam", "top2siz", "r2", "donem")},
                    "iyilesen": round(float(100 * (g["d_top2siz"] > 0.5).mean()), 0),
                    "kotulesen": round(float(100 * (g["d_top2siz"] < -0.5).mean()), 0),
                    "sembol_iyi": int((g.groupby("sym")["d_top2siz"].mean() > 0).sum())})
    out["cikis"] = cik
    # filtre / gunstop / lot etkisi (temel cikis, digerleri sabit)
    for alan, ref in (("filtre", "Yok"), ("gunstop", False), ("lot", False)):
        an = [a for a in ["sym", "aday", "filtre", "cikis", "gunstop", "lot"] if a != alan]
        b = df[df[alan] == ref].set_index(an)[["toplam", "top2siz", "r2", "donem"]]
        jj = df[df[alan] != ref].join(b, on=an, rsuffix="_b")
        satir = []
        for v, g in jj.groupby(alan, sort=False):
            fark = g["top2siz"] - g["top2siz_b"]
            satir.append({"ad": str(v), **{o: round(float((g[o] - g[o + "_b"]).mean()), 1) for o in ("toplam", "top2siz", "r2", "donem")},
                          "iyilesen": round(float(100 * (fark > 0.5).mean()), 0), "kotulesen": round(float(100 * (fark < -0.5).mean()), 0),
                          "sembol_iyi": int((fark.groupby(g["sym"]).mean() > 0).sum())})
        out[alan] = satir
    return out


def enler(df, kapsam):
    d = df[(df["n"] >= MIN_ISLEM) & (df["toplam"] > 0)]
    if d.empty:
        return []
    kat = [("💰 En kârlı (toplam)", "toplam", False), ("🧱 Büyük 2 işlem hariç en kârlı", "top2siz", False),
           ("📈 En düzenli eğri (R²)", "r2", False), ("📅 En çok kârlı 10-günlük dönem", "donem", False),
           ("🛡️ En küçük düşüş", "maxdd", True), ("🔒 En sağlam (eğitim ve test birlikte)", "saglam", False),
           ("⭐ Dengeli skor (hepsi birlikte)", "denge", False)]
    out = []
    for ad, kol, asc in kat:
        dd = d if kol not in ("r2", "donem", "maxdd") else d[d["top2siz"] > 0] if (d["top2siz"] > 0).any() else d
        s = tekil(dd.sort_values([kol, "toplam", "ci"], ascending=[asc, False, True])).head(3)
        out.append({"kategori": ad, "kol": kol, "satir": [satir_json(r) for _, r in s.iterrows()]})
    return out


def tekil(d):
    return d.drop_duplicates(subset=["sym", "aday", "n", "toplam", "top2siz", "r2"])


def satir_json(r):
    return {"sym": r["sym"], "strateji": f"{r['sym']} {YK[r['yontem']]} · {r['ayar']} · {int(r['tf'])}dk", "yontem": YK[r["yontem"]],
            "filtre": r["filtre"], "cikis": r["cikis"], "gunstop": bool(r["gunstop"]), "lot": bool(r["lot"]),
            **{k: round(float(r[k]), 1) for k in ("n", "toplam", "top2siz", "r2", "maxdd", "donem", "kazanma", "saglam", "denge")}}


def temizle(o):
    if isinstance(o, dict):
        return {str(k): temizle(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [temizle(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return temizle(o.tolist())
    if isinstance(o, (date, datetime)):
        return str(o)
    return o


# ---------------------------------------------------------------------
#  ANA AKIS
# ---------------------------------------------------------------------
def main():
    os.makedirs(T.ONBELLEK, exist_ok=True)
    yaz("=" * 70)
    yaz(" RSI-ABAH TUNEL v4 | HISSE + ETF | KARTEZYEN YARIS")
    yaz("=" * 70)
    if not DEMO:
        key, sec = T.anahtarlari_oku()
        if not key:
            yaz("Alpaca anahtari bulunamadi! .txt dosyani bu klasore koy.")
            input("Enter...")
            return
        T.OTURUM.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
    if V31 is not None:
        os.makedirs(V31.TICK, exist_ok=True)
    if ANATOMI and V31 is None:
        yaz("Not: tunel_v31.py bulunamadi, saniye anatomisi atlanacak.")
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    bas = bit - timedelta(days=GUN_SAYISI + 110)
    analiz_bas = (bit - timedelta(days=GUN_SAYISI)).date()
    yaz(f"{len(SEMBOLLER)} sembol · sembol basina {len(T.cfg_listesi()) * len(T.TF_LISTESI)} giris testi · "
        f"kartezyen: {4 * ADAY_SAYISI} aday x {len(RADAR_TOL) + 6} filtre x {len(CIKIS)} cikis x 2 gun-stop x 2 lot")
    tum, semb = [], {}
    for sn, sym in enumerate(SEMBOLLER):
        try:
            yaz(f"\n[{sn + 1}/{len(SEMBOLLER)}] {sym} · dakika verisi...")
            AKTIF_SYM[0] = sym
            df = demo_hisse4(sym, bas, bit) if DEMO else T.hisse_cek(sym, bas, bit)
            if DEMO:
                T.DEMO_HISSE[sym] = df
            D = T.Dakika(df)
            agun = sorted(g for g in D.gun_no if g >= analiz_bas)
            gun0, ngun = D.gun_no[agun[0]], len(agun)
            test0 = int(ngun * 0.67)
            yaz(f"[{sym}] opsiyon verisi ({ngun} gun)...")
            ops = opsiyon_gunleri(sym, D, agun)
            dolu = sum(1 for g in agun if len(OPSMETA[(sym, D.gun_no[g])][1]))
            if dolu < ngun * 0.5:
                yaz(f"[{sym}] opsiyon verisi yetersiz ({dolu}/{ngun} gun), atlandi")
                continue
            yaz(f"[{sym}] giris yarisi...")
            M30, yapi, sonuc, GN, GS = giris_yarisi(sym, D, ops, gun0, ngun, test0)
            kars, adaylar = yontem_ozeti(sonuc, GN, GS, ngun)
            if not adaylar:
                yaz(f"[{sym}] yeterli islem yapan ayar yok, atlandi")
                continue
            yaz(f"[{sym}] filtreler + kartezyen ({len(adaylar)} aday)...")
            Rj = rejim_hesapla(D, M30, gun0)
            KAP = dakika_kapilari(D, M30, Rj)
            sat, paket = kartezyen(sym, D, ops, gun0, ngun, test0, M30, yapi, sonuc, adaylar, KAP, Rj)
            dfs = pd.DataFrame(sat, columns=KOL)
            dfs["denge"] = dengeli(dfs)
            tum.append(dfs)
            ok = dfs[dfs["n"] >= MIN_ISLEM]
            sec_ = (ok if not ok.empty else dfs).sort_values(["denge", "ci"], ascending=[False, True]).iloc[0]
            yaz(f"[{sym}] sampiyon detayi: {sec_['cikis']} · {sec_['filtre']}")
            det = sampiyon_detay(sym, D, ops, gun0, ngun, test0, M30, yapi, sonuc, adaylar, KAP, Rj, paket, sec_)
            semb[sym] = {"kars": kars, "detay": det, "enler": enler(dfs, sym), "n_kombo": len(dfs),
                         "ust": [satir_json(r) for _, r in tekil(dfs.sort_values(["denge", "ci"], ascending=[False, True])).head(150).iterrows()],
                         "bilanco_gun": det["bilanco"]["gun_sayisi"], "n_kutu": Rj["n_kutu"]}
            del ops, paket
        except Exception:
            import traceback
            traceback.print_exc()
            yaz(f"[{sym}] hata, atlandi")
    if not tum:
        yaz("Hic sonuc yok.")
        return
    D_ = pd.concat(tum, ignore_index=True)
    D_["denge_g"] = dengeli(D_)
    D_g = D_.copy(); D_g["denge"] = D_g["denge_g"]
    veri = {"semboller": list(semb.keys()), "sembol": semb, "enler": enler(D_g, "tumu"), "etki": etki(D_),
            "ust": [satir_json(r) for _, r in tekil(D_g.sort_values(["denge", "ci"], ascending=[False, True])).head(300).iterrows()],
            "sampiyonlar": [], "cikislar": CIKIS, "n_kombo": int(len(D_))}
    for sym in semb:
        d = D_[(D_["sym"] == sym) & (D_["n"] >= MIN_ISLEM)]
        if not d.empty:
            veri["sampiyonlar"].append(satir_json(d.sort_values(["denge", "ci"], ascending=[False, True]).iloc[0]))
    bilgi = (f"Son {GUN_SAYISI} gün · {len(semb)} sembol · {len(D_):,} kombinasyon · Opsiyon: SPY/QQQ 0DTE, diğerleri en yakın vade · "
             f"ATM · maliyet ±{T.MALIYET:.2f}$ + {T.KOMISYON}$/kontrat/taraf · dönem {DONEM_GUN} işlem günü · en az {MIN_ISLEM} işlem"
             + (" · ⚠️ DEMO VERİ" if DEMO else ""))
    html = SABLON.replace("__MIN__", str(MIN_ISLEM)).replace("__BILGI__", bilgi).replace("__VERI__", json.dumps(temizle(veri), ensure_ascii=False, separators=(",", ":")))
    open(RAPOR, "w", encoding="utf-8").write(html)
    yaz(f"\nRapor hazir: {RAPOR}")
    webbrowser.open("file:///" + RAPOR.replace("\\", "/"))


SABLON = r"""<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tünel v4 · Hisse + ETF kartezyen yarış</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
body{font-family:Segoe UI,Arial,sans-serif;background:#0f1218;color:#e6e6e6;margin:0;padding:16px 24px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:17px;margin:0 0 10px}h3{font-size:15px;margin:14px 0 8px;color:#cfd6e4}
.bilgi{color:#8a93a6;font-size:13px;margin-bottom:12px}
#bar{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;position:sticky;top:0;background:#0f1218;padding:6px 0;z-index:5}
#bar button{background:#1c2230;color:#cfd6e4;border:1px solid #2c3446;border-radius:8px;padding:8px 14px;font-size:14px;cursor:pointer}
#bar button.on{background:#3b8cf0;border-color:#3b8cf0;color:#fff}
.sayfa{display:none}.sayfa.on{display:block}
.kutu{background:#171b24;border:1px solid #262c3a;border-radius:10px;padding:14px 18px;margin-bottom:14px}
.iki{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}@media(max-width:1100px){.iki{grid-template-columns:1fr}}
.kartlar{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.kart{background:#1e2430;border-radius:8px;padding:10px 12px}.kart .k{color:#8a93a6;font-size:12px}.kart .v{font-size:20px;font-weight:600}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:6px 8px;border-bottom:1px solid #262c3a;text-align:right;white-space:nowrap}
th{color:#8a93a6;font-weight:500;position:sticky;top:0;background:#171b24}td.l,th.l{text-align:left}
.ar{color:#3ecf7a}.ek{color:#ff6b6b}.gri{color:#8a93a6}.not{color:#8a93a6;font-size:12.5px;line-height:1.65}
select,input{background:#232a38;color:#dfe5f1;border:1px solid #33405a;border-radius:7px;padding:7px;font-size:13.5px}
.fsat{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
.rozet{display:inline-block;background:#24324a;color:#9cc3ff;border-radius:6px;padding:1px 7px;font-size:12px;margin-left:4px}
.yorum{background:#1e2430;border-left:3px solid #3b8cf0;padding:8px 12px;margin:6px 0;font-size:14px;border-radius:0 6px 6px 0}
</style></head><body>
<h1>🧭 Tünel v4 · Hisse + ETF · kartezyen yarış</h1>
<div class="bilgi">__BILGI__</div>
<div id="bar">
 <button data-s="s1" class="on">🏆 En'ler</button><button data-s="s2">🧮 Kartezyen tablo</button>
 <button data-s="s3">📊 Neyin etkisi ne?</button><button data-s="s4">🔎 Sembol detayı</button><button data-s="s5">📖 Sözlük</button>
</div>

<div class="sayfa on" id="s1">
 <div class="kutu"><div class="kartlar" id="ozet"></div></div>
 <div class="kutu"><h2>Otomatik yorum</h2><div id="yorum"></div></div>
 <div class="kutu"><h2>Kategori kategori en iyiler (tüm semboller)</h2><div id="enler"></div>
  <div class="not">Her kategoride en az __MIN__ işlem ve pozitif toplam şartı var. Düzenlilik kategorilerinde (R², kârlı dönem, düşüş) ayrıca "büyük 2 işlem hariç" kârın artıda olması aranır. Tutarlar 1 kontrat ya da "prime göre lot" (~100 $ prim) ile.</div></div>
 <div class="kutu"><h2>Her sembolün şampiyonu (dengeli skor)</h2><div class="scroll"><table id="samp"></table></div></div>
 <div class="kutu"><div id="gs" style="height:380px"></div></div>
</div>

<div class="sayfa" id="s2">
 <div class="kutu"><h2>Kartezyen tablo · strateji × filtre × çıkış × gün-stop × lot</h2>
  <div class="fsat">
   <select id="ks"></select><select id="ky"><option value="">Tüm yöntemler</option><option>Tek</option><option>Y1</option><option>Y2</option><option>Y3</option></select>
   <select id="kf"><option value="">Tüm filtreler</option></select><select id="kc"><option value="">Tüm çıkışlar</option></select>
   <select id="kd"><option value="">Gün-stop: hepsi</option><option value="1">Gün-stop var</option><option value="0">Gün-stop yok</option></select>
   <select id="kl"><option value="">Lot: hepsi</option><option value="1">Prime göre lot</option><option value="0">1 kontrat</option></select>
   <select id="ko"><option value="denge">Sırala: dengeli skor</option><option value="toplam">toplam</option><option value="top2siz">büyük 2 hariç</option><option value="r2">R²</option><option value="donem">kârlı dönem</option><option value="maxdd">en küçük düşüş</option><option value="saglam">sağlam</option></select>
  </div><div class="scroll" style="max-height:640px;overflow:auto"><table id="kt"></table></div>
  <div class="not">Tüm semboller seçiliyken genel ilk 300, bir sembol seçiliyken o sembolün ilk 150 kombinasyonu (dengeli skora göre) listelenir.</div></div>
</div>

<div class="sayfa" id="s3">
 <div class="kutu"><h2>Çıkış kurallarının etkisi (temel kurala göre, ortalama fark)</h2><div id="ge" style="height:420px"></div><div class="scroll"><table id="te"></table></div></div>
 <div class="iki">
  <div class="kutu"><h2>Giriş filtrelerinin etkisi</h2><div class="scroll"><table id="tf"></table></div></div>
  <div class="kutu"><h2>Gün-stop ve lot etkisi</h2><div class="scroll"><table id="tg"></table></div></div>
 </div>
 <div class="kutu not">Her satır: o kuralı/filtreyi ekleyince, diğer her şey aynı kalırken ölçülerin <b>ortalama</b> ne kadar değiştiği. "İyileşen / kötüleşen" = büyük 2 hariç kârın arttığı / azaldığı kombinasyon oranı (geri kalanında değişmedi). "Sembol" = kaç sembolde ortalama etkinin artı olduğu.</div>
</div>

<div class="sayfa" id="s4">
 <div class="kutu"><div class="fsat"><b>Sembol:</b><select id="ds"></select></div><div id="dkart"></div></div>
 <div class="iki"><div class="kutu"><div id="g_eg" style="height:340px"></div></div><div class="kutu"><div id="g_dn" style="height:340px"></div></div></div>
 <div class="kutu"><h2>Sembolün kategori en iyileri</h2><div id="denler"></div></div>
 <div class="kutu"><h2>Tetik (X) + stop (Y) haritası · şampiyon strateji</h2>
  <div class="fsat"><select id="xm"><option value="top2siz">Büyük 2 hariç kâr</option><option value="toplam">Toplam</option><option value="r2">Düzgünlük R²</option><option value="donem">Kârlı dönem %</option><option value="maxdd">Max düşüş</option></select><span class="gri" id="xbest"></span></div>
  <div id="g_xy" style="height:430px"></div></div>
 <div class="kutu"><h2>Yöntem yarışı (giriş · temel çıkış)</h2><div class="scroll"><table id="dkars"></table></div><h3>İlk 10 ayar</h3><div class="fsat"><select id="dky"></select></div><div class="scroll"><table id="dilk"></table></div></div>
 <div class="iki">
  <div class="kutu"><h2>Prim seviyesi (prim / hisse fiyatı)</h2><table id="dprim"></table><h3>Bilanço / haber günleri</h3><div id="dbil"></div></div>
  <div class="kutu"><h2>Filtre teşhisi (filtre yok'a göre)</h2><div class="scroll"><table id="dfil"></table></div></div>
 </div>
 <div class="iki">
  <div class="kutu"><h2>Kaçırılan sinyaller</h2><table id="dkac"></table><h3>Son 40</h3><div class="scroll" style="max-height:300px;overflow:auto"><table id="dkacl"></table></div></div>
  <div class="kutu"><h2>v3 analizleri (şampiyon giriş ayarı)</h2><div id="dv3"></div></div>
 </div>
 <div class="kutu" id="danat"></div>
</div>

<div class="sayfa" id="s5"><div class="kutu not" style="font-size:14px">
<h3>Ölçüler</h3>
<b>Toplam</b>: dönemdeki toplam net kâr ($). <b>Büyük 2 hariç</b>: en kârlı 2 işlem çıkarılınca kalan; birkaç patlamaya bağımlılığı ölçer. <b>R²</b>: günlük kasa eğrisinin düz yükselen bir çizgiye benzerliği (100 = kusursuz, eksi = düşen). <b>Kârlı dönem</b>: 10 işlem günlük dönemlerin artıda kapananların oranı. <b>Max düşüş</b>: kasanın zirveden en derin geri çekilmesi. <b>Sağlam</b>: ilk %67 gün ve son %33 günün günlük ortalamalarından küçüğü (ikisi de iyi olmalı). <b>Dengeli skor</b>: büyük 2 hariç, R², kârlı dönem, sağlam ve düşüşün sıralama yüzdelerinin ortalaması (0–100).
<h3>Kartezyen boyutlar</h3>
<b>Strateji</b>: her yöntemin (Tek, Y1, Y2, Y3) giriş yarışındaki en iyi adayları. <b>Filtre</b>: Testere (2 veya 3 oy), geçmiş yatay radar (sapma payı ve geriye bakış), ikisi birlikte, bilanço/haber günü hariç. Filtreler yalnızca YENİ işlemi durdurur, açık işleme dokunmaz. <b>Çıkış</b>: temel (aday çizgisi), erken çıkış, yarı kâr, iz süren stop, geri çekilme kuralları, X/Y (prim %X görünce stop %Y'ye; Y = X ise kâr al). <b>Gün-stop</b>: günün ilk kaybından sonra o gün yeni işlem yok. <b>Lot</b>: 1 kontrat veya prime göre (~100 $ prim).
<h3>Testere dedektörü oyları (30 dk mum)</h3>
Verimlilik oranı &lt; 0,30 · Choppiness &gt; 61,8 · ADX &lt; 20 · son 10 mumda EMA20'yi ≥4 kez kesme · fiyat ilk saat aralığının içinde · fiyat dünün değer alanında. 2 mum üst üste yeterli oy → yatay (dur). Kutudan hacimle kopuş → hemen serbest.
<h3>Geçmiş yatay radar</h3>
Önceki testere kutuları ve günlük değer alanları (hacmin %70'i) hafızada tutulur. Fiyat son N gündeki bir kutunun içindeyse (± sapma payı × ATR) yeni işlem açılmaz.
<h3>Bilanço / haber günü</h3>
Açılış boşluğu ≥ %3 (ve sembolün olağan boşluğunun 3 katı) ve ilk 30 dk hacmi medyanın 2,5 katı olan gün.
<h3>Uyarı</h3>
Çok sayıda kombinasyon denendiğinde en iyiler arasında tesadüf de vardır. Tek bir parlak satır yerine: birden fazla sembolde ve "sağlam" ölçüsünde de iyi olan kuralları tercih et.
</div></div>

<script>
const V=__VERI__;const $=i=>document.getElementById(i);
const L={paper_bgcolor:'#171b24',plot_bgcolor:'#171b24',font:{color:'#cfd6e4',size:12},margin:{l:60,r:20,t:40,b:60},legend:{orientation:'h',y:1.12}};
const cfg={displayModeBar:false,responsive:true};
const f$=v=>v==null?'—':(v<0?'−':'+')+Math.abs(Math.round(v)).toLocaleString('tr-TR')+' $';
const fd=v=>v==null?'—':Math.round(v).toLocaleString('tr-TR')+' $';
const fp=v=>v==null?'—':'%'+Math.round(v);const fn=v=>v==null?'—':Math.round(v);
const cl=(v,ref=0)=>v==null?'':(v>=ref?'ar':'ek');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
document.querySelectorAll('#bar button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#bar button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
 document.querySelectorAll('.sayfa').forEach(s=>s.classList.remove('on'));$(b.dataset.s).classList.add('on');window.dispatchEvent(new Event('resize'))});
const BAS='<tr><th class="l">Strateji</th><th class="l">Çıkış</th><th class="l">Filtre</th><th>Gün-stop</th><th>Lot</th><th>İşlem</th><th>Toplam</th><th>2 hariç</th><th>R²</th><th>Kârlı dönem</th><th>Max düşüş</th><th>Kazanma</th><th>Sağlam $/gün</th><th>Denge</th></tr>';
const SAT=r=>`<tr><td class="l">${esc(r.strateji)}</td><td class="l">${esc(r.cikis)}</td><td class="l">${esc(r.filtre)}</td><td>${r.gunstop?'✓':''}</td><td>${r.lot?'prim':'1'}</td><td>${fn(r.n)}</td><td class="${cl(r.toplam)}">${f$(r.toplam)}</td><td class="${cl(r.top2siz)}">${f$(r.top2siz)}</td><td>${fn(r.r2)}</td><td>${fp(r.donem)}</td><td>${fd(r.maxdd)}</td><td>${fp(r.kazanma)}</td><td class="${cl(r.saglam)}">${r.saglam==null?'—':r.saglam.toFixed(1)}</td><td>${fn(r.denge)}</td></tr>`;
function enTablo(E){return E.map(k=>`<h3>${esc(k.kategori)}</h3><div class="scroll"><table>${BAS}${k.satir.map(SAT).join('')}</table></div>`).join('')||'<div class="gri">Şartları sağlayan kombinasyon yok.</div>'}
// ---- s1
(function(){const S=V.sampiyonlar;
 $('ozet').innerHTML=[['Sembol',V.semboller.length],['Kombinasyon',V.n_kombo.toLocaleString('tr-TR')],['Çıkış kuralı',V.cikislar.length],
  ['Şampiyonu artıda (2 hariç)',S.filter(r=>r.top2siz>0).length+' / '+S.length],['Şampiyon R² ≥ 70',S.filter(r=>r.r2>=70).length+' / '+S.length]]
  .map(([k,v])=>`<div class="kart"><div class="k">${k}</div><div class="v">${v}</div></div>`).join('');
 $('enler').innerHTML=enTablo(V.enler);
 $('samp').innerHTML=BAS+S.map(SAT).join('');
 Plotly.newPlot('gs',[{type:'bar',x:S.map(r=>r.sym),y:S.map(r=>r.toplam),name:'Toplam',marker:{color:'#3b8cf0'}},{type:'bar',x:S.map(r=>r.sym),y:S.map(r=>r.top2siz),name:'Büyük 2 hariç',marker:{color:S.map(r=>r.top2siz>=0?'#1fae5b':'#e04848')}}],
  {...L,title:'Sembol şampiyonları: toplam ve büyük 2 hariç kâr ($)',barmode:'group'},cfg);
 const Y=[];const E=V.etki.cikis.filter(r=>r.ad!==V.cikislar[0]).sort((a,b)=>b.top2siz-a.top2siz);
 if(E.length)Y.push(E[0].top2siz>0?`🚪 Büyük 2 hariç kâra ortalama en çok katkı yapan çıkış: <b>${esc(E[0].ad)}</b> (${f$(E[0].top2siz)}, ${E[0].sembol_iyi} sembolde artı).`:`🚪 Hiçbir çıkış kuralı büyük 2 hariç kârda ortalamada temel kuralı geçemedi. En az zarar veren: <b>${esc(E[0].ad)}</b> (${f$(E[0].top2siz)}).`);
 const F=V.etki.filtre.slice().sort((a,b)=>b.top2siz-a.top2siz);if(F.length)Y.push(`🧱 En faydalı giriş filtresi: <b>${esc(F[0].ad)}</b> (2 hariç ${f$(F[0].top2siz)}, R² ${F[0].r2>=0?'+':''}${F[0].r2}, ${F[0].sembol_iyi} sembolde artı). En zararlı: <b>${esc(F[F.length-1].ad)}</b> (${f$(F[F.length-1].top2siz)}).`);
 const G=V.etki.gunstop[0];if(G)Y.push(`⛔ Günün ilk kaybında durmak: 2 hariç ${f$(G.top2siz)}, R² ${G.r2>=0?'+':''}${G.r2} (ortalama), ${G.sembol_iyi} sembolde artı.`);
 const Lt=V.etki.lot[0];if(Lt)Y.push(`⚖️ Prime göre lot: 2 hariç ${f$(Lt.top2siz)}, R² ${Lt.r2>=0?'+':''}${Lt.r2} (ortalama).`);
 const iyi=S.filter(r=>r.top2siz>0&&r.r2>=60).map(r=>r.sym);Y.push(`📈 Düzenli ve büyük işlemlere bağımlı olmayan şampiyonu olan semboller: <b>${iyi.length?iyi.join(', '):'yok'}</b>.`);
 const yc={};S.forEach(r=>{yc[r.yontem]=(yc[r.yontem]||0)+1});Y.push(`🏁 Şampiyonların yöntem dağılımı: ${Object.entries(yc).map(([k,v])=>`${k}: ${v}`).join(' · ')}.`);
 $('yorum').innerHTML=Y.map(y=>`<div class="yorum">${y}</div>`).join('');
})();
// ---- s2
$('ks').innerHTML='<option value="">Tüm semboller (genel ilk 300)</option>'+V.semboller.map(s=>`<option>${s}</option>`).join('');
const FL=[...new Set(V.ust.map(r=>r.filtre).concat(...V.semboller.map(s=>V.sembol[s].ust.map(r=>r.filtre))))];$('kf').innerHTML+=FL.map(f=>`<option>${esc(f)}</option>`).join('');
$('kc').innerHTML+=V.cikislar.map(c=>`<option>${esc(c)}</option>`).join('');
function kt(){const s=$('ks').value;let R=s?V.sembol[s].ust:V.ust;const y=$('ky').value,f=$('kf').value,c=$('kc').value,d=$('kd').value,l=$('kl').value,o=$('ko').value;
 R=R.filter(r=>(!y||r.yontem===y)&&(!f||r.filtre===f)&&(!c||r.cikis===c)&&(d===''||r.gunstop===(d==='1'))&&(l===''||r.lot===(l==='1')));
 R=R.slice().sort((a,b)=>o==='maxdd'?a.maxdd-b.maxdd:(b[o]??-1e9)-(a[o]??-1e9));$('kt').innerHTML=BAS+R.map(SAT).join('')}
['ks','ky','kf','kc','kd','kl','ko'].forEach(i=>$(i).onchange=kt);kt();
// ---- s3
(function(){const E=V.etki.cikis.filter(r=>r.ad!==V.cikislar[0]).sort((a,b)=>b.top2siz-a.top2siz);
 Plotly.newPlot('ge',[{type:'bar',x:E.map(r=>r.ad),y:E.map(r=>r.top2siz),name:'Δ büyük 2 hariç',marker:{color:E.map(r=>r.top2siz>=0?'#1fae5b':'#e04848')}},{type:'bar',x:E.map(r=>r.ad),y:E.map(r=>r.toplam),name:'Δ toplam',marker:{color:'#6b7385'}}],
  {...L,barmode:'group',title:'Ortalama fark ($)',margin:{...L.margin,b:150},xaxis:{tickangle:-50}},cfg);
 const H='<tr><th class="l">Kural / filtre</th><th>Δ Toplam</th><th>Δ 2 hariç</th><th>Δ R²</th><th>Δ Kârlı dönem</th><th>İyileşen</th><th>Kötüleşen</th><th>Sembol</th></tr>';
 const S=r=>`<tr><td class="l">${esc(r.ad)}</td><td class="${cl(r.toplam)}">${f$(r.toplam)}</td><td class="${cl(r.top2siz)}">${f$(r.top2siz)}</td><td class="${cl(r.r2)}">${r.r2}</td><td class="${cl(r.donem)}">${r.donem}</td><td class="ar">${fp(r.iyilesen)}</td><td class="ek">${fp(r.kotulesen)}</td><td>${r.sembol_iyi} / ${V.semboller.length}</td></tr>`;
 $('te').innerHTML=H+E.map(S).join('');$('tf').innerHTML=H+V.etki.filtre.slice().sort((a,b)=>b.top2siz-a.top2siz).map(S).join('');
 $('tg').innerHTML=H+V.etki.gunstop.map(r=>S({...r,ad:'Günün ilk kaybında dur'})).join('')+V.etki.lot.map(r=>S({...r,ad:'Prime göre lot (~100 $)'})).join('');})();
// ---- s4
$('ds').innerHTML=V.semboller.map(s=>`<option>${s}</option>`).join('');
function ds(){const s=$('ds').value,B=V.sembol[s],d=B.detay;
 $('dkart').innerHTML=`<div class="kartlar"><div class="kart"><div class="k">Şampiyon strateji</div><div class="v" style="font-size:16px">${esc(d.ad)}</div></div><div class="kart"><div class="k">Çıkış</div><div class="v" style="font-size:16px">${esc(d.cikis)}</div></div><div class="kart"><div class="k">Filtre</div><div class="v" style="font-size:16px">${esc(d.filtre)}</div></div><div class="kart"><div class="k">Gün-stop · lot</div><div class="v" style="font-size:16px">${d.gunstop?'var':'yok'} · ${d.lot?'prime göre':'1 kontrat'}</div></div><div class="kart"><div class="k">Denenen kombinasyon</div><div class="v">${B.n_kombo.toLocaleString('tr-TR')}</div></div></div>`;
 Plotly.react('g_eg',[{x:d.egri.x,y:d.egri.temel,name:'Temel (filtre yok, aday çıkış)',line:{color:'#6b7385',dash:'dot'}},{x:d.egri.x,y:d.egri.secili,name:'Şampiyon kombinasyon',line:{color:'#3b8cf0',width:2.5}}],{...L,title:'Kasa eğrisi (işlem işlem)',xaxis:{type:'category',nticks:8}},cfg);
 Plotly.react('g_dn',[{type:'bar',x:d.donem.ad,y:d.donem.temel,name:'Temel',marker:{color:'#6b7385'}},{type:'bar',x:d.donem.ad,y:d.donem.secili,name:'Şampiyon',marker:{color:d.donem.secili.map(v=>v>=0?'#1fae5b':'#e04848')}}],{...L,title:'10 işlem günlük dönemler ($)',barmode:'group'},cfg);
 $('denler').innerHTML=enTablo(B.enler);
 xy();
 $('dkars').innerHTML='<tr><th class="l">Yöntem</th><th>Denenen</th><th>Kârlı ayar</th><th class="l">En iyi</th><th>$/gün</th><th>Test $/gün</th><th>İlk %10 ort.</th><th>Medyan</th><th>Dönen test $/gün</th></tr>'+B.kars.map(k=>`<tr><td class="l">${esc(k.ad)}</td><td>${k.deneme}</td><td>${fp(k.karli_pct)}</td><td class="l">${esc(k.en_iyi)}</td><td class="${cl(k.en_iyi_net)}">${k.en_iyi_net}</td><td class="${cl(k.en_iyi_test)}">${k.en_iyi_test}</td><td>${k.ust10}</td><td>${k.medyan}</td><td class="${cl(k.wf_gun)}">${k.wf_gun}</td></tr>`).join('');
 $('dky').innerHTML=B.kars.map((k,i)=>`<option value="${i}">${esc(k.ad)}</option>`).join('');$('dky').onchange=ilk;ilk();
 $('dprim').innerHTML='<tr><th class="l">Prim</th><th>Aralık</th><th>İşlem</th><th>Kazanma</th><th>Temel</th><th>Şampiyon</th></tr>'+d.prim.map(p=>`<tr><td class="l">${p.grup}</td><td>${p.aralik}</td><td>${p.n}</td><td>${fp(p.kazanma)}</td><td class="${cl(p.temel)}">${f$(p.temel)}</td><td class="${cl(p.secili)}">${f$(p.secili)}</td></tr>`).join('');
 const b=d.bilanco;$('dbil').innerHTML=`<table><tr><th class="l">Tespit edilen gün</th><td>${b.gun_sayisi} ${b.gunler.length?'<span class="gri">('+b.gunler.join(', ')+')</span>':''}</td></tr><tr><th class="l">O günlerdeki işlem</th><td>${b.islem} · ${f$(b.o_gunlerde)}</td></tr><tr><th class="l">Dahil</th><td class="${cl(b.dahil)}">${f$(b.dahil)}</td></tr><tr><th class="l">Hariç</th><td class="${cl(b.haric)}">${f$(b.haric)}</td></tr></table>`;
 $('dfil').innerHTML='<tr><th class="l">Filtre</th><th>Kapalı süre</th><th>Engellenen</th><th>Doğru (zarar)</th><th>Yanlış (kâr)</th><th>Önlenen zarar</th><th>Kaçan kâr</th><th>Yeni işlem</th><th>Sonuç (temel çıkış)</th></tr>'+d.filtre_teshis.map(t=>`<tr><td class="l">${esc(t.filtre)}</td><td>${t.kapali_pct==null?'—':'%'+t.kapali_pct}</td><td>${t.engellenen}</td><td class="ar">${t.dogru}</td><td class="ek">${t.yanlis}</td><td class="ar">${fd(t.onlenen_zarar)}</td><td class="ek">${fd(t.kacan_kar)}</td><td>${t.yeni_islem} · ${f$(t.yeni_net)}</td><td class="${cl(t.sonuc)}">${f$(t.sonuc)}</td></tr>`).join('');
 $('dkac').innerHTML='<tr><th class="l">Neden</th><th>Sinyal</th></tr>'+Object.entries(d.kacan.sayim).map(([k,v])=>`<tr><td class="l">${esc(k)}</td><td>${v}</td></tr>`).join('');
 $('dkacl').innerHTML='<tr><th class="l">Zaman</th><th>Yön</th><th>Fiyat</th><th class="l">Neden</th></tr>'+d.kacan.son.slice().reverse().map(k=>`<tr><td class="l">${k.t}</td><td>${k.yon}</td><td>${k.fiyat}</td><td class="l">${esc(k.neden)}</td></tr>`).join('');
 const v=d.v3;let h='';
 if(v){h+=`<div class="gri">${esc(v.ad)} · ${esc(v.cfg)} · ${v.tf} dk</div>`;
  if(v.rejim)h+='<h3>Gün tipi</h3><table><tr><th class="l">Gün</th><th>Sayı</th><th>Ort. $</th><th>Toplam</th></tr>'+Object.entries(v.rejim).map(([k,r])=>`<tr><td class="l">${k}</td><td>${r.gun}</td><td class="${cl(r.ort)}">${r.ort}</td><td class="${cl(r.toplam)}">${f$(r.toplam)}</td></tr>`).join('')+'</table>';
  if(v.egim&&v.egim['2'])h+='<h3>İlk 2 mum: eğim / hacim / işlem sayısı</h3><table><tr><th class="l">Ölçü</th><th>Grup</th><th>İşlem</th><th>Kazanma</th><th>Ort. $</th></tr>'+v.egim['2'].map(r=>`<tr><td class="l">${r.olcu}</td><td>${r.grup}</td><td>${r.n}</td><td>${fp(r.kazanma)}</td><td class="${cl(r.ort)}">${r.ort??'—'}</td></tr>`).join('')+'</table>';
  if(v.gex)h+=`<h3>GEX (yaklaşık)</h3><table><tr><th class="l">GEX</th><th>İşlem</th><th>Kazanma</th><th>Ort. $</th><th>Toplam</th></tr>${['pozitif','negatif'].map(k=>`<tr><td class="l">${k}</td><td>${v.gex[k].n}</td><td>${fp(v.gex[k].kazanma)}</td><td>${v.gex[k].ort??'—'}</td><td class="${cl(v.gex[k].toplam)}">${f$(v.gex[k].toplam)}</td></tr>`).join('')}</table>`;
  if(v.macd)h+='<h3>MACD onayı</h3><table><tr><th class="l">Ayar</th><th>Onaylı ort.</th><th>Ters ort.</th><th>Fark</th></tr>'+v.macd.map(m=>`<tr><td class="l">${m.ayar}</td><td>${m.onay.ort??'—'}</td><td>${m.ret.ort??'—'}</td><td class="${cl(m.fark)}">${m.fark??'—'}</td></tr>`).join('')+'</table>';
  if(v.katman&&v.katman.length)h+='<h3>Katman katkısı</h3><table><tr><th class="l">Katman</th><th>İşlem</th><th>$/gün</th><th>Kazanma</th></tr>'+v.katman.map(k=>`<tr><td class="l">${k.ad}</td><td>${k.n??'—'}</td><td class="${cl(k.net_gun)}">${k.net_gun??'—'}</td><td>${fp(k.kazanma)}</td></tr>`).join('')+'</table>';}
 $('dv3').innerHTML=h||'<div class="gri">Yok</div>';
 const a=d.anatomi;if(a){const top=a.ozellik.filter(o=>o.giris_gucu!=null).sort((x,y)=>Math.abs(y.giris_gucu)-Math.abs(x.giris_gucu)).slice(0,5);
  $('danat').innerHTML='<h2>Saniye anatomisi · kazananı ayıran değerler (güç, zaman)</h2><div id="g_an" style="height:340px"></div>';
  Plotly.react('g_an',top.map(o=>({x:a.zaman,y:o.guc,name:o.ad})),{...L,xaxis:{title:'girişe göre saniye'},yaxis:{title:'ayırma gücü'}},cfg)}else $('danat').innerHTML='<div class="gri">Saniye anatomisi bu sembol için yok (tunel_v31.py yok, veri yetersiz ya da kapalı).</div>';
}
function ilk(){const k=V.sembol[$('ds').value].kars[+$('dky').value];$('dilk').innerHTML='<tr><th class="l">Ayar</th><th>$/gün</th><th>Test $/gün</th><th>İşlem</th></tr>'+k.ilk10.map(r=>`<tr><td class="l">${esc(r.ad)}</td><td class="${cl(r.net)}">${r.net}</td><td class="${cl(r.test)}">${r.test}</td><td>${r.n}</td></tr>`).join('')}
function xy(){const d=V.sembol[$('ds').value].detay.xy,m=$('xm').value,sg=m==='maxdd'?-1:1,t0=d.temel[m];
 const z=d.Y.map((_,j)=>d.X.map((_,i)=>{const v=d.harita[m][i][j];return v==null?null:sg*(v-t0)}));const cd=d.Y.map((_,j)=>d.X.map((_,i)=>d.harita[m][i][j]));
 let mx=1,b=null;d.X.forEach((x,i)=>d.Y.forEach((y,j)=>{const v=d.harita[m][i][j];if(v==null)return;mx=Math.max(mx,Math.abs(sg*(v-t0)));if(!b||sg*v>sg*b.v)b={x,y,v}}));
 $('xbest').textContent=b?`En iyi: X %${b.x} · Y %${b.y} → ${m==='r2'?fn(b.v):m==='donem'?fp(b.v):f$(b.v)} (temel: ${m==='r2'?fn(t0):m==='donem'?fp(t0):f$(t0)})`:'';
 Plotly.react('g_xy',[{type:'heatmap',x:d.X,y:d.Y,z,customdata:cd,zmin:-mx,zmax:mx,colorscale:[[0,'#c0262d'],[0.5,'#2a2f3a'],[1,'#1fae5b']],hovertemplate:'X %{x} · Y %{y}<br>%{customdata}<extra></extra>'},
  ...(b?[{x:[b.x],y:[b.y],mode:'markers',marker:{symbol:'star',size:16,color:'#ffd166'},hoverinfo:'skip'}]:[])],{...L,showlegend:false,xaxis:{title:'X: tetik (%)'},yaxis:{title:'Y: stop yeri (%) · köşegen = kâr al'}},cfg)}
$('ds').onchange=ds;$('xm').onchange=xy;ds();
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
