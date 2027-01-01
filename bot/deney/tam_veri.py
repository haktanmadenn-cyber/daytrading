# -*- coding: utf-8 -*-
"""Kabul testi: bildirim botlari yeni canli veriyle gecmis seanslari saat saat yasar (her dakika o saatin verisini API'den ister). Bildirim gitmez."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sinyal as Q
from sinyal import *
canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); T.time.sleep = lambda x: None; M_ = []; Q.gonder = lambda b, t, e, o=4, konu=None: M_.append((b, t.replace("\n", " / "))) or True
print("OPRA", CV.opra(T.api_get)("/v1beta1/options/snapshots/COIN", {"feed": "indicative", "limit": 1}).keys())
Q.B.vade_bul = lambda s, g: g; Q.B.teklif = lambda s, v, t, f: (f"{s}{v:%y%m%d}{t}{int(round(f)) * 1000:08d}", 1.0, 1.1); Q.B.kontrat_teklif = lambda o: (1.0, 1.1); SEC = {"4-2", "5-1", "2-1"}; sy = sorted({S[i]["sym"] for k in KOMBI if k["kod"] in SEC for i in k["u"]})
class F0:
    def __init__(s, v): s.v = v
    def result(s): return s.v
for gun in [date for date in (datetime(2026, 12, 23).date(), datetime(2026, 12, 30).date(), datetime(2026, 12, 31).date())]:
    rj = hist_yukle(sy, gun); d = {"acik": [], "kapali": []}; onb = {"son": {}, "cizgi": {}}; M_.clear(); ek = 0
    for m in range(600, 942):
        s = pd.Timestamp(f"{gun} {m // 60:02d}:{m % 60:02d}:04", tz=NY); bg = CV.bugun(cek, sy, gun, s, bekle=0); ek += bg is None; adim(d, KOMBI, SEC, True, gun, rj, bg, s, lambda f, *a: F0(f(*a)), {}, onb)
    J = json.load(open(os.path.join(KOK, "docs", "veri", f"gun_{gun}.json")))["S"]; FL = json.load(open(os.path.join(KOK, "docs", "veri", "ozet.json")))["filtreler"]
    pa = sorted((x["kisa"], r[4], r[2], r[3]) for i, x in enumerate(S) if any(k["kod"] in SEC and i in k["u"] for k in KOMBI) for r in J.get(x["sym"], {}).get("I", []) if r[0] == x["aday"] and (r[1] >> FL.index(x["f"])) & 1)
    print("SONUC", gun, "bot", sorted((p["kisa"], p["yon"], p["mum"] // 60, p["mum"] % 60, p["saat0"], p.get("saat1")) for p in d["kapali"] + d["acik"]), "| panel", pa, "| veri gelmeyen dk", ek, CV.DURUM, flush=True)
k, v = CV.gizle({"acik": [{"p0": 1, "h0": 2, "ts0": time.time()}], "kapali": [{"p0": 1, "p1": 3, "ts0": 1, "ts1": time.time() - 1000}]}); print("SONUC gizle", k, v)
