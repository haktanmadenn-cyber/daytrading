# -*- coding: utf-8 -*-
"""Gecmis doldurma parcalarini gun dosyalarina birlestirir: docs/veri/gecmis/gun_YYYY-MM-DD.json"""
import os, sys, json, glob
import pandas as pd

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIKTI = os.path.join(KOK, "docs", "veri", "gecmis")


def main(parca):
    os.makedirs(CIKTI, exist_ok=True)
    gunler = {}
    for f in sorted(glob.glob(os.path.join(parca, "**", "*.json"), recursive=True)):
        z = json.load(open(f, encoding="utf-8"))
        for g, S in z["gunler"].items():
            gunler.setdefault(g, {})[z["sym"]] = S
    simdi = pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d %H:%M")
    for g, S in gunler.items():
        yol = os.path.join(CIKTI, f"gun_{g}.json")
        if os.path.exists(yol):            # baska sembollerin onceki sonuclarini koru, gelenleri ustune yaz
            eski = json.load(open(yol, encoding="utf-8")).get("S", {})
            eski.update(S)
            S = eski
        json.dump({"tarih": g, "veri_son": "16:00", "guncelleme": simdi, "tamam": True, "S": S},
                  open(os.path.join(CIKTI, f"gun_{g}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    oz = os.path.join(KOK, "docs", "veri", "ozet.json")
    if os.path.exists(oz):
        o = json.load(open(oz, encoding="utf-8"))
        o["gecmis"] = sorted(f[4:14] for f in os.listdir(CIKTI) if f.startswith("gun_"))
        json.dump(o, open(oz, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{len(gunler)} gun yazildi")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "parca")
