# -*- coding: utf-8 -*-
"""HISSE TARAMASI: likit + volatil + opsiyonu islek semboller.
Her sembol icin: gunluk hareket (%), ATR%, dolar hacmi, en yakin vade (kac gunde bir vade var),
ATM opsiyon hacmi (son 5 gun) ve alis-satis farki (indicative anlik).
Kullanim: python bot/tarama.py --cikti tarama.json"""
import os, sys, json, argparse, math
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli

T, V4, NY = canli.T, canli.V4, canli.NY

ADAYLAR = """SNDK MU WDC STX AVGO AMD NVDA TSM ARM MRVL SMCI DELL ANET VRT ALAB CRDO COHR LITE CIEN
LRCX AMAT KLAC ASML INTC QCOM MPWR ON TER PLTR CRWD NET SNOW DDOG MDB ZS PANW NOW ORCL APP SHOP
TSLA RIVN UBER DASH ABNB CVNA HOOD COIN MSTR SOFI AFRM UPST NFLX META AMZN GOOGL MSFT AAPL
CEG VST OKLO NBIS CRWV IREN RKLB IONQ RGTI ASTS LLY UNH NKE BA CAT GS JPM XOM
SMH SOXX IWM QQQ SPY XLK XLE GDX ARKK TQQQ SOXL""".split()


def gunluk(sym, bas, bit):
    satir, token = [], None
    while True:
        p = {"timeframe": "1Day", "start": T.zs(bas), "end": T.zs(bit), "limit": 10000, "adjustment": "raw", "feed": "sip"}
        if token:
            p["page_token"] = token
        j = T.api_get(f"/v2/stocks/{sym}/bars", p)
        satir += j.get("bars") or []
        token = j.get("next_page_token")
        if not token:
            break
    return pd.DataFrame(satir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="tarama.json")
    a = ap.parse_args()
    os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    simdi = datetime.now(timezone.utc)
    bit = simdi - timedelta(minutes=20)
    bas = simdi - timedelta(days=130)
    sonuc = []
    for sym in ADAYLAR:
        try:
            d = gunluk(sym, bas, bit)
            if len(d) < 40:
                print(sym, "yetersiz gunluk veri"); continue
            d = d.tail(63).reset_index(drop=True)
            o, h, l, c, v = (d[k].astype(float).values for k in "ohlcv")
            onc = np.r_[np.nan, c[:-1]]
            tr = np.nanmax(np.vstack([h - l, np.abs(h - onc), np.abs(l - onc)]), axis=0)
            r = {"sym": sym, "fiyat": round(c[-1], 2),
                 "aralik": round(float(np.mean((h - l) / o) * 100), 2),          # gun ici en yuksek-en dusuk %
                 "govde": round(float(np.mean(np.abs(c / o - 1)) * 100), 2),     # acilis->kapanis mutlak %
                 "bosluk": round(float(np.nanmean(np.abs(o / onc - 1)) * 100), 2),
                 "atr": round(float(np.nanmean(tr[-14:]) / c[-1] * 100), 2),
                 "trend": round(float(np.mean(np.abs(c / o - 1)) / np.mean((h - l) / o)), 2),   # govde/aralik: 1'e yakin = tek yonlu gunler
                 "dolar_hacim_m": round(float(np.mean(c * v)) / 1e6, 0)}
            # opsiyon: son 5 islem gununde ATM +-2 basamak, en yakin vade
            gunler = [pd.Timestamp(t).date() for t in d["t"]][-5:]
            hacim, vadeler, primler = [], [], []
            for g in gunler:
                S = float(d["o"].iloc[[pd.Timestamp(t).date() for t in d["t"]].index(g)])
                vade, adim = V4.vade_ve_adim(sym, g, S)
                if vade is None:
                    continue
                vadeler.append((vade - g).days)
                f = math.floor(S / adim) * adim
                ks = [round(f + j * adim, 2) for j in range(-2, 4)]
                adlar = [V4.occ(sym, vade, t, k) for k in ks for t in "CP"]
                var = V4.bar_cek(adlar, g, "1Hour")
                hacim.append(sum(b.get("v", 0) for l_ in var.values() for b in l_))
                # ATM prim (ilk saat kapanisi, call+put ortalamasi) / hisse fiyati = opsiyonun "fiyatladigi" hareket
                atm = [V4.occ(sym, vade, t, k) for k in (round(f, 2), round(f + adim, 2)) for t in "CP"]
                pp = [var[x][0]["c"] for x in atm if var.get(x)]
                if pp:
                    primler.append(float(np.mean(pp)) / S * 100)
            r["ops_hacim"] = int(np.mean(hacim)) if hacim else 0
            r["atm_prim"] = round(float(np.median(primler)), 2) if primler else None
            r["hareket_prim"] = round(r["aralik"] / r["atm_prim"], 2) if primler and r["atm_prim"] else None
            r["vade_gun"] = round(float(np.mean(vadeler)), 1) if vadeler else None
            # alis-satis farki: indicative anlik (yaklasik)
            try:
                j = T.api_get(f"/v1beta1/options/snapshots/{sym}",
                              {"feed": "indicative", "limit": 1000, "expiration_date_lte": str(date.today() + timedelta(days=8)),
                               "strike_price_gte": round(c[-1] * 0.97, 2), "strike_price_lte": round(c[-1] * 1.03, 2)})
                sp = []
                for ad, s in (j.get("snapshots") or {}).items():
                    q = s.get("latestQuote") or {}
                    b_, a_ = q.get("bp"), q.get("ap")
                    if b_ and a_ and a_ > b_ > 0:
                        sp.append((a_ - b_) / ((a_ + b_) / 2) * 100)
                r["spread"] = round(float(np.median(sp)), 1) if sp else None
            except Exception as e:
                r["spread"] = None
                print(sym, "spread alinamadi:", str(e)[:80])
            print(r, flush=True)
            sonuc.append(r)
        except Exception as e:
            print(sym, "hata:", str(e)[:120])
    json.dump(sonuc, open(a.cikti, "w"), ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
