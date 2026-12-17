# -*- coding: utf-8 -*-
"""
RSI-ABAH TUNEL · CANLI GOZLEM BOTU (kagit, sanal defter)
========================================================
GitHub Actions her 15 dakikada bir calistirir. Her calismada BUGUNU bastan, gercek veriyle yeniden oynatir:
  19 sembol x 12 aday strateji x 9 giris filtresi -> islemler,
  her islem icin 65 cikis kuralinin sonucu (gercek dakikalik opsiyon primi).
Gun-stop ve lot varyantlari panelde hesaplanir. Boylece v4'teki TUM kartezyen birlesimler ileri testte izlenir.
Cikti: docs/veri/gun_YYYY-MM-DD.json (+ docs/veri/ozet.json). Panel: docs/index.html (GitHub Pages).

Kurallar backtest ile birebir ayni: sadece TAMAMLANMIS mumlar kullanilir; veri ucretsiz planda 16 dk gecikmeli.
Anahtarlar ortam degiskeninden: ALPACA_KEY, ALPACA_SECRET (GitHub Secrets). Kodda anahtar yoktur.
"""
import os, sys, json, math, time
from datetime import datetime, timedelta, timezone, date

KLASOR = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(KLASOR)
sys.path.insert(0, KLASOR)
import numpy as np
import pandas as pd
import tunel_v3 as T
import tunel_v4 as V4
import vwap as VW

GECIKME_DK = 16          # ucretsiz SIP verisi en az 15 dk eski olmali
GECMIS_GUN = 200         # RSI isinmasi icin gecmis (takvim gunu) - backtest ile ayni
REJIM_GUN = 25           # testere/radar icin kullanilan gecmis (islem gunu)
CIKTI = os.path.join(KOK, "docs", "veri")
ADAY_DOSYA = os.path.join(KLASOR, "adaylar.json")
BT_DOSYA = os.path.join(KLASOR, "bt_referans.json")
yaz = T.yaz
NY = T.NY


def anahtar():
    k, s = os.environ.get("ALPACA_KEY", "").strip(), os.environ.get("ALPACA_SECRET", "").strip()
    if not k or not s:
        k, s = T.anahtarlari_oku()
    if not k:
        yaz("ALPACA_KEY / ALPACA_SECRET bulunamadi (GitHub Secrets).")
        sys.exit(1)
    T.OTURUM.headers.update({"APCA-API-KEY-ID": k, "APCA-API-SECRET-KEY": s})


def bugun_cek(sym, gun, bit_utc):
    bas = datetime(gun.year, gun.month, gun.day, 12, 0, tzinfo=timezone.utc)
    satir, token, feed = [], None, "sip"
    while True:
        p = {"timeframe": "1Min", "start": T.zs(bas), "end": T.zs(bit_utc), "limit": 10000, "adjustment": "raw", "feed": feed}
        if token:
            p["page_token"] = token
        try:
            j = T.api_get(f"/v2/stocks/{sym}/bars", p)
        except RuntimeError as e:
            if feed == "sip" and ("403" in str(e) or "subscription" in str(e).lower()):
                feed, satir, token = "iex", [], None
                continue
            raise
        satir += j.get("bars") or []
        token = j.get("next_page_token")
        if not token:
            break
    if not satir:
        return None
    df = pd.DataFrame(satir)
    df["t"] = pd.to_datetime(df["t"], utc=True)
    for k in ("v", "n", "vw"):
        if k not in df:
            df[k] = 0.0
    df = df.set_index("t")[["o", "h", "l", "c", "v", "n", "vw"]].astype(float)
    df.index = df.index.tz_convert(NY)
    dk = df.index.hour * 60 + df.index.minute
    return df[(dk >= 570) & (dk < 960)].copy()


def vade_bul(sym, gun, S):
    if sym in V4.GUNLUK_VADE:
        return gun, 1.0
    dosya = os.path.join(T.ONBELLEK, f"canli_vade_{sym}_{gun:%Y%m%d}.json")
    if os.path.exists(dosya):
        z = json.load(open(dosya))
        return date.fromisoformat(z["vade"]), z["adim"]
    vade, adim = V4.vade_ve_adim(sym, gun, S)
    if vade is not None:
        json.dump({"vade": str(vade), "adim": adim}, open(dosya, "w"))
    return vade, adim


