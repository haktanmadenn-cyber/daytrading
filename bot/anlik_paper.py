# -*- coding: utf-8 -*-
"""ANLIK FIYATLI AYRI PAPER BOT (eski bota ve panele dokunmaz).
Ayni 4 strateji (4'lu #2), ayni kurallar, 1'er kontrat. Farki: sinyali gecikmeli veriyle degil, su anki fiyatla uretir.
  - 16 dakikadan eski kisim: butun borsalar (SIP). Son 16 dakika: ucretsiz anlik IEX. Son kismin hacmi, bugunku IEX/toplam oraniyla olceklenir.
  - Giris: 30 dakikalik mum kapaninca. Cikis: fiyat cikis cizgisine degince (her dakika bakilir) ya da gun sonu saati.
  - 17 dakika sonra tam veri gelince sinyal yeniden hesaplanir: 'dogru' alani giris sinyalinin tam veriyle de olusup olusmadigini soyler (islemi degistirmez).
Emir SADECE ikinci paper hesabina gider (ALPACA_KEY2 / ALPACA_SECRET2). Bu anahtarlar yoksa KURU calisir: emir yok, anlik alis-satis fiyatiyla sanal kayit.
Kullanim: python bot/anlik_paper.py --dakika 320   |  --tek (bir kez calis, yaz)"""
import os, sys, json, time, argparse, subprocess, traceback
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import requests
import canli

T, V4, VW, NY = canli.T, canli.V4, canli.VW, canli.NY
PAPER = "https://paper-api.alpaca.markets"                  # SADECE paper. Gercek hesap adresi bu dosyada yok.
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
AYAR = os.path.join(KOK, "docs", "veri", "paper_ayar.json")
DURUM = os.path.join(KOK, "docs", "deney", "veri", "anlik_durum.json")
K2, S2 = os.environ.get("ALPACA_KEY2", "").strip(), os.environ.get("ALPACA_SECRET2", "").strip()
GERCEK_EMIR = bool(K2 and S2)
E = requests.Session(); E.headers.update({"APCA-API-KEY-ID": K2, "APCA-API-SECRET-KEY": S2})
GEC_KALMA = 4                                               # mum kapanisindan bu kadar dakika sonra hala acilmamissa girme (kacti say)


def ny():
    return pd.Timestamp.now(tz=NY)


def api(yontem, yol, **kw):
    r = E.request(yontem, PAPER + yol, timeout=15, **kw)
    try:
        return r.status_code, r.json()
    except Exception:
        return r.status_code, {"metin": r.text[:200]}


def dakika(sym, feed, bas, bit):
    j = T.api_get(f"/v2/stocks/{sym}/bars", {"timeframe": "1Min", "start": T.zs(bas), "end": T.zs(bit), "limit": 10000, "adjustment": "raw", "feed": feed})
    d = pd.DataFrame(j.get("bars") or [])
    if d.empty:
        return None
    d["t"] = pd.to_datetime(d["t"], utc=True); d = d.set_index("t")[["o", "h", "l", "c", "v", "n", "vw"]].astype(float); d.index = d.index.tz_convert(NY)
    dk = d.index.hour * 60 + d.index.minute
    return d[(dk >= 570) & (dk < 960)]


def bugun(sym, gun, simdi):
    """bugunun dakikalari: SIP (eski) + IEX (son 16 dk). Donus: df, kac dakikasi IEX, son dakika"""
    bas = pd.Timestamp(f"{gun} 09:30", tz=NY).tz_convert("UTC"); su = simdi.tz_convert("UTC")
    sinir = su - pd.Timedelta(minutes=16)
    sip = dakika(sym, "sip", bas, sinir) if sinir > bas else None
    iex = dakika(sym, "iex", bas, su)
    if iex is None:
        return None, 0
    iex = iex[iex.index < simdi.floor("min")]               # sadece tamamlanmis dakikalar
    if sip is None or sip.empty:
        return iex, len(iex)
    ort = iex.index.intersection(sip.index); oran = sip.loc[ort, "v"].sum() / max(iex.loc[ort, "v"].sum(), 1) if len(ort) else 1.0
    ek = iex[iex.index > sip.index[-1]].copy(); ek["v"] *= oran; ek["n"] *= oran
    return pd.concat([sip, ek]), len(ek)


