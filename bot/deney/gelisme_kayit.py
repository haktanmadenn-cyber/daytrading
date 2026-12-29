# -*- coding: utf-8 -*-
"""GELISMELER ile GETIRI arastirmasi, acik kaynaklar: GDELT gunluk haber sayisi, Wikipedia gunluk ilgi.
Sadece okur, ayri dala yazar. python bot/deney/gelisme_kayit.py --cikti cik"""
import os, sys, json, time, argparse, urllib.parse
import requests

UA = {"User-Agent": "daytrading-research tunel-bot@users.noreply.github.com", "Accept-Encoding": "gzip, deflate"}
HABER = {"AMD": '"Advanced Micro Devices"', "COIN": "Coinbase", "MSTR": "MicroStrategy", "MU": '"Micron Technology"', "TARIFE": "tariffs", "FED": '"Federal Reserve"', "BTC": "bitcoin", "AVGO": "Broadcom", "GOOGL": '"Alphabet Inc"', "NVDA": "Nvidia",
         "TQQQ": '"stock market"', "GLD": '"gold prices"'}
WIKI = {"AMD": "AMD", "AVGO": "Broadcom", "COIN": "Coinbase", "GOOGL": "Alphabet_Inc.", "MSTR": "Strategy_(company)", "MSTR2": "MicroStrategy", "MU": "Micron_Technology", "NVDA": "Nvidia", "TSM": "TSMC", "GLD": "Gold", "TQQQ": "Nasdaq-100", "BTC": "Bitcoin"}
OZ = requests.Session()


def al(u, ara, n=6, **k):
    for d in range(n):
        time.sleep(ara)
        try: r = OZ.get(u, headers=UA, timeout=60, **k)
        except requests.RequestException as e: print("baglanti", type(e).__name__, u[:70], flush=True); time.sleep(5 * (d + 1)); continue
        if r.status_code == 200: return r
        print("cevap", r.status_code, u[:90], flush=True); time.sleep(8 * (d + 1))
    return None


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--cikti", default="cik"); a = ap.parse_args(); os.makedirs(a.cikti, exist_ok=True); yaz = lambda f, x: json.dump(x, open(os.path.join(a.cikti, f), "w"), separators=(",", ":"))
    W = {}
    for s, t in WIKI.items():
        r = al(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{urllib.parse.quote(t, safe='')}/daily/20240101/20261228", .3, 2)
        if r: W[s] = [[x["timestamp"][:8], x["views"]] for x in r.json()["items"]]; print("WIKI", s, len(W[s]), flush=True)
    yaz("wiki.json", W); H = {}
    for s, q in HABER.items():
        H[s] = []
        for b, e in (("20240101000000", "20241231235959"), ("20250101000000", "20251231235959"), ("20260101000000", "20261228235959")):
            r = al("https://api.gdeltproject.org/api/v2/doc/doc", 35, 4, params={"query": q + " sourcelang:english", "mode": "timelinevolraw", "format": "json", "startdatetime": b, "enddatetime": e})
            try: z = r.json()["timeline"][0]["data"]; H[s] += [[x["date"][:8], x["value"], x.get("norm")] for x in z]
            except Exception as ex: print("GDELT", s, b[:4], type(ex).__name__, (r.text[:120] if r else ""), flush=True)
        print("GDELT", s, len(H[s]), H[s][:1], H[s][-1:], flush=True); yaz("gdelt.json", H)
    yaz("gdelt.json", H)
