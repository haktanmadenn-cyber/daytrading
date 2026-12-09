# -*- coding: utf-8 -*-
"""GECMISI DOLDUR: son N islem gununu canli botla birebir ayni kodla yeniden oynatir (VWAP olculeri dahil).
Kullanim: python bot/gecmis.py --sembol NVDA --gun 64 --cikti parca"""
import os, sys, json, argparse, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import canli

T, NY = canli.T, canli.NY


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True)
    ap.add_argument("--gun", type=int, default=64)
    ap.add_argument("--cikti", default="parca")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    ADAY = json.load(open(canli.ADAY_DOSYA, encoding="utf-8"))
    bugun = pd.Timestamp.now(tz=NY).date()
    for sym in a.sembol.split(","):
        t0 = time.time()
        bit = datetime(bugun.year, bugun.month, bugun.day, 13, 0, tzinfo=timezone.utc)
        bas = bit - timedelta(days=canli.GECMIS_GUN + int(a.gun * 1.6) + 10)
        H = T.hisse_cek(sym, bas, bit)
        gunler = sorted(set(H.index.date))
        hedef = [g for g in gunler if g < bugun][-a.gun:]
        sonuc, filtreler = {}, None
        for k, gun in enumerate(hedef):
            gd = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
            hist = H[(H.index.date < gun) & (H.index >= pd.Timestamp(gd - timedelta(days=canli.GECMIS_GUN)).tz_convert(NY))]
            bg = H[H.index.date == gun]
            try:
                r = canli.sembol_isle(sym, ADAY[sym], gun, pd.Timestamp(f"{gun} 16:00", tz=NY), hist, bg=bg.copy())
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"{sym} {gun}: hata ({e})")
                r = None
            if r:
                sonuc[str(gun)], filtreler = r[0], r[1]
            if (k + 1) % 10 == 0:
                print(f"{sym}: {k + 1}/{len(hedef)} gun ({time.time() - t0:.0f} sn)", flush=True)
        n = sum(len(v["I"]) for v in sonuc.values())
        print(f"{sym}: {len(sonuc)} gun, {n} islem ({time.time() - t0:.0f} sn)")
        json.dump({"sym": sym, "filtreler": filtreler, "gunler": sonuc}, open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
