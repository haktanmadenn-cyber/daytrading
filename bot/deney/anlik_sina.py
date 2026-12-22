# -*- coding: utf-8 -*-
"""Anlik paper botun sinavi: son seanslari dakika dakika oynatir (emir yok, fiyat sorgusu yok), islemleri motorun kendi sonucuyla karsilastirir."""
import os, sys, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kibar
from datetime import datetime, timezone, timedelta
import numpy as np, pandas as pd
import anlik_paper as B
T, V4, canli = B.T, B.V4, B.canli
canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); B.GERCEK_EMIR = False
ayar = json.load(open(B.AYAR, encoding="utf-8")); saat = [None]; GUN = {}
B.ny = lambda: saat[0]
B.vade_bul = lambda s, g: g
B.teklif = lambda s, v, t, f: (f"{s}{t}{f}", 1.0, 1.1)
B.kontrat_teklif = lambda o: (1.0, 1.1)
B.son_islem = lambda s: {}
B.bugun = lambda s, g, z: ((lambda d: d[d.index < z.floor("min")])(GUN[s]), 0)
import builtins; pr = builtins.print; B.print = lambda *a, **k: None
gunler = sorted(f[4:14] for f in os.listdir(os.path.join(B.KOK, "docs", "veri")) if f.startswith("gun_"))[-8:]
ayni = top = 0
for g in gunler:
    gun = datetime.fromisoformat(g).date(); H = [B.Hisse(k, u, gun) for k, u in ayar["uyeler"].items()]
    for h in H:
        GUN[h.sym] = canli.bugun_cek(h.sym, gun, pd.Timestamp(f"{g} 16:00", tz=B.NY).tz_convert("UTC").to_pydatetime())
    d = {"acik": {}, "kapali": [], "kacan": []}
    for m in range(600, 946):
        saat[0] = pd.Timestamp(f"{g} {m // 60:02d}:{m % 60:02d}:04", tz=B.NY); B.adim([h for h in H if m % 30 in (0, 1, 17) or any(p["uye"] == h.uk for p in d["acik"].values())], d, ayar)
    for h in H:
        if not h.acik_mi:
            pr(g, h.sym, h.rejim, "kapali gun"); continue
        df = pd.concat([h.hist, GUN[h.sym]]); D = T.Dakika(df); M = T.Mumlar(D, 30); A = T.Adimlar(D, 30, M, M); L = T.cizgi_seti(T.Cizgiler(M, A), h.y, h.cfg)[:6]
        f = h.u["filtre"]; k = np.zeros(len(D.c), bool)
        if f.startswith("14:00"):
            k = D.dk >= 840
        elif "HY" in f:
            gl = sorted(set(D.tarih)); Dr = T.Dakika(df[df.index.date >= gl[-canli.REJIM_GUN]]); Mr = T.Mumlar(Dr, 30); hy = canli.dusuk_hacim(Dr) | V4.dakika_kapilari(Dr, Mr, V4.rejim_hesapla(Dr, Mr, Dr.gun_no[gun]))["Testere (3 oy)"]; j = np.searchsorted(Dr.t, D.t, side="right") - 1; k = np.where(j >= 0, hy[np.maximum(j, 0)], False)
        e, T.TMUM = T.TMUM, False; g0 = D.gun_no[gun]; isl = V4.simule4(A, D, *L, int(np.searchsorted(A.gun, g0)) - 1, kapali=(k[A.e], k[A.e])); T.TMUM = e
        mot = [(q[0], int(D.dk[q[3]]) + 1, min(int(D.dk[q[4]]) + 1, 940)) for q in isl if D.gun[q[3]] == g0 and D.dk[q[3]] + 1 <= 930]
        bot = [(p["poz"], p["mum_son"], int(p["sat"]["zaman"][:2]) * 60 + int(p["sat"]["zaman"][3:5])) for p in d["kapali"] if p["uye"] == h.uk]
        yanlis = [p["mum_son"] for p in d["kapali"] if p["uye"] == h.uk and p.get("dogru") is False] + [k["zaman"] for k in d["kacan"] if k["uye"] == h.uk]
        es = len(mot) == len(bot) and all(a[:2] == b[:2] and abs(a[2] - b[2]) <= 1 for a, b in zip(mot, bot)); top += 1; ayni += es
        pr(g, h.sym, "AYNI" if es else "FARKLI", "motor", mot, "bot", bot, "dogrulanmayan", yanlis, flush=True)
pr("SONUC", ayni, "/", top)
