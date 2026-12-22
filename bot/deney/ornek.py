# -*- coding: utf-8 -*-
"""Bosluklu gun kuralini anlatan tek ornek grafik: AMD, 17 Aralik 2026."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from datetime import date
import pandas as pd, pozisyon_grafik as G, canli
canli.anahtar(); os.makedirs(G.T.ONBELLEK, exist_ok=True)
r = G.sembol("AMD", date(2026, 12, 17), {0: {"tf": 30, "yontem": "m2", "cfg": [10, 52.5, 55, 57.5]}}, pd.Timestamp("2026-12-17 16:00", tz=G.NY).tz_convert("UTC").to_pydatetime())
json.dump(r, open(os.path.join(canli.KOK, "docs", "deney", "veri", "ornek_bosluk.json"), "w"), separators=(",", ":"))
