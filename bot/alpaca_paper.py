# -*- coding: utf-8 -*-
"""Alpaca PAPER hesabinda 100k portfoy #2'yi uygular.
Canli bot (canli.py) her 15 dakikada sinyalleri hesaplar; bu betik ardindan calisir:
  - portfoy stratejilerinde yeni acilan pozisyon varsa: 1 kontrat AL (market, gunluk)
  - bot pozisyonu kapattiysa ya da saat >= zorla_kapat ise: SAT (pozisyonu kapat)
Sadece paper-api.alpaca.markets adresine emir gonderir; gercek hesaba dokunamaz.
Durum: docs/veri/paper_durum.json   Ayar: docs/veri/paper_ayar.json
Kullanim: python bot/alpaca_paper.py [--kontrol]"""
import os, sys, json, argparse
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import canli

T, V4, NY = canli.T, canli.V4, canli.NY


def ny_simdi():
    """New York saati. (NY bir metin; datetime.now(NY) hata veriyordu, pandas metni saat dilimi olarak kabul ediyor.)"""
    return pd.Timestamp.now(tz=NY)


PAPER = "https://paper-api.alpaca.markets"          # SADECE paper. Gercek hesap adresi bu dosyada yok.
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "veri")
AYAR, DURUM = os.path.join(KOK, "paper_ayar.json"), os.path.join(KOK, "paper_durum.json")


def api(yontem, yol, **kw):
    r = T.OTURUM.request(yontem, PAPER + yol, timeout=20, **kw)
    try:
        j = r.json()
    except Exception:
        j = {"metin": r.text[:300]}
    return r.status_code, j


def hesap_ozet():
    k, h = api("GET", "/v2/account")
    if k != 200:
        return k, {"hata": h}
    al = ("status", "equity", "cash", "buying_power", "options_buying_power", "options_approved_level", "options_trading_level", "crypto_status")
    return k, {a: h.get(a) for a in al}


def emir(sembol, taraf, adet, not_):
    k, h = api("POST", "/v2/orders", json={"symbol": sembol, "qty": str(adet), "side": taraf, "type": "market", "time_in_force": "day"})
    canli.yaz(f"  PAPER {taraf} {adet} {sembol} ({not_}) -> {k} {h.get('status') or h}")
    return {"id": h.get("id"), "durum": h.get("status"), "kod": k, "hata": None if k in (200, 201) else h, "zaman": ny_simdi().strftime("%H:%M")}