def ops_bugun(sym, gun, vade, adim, lo, hi):
    ks = np.round(np.arange(math.floor(lo / adim) * adim - 2 * adim, math.ceil(hi / adim) * adim + 2.01 * adim, adim), 2)
    adlar = {V4.occ(sym, vade, t, k): (t, float(k)) for k in ks for t in "CP"}
    var = V4.bar_cek(adlar, gun)
    depo = {}
    for a, key in adlar.items():
        l = var.get(a) or []
        if l:
            t = pd.to_datetime([b["t"] for b in l], utc=True).values.astype("datetime64[ns]").astype("int64")
            o = np.argsort(t)
            depo[key] = (t[o], np.array([b["c"] for b in l], float)[o], np.array([b.get("v", 0) for b in l], float)[o])
    return depo


def kesim_dk(tf, son_dk):
    """Bu TF icin tamamlanmis son mumun bitis dakikasi (NY, gece yarisindan dakika)."""
    if son_dk >= 960:
        return 960                      # gun bitti: son (kisa) mum da tamam
    adim = tf if tf <= 180 else 30
    k = (son_dk - 570) // adim
    return min(570 + k * adim, 960)


EK_FILTRE = ["Düşük hacim / testere (HY)", "14:00 + VWAP 0,5–1σ + HY"]   # sona eklendi (eski bit sirasi bozulmasin)
HACIM_ORAN = 0.5
# VWAP profili eklenmis filtreler (taban filtre + VWAP kosulu). Sona eklendi, eski bitler bozulmaz.
EK2_VAR = ["+ yön uyumu", "+ VWAP'tan ≥0,5 ATR", "+ dünün VWAP'ına ≤1 ATR"]
EK2 = [ "14:00 + VWAP 0,5–1σ + HY + yön uyumu", "14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge) + dünün VWAP'ına ≤1 ATR", "14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge) + yön uyumu", "14:00 sonrası + VWAP'a yapışık girme (ikisi) + yön uyumu", "14:00'ten sonra girme + VWAP'tan ≥0,5 ATR", "14:00'ten sonra girme + yön uyumu", "VWAP 0,5–1σ arasında girme (dar ölü bölge, saat sınırı yok) + VWAP'tan ≥0,5 ATR", "VWAP 0,5–1σ arasında girme (dar ölü bölge, saat sınırı yok) + yön uyumu", "Yok + VWAP'tan ≥0,5 ATR" ]


def vwap_ek_kapilari(W, D):
    c, vw, at = D.c, W["vw"], W["atr30"]
    with np.errstate(invalid="ignore", divide="ignore"):
        u = (c - vw) / at; dd = (c - W["dun"]) / at
    return {EK2_VAR[0]: (c <= vw, c >= vw), EK2_VAR[1]: (u < 0.5, -u < 0.5), EK2_VAR[2]: (dd > 1, -dd > 1)}


