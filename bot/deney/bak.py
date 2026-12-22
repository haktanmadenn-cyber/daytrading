# -*- coding: utf-8 -*-
"""SALT OKUNUR: paper hesabinin emir gecmisi + ucretsiz IEX verisinin ne kadar taze oldugu. Emir gondermez."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from datetime import datetime, timedelta, timezone
import alpaca_paper as P, canli, tunel_v3 as T
canli.anahtar()
print("HESAP", P.hesap_ozet())
k, e = P.api("GET", "/v2/orders", params={"status": "all", "limit": 500, "after": "2026-12-01T00:00:00Z"})
print("EMIR SAYISI", k, len(e) if isinstance(e, list) else e)
for o in (e if isinstance(e, list) else []):
    print("  ", o["submitted_at"][:19], o["symbol"], o["side"], o["qty"], o["status"], o.get("filled_avg_price"))
k, h = P.api("GET", "/v2/account/activities", params={"page_size": 50}); print("HAREKET", k, len(h) if isinstance(h, list) else h, [(x.get("activity_type"), x.get("symbol"), x.get("date") or x.get("transaction_time")) for x in h][:20] if isinstance(h, list) else "")
s = datetime.now(timezone.utc); print("SIMDI", s)
for sym in ("AMD", "COIN", "GLD", "MSTR"):
    for f in ("iex", "sip"):
        try:
            b = T.api_get(f"/v2/stocks/{sym}/bars", {"timeframe": "1Min", "start": T.zs(s - timedelta(hours=1)), "end": T.zs(s), "limit": 100, "feed": f}).get("bars") or []
            print(sym, f, len(b), b[-1] if b else None)
        except Exception as x:
            print(sym, f, "HATA", str(x)[:160])
    try:
        print(sym, "son", T.api_get(f"/v2/stocks/{sym}/snapshot", {"feed": "iex"}).get("latestTrade"))
        z = T.api_get(f"/v1beta1/options/snapshots/{sym}", {"feed": "indicative", "limit": 3})["snapshots"]
        for a, b in z.items(): print("   ops", a, b.get("latestQuote"))
    except Exception as x:
        print(sym, "HATA", str(x)[:160])
