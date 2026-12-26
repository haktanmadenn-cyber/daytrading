# -*- coding: utf-8 -*-
"""Piyasa acikken gerceklesen alis-satis farki: 22-24 Aralik islemlerinden (Roll olcusu + ardisik islem farki). Sembol basina 2-4 istek."""
import os, sys, json
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from aktif2 import al, VERI, KOK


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
            j = al(VERI + f"/v1beta1/options/snapshots/{s}", {"feed": "indicative", "limit": 1000, "expiration_date_gte": str((simdi + timedelta(days=1)).date()), "expiration_date_lte": str((simdi + timedelta(days=22)).date()), "strike_price_gte": round(f * .95, 2), "strike_price_lte": round(f * 1.05, 2)})
            ad = list(j.get("snapshots") or {})
            if not ad: print(s, "kontrat yok"); continue
            v0 = min(a[len(a) - 15:len(a) - 9] for a in ad); ad = [a for a in ad if a[len(a) - 15:len(a) - 9] == v0]
            ks = sorted({int(a[-8:]) / 1000 for a in ad}, key=lambda k: abs(k - f))[:3]; ad = [a for a in ad if int(a[-8:]) / 1000 in ks]
            T, tok = {}, None
            for _ in range(4):
                p = {"symbols": ",".join(ad), "start": "2026-12-22T15:00:00Z", "end": "2026-12-24T17:50:00Z", "limit": 10000}
                if tok: p["page_token"] = tok
                q = al(VERI + "/v1beta1/options/trades", p)
                for a, l in (q.get("trades") or {}).items(): T.setdefault(a, []).extend(l)
                tok = q.get("next_page_token")
                if not tok: break
        except Exception as e:
            print(s, "hata", str(e)[:90], flush=True); continue
        ro, ar, pr, n = [], [], [], 0
        for a, l in T.items():
            G = {}
            for x in l: G.setdefault(x["t"][:10], []).append((x["t"], float(x["p"])))
            for g, y in G.items():
                y.sort(); p = np.array([z[1] for z in y]); n += len(p)
                if len(p) < 25: continue
                d = np.diff(p); m = np.abs(d) < .25 * np.median(p); d = np.where(m, d, 0.); c = float(np.mean(d[1:] * d[:-1])); ro.append((2 * np.sqrt(max(0., -c)), len(p))); pr.append((float(np.median(p)), len(p)))
                t = np.array([datetime.fromisoformat(z[0][:19] + "+00:00").timestamp() for z in y]); k = (np.diff(t) <= 3) & (d != 0); ar += list(np.abs(d[k]))
        if not ro: print(s, v0, "islem az", n, flush=True); C[s] = [v0, None, None, None, n]; continue
        w = np.array([x[1] for x in ro], float); R = float(np.sum(np.array([x[0] for x in ro]) * w) / w.sum()); M = float(np.sum(np.array([x[0] for x in pr]) * w) / w.sum())
        C[s] = [v0, round(R * 100, 1), round(float(np.median(ar)) * 100, 1) if ar else None, round(M * 100), n]; print(s, v0, "roll", C[s][1], "ardisik", C[s][2], "prim", C[s][3], "islem", n, flush=True)
    json.dump(C, open("fark2.json", "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
