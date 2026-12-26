# -*- coding: utf-8 -*-
"""ara.py'nin buldugu listeleri sayfaya yazar: her "en", boy, sermaye ve havuz icin ilk 100 (+ benzerleri ayiklanmis ilk 100). Olculer burada ikinci kez, bagimsiz hesaplanir ve karsilastirilir."""
import json, os, sys
import numpy as np
import ara as A


def main():
    J = json.load(open(os.path.join(A.BU, "havuz.json"), encoding="utf-8")); Hv = A.Havuz(J["uye"], J["gun"], J["var"]); W = {}
    for h in ("hepsi", "saglam"):
        W[h] = {"YH": {}, "say": {}}
        for b in A.BUTCE: z = json.load(open(f"{sys.argv[1]}/ara_{h}_{b}.json")); W[h]["YH"].update(z["YH"]); W[h]["say"].update(z["say"])
   ; os.makedirs(A.CIK, exist_ok=True); Dm = Hv.D.max(1); hata = 0; ust = {"say": {}, "bas": J["gun"][0], "bit": J["gun"][-1], "ay": Hv.NM, "havuz": {h: 0 for h in W}}
    ust["havuz"] = {"hepsi": Hv.n, "saglam": sum(not s["seyrek"] and J["var"][s["sym"]].count("1") >= 30 for s in J["uye"])}
    for k in (2, 3, 4, 5):
        out = {}; kon = np.array([s["kon"][k > 2] for s in J["uye"]], float)
        for h, w in W.items():
            out[h] = {}
            for b in A.BUTCE:
                a = f"{k}|{b}"; ust["say"][f"{h}|{a}"] = w["say"][a]; out[h][b] = {}
                for en in A.EN:
                    L = [tuple(c) for _, c in w["YH"][a][en]]; ay, gor = [], []
                    for i, c in enumerate(L):                                     # benzer: k-1 uyesi ayni olan
                        if len(ay) >= 100: break
                        if k > 2 and any(len(set(c) & g) >= k - 1 for g in gor): continue
                        ay.append(i); gor.append(set(c))
                    ix = sorted(set(range(min(100, len(L)))) | set(ay)); 
                    if not ix: out[h][b][en] = {"t": 0, "s": []}; continue
                    C = np.array([L[i] for i in ix]); Z = A.degerle(Hv, k, C, A.BUTCE[b]); hata += int((~Z["uygun"]).sum())
                    if en != "denge":
                        P = np.array([w["YH"][a][en][i][0] for i in ix]); hata += int((np.abs(A.puan(en, Z, -1e18) - P) > 1e-3 * np.maximum(1, np.abs(P)) * (1 if en != "guven" else 2)).sum())
                    out[h][b][en] = {"t": min(100, len(L)), "a": ay, "s": [[i + 1, *map(int, C[q]), round(Z["kar"][q]), round(Z["k26"][q]), round(Z["dd"][q]), round(float(Z["r2"][q]), 3), int(Z["zay"][q]), round(Z["kotu"][q]), round(Z["gerek"][q]), round(100 * float((Dm[C[q]] * kon[C[q]] / 100).max()) / float(Z["kar"][q]))] for q, i in enumerate(ix)]}
        json.dump(out, open(os.path.join(A.CIK, f"liste_{k}.json"), "w"), separators=(",", ":")); print(k, os.path.getsize(os.path.join(A.CIK, f"liste_{k}.json")) // 1024, "KB")
    json.dump(ust, open(os.path.join(A.CIK, "ust.json"), "w"), separators=(",", ":")); print("bagimsiz hesapla uyusmayan", hata); assert hata == 0


if __name__ == "__main__":
    main()
