# -*- coding: utf-8 -*-
"""SAMURAI v1.1 ileri sinav: 3 ayri tarihte sadece o gune kadarki veriyle ayni yoldan kombinasyon secilir, sonraki 6 ayda ne yaptigina bakilir.
Kurallar: v11 (once kar), v10 (v1.0'daki gibi en az 1 bull + 1 bear ve hepsinin zarar ettigi ay yok), rast (ayni havuzdan rastgele)."""
import sys, json
import numpy as np
from kombi import *


def ay_no(gun): a = sorted({g[:7] for g in gun}); return np.array([a.index(g[:7]) for g in gun]), len(a)


def v10_mu(P, u, t, ay, na, k):
    if len({t[i] for i in u}) < 2: return False
    M = np.zeros((k, na)); 
    for j, i in enumerate(u): np.add.at(M[j], ay, P[:, i])
    return int((M < 0).all(0).sum()) <= (2 if k == 2 else 0)


def main(yol, kapsam=75, but=("100", "250", "0"), yaz=print, tohum=5, vade_min=0, semboller=None, suz=None):
    O = {}; rng = np.random.default_rng(tohum)
    for c in KESIM:
        H = Havuz(yol, c, vade_min, semboller, suz); b0 = next(i for i, g in enumerate(H.gun) if g > c); b1 = len(H.gun) if c == KESIM[-1] else next(i for i, g in enumerate(H.gun) if g > KESIM[KESIM.index(c) + 1])
        se = [i for i, x in enumerate(H.L) if x["kap"] >= kapsam and x["p"][:b0].sum() > 0 and (x["p"][:b0] != 0).sum() >= 20]; P, C, P2, C2 = (q[:, se] for q in (H.P, H.C, H.P2, H.C2)); ger = lambda u: max(gerek(P[:b0, u].sum(1), C[:b0, u].sum(1)), gerek(P2[:b0 + 1, u].sum(1), C2[:b0 + 1, u].sum(1))); his = [H.L[i]["sym"] for i in se]; t = [H.L[i]["t"] for i in se]; yeni = [H.L[i]["sym"] not in H.eski for i in se]
        A = Arama(P[:b0], C[:b0], his, yeni, P2[:b0 + 1], C2[:b0 + 1]); B = [BUT[b] for b in but]; R = A.ara(B, K=6000, gen=15000); ay, na = ay_no(H.gun[:b0]); ek = f"{c}"; yaz(c, "havuz", len(se), "sonraki gun", b1 - b0, flush=True)
        def ileri(u, b): 
            u = list(u); g = ger(u); tk = max(1, int(B[b] // g)) if B[b] else 1; q = P[b0:b1, u].sum(1) * tk; return q.sum(), P[:b0, u].sum() * tk, float((np.maximum.accumulate(np.r_[0, np.cumsum(q)]) - np.r_[0, np.cumsum(q)]).max())
        for k in R:
            for b in range(len(B)):
                L = {"kar": ayikla(R[k][b]["kar"], k, A.yas), "kayip": ayikla(R[k][b]["kayip"], k, A.yas), "v10": ayikla([z for z in R[k][b]["kar"] if v10_mu(P[:b0], z[0], t, ay, na, k)], k, A.yas)}; r = []
                while len(r) < 100:
                    u = tuple(sorted(rng.choice(len(se), k, replace=False)))
                    if any(A.yas[i, j] for i in u for j in u if i < j) or max(his.count(his[i]) and [his[x] for x in u].count(his[i]) for i in u) > 2: continue
                    if B[b] and ger(list(u)) > B[b]:
                        if rng.random() < .97: continue
                        break
                    r.append((u, 0))
                L["rast"] = r
                for ad, l in L.items():
                    if not l: continue
                    z = np.array([ileri(u, b) for u, _ in l]); O[f"{c}|{k}|{but[b]}|{ad}"] = dict(n=len(z), ort=float(z[:, 0].mean()), med=float(np.median(z[:, 0])), arti=float((z[:, 0] > 0).mean()), once=float(z[:, 1].mean()), dus=float(z[:, 2].mean()), ilk10=float(z[:10, 0].mean()))
        yaz(json.dumps({q: [O[f"{c}|{k}|{b}|{q}"]["n"] and round(O[f"{c}|{k}|{b}|{q}"]["ort"]) for k in (2, 3, 4, 5) for b in but if f"{c}|{k}|{b}|{q}" in O] for q in ("kar", "kayip", "v10", "rast")}), flush=True)
    return O


if __name__ == "__main__":
    O = main(sys.argv[1], vade_min=int(sys.argv[3]) if len(sys.argv) > 3 else 0); json.dump(O, open(sys.argv[2], "w"))
    for q in ("kar", "kayip", "v10", "rast"):
        for b in ("100", "250", "0"):
            z = [v for a, v in O.items() if a.endswith(f"|{b}|{q}")]; 
            if z: print(q, b, "liste", len(z), "gecmiste ort", round(np.mean([v["once"] for v in z])), "| sonraki 6 ay ort", round(np.mean([v["ort"] for v in z])), "arti %", round(100 * np.mean([v["arti"] for v in z])), "dusus", round(np.mean([v["dus"] for v in z])), "ilk 10", round(np.mean([v["ilk10"] for v in z])))
