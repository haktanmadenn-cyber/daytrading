# -*- coding: utf-8 -*-
"""PANEL SINAVI: canli gunleri bastan ve TAM veriyle yeniden hesaplar, panelin 16 dk gecikmeli veriyle yazdigi kayitla karsilastirir.
Panele, botlara ve kurallara dokunmaz; sadece okur. Kullanim: python bot/deney/panel_sina.py --gunler 2026-12-17,2026-12-18 --sembol AMD,COIN --cikti KLASOR"""
import os, sys, json, argparse, time, traceback
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pandas as pd
import canli

T, NY = canli.T, canli.NY
VERI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "veri")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--gunler", required=True); ap.add_argument("--sembol", required=True); ap.add_argument("--cikti", required=True); a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True); canli.anahtar()
    ADAY = json.load(open(canli.ADAY_DOSYA, encoding="utf-8")); G = [date.fromisoformat(g) for g in a.gunler.split(",")]
    bit = datetime.now(timezone.utc) - timedelta(minutes=20); bas = datetime(G[0].year, G[0].month, G[0].day, 13, tzinfo=timezone.utc) - timedelta(days=canli.GECMIS_GUN + 3)
    for sym in a.sembol.split(","):
        t0 = time.time(); H = T.hisse_cek(sym, bas, bit); out = {}
        for gun in G:
            gd = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
            hist = H[(H.index.date < gun) & (H.index >= pd.Timestamp(gd - timedelta(days=canli.GECMIS_GUN)).tz_convert(NY))]; bg = H[H.index.date == gun]
            try:
                r = canli.sembol_isle(sym, ADAY[sym], gun, pd.Timestamp(f"{gun} 16:00", tz=NY), hist, bg=bg.copy())
            except Exception as e:
                traceback.print_exc(); out[str(gun)] = {"hata": f"{type(e).__name__}: {e}"[:200]}; continue
            P = json.load(open(os.path.join(VERI, f"gun_{gun}.json"), encoding="utf-8"))["S"].get(sym) or {"I": []}; f = lambda L: {f"{x[0]}|{x[2]}|{x[4]}": [x[1], x[3], x[5], x[6], x[7], x[8]] for x in L}
            y, p = f(r[0]["I"] if r else []), f(P["I"]); ort = [k for k in p if k in y]
            out[str(gun)] = {"panel": len(p), "yeni": len(y), "ortak": len(ort), "ayni": sum(p[k][1:] == y[k][1:] for k in ort), "filtre_ayni": sum(p[k][0] == y[k][0] for k in ort),
                             "fark": [[k, p[k], y[k]] for k in ort if p[k] != y[k]][:40], "panelde_fazla": [[k, p[k]] for k in p if k not in y][:60], "panelde_eksik": [[k, y[k]] for k in y if k not in p][:60]}
        json.dump(out, open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        print(sym, {g: {k: v for k, v in x.items() if isinstance(v, (int, str))} for g, x in out.items()}, f"{time.time() - t0:.0f} sn", flush=True)


if __name__ == "__main__":
    main()
