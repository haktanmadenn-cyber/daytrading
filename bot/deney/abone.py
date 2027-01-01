# -*- coding: utf-8 -*-
"""Canli veri aboneligi calisiyor mu? Sadece okur, anahtar yazmaz."""
import os, requests, pandas as pd
H = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"].strip(), "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"].strip()}; V = "https://data.alpaca.markets"
n = pd.Timestamp.now(tz="UTC"); z = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
def dene(ad, yol, **p):
    r = requests.get(V + yol, headers=H, params=p, timeout=20); print("TEST", ad, r.status_code, "limit", r.headers.get("X-RateLimit-Limit"), r.text[:260].replace("\n", " "), flush=True); return r
print("TEST saat", n)
dene("SIP son teklif", "/v2/stocks/quotes/latest", symbols="COIN", feed="sip")
dene("SIP son islem", "/v2/stocks/trades/latest", symbols="COIN", feed="sip")
dene("SIP mum, bitis simdi", "/v2/stocks/bars", symbols="COIN", timeframe="1Min", start=z(n - pd.Timedelta(days=2)), end=z(n), feed="sip", limit=3, sort="desc")
r = dene("OPRA zincir", "/v1beta1/options/snapshots/COIN", feed="opra", limit=2)
dene("indicative zincir", "/v1beta1/options/snapshots/COIN", feed="indicative", limit=2)
if r.ok and r.json().get("snapshots"):
    o = next(iter(r.json()["snapshots"])); dene("OPRA son teklif", "/v1beta1/options/quotes/latest", symbols=o, feed="opra")
dene("opsiyon mumu, bitis simdi", "/v1beta1/options/bars", symbols="COIN270108C00095000", timeframe="1Min", start=z(n - pd.Timedelta(days=2)), end=z(n), limit=3)
