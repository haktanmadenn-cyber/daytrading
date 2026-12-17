# -*- coding: utf-8 -*-
"""Bir gunde Bull/Bear listesindeki stratejiler neden girdi / girmedi: her sinyal mumu icin sebep.
Kullanim: python bot/neden_girmedi.py --gun 2026-12-17 --semboller AMD,TQQQ --cikti docs/uzun/neden_2026-12-17.json"""
import os, sys, json, argparse, sys as _s
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli

T, V4, NY = canli.T, canli.V4, canli.NY
ORJ = V4.simule4
KAYIT, ISTEK = {}, {}


def sarici(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=None, log=None, acik=None):
    f = _s._getframe(1).f_locals
    ai, fi, filtreler = f.get("ai"), f.get("fi"), f.get("filtreler")
    anah = (ai, filtreler[fi]) if filtreler is not None and fi is not None else None
    if anah in ISTEK or (ai, "Yok") in ISTEK and filtreler[fi] == "Yok":
        lg = []
        out = ORJ(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kapali, log=lg, acik=acik)
        g0 = A.gun[-1]
        L = {k: np.asarray(A.L[k]) for k in ("o", "c", "e", "atr")}
        tp = T.TAMPON * L["atr"]
        sat = []
        for (i, ham, neden) in lg:
            if A.gun[i] != g0:
                continue
            sat.append([canli.ny_saat(D.t[L["e"][i]]), "Call" if ham > 0 else "Put", round(float(L["c"][i]), 2),
                        round(float(Ug[i] + tp[i]), 2) if ham > 0 else round(float(Lg[i] - tp[i]), 2),
                        round(float(L["o"][i]), 2), round(float(L["atr"][i]), 2), neden])
        isl = [[canli.ny_saat(D.t[L["e"][o_[1]]]), "Call" if o_[0] > 0 else "Put", round(float(o_[5]), 2), canli.ny_saat(D.t[o_[4]])]
               for o_ in out if A.gun[o_[1]] == g0]
        mum = [[canli.ny_saat(D.t[L["e"][i]]), round(float(L["o"][i]), 2), round(float(L["c"][i]), 2),
                round(float(Ug[i] + tp[i]), 2) if Ug[i] == Ug[i] else None, round(float(Lg[i] - tp[i]), 2) if Lg[i] == Lg[i] else None]
               for i in range(len(A.gun)) if A.gun[i] == g0]
        KAYIT[(ai, filtreler[fi])] = {"sinyal": sat, "islem": isl, "mum": mum}
        return out
    return ORJ(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kapali, acik=acik)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gun", required=True); ap.add_argument("--semboller", required=True); ap.add_argument("--cikti", required=True)
    a = ap.parse_args()
    gun = date.fromisoformat(a.gun)
    canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True)
    V4.simule4 = sarici
    ADAY = json.load(open(canli.ADAY_DOSYA, encoding="utf-8"))
    BB = json.load(open("docs/veri/bullbear.json", encoding="utf-8"))
    out = {"gun": a.gun, "semboller": {}}
    for sym in a.semboller.split(","):
        ISTEK.clear(); KAYIT.clear()
        rows = [b for b in BB if b["sembol"] == sym]
        for b in rows:
            ISTEK[(b["aday"], b["filtre"])] = 1; ISTEK[(b["aday"], "Yok")] = 1
        bit = datetime(gun.year, gun.month, gun.day, 22, 0, tzinfo=timezone.utc)
        H = T.hisse_cek(sym, bit - timedelta(days=canli.GECMIS_GUN + 5), bit)
        hist = H[H.index.date < gun]; bg = H[H.index.date == gun]
        r = canli.sembol_isle(sym, ADAY[sym], gun, pd.Timestamp(f"{gun} 16:00", tz=NY), hist, bg=bg.copy())
        S = {"rejim": canli.gunluk_rejim(pd.concat([hist, bg]), gun), "acilis": float(bg["o"].iloc[0]), "kapanis": float(bg["c"].iloc[-1]),
             "yuksek": float(bg["h"].max()), "dusuk": float(bg["l"].min()), "stratejiler": []}
        for b in rows:
            k = KAYIT.get((b["aday"], b["filtre"])); y = KAYIT.get((b["aday"], "Yok"))
            S["stratejiler"].append({"no": b["no"], "taraf": b["taraf"], "liste": b["liste"], "strateji": b["strateji"], "filtre": b["filtre"],
                                     "kapali": k is None and b["taraf"] == "bear" and S["rejim"] != "ayi", "kendi": k, "filtresiz": y})
        out["semboller"][sym] = S
        print(sym, S["rejim"], len(KAYIT), flush=True)
    json.dump(out, open(a.cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
