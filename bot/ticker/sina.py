# -*- coding: utf-8 -*-
"""Gercek veride sinama: yeni tarama, 2,8 yillik eski uzun taramayla (17.776 x 7 filtre) ayni kari buluyor mu?
Kullanim: python bot/ticker/sina.py SEMBOL ESKI_NPZ"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from datetime import date
import motor as M, veri
from motor import FIL, KI
ESKI = [(), ("G",), ("D",), ("G", "D"), ("G", "Y"), ("H",), ("G", "D", "H")]
sym, npz = sys.argv[1:3]
z = np.load(npz); gl = [str(x) for x in z["gunler"]]; V = veri.yukle(sym, date.fromisoformat(gl[-1])); benim = [str(g) for g, k in zip(V["agun"], V["gecerli"]) if k]
print(sym, "eski gun", len(gl), "yeni gun", len(benim), "yalniz eskide", sorted(set(gl) - set(benim))[:8], "yalniz yenide", sorted(set(benim) - set(gl))[:8], flush=True)
ortak = set(gl) & set(benim); gec = np.array([str(g) in ortak for g in V["agun"]]); dg = M.Deger(sym, V["D"], V["agun"], V["ops"], V["strik"], gec, V["ayi"]); t = time.time(); R = dg.tara(4); print("tarama", round(time.time() - t, 1), "sn", R.shape, flush=True)
m = np.array([x in ortak for x in gl])
for fi, f in enumerate(ESKI):
    i = FIL.index(tuple(x for x in "GDYUAVH" if x in f)); e = z["R"][:, fi, :][:, m].astype(np.float64).sum(1) * 100; n = (z["R"][:, fi, :][:, m] != 0).sum(1); y = R[:, i, 0, KI["top"]]; yn = R[:, i, 0, KI["gun"]]; d = np.abs(e - y)
    print(f"  {M.FAD[i]:38s} ayni (fark < 3 $): %{100 * (d < 3).mean():.2f}  gun sayisi ayni: %{100 * (n == yn).mean():.2f}  en buyuk fark {d.max():.0f} $  korelasyon {np.corrcoef(e, y)[0, 1]:.6f}", flush=True)
