# -*- coding: utf-8 -*-
"""GELISMELER ile GETIRI arastirmasi icin ham veri: hisse haberleri (Alpaca haber arsivi, yalniz baslik ve saat) ve gunluk mumlar.
Sadece okur. Panele, listelere, botlara dokunmaz. Baslik metinleri lisansli oldugu icin acik yazilmaz: sonuc sifreli bir dosya olarak ayri dala gider.
Kullanim: python bot/deney/gelisme_cek.py --grup cekirdek --cikti cik"""
import os, sys, json, gzip, time, argparse
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import requests

URL = "https://data.alpaca.markets"
GRUP = {"cekirdek": "AMD AVGO COIN GLD GOOGL MSTR MU TQQQ NVDA TSM SPY QQQ".split(),
        "buyuk": "AAPL AMZN META MSFT PLTR TSLA".split(),
        "diger": "ASML ASTS BABA CRCL CRWV CVNA EWY EWZ FCX HOOD IBIT INTC IONQ IREN IWM MP MRVL NBIS NOW ORCL RBLX RDDT RKLB SHOP SKHY SLV SMCI SNDK SOFI SOXL SOXX SPCX SQQQ TLT TM UNG USO".split()}
GUNLUK = sorted({s for g in GRUP.values() for s in g} | set("VIXY UVXY DIA UUP HYG".split()))
SES = requests.Session(); SES.headers.update({"APCA-API-KEY-ID": os.environ.get("ALPACA_KEY", "").strip(), "APCA-API-SECRET-KEY": os.environ.get("ALPACA_SECRET", "").strip()})
SON = [0.0]


def al(yol, p, ara):
    for d in range(8):
        time.sleep(max(0, SON[0] + ara - time.time())); SON[0] = time.time()
        try: r = SES.get(URL + yol, params=p, timeout=40)
        except requests.RequestException as e: print("baglanti", type(e).__name__, flush=True); time.sleep(4 + 3 * d); continue
        if r.status_code == 429 or r.status_code >= 500: time.sleep(6 + 6 * d); continue
        if r.status_code != 200: raise RuntimeError(f"cevap {r.status_code}: {r.text[:160]}")
        return r.json()
    raise RuntimeError("ulasilamadi")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--grup", required=True); ap.add_argument("--cikti", default="cik"); ap.add_argument("--ara", type=float, default=1.15); a = ap.parse_args(); os.makedirs(a.cikti, exist_ok=True)
    sem = GRUP[a.grup]; kume = set(sem); t0 = time.time()
    if a.grup == "cekirdek":
        mum, tok = {}, None
        while True:
            p = {"symbols": ",".join(GUNLUK), "timeframe": "1Day", "start": "2023-11-01", "end": "2026-12-28T23:59:00Z", "limit": 10000, "adjustment": "split", "feed": "sip"}; p.update({"page_token": tok} if tok else {}); j = al("/v2/stocks/bars", p, a.ara)
            for s, b in (j.get("bars") or {}).items(): mum.setdefault(s, []).extend([x["t"][:10], x["o"], x["h"], x["l"], x["c"], x["v"], x["n"]] for x in b)
            tok = j.get("next_page_token")
            if not tok: break
        json.dump(mum, open(os.path.join(a.cikti, "gunluk.json"), "w")); print("gunluk mum", {s: len(v) for s, v in mum.items()}, flush=True)
    H, bas, son = {}, datetime(2024, 1, 25, tzinfo=timezone.utc), datetime(2026, 12, 29, tzinfo=timezone.utc); n = 0
    while bas < son:
        bit = min(bas + timedelta(days=15), son); tok = None; k = 0
        while True:
            p = {"symbols": ",".join(sem), "start": bas.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": bit.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 50, "sort": "asc", "include_content": "false"}; p.update({"page_token": tok} if tok else {}); j = al("/v1beta1/news", p, a.ara); n += 1
            for x in j.get("news") or []: H[x["id"]] = [x["created_at"], x["headline"], [s for s in x.get("symbols") or [] if s in kume], len(x.get("symbols") or []), x.get("author") or ""]; k += 1
            tok = j.get("next_page_token")
            if not tok: break
        print(f"{bas:%Y-%m-%d} haber {k} toplam {len(H)} istek {n} sure {time.time() - t0:.0f}", flush=True); bas = bit
    with gzip.open(os.path.join(a.cikti, f"haber_{a.grup}.json.gz"), "wt", encoding="utf-8") as f: json.dump(sorted([[i] + v for i, v in H.items()], key=lambda z: z[1]), f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