def son_islem(semboller):
    """IEX'teki son islem: mum kapanirken son dakikanin mumu henuz gelmemisse kapanis olarak kullanilir"""
    j = T.api_get("/v2/stocks/trades/latest", {"symbols": ",".join(semboller), "feed": "iex"}).get("trades") or {}
    return {s: (pd.Timestamp(x["t"]).tz_convert(NY).floor("min"), float(x["p"])) for s, x in j.items() if x.get("p")}


def teklif(sym, vade, tip, fiyat):
    """fiyata en yakin kullanim fiyatinin anlik (gosterge) alis-satis fiyati"""
    b = max(1.0, fiyat * .03)
    j = T.api_get(f"/v1beta1/options/snapshots/{sym}", {"feed": "indicative", "limit": 200, "type": "call" if tip == "C" else "put", "expiration_date": str(vade), "strike_price_gte": round(fiyat - b, 2), "strike_price_lte": round(fiyat + b, 2)})
    A = []
    for occ, x in (j.get("snapshots") or {}).items():
        q = x.get("latestQuote") or {}
        if q.get("ap"):
            A.append((abs(int(occ[-8:]) / 1000 - fiyat), occ, float(q.get("bp") or 0), float(q["ap"])))
    return min(A)[1:] if A else None


def kontrat_teklif(occ):
    q = ((T.api_get("/v1beta1/options/quotes/latest", {"symbols": occ, "feed": "indicative"}).get("quotes") or {}).get(occ)) or {}
    return float(q.get("bp") or 0), float(q.get("ap") or 0)


def vade_bul(sym, gun):
    """bugunden baslayarak teklifi olan en yakin vade"""
    j = T.api_get(f"/v1beta1/options/snapshots/{sym}", {"feed": "indicative", "limit": 1000, "type": "call", "expiration_date_gte": str(gun), "expiration_date_lte": str(gun + timedelta(days=10))})
    v = sorted({k[len(sym):len(sym) + 6] for k, x in (j.get("snapshots") or {}).items() if x.get("latestQuote")})
    return datetime.strptime(v[0], "%y%m%d").date() if v else None


def emir(occ, taraf, adet=1):
    b, a = kontrat_teklif(occ); z = ny().strftime("%H:%M:%S")
    o = {"zaman": z, "alis": b, "satis": a, "sanal": a if taraf == "buy" else b}
    if GERCEK_EMIR:
        k, h = api("POST", "/v2/orders", json={"symbol": occ, "qty": str(adet), "side": taraf, "type": "market", "time_in_force": "day"})
        o |= {"id": h.get("id"), "durum": h.get("status"), "hata": None if k in (200, 201) else h}
    print("EMIR", taraf, occ, o, flush=True)
    return o


def dolum(o):
    if o and o.get("id") and o.get("fiyat") is None:
        k, h = api("GET", f"/v2/orders/{o['id']}")
        if k == 200:
            o["durum"] = h.get("status")
            if h.get("filled_avg_price"):
                o["fiyat"] = float(h["filled_avg_price"])


