# -*- coding: utf-8 -*-
"""Hisse bolunmesine gore duzeltilmis hesap. Mevcut motoru DEGISTIRMEZ, sadece bu surec icinde sarar:
sinyaller duzeltilmis fiyattan, opsiyon kontrati ve primi gercek (ham) fiyattan gelir."""
import os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
import pandas as pd
import tunel_v3 as T
import tunel_v4 as V4
import gunluk_cek

if os.environ.get("KIBAR"):                       # canli dongu her ceyregin basinda calisir: o dakikalarda veri istegi atma
    import time
    _get = T.api_get

    def _kibar(yol, params):
        while datetime.now().minute % 15 < 4:
            time.sleep(5)
        return _get(yol, params)
    T.api_get = _kibar

KATSAYI = np.array([1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 25])
_Dakika, _ops, _sim = T.Dakika, V4.opsiyon_gunleri, V4.simule4
BOLUNME, GUNLUK = {}, {}


def gunluk(sym):
    if sym not in GUNLUK:
        GUNLUK[sym] = pd.DataFrame(gunluk_cek.cek(sym, datetime(2023, 1, 1, tzinfo=timezone.utc)), columns=["tarih", "o", "h", "l", "c", "v"]).set_index("tarih")
    return GUNLUK[sym]


def duz_dakika(df):
    sym = V4.AKTIF_SYM[0]
    H = _Dakika(df); G = gunluk(sym); kg = {}
    for g, ix in H.gun_no.items():
        r = H.gun_acilis[ix] / float(G.o.get(str(g), H.gun_acilis[ix]))
        kg[ix] = float(KATSAYI[np.argmin(np.abs(np.log(KATSAYI / r)))])
    kat = np.array([kg[x] for x in H.gun])
    d = df.copy()
    for k in ("o", "h", "l", "c", "vw"):
        d[k] = d[k].values / kat
    d["v"] = d["v"].values * kat
    D = _Dakika(d); D.ham, D.kat = H, kat
    BOLUNME[sym] = [(str(H.gun_ad[i]), kg[i - 1] / kg[i]) for i in sorted(kg) if i - 1 in kg and kg[i - 1] != kg[i]]
    return D


def hamla(isl, D):
    return [(q[0], q[1], q[2], q[3], q[4], q[5] * D.kat[int(q[3])], q[6] * D.kat[int(q[4])], *q[7:]) for q in isl]


def kur():
    T.Dakika = duz_dakika
    V4.opsiyon_gunleri = lambda sym, D, agun: _ops(sym, D.ham, agun)
    V4.simule4 = lambda A, D, *a, **k: hamla(_sim(A, D, *a, **k), D)
