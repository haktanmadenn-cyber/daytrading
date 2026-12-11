# -*- coding: utf-8 -*-
"""Gunluk ozellikler (dakika verisinden): hacim, emir akisi tahmini (tick kurali ile isaretli hacim), gun ici verim,
gerceklesen oynaklik, VWAP kesisimleri, son saat hacim payi. Yatay bolge oncesi farklari incelemek icin.
Kullanim: python bot/yatay_ozellik.py --sembol AAPL,AMD --bas 2024-01-01 --cikti docs/uzun/ozellik"""
import os, sys, json, argparse
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli
import tam_uzun as U

T, NY = canli.T, canli.NY


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True)
    ap.add_argument("--bas", default="2024-01-01")
    ap.add_argument("--cikti", default="docs/uzun/ozellik")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    bas = datetime.combine(date.fromisoformat(a.bas), datetime.min.time(), timezone.utc)
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    for sym in a.sembol.split(","):
        try:
            df = T.hisse_cek(sym, bas, bit)
            dk = df.index.hour * 60 + df.index.minute
            df = df[(dk >= 570) & (dk < 960)]
            satir = []
            for g, d in df.groupby(df.index.date):
                if len(d) < 200:
                    continue
                c, v, h, l, o = d["c"].values, d["v"].values.astype(float), d["h"].values, d["l"].values, d["o"].values
                dc = np.diff(c, prepend=o[0])
                sgn = np.sign(dc)
                imb = float((sgn * v).sum() / max(v.sum(), 1))
                son = d.index.hour * 60 + d.index.minute >= 900
                imb_son = float((sgn[son] * v[son]).sum() / max(v[son].sum(), 1))
                ilk = d.index.hour * 60 + d.index.minute < 630
                tp = (h + l + c) / 3
                vw = np.cumsum(tp * v) / np.maximum(np.cumsum(v), 1)
                kes = int((np.diff(np.sign(c - vw)[5:]) != 0).sum())
                lr = np.diff(np.log(c))
                satir.append([str(g), round(float(o[0]), 4), round(float(h.max()), 4), round(float(l.min()), 4), round(float(c[-1]), 4),
                              int(v.sum()), round(imb, 4), round(imb_son, 4),
                              round(float(abs(c[-1] - o[0]) / max(np.abs(dc).sum(), 1e-9)), 4),        # gun ici verim
                              round(float(lr.std() * np.sqrt(390) * 100), 4),                          # gerceklesen oynaklik %
                              kes, round(float(v[son].sum() / max(v.sum(), 1)), 4),
                              round(float((h[ilk].max() - l[ilk].min()) / max(h.max() - l.min(), 1e-9)), 4),  # ilk saat araligi payi
                              round(float((c[-1] - vw[-1]) / max(h.max() - l.min(), 1e-9)), 4)])        # kapanis-VWAP / gun araligi
            json.dump({"sym": sym, "kolon": ["tarih", "o", "h", "l", "c", "hacim", "emir_akisi", "emir_akisi_son_saat", "gun_ici_verim",
                                              "oynaklik", "vwap_kesisim", "son_saat_hacim", "ilk_saat_payi", "kapanis_vwap"], "gun": satir},
                      open(os.path.join(a.cikti, f"{sym}.json"), "w"), separators=(",", ":"))
            print(sym, len(satir), flush=True)
        except Exception as e:
            print(sym, "hata", e)


if __name__ == "__main__":
    main()
