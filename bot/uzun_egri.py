# -*- coding: utf-8 -*-
"""Secili stratejilerin haftalik birikimli kar egrisi (100 $/islem). Kullanim: python bot/uzun_egri.py KLASOR LISTE.json CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
AD = {f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk": i for i, (tf, y, cfg) in enumerate(strateji_listesi())}
liste = json.load(open(sys.argv[2], encoding="utf-8"))
out = []
for it in liste:
    f = glob.glob(os.path.join(sys.argv[1], "**", f"{it['sym']}_uzun.npz"), recursive=True)
    if not f or it["ad"] not in AD:
        print("yok", it); continue
    z = np.load(f[0]); s = AD[it["ad"]]; fi = FILTRE.index(it["filtre"])
    eq = np.cumsum(z["R"][s, fi, :].astype(np.float32)) * 100
    g = [str(x) for x in z["gunler"]]
    hafta = {}
    for d, v in zip(g, eq):
        import datetime as dt
        y, w, _ = dt.date.fromisoformat(d).isocalendar(); hafta[f"{y}-H{w:02d}"] = round(float(v))
    out.append({**it, "hafta": hafta})
json.dump(out, open(sys.argv[3], "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(out), "egri")