def dusuk_hacim(D):
    """Dakika bazli: son 30 dk hacmi < ayni dakikanin onceki 20 gun medyani * HACIM_ORAN (tam_uzun ile ayni)."""
    gun_ix = D.gun.astype(int)
    ng = gun_ix.max() + 1
    dk = (D.dk - 570).astype(int)
    ok = (dk >= 0) & (dk < 390)
    V = np.full((ng, 390), np.nan)
    V[gun_ix[ok], dk[ok]] = D.v[ok]
    cs = np.cumsum(np.nan_to_num(V), 1)
    V30 = cs - np.concatenate([np.zeros((ng, 30)), cs[:, :-30]], 1)
    V30[np.isnan(V)] = np.nan
    base = np.full_like(V30, np.nan)
    for g in range(20, ng):
        base[g] = np.nanmedian(V30[g - 20:g], 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        dus = (V30 / base) < HACIM_ORAN
    out = np.zeros(len(D.c), bool)
    out[ok] = dus[gun_ix[ok], dk[ok]]
    return out


def gunluk_rejim(df, gun):
    """Dunku kapanisa gore MA 30/20/3: boga / ayi / kararsiz (bear stratejileri sadece ayi gunlerinde acar)."""
    c = df[df.index.date < gun].groupby(df[df.index.date < gun].index.date)["c"].last()
    if len(c) < 34:
        return "kararsiz"
    u, m = c.rolling(30).mean(), c.rolling(20).mean()
    if c.iloc[-1] > u.iloc[-1] and m.iloc[-1] > m.iloc[-4]:
        return "boga"
    if c.iloc[-1] < u.iloc[-1] and m.iloc[-1] < m.iloc[-4]:
        return "ayi"
    return "kararsiz"


def ny_saat(t_ns):
    return str(pd.Timestamp(int(t_ns), tz="UTC").tz_convert(NY))[11:16]


def sembol_isle(sym, adaylar, gun, t_son_ny, hist, bg=None):
    son_dk = t_son_ny.hour * 60 + t_son_ny.minute
    bit_utc = t_son_ny.tz_convert("UTC").to_pydatetime()
    if bg is None:
        bg = bugun_cek(sym, gun, bit_utc)
    if bg is None or bg.empty:
        return None
    df = pd.concat([hist[hist.index.date < gun], bg])
    df = df[~df.index.duplicated(keep="last")]
    gdf = df[df.index.date == gun]
    S0, lo, hi, son_fiyat = float(gdf["o"].iloc[0]), float(gdf["l"].min()), float(gdf["h"].max()), float(gdf["c"].iloc[-1])
    vade, adim = vade_bul(sym, gun, S0)
    depo = ops_bugun(sym, gun, vade, adim, lo, hi) if vade is not None else {}
    ks = np.array(sorted({k for (_, k) in depo}), float)
    # --- filtreler (son REJIM_GUN islem gunu, tamamlanmis 30 dk mumlar)
    gunler = sorted(set(df.index.date))
    dfr = df[df.index.date >= gunler[max(0, len(gunler) - REJIM_GUN)]]
    dkr = dfr.index.hour * 60 + dfr.index.minute
    dfr = dfr[(dfr.index.date < gun) | (dkr < kesim_dk(30, son_dk))]
    Dr = T.Dakika(dfr)
    M30r = T.Mumlar(Dr, 30)
    Rj = V4.rejim_hesapla(Dr, M30r, Dr.gun_no.get(gun, 0))
    KAPr = V4.dakika_kapilari(Dr, M30r, Rj)
    filtreler = list(KAPr.keys()) + V4.FILTRELER_GUN + VW.VWAP_FILTRELER + EK_FILTRE + EK2
    HYr = dusuk_hacim(Dr) | KAPr["Testere (3 oy)"]
    rejim = gunluk_rejim(df, gun)
    bilanco = Dr.gun_no.get(gun, -1) in Rj["bilanco"]
    islemler, acik = {}, {}
    t_veri_son = int(df.index[-1].value)
    V4.AKTIF_SYM[0] = sym
    for tf in sorted({a["tf"] for a in adaylar}):
        kd = kesim_dk(tf, son_dk)
        dk = df.index.hour * 60 + df.index.minute
        dft = df[(df.index.date < gun) | (dk < kd)]
        if not (dft.index.date == gun).any():
            continue
        D = T.Dakika(dft)
        g0 = D.gun_no[gun]
        ops = {g0: depo}
        V4.OPSMETA[(sym, g0)] = (vade, ks)
        M30 = T.Mumlar(D, 30)
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30)
        if kd < 960:
            # gun bitmedi: verinin son mumu gunun son mumu DEGIL (zorla kapanis / giris yasagi olmasin)
            A.son_mum = A.son_mum.copy()
            A.son_mum[-1] = False
            A.L["son_mum"][-1] = False
        C = T.Cizgiler(M, A)
        W = VW.vwap_seti(D, M30)
        VK = VW.kapilar(W, D)
        VEK = vwap_ek_kapilari(W, D)
        i0 = max(int(np.searchsorted(A.gun, g0)) - 1, 0)
        harita = np.searchsorted(Dr.t, D.t, side="right") - 1
        gecerli = harita >= 0
        hyD = np.where(gecerli, HYr[np.maximum(harita, 0)], False)
        for ai, a in enumerate(adaylar):
            if a["tf"] != tf:
                continue
            if a.get("rejim") == "ayi" and rejim != "ayi":       # bear stratejisi: bugun ayi degil, kapali
                continue
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, a["yontem"], tuple(a["cfg"]))
            for fi, f in enumerate(filtreler):
                if f in KAPr:
                    kap = np.where(gecerli, KAPr[f][np.maximum(harita, 0)], False)
                    ac = []
                    isl = V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap[A.e], acik=ac)
                elif f in EK2:                    # taban filtre + VWAP profili
                    taban, var = next((b, v) for v in EK2_VAR for b in [f[:-len(v) - 1]] if f.endswith(" " + v))
                    if taban == "Yok":
                        bL = bS = np.zeros(len(D.c), bool)
                    elif taban == EK_FILTRE[1]:
                        dL, dS = VK["14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge)"]
                        bL, bS = dL | hyD, dS | hyD
                    else:
                        bL, bS = VK[taban]
                    vL, vS = VEK[var]
                    kL, kS = bL | vL, bS | vS
                    ac = []
                    isl = V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=(kL[A.e], kS[A.e]), acik=ac)
                elif f in EK_FILTRE:              # HY: dusuk hacim / testere varken girme
                    if f == EK_FILTRE[0]:
                        kL = kS = hyD
                    else:
                        dL, dS = VK["14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge)"]
                        kL, kS = dL | hyD, dS | hyD
                    ac = []
                    isl = V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=(kL[A.e], kS[A.e]), acik=ac)
                elif f in V4.FILTRELER_GUN:       # bilanco/haber gunu haric
                    if bilanco:
                        continue
                    ac = []
                    isl = V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, acik=ac)
                else:                             # VWAP filtreleri (yone gore)
                    kL, kS = VK[f]
                    ac = []
                    isl = V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=(kL[A.e], kS[A.e]), acik=ac)
                X = V4.degerlendir4(isl, D, ops, g0, 1)
                if X is not None:
                    for k in np.flatnonzero(X["gecerli"]):
                        anah = (ai, int(D.t[X["gdk"][k]]), int(X["yon"][k]))
                        if anah not in islemler:
                            vek, yol = V4.cikis_matrisi(X, k, D, A, ops)
                            gdk_, yon_ = int(X["gdk"][k]), int(X["yon"][k])
                            vwc = VW.cikis(W, D, np.arange(gdk_, gdk_ + (len(yol) if yol is not None else 0)), yol, yon_,
                                           float(X["p0"][k]), float(X["net"][k]), V4.net_v)
                            islemler[anah] = [ai, 0, ny_saat(D.t[gdk_]), ny_saat(D.t[X["cdk"][k]]), yon_,
                                              float(X["strike"][k]), round(float(X["p0"][k]), 2), round(float(X["p1"][k]), 2),
                                              round(float(X["net"][k]), 1), [round(float(v), 1) for v in vek] + [vwc] + VW.stoplar(yol, float(X["p0"][k]), float(X["net"][k]), V4.net_v),
                                              VW.olcu(W, D, A, int(X["gi"][k]), gdk_, yon_)]
                        islemler[anah][1] |= (1 << fi)
                for (poz, gi_, gdk, gf) in ac:
                    if D.gun[gdk] != g0:
                        continue
                    anah = (ai, int(D.t[gdk]), int(poz))
                    if anah not in acik:
                        k_ = float(ks[np.argmin(np.abs(ks - gf))]) if len(ks) else None
                        seri = depo.get(("C" if poz > 0 else "P", k_)) if k_ is not None else None
                        p0 = T.ops_fiyat(seri, D.t[gdk])
                        pn = T.ops_fiyat(seri, t_veri_son, 120)      # en son dakika (TF mumunun kapanisi degil)
                        un = None if (np.isnan(p0) or np.isnan(pn)) else round(float(V4.net_v(p0, pn)), 1)
                        acik[anah] = [ai, 0, ny_saat(D.t[gdk]), int(poz), k_, None if np.isnan(p0) else round(float(p0), 2),
                                      None if np.isnan(pn) else round(float(pn), 2), un]
                    acik[anah][1] |= (1 << fi)
    return {"bilanco": bool(bilanco), "rejim": rejim, "vade": str(vade) if vade else None, "adim": adim, "fiyat": round(son_fiyat, 2),
            "acilis": round(S0, 2), "kontrat": len(depo),
            "I": sorted(islemler.values(), key=lambda z: (z[2], z[0])), "A": sorted(acik.values(), key=lambda z: (z[2], z[0]))}, filtreler


