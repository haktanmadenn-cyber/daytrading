# -*- coding: utf-8 -*-
"""Bolunmeye (split) gore duzeltilmis gunluk mumlar, 2023'ten bugune.
Kullanim: python bot/gunluk_cek.py SEMBOLLER(virgullu) CIKTI_KLASOR [BASLANGIC]"""
import os, sys, json
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import tunel_v3 as T
import canli


def cek(sym, bas):
    bit = datetime.now(timezone.utc) - timedelta(minutes=16)
    satir, token, feed = [], None, "sip"
    while True:
        p = {"timeframe": "1Day", "start": T.zs(bas), "end": T.zs(bit), "limit": 10000, "adjustment": "split", "feed": feed}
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
    df = pd.DataFrame(satir)
    df["tarih"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(T.NY).dt.strftime("%Y-%m-%d")
    return [[r.tarih, float(r.o), float(r.h), float(r.l), float(r.c), float(r.v)] for r in df.itertuples()]


def main(semboller, klasor, bas="2023-01-01"):
    canli.anahtar()
    os.makedirs(klasor, exist_ok=True)
    b = datetime.fromisoformat(bas).replace(tzinfo=timezone.utc)
    for s in semboller.split(","):
        g = cek(s.strip(), b)
        json.dump({"sym": s.strip(), "kolon": ["tarih", "o", "h", "l", "c", "v"], "duzeltme": "split", "gun": g},
                  open(os.path.join(klasor, f"{s.strip()}.json"), "w"), separators=(",", ":"))
        print(s, len(g), g[0][0], g[-1][0], flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
