# -*- coding: utf-8 -*-
"""Alis-satis farki: indicative son kotasyonlar. Sembol basina 1-2 istek."""
import os, sys, json, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from aktif2 import al, VERI, KOK, zs


def main():
    P = {}
    for ad in ("aktif.json", "dunya.json"):
        j = json.load(open(os.path.join(KOK, ad), encoding="utf-8"))
        for k in ("hisse", "fon", "liste"):
            for r in j.get(k) or []: P[r["sym"]] = r["fiyat"]
        for r in j.get("hepsi") or []: P.setdefault(r[0], r[1])
    L = open(os.path.join(KOK, "liste2.txt")).read().split(); C = {}; simdi = datetime.now(timezone.utc)
    for s in L:
        f = P.get(s)
        if not f: print(s, "fiyat yok"); continue
        try:
            j = al(VERI + f"/v1beta1/options/snapshots/{s}", {"feed": "indicative", "limit": 1000, "expiration_date_gte": str((simdi + timedelta(days=1)).date()), "expiration_date_lte": str((simdi + timedelta(days=22)).date()), "strike_price_gte": round(f * .97, 2), "strike_price_lte": round(f * 1.03, 2)})
        except Exception as e:
            print(s, "hata", str(e)[:90]); continue
        S = {}
        for a, x in (j.get("snapshots") or {}).items():
            k = x.get("latestQuote") or {}; b_, a_ = k.get("bp"), k.get("ap"); v = a[len(a) - 15:len(a) - 9]
            if b_ and a_ and a_ > b_ > 0: S.setdefault(v, []).append((a_ - b_, (a_ + b_) / 2, k.get("t", "")))
        r = {}
        for v in sorted(S)[:3]:
            q = S[v]; r[v] = [round(float(np.median([x[0] for x in q])) * 100, 1), round(float(np.median([x[0] / x[1] for x in q])) * 100, 1), round(float(np.median([x[1] for x in q])) * 100), len(q), max(x[2] for x in q)[:16]]
        C[s] = r; print(s, f, r, flush=True)
    json.dump(C, open("fark.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