def dolum(o):
    """Emir dolum fiyatini guncelle."""
    if not o or not o.get("id") or o.get("fiyat") is not None:
        return
    k, h = api("GET", f"/v2/orders/{o['id']}")
    if k == 200:
        o["durum"] = h.get("status")
        if h.get("filled_avg_price"):
            o["fiyat"] = float(h["filled_avg_price"])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--kontrol", action="store_true"); a = ap.parse_args()
    canli.anahtar()
    k, hs = hesap_ozet()
    canli.yaz(f"PAPER hesap: {k} {hs}")
    if a.kontrol or k != 200:
        return
    ayar = json.load(open(AYAR, encoding="utf-8"))
    durum = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {"acik": {}, "kapali": []}
    simdi = ny_simdi(); hm = simdi.strftime("%H:%M"); gun = simdi.date()
    ayar |= (ayar.get("ozel_gun") or {}).get(str(gun), {})     # yarim gun: sadece o gunun saatleri degisir
    dosya = os.path.join(KOK, f"gun_{gun}.json")
    if simdi.weekday() > 4 or not os.path.exists(dosya):
        canli.yaz("PAPER: bugun veri yok, emir yok"); return
    G = json.load(open(dosya, encoding="utf-8")); F = json.load(open(os.path.join(KOK, "ozet.json"), encoding="utf-8"))["filtreler"]
    istenen = {}                                   # anahtar -> (uye, sembol, occ, poz)
    kapanan = set()
    for uk, u in ayar["uyeler"].items():
        S = G["S"].get(u["sembol"])
        if not S or not S.get("vade") or u["filtre"] not in F:
            continue
        fi = F.index(u["filtre"]); vade = date.fromisoformat(S["vade"])
        for r in S.get("A", []):
            if r[0] == u["aday"] and (r[1] >> fi) & 1 and r[4] is not None:
                anah = f"{gun}|{uk}|{r[2]}|{r[3]}"
                istenen[anah] = (uk, u["sembol"], V4.occ(u["sembol"], vade, "C" if r[3] > 0 else "P", r[4]), r[3], r[5])
        for r in S.get("I", []):
            if r[0] == u["aday"] and (r[1] >> fi) & 1:
                kapanan.add(f"{gun}|{uk}|{r[2]}|{r[4]}")
    zorla = hm >= ayar["zorla_kapat"]
    bakiye = ayar.get("sanal_baslangic_tl", 100000) / ayar.get("kur", 51.2) + sum(p.get("kar") or 0 for p in durum["kapali"])
    durum["sanal_bakiye_usd"] = round(bakiye, 2)

    def adet_hesapla(p0):
        if not ayar.get("bilesik") or not p0:
            return ayar.get("adet", 1)
        return max(1, int(ayar["pay"] * bakiye // (p0 * 100)))     # 0-1 arasi -> 1, islem atlanmaz
    # 1) kapat: bot kapattiysa, artik acik degilse, ya da gun sonu
    for anah, p in list(durum["acik"].items()):
        dolum(p.get("al"))
        if zorla or anah in kapanan or anah not in istenen or not anah.startswith(str(gun)):
            neden = "gün sonu" if zorla else ("bot kapattı" if anah in kapanan else "sinyal yok")
            if p.get("al", {}).get("kod") in (200, 201):
                p["sat"] = emir(p["occ"], "sell", p["adet"], neden)
            p["neden"] = neden
            durum["kapali"].append({"anahtar": anah, **p}); del durum["acik"][anah]
    # 2) ac: yeni pozisyonlar
    if ayar.get("aktif") and not zorla and hm <= ayar["son_giris"]:
        for anah, (uk, sym, occ, poz, p0) in istenen.items():
            if anah in durum["acik"] or anah in kapanan or any(x["anahtar"] == anah for x in durum["kapali"]):
                continue
            n = adet_hesapla(p0)
            durum["acik"][anah] = {"uye": uk, "sembol": sym, "occ": occ, "yon": "Call" if poz > 0 else "Put", "adet": n,
                                   "sinyal_prim": p0, "bakiye_usd": round(bakiye, 2), "al": emir(occ, "buy", n, ayar["uyeler"][uk]["kisa"])}
    for p in durum["kapali"][-40:]:
        dolum(p.get("al")); dolum(p.get("sat"))
        if p.get("al", {}).get("fiyat") is not None and p.get("sat", {}).get("fiyat") is not None:
            p["kar"] = round((p["sat"]["fiyat"] - p["al"]["fiyat"]) * 100 * p["adet"], 2)
    _, pozlar = api("GET", "/v2/positions")
    durum.pop("hata", None)
    durum["hesap"] = hs; durum["guncel"] = simdi.strftime("%Y-%m-%d %H:%M")
    durum["pozisyonlar"] = [{a: x.get(a) for a in ("symbol", "qty", "avg_entry_price", "current_price", "unrealized_pl")} for x in pozlar] if isinstance(pozlar, list) else []
    json.dump(durum, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def hata_yaz(e):
    """Hata sessiz kalmasin: durum dosyasina yaz, panel kirmizi uyari gostersin."""
    d = json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {"acik": {}, "kapali": []}
    d["hata"] = {"zaman": ny_simdi().strftime("%Y-%m-%d %H:%M"), "metin": f"{type(e).__name__}: {e}"[:300]}
    json.dump(d, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        hata_yaz(e)
        raise