def gecmis_listesi():
    d = os.path.join(CIKTI, "gecmis")
    if not os.path.isdir(d):
        return []
    return sorted(f[4:14] for f in os.listdir(d) if f.startswith("gun_") and f.endswith(".json"))


def main():
    os.makedirs(T.ONBELLEK, exist_ok=True)
    os.makedirs(CIKTI, exist_ok=True)
    simdi = pd.Timestamp.now(tz="UTC")
    ny = simdi.tz_convert(NY)
    gun = ny.date()
    if ny.weekday() >= 5:
        yaz("Hafta sonu, cikiliyor.")
        return
    t_son = (simdi - pd.Timedelta(minutes=GECIKME_DK)).tz_convert(NY).floor("min")
    if t_son.hour * 60 + t_son.minute < 600:
        yaz(f"Henuz ilk 30 dk tamamlanmadi (veri saati {t_son:%H:%M} NY).")
        return
    tamam = t_son.hour * 60 + t_son.minute >= 960
    if tamam:
        t_son = pd.Timestamp(f"{gun} 16:00", tz=NY)
    dosya = os.path.join(CIKTI, f"gun_{gun}.json")
    if os.path.exists(dosya) and json.load(open(dosya)).get("tamam") and os.environ.get("YENIDEN") != "true":
        yaz("Bugun zaten tamamlandi.")
        return
    anahtar()
    ADAY = json.load(open(ADAY_DOSYA, encoding="utf-8"))
    bit_hist = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
    bas_hist = bit_hist - timedelta(days=GECMIS_GUN)
    kayit = {"tarih": str(gun), "veri_son": f"{t_son:%H:%M}", "guncelleme": f"{ny:%Y-%m-%d %H:%M}", "tamam": bool(tamam), "S": {}}
    filtreler = None
    for sym, adaylar in ADAY.items():
        t0 = time.time()
        try:
            try:
                hist = T.hisse_cek(sym, bas_hist, bit_hist)
            except Exception:       # bozuk/uyumsuz onbellek dosyasi: sil ve yeniden indir
                f_ = os.path.join(T.ONBELLEK, f"v3_hisse_{sym}_{bas_hist:%Y%m%d}_{bit_hist:%Y%m%d%H}.pkl")
                if os.path.exists(f_):
                    os.remove(f_)
                hist = T.hisse_cek(sym, bas_hist, bit_hist)
            r = sembol_isle(sym, adaylar, gun, t_son, hist)
            if r is None:
                yaz(f"{sym}: bugun veri yok")
                continue
            kayit["S"][sym], filtreler = r[0], r[1]
            yaz(f"{sym}: {len(r[0]['I'])} islem, {len(r[0]['A'])} acik pozisyon ({time.time() - t0:.0f} sn)")
        except Exception as e:
            import traceback
            traceback.print_exc()
            yaz(f"{sym}: hata ({e})")
    if not kayit["S"]:
        yaz("Hic sembolde veri yok (tatil olabilir).")
        return
    json.dump(kayit, open(dosya, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # ozet / meta
    oz_d = os.path.join(CIKTI, "ozet.json")
    gunler = sorted(f[4:14] for f in os.listdir(CIKTI) if f.startswith("gun_") and f.endswith(".json"))
    bt = json.load(open(BT_DOSYA, encoding="utf-8")) if os.path.exists(BT_DOSYA) else {}
    oz = {"gunler": gunler, "son": kayit["guncelleme"], "veri_son": kayit["veri_son"], "bugun": str(gun), "tamam": kayit["tamam"],
          "adaylar": ADAY, "filtreler": filtreler or [], "cikislar": V4.CIKIS + [VW.VWAP_CIKIS] + VW.STOP_CIKIS, "lot_hedef": V4.LOT_HEDEF,
          "vwap_olcu": VW.VWAP_OLCU, "gecmis": gecmis_listesi(),
          "gecikme_dk": GECIKME_DK, "bt": bt}
    json.dump(oz, open(oz_d, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    yaz(f"Kaydedildi: {dosya}")


if __name__ == "__main__":
    main()
