# -*- coding: utf-8 -*-
"""gercek alis-satis farki tahmini: (1) 31 Aralik kapanisindaki OPRA teklifleri, (2) gecmis girislerin ilk dakikasindaki opsiyon islemlerinin ziplamasi"""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v11"))
import paper11 as P
from concurrent.futures import ThreadPoolExecutor
pd = P.pd; P.Z.TU.canli.anahtar(); P.OT.headers.update(P.T.OTURUM.headers); L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "occ.json"))); O = {"teklif": {}, "giris": []}
S = sorted({x[4] for x in L}); F = P.son_islem(S)
for s in S:
    try:
        f = F[s][1]; j = P.veri_al(f"/v1beta1/options/snapshots/{s}", {"feed": "opra", "limit": 1000, "expiration_date_gte": "2027-01-02", "expiration_date_lte": "2027-01-15", "strike_price_gte": round(f * .97 - 1, 2), "strike_price_lte": round(f * 1.03 + 1, 2)})["snapshots"]; v = min(k[len(s):len(s) + 6] for k in j); r = []
        for tip in "CP":
            A = [(abs(int(k[-8:]) / 1000 - f), k, x["latestQuote"]) for k, x in j.items() if k[len(s):len(s) + 6] == v and k[len(s) + 6] == tip and x.get("latestQuote", {}).get("ap")]
            if A: q = min(A, key=lambda a: a[0]); r.append([q[1], q[2]["bp"], q[2]["ap"], q[2]["t"]])
        O["teklif"][s] = r
    except Exception as e: O["teklif"][s] = str(e)[:100]
def bir(x):
    occ, t, p0 = x[:3]; a = pd.Timestamp(t); b = a + pd.Timedelta(seconds=90); T = []; tok = None
    try:
        while True:
            p = {"symbols": occ, "start": a.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": b.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 10000}; p.update({"page_token": tok} if tok else {}); j = P.veri_al("/v1beta1/options/trades", p); T += (j.get("trades") or {}).get(occ) or []; tok = j.get("next_page_token")
            if not tok: break
    except Exception as e: return x + [str(e)[:80]]
    if len(T) < 2: return x + [len(T), None, None, None]
    ts = np.array([pd.Timestamp(q["t"]).value / 1e9 for q in T]); pr = np.array([float(q["p"]) for q in T]); d = np.abs(np.diff(pr)); m = (np.diff(ts) < 2) & (d > 0); w = ((ts - ts[0]) // 5).astype(int); g = [pr[w == i].max() - pr[w == i].min() for i in set(w) if (w == i).sum() >= 3]
    return x + [len(T), round(float(np.median(d[m])), 4) if m.any() else 0.0, round(float(np.median(g)), 4) if g else None, round(float(pr[0]), 3)]
with ThreadPoolExecutor(8) as ex: O["giris"] = list(ex.map(bir, L))
os.makedirs("/tmp/cik", exist_ok=True); json.dump(O, open("/tmp/cik/fark.json", "w")); print({s: [(q[1], q[2]) for q in r] if isinstance(r, list) else r for s, r in O["teklif"].items()}); print(len(O["giris"]), sum(isinstance(x[7], str) for x in O["giris"]))
