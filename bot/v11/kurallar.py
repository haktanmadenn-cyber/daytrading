# -*- coding: utf-8 -*-
"""Vade gunu kurallarinin yan yana ozeti (docs/v11/veri/kurallar.json): her kural icin listelerin birincileri, ileri sinav sonucu ve paper hesaptaki stratejilerin adlari.
python bot/v11/kurallar.py SINAV_normal.json SINAV_atla.json [SINAV_sonraki.json]"""
import json, os, sys
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.abspath(os.path.join(BU, "..", "..")); V = os.path.join(KOK, "docs", "v11", "veri"); oku = lambda *a: json.load(open(os.path.join(*a), encoding="utf-8"))


def main(*sinav):
    O, ad, iz = {}, {}, {}; paper = {u for k in oku(BU, "paper11.json")["kombi"] for u in k["uye"]}
    for r, f in zip(("", "atla", "sonraki"), sinav):
        x = oku(V, r, "strateji.json"); S = [dict(zip(x["alan"], z)) for z in x["s"]]; L = oku(V, r, "liste_hepsi.json"); Z = oku(f); ad.update({s["k"]: s["a"] for s in S if s["k"] in paper}); iz.update({s["k"]: s["iz"] for s in S if s["k"] in paper and s["iz"]})
        ilk = {k: {b: (lambda z: z and {"tk": z[1], "kar": z[2], "g": z[3], "u": [[S[i]["k"], S[i]["iz"]] for i in z[0]]})(L[k][b]["kar"][0] if L[k][b]["kar"] else None) for b in ("100", "250", "0")} for k in "2345"}
        O[r] = {"ilk": ilk, "sinav": {b: [round(float(np.mean([v[a] for q, v in Z.items() if q.endswith(f"|{b}|kar")])), 3) for a in ("ort", "arti", "once")] for b in ("100", "250", "0")}, "hisse": x["ust"]["hisse"], "strateji": x["ust"]["strateji"]}
    O["ad"] = ad; O["iz"] = iz; O["not"] = "30 Aralık’ta testteki bir çıkış hatasını düzelttim, bütün listeler yeniden kuruldu. En çok sınırsız bütçe listesi değişti. Ayrıntısı “Ne öğrendik” bölümünde."; json.dump(O, open(os.path.join(V, "kurallar.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); return O


if __name__ == "__main__":
    for r, x in main(*sys.argv[1:]).items():
        if r not in ("ad", "iz", "not"): print(r or "normal", x["sinav"], {k: x["ilk"][k]["250"] and x["ilk"][k]["250"]["tk"] * x["ilk"][k]["250"]["kar"] for k in "2345"})