class Hisse:
    def __init__(self, uk, u, gun):
        self.uk, self.u, self.sym, self.gun = uk, u, u["sembol"], gun
        a = json.load(open(canli.ADAY_DOSYA, encoding="utf-8"))[self.sym][u["aday"]]
        assert a["tf"] == 30, "bu bot 30 dakikalik stratejiler icin"
        self.y, self.cfg, self.bear = a["yontem"], tuple(a["cfg"]), a.get("rejim") == "ayi"
        bit = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
        self.hist = T.hisse_cek(self.sym, bit - timedelta(days=canli.GECMIS_GUN), bit); self.hist = self.hist[self.hist.index.date < gun]
        self.rejim = canli.gunluk_rejim(self.hist, gun); self.acik_mi = not self.bear or self.rejim == "ayi"; self.vade = None

    def hesap(self, bg, simdi_dk):
        """tamamlanmis mumlarla acik pozisyon sinyali + su an gecerli cikis cizgisi"""
        self.kapanan, self.giris = [], (np.nan, np.nan)
        df = pd.concat([self.hist, bg]); df = df[~df.index.duplicated(keep="last")]
        dk = df.index.hour * 60 + df.index.minute; kd = min(570 + (simdi_dk - 570) // 30 * 30, 960)
        tam = df[(df.index.date < self.gun) | (dk < kd)]
        D = T.Dakika(tam); g0 = D.gun_no.get(self.gun)
        if g0 is None:
            return None, None
        M = T.Mumlar(D, 30); A = T.Adimlar(D, 30, M, M); A.son_mum = A.son_mum.copy(); A.son_mum[-1] = False; A.L["son_mum"][-1] = False
        C = T.Cizgiler(M, A); L = T.cizgi_seti(C, self.y, self.cfg)[:6]; f = self.u["filtre"]; kap = None
        self.giris = (float(L[0][-1]), float(L[1][-1]))        # son kapanan mumda giris cizgileri (sinav icin)
        if f == "14:00'ten sonra girme":
            k = (D.dk >= VW.SAAT_ESIK)[A.e]; kap = (k, k)
        elif f == "Düşük hacim / testere (HY)":
            gl = sorted(set(D.tarih)); r = tam[tam.index.date >= gl[max(0, len(gl) - canli.REJIM_GUN)]]; Dr = T.Dakika(r); Mr = T.Mumlar(Dr, 30)
            hy = canli.dusuk_hacim(Dr) | V4.dakika_kapilari(Dr, Mr, V4.rejim_hesapla(Dr, Mr, Dr.gun_no[self.gun]))["Testere (3 oy)"]
            h = np.searchsorted(Dr.t, D.t, side="right") - 1; k = np.where(h >= 0, hy[np.maximum(h, 0)], False)[A.e]; kap = (k, k)
        elif f != "Yok":
            raise ValueError("filtre desteklenmiyor: " + f)
        ac = []; eski, T.TMUM = T.TMUM, False                 # cikis cizgisine degince hemen cikiyoruz: T mumu istisnasi canlida bilinemez
        try:
            isl = V4.simule4(A, D, *L, max(int(np.searchsorted(A.gun, g0)) - 1, 0), kapali=kap, acik=ac)
        finally:
            T.TMUM = eski
        self.kapanan = [int(D.dk[int(q[3])]) + 1 for q in (isl or []) if D.gun[int(q[3])] == g0]   # bugun girip cikmis sinyallerin giris dakikasi
        sin = None
        if ac:
            poz, gi, gdk, gf = ac[0]
            if D.gun[gdk] == g0 and gi == A.N - 1:
                sin = (int(poz), kd, float(gf))
        # su an olusmakta olan mumun cizgileri: bir sahte adim ekle
        ek = df[(df.index.date == self.gun) & (dk >= kd)]
        if ek.empty:
            return sin, None
        D2 = T.Dakika(df); M2 = T.Mumlar(D2, 30); A2 = T.Adimlar(D2, 30, M2, M2); L2 = T.cizgi_seti(T.Cizgiler(M2, A2), self.y, self.cfg)
        tp = T.TAMPON * A2.atr[-1]
        return sin, (float(L2[2][-1] - tp), float(L2[3][-1] + tp), float(ek["l"].min()), float(ek["h"].max()), kd)


def oku():
    return json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {"acik": {}, "kapali": [], "kacan": []}


def yaz(d, mesaj=None):
    d["guncel"] = ny().strftime("%Y-%m-%d %H:%M:%S"); d["emir"] = GERCEK_EMIR
    os.makedirs(os.path.dirname(DURUM), exist_ok=True); json.dump(d, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if mesaj and os.environ.get("GITHUB_ACTIONS"):
        for _ in range(4):
            if subprocess.run(f"git add docs/deney/veri/anlik_durum.json && (git diff --cached --quiet || git commit -q -m '{mesaj}') && git pull -q --rebase origin main && git push -q", shell=True, cwd=KOK).returncode == 0:
                break
            time.sleep(4)


def adim(H, d, ayar):
    s = ny(); m = s.hour * 60 + s.minute; gun = s.date(); degisti = False
    ayar = {**ayar, **(ayar.get("ozel_gun") or {}).get(str(gun), {})}   # yarim gun: sadece o gunun saatleri degisir
    zorla = s.strftime("%H:%M") >= ayar["zorla_kapat"]; son = son_islem([h.sym for h in H if h.acik_mi]) if m % 30 == 0 and any(h.acik_mi for h in H) else {}
    for h in H:
        if not h.acik_mi:
            continue
        bg, niex = bugun(h.sym, gun, s)
        if bg is None or bg.empty:
            continue
        if h.sym in son:                                     # mum yeni kapandi: son dakikanin mumu gelmediyse son islem fiyatini kullan
            t, f = son[h.sym]; t = min(t, s.floor("min") - pd.Timedelta(minutes=1))
            if t > bg.index[-1]:
                bg.loc[t, ["o", "h", "l", "c", "vw"]] = f; bg.loc[t, ["v", "n"]] = 0.0
        sin, cik = h.hesap(bg, m); kapanan = h.kapanan; ak = next((k for k, p in d["acik"].items() if p["uye"] == h.uk), None)
        if (m - 570) % 30 == 17 and m >= 617:                # mum kapanali 17 dk oldu: artik tam veri var, sinyal ayni mi?
            dk = bg.index.hour * 60 + bg.index.minute; on = f"{gun}|{h.uk}|"
            bugunku = [p for k, p in d["acik"].items() if k.startswith(on)] + [k for k in d["kapali"] if k["anahtar"].startswith(on)]; mum = lambda p: 570 - (570 - p["mum_son"]) // 30 * 30
            for p in bugunku:
                if "dogru" not in p and m >= mum(p) + 17:
                    tam = h.hesap(bg[dk < mum(p)], mum(p))[0]; p["dogru"] = bool(tam and tam[0] == p["poz"]); degisti = True
            m0 = m - 17
            if m0 <= 930 and not zorla and not ak and not any(mum(p) == m0 for p in bugunku) and not any(k["anahtar"] == f"{on}{m0}" for k in d["kacan"]):
                tam = h.hesap(bg[dk < m0], m0)[0]
                if tam:
                    d["kacan"].append({"anahtar": f"{on}{m0}", "uye": h.uk, "sembol": h.sym, "poz": tam[0], "zaman": f"{m0 // 60:02d}:{m0 % 60:02d}", "neden": "ücretsiz fiyatta sinyal oluşmadı"}); degisti = True
        if ak:
            p = d["acik"][ak]; dolum(p["al"]); neden = None
            if zorla:
                neden = "gün sonu"
            elif cik and cik[4] >= p["mum_son"] and ((p["poz"] > 0 and cik[2] <= cik[0]) or (p["poz"] < 0 and cik[3] >= cik[1])):
                neden = "çıkış çizgisi"
            elif any(abs(k - p["mum_son"]) <= 2 for k in kapanan):
                neden = "çıkış çizgisi (tam veriyle görüldü)"
            if neden:
                p["sat"] = emir(p["occ"], "sell"); p["neden"] = neden; p["hisse_cikis"] = float(bg["c"].iloc[-1]); d["kapali"].append({"anahtar": ak, **p}); del d["acik"][ak]; degisti = True
            continue
        if sin and not zorla and s.strftime("%H:%M") <= ayar["son_giris"]:
            poz, bitis, gf = sin; ak = f"{gun}|{h.uk}|{bitis}"
            if any(k["anahtar"] == ak for k in d["kapali"]) or any(k.get("anahtar") == ak for k in d["kacan"]):
                continue
            if m - bitis > GEC_KALMA:
                d["kacan"].append({"anahtar": ak, "uye": h.uk, "sembol": h.sym, "zaman": s.strftime("%H:%M")}); degisti = True; continue
            h.vade = h.vade or vade_bul(h.sym, gun); q = teklif(h.sym, h.vade, "C" if poz > 0 else "P", gf) if h.vade else None
            if not q or q[2] < 0.05:
                print("kontrat bulunamadi", h.sym, h.vade, q, flush=True); continue
            d["acik"][ak] = {"uye": h.uk, "sembol": h.sym, "kisa": h.u["kisa"], "poz": poz, "occ": q[0], "mum_son": bitis, "hisse_giris": gf, "iex_dk": niex, "gecikme_sn": round((s - pd.Timestamp(f"{gun} {bitis // 60:02d}:{bitis % 60:02d}", tz=NY)).total_seconds()), "al": emir(q[0], "buy")}; degisti = True
    if m % 15 == 2:                                          # acik pozisyonun su anki fiyati (sayfada gosterilir)
        for p in d["acik"].values():
            b, a = kontrat_teklif(p["occ"]); p["simdi"] = {"zaman": s.strftime("%H:%M"), "alis": b, "satis": a}
    for p in d["kapali"][-20:]:
        dolum(p.get("al")); dolum(p.get("sat")); a, b = p.get("al") or {}, p.get("sat") or {}
        x, y = (a.get("fiyat"), b.get("fiyat")) if a.get("id") else (a.get("sanal"), b.get("sanal"))
        if x and y is not None:
            p["kar"] = round((y - x) * 100 - 0.10, 1)
    return degisti


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dakika", type=int, default=320); ap.add_argument("--tek", action="store_true"); a = ap.parse_args()
    bas = time.time(); canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); H, hgun = None, None; ayar = json.load(open(AYAR, encoding="utf-8"))
    while time.time() - bas < a.dakika * 60:
        s = ny(); m = s.hour * 60 + s.minute
        if not a.tek and (s.weekday() > 4 or m < 585 or m >= 950):
            time.sleep(min(300, 60 if 570 <= m < 585 else 300)); continue
        try:
            d = oku()
            if hgun != s.date():
                H = [Hisse(k, u, s.date()) for k, u in ayar["uyeler"].items()]; hgun = s.date(); d["rejim"] = {h.sym: h.rejim for h in H}; print("hazir", d["rejim"], "gercek emir:", GERCEK_EMIR, flush=True)
                for k in [k for k in d["acik"] if not k.startswith(str(hgun))]:
                    d["kapali"].append({"anahtar": k, **d["acik"].pop(k), "neden": "ertesi güne kaldı, kontrol et"})
                ilk = True
            else:
                ilk = False
            deg = adim(H, d, ayar)
            if deg or ilk or m % 15 == 2:
                d.pop("hata", None)
                if GERCEK_EMIR:
                    k, h = api("GET", "/v2/account"); d["hesap"] = {x: h.get(x) for x in ("equity", "cash", "options_trading_level")} if k == 200 else {"hata": h}
                yaz(d, "Anlik paper bot")
        except Exception as e:
            traceback.print_exc(); d = oku(); d["hata"] = {"zaman": ny().strftime("%Y-%m-%d %H:%M"), "metin": f"{type(e).__name__}: {e}"[:300]}; yaz(d, "Anlik paper bot: hata"); time.sleep(20)
        if a.tek:
            break
        time.sleep(max(1, 60 - ny().second + 4))             # dakika kapandiktan ~4 saniye sonra


if __name__ == "__main__":
    main()
