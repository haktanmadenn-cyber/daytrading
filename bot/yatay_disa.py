# -*- coding: utf-8 -*-
"""Elle yatay isaretleme icin gunluk veri: OHLC + otomatik testere (2/3 oy) ve dusuk hacim dakika paylari.
Kullanim: python bot/yatay_disa.py --bas 2024-02-01 --cikti docs/uzun/yatay"""
import os, sys, json, argparse
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli
import tam_uzun as U

T, V4, NY = canli.T, canli.V4, canli.NY
SEMB = "QQQ,SPY,NVDA,TSLA,AAPL,AMZN,META,MSFT,GOOGL,AMD,PLTR,COIN,MSTR,SNDK,TSM,UNG,GLD,SLV,FCX,MU,AVGO,IWM,TQQQ"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bas", default="2024-02-01")
    ap.add_argument("--sembol", default=SEMB)
    ap.add_argument("--cikti", default="docs/uzun/yatay")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    bas_t = date.fromisoformat(a.bas)
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    for sym in a.sembol.split(","):
        try:
            df = T.hisse_cek(sym, datetime.combine(bas_t, datetime.min.time(), timezone.utc) - timedelta(days=60), bit)
            D = T.Dakika(df)
            gl = [g for g in sorted(D.gun_no) if g >= bas_t]
            M30 = T.Mumlar(D, 30)
            R = V4.rejim_hesapla(D, M30, D.gun_no[gl[0]])
            K = V4.dakika_kapilari(D, M30, R)
            lv = U.dusuk_hacim(D)
            satir = []
            for g in gl:
                m = D.tarih == g
                if not m.any():
                    continue
                satir.append([str(g), round(float(D.o[m][0]), 2), round(float(D.h[m].max()), 2), round(float(D.l[m].min()), 2), round(float(D.c[m][-1]), 2),
                              round(float(K["Testere (2 oy)"][m].mean()), 2), round(float(K["Testere (3 oy)"][m].mean()), 2), round(float(lv[m].mean()), 2)])
            json.dump({"sym": sym, "kolon": ["tarih", "o", "h", "l", "c", "testere2", "testere3", "dusuk_hacim"], "gun": satir},
                      open(os.path.join(a.cikti, f"{sym}.json"), "w"), separators=(",", ":"))
            print(sym, len(satir), "gun", flush=True)
        except Exception as e:
            print(sym, "hata:", e)


if __name__ == "__main__":
    main()
