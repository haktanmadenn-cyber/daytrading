# -*- coding: utf-8 -*-
"""SAMURAI v1.1 havuzu: bastan testin (test.py) islem dokumlerinden strateji strateji gunluk para. Olcu: her islemde GERCEK 1 kontrat (o gunku prim, hisse bolunmesine gore duzeltilmis).
gereken para = hangi gun baslarsan basla para bitmesin: max_gun [ o gun odenen primler + F x (o gune kadar zirveden dusus) ]; F=1,5 paneldeki pay."""
import glob, json, os
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.join(BU, "..", ".."); F, KUR = 1.5, 51.2
KESIM = ["2025-06-30", "2025-12-31", "2026-06-30"]; ILK = None


def gerek(P, C, f=F):
    """P: gun -> kar, C: gun -> odenen prim. (tek seri ya da gun x n)"""
    P, C = np.asarray(P, float), np.asarray(C, float); e = np.cumsum(P, 0); z = np.maximum.accumulate(np.concatenate([np.zeros_like(e[:1]), e]), 0); d = z - np.concatenate([np.zeros_like(e[:1]), e]); return np.maximum((C + f * d[:-1]).max(0), f * d[-1])


class Havuz:
    """yol: test ciktilari. hangi: 'son' (bugunku secimler + canli testteki 735 + paneldeki 70) ya da bir kesim tarihi (o gune kadar secilenler). vade_min=1: vade gunu acilan islemler sayilmaz"""
    def __init__(self, yol, hangi="son", vade_min=0, semboller=None):
        self.X = {}; L = []; P7 = json.load(open(os.path.join(BU, "panel70.json"), encoding="utf-8")); self.kap = {}
        for f in sorted(glob.glob(os.path.join(yol, "islem_*.json"))):
            x = json.load(open(f, encoding="utf-8"))
            if semboller is None or x["sym"] in semboller: self.X[x["sym"]] = x
        self.gun = sorted({g for x in self.X.values() for g in x["gun"]}); gi = {g: i for i, g in enumerate(self.gun)}; T = self.T = len(self.gun); self.eski = {v[0] for v in P7.values()}
        for s, x in self.X.items():
            f = os.path.join(KOK, "docs", "ticker", "veri", f"{s}.json"); self.kap[s] = json.load(open(f, encoding="utf-8")).get("kapsama", 0) if os.path.exists(f) else 0; gx = np.array([gi[g] for g in x["gun"]]); kat = np.array(x["kat"]); vd = np.array(x["vade"]); kod = {}
            for a, k in x["id"].items(): kod.setdefault(k, []).append(a)
            if hangi == "son":
                sec = {}
                for t, ad in (("u", "bull"), ("e", "bear")):
                    for kt, v in x["en"][ad].items():
                        for j, i in enumerate(v): sec.setdefault(f"{t}{i}", []).append(kt if kt not in ("kar", "gercek") else f"{kt}{j + 1}")
                kl = set(kod) | set(sec)
            else:
                if hangi not in x["sinav"]: continue
                sec = {f"{t}{i}": [kt] for t, ad in (("u", "bull"), ("e", "bear")) for kt, v in x["sinav"][hangi][ad].items() for i in v}; kl = set(sec)
            for k in sorted(kl):
                q = x["s"][k]; z = np.array(q["i"], float).reshape(-1, 10); z = z[vd[z[:, 0].astype(int)] >= vade_min] if vade_min else z; g = gx[z[:, 0].astype(int)]; kt = kat[z[:, 0].astype(int)]; prim = z[:, 5] / kt * 100; kar = z[:, 9] / 100 * prim
                p, c, r = np.zeros(T), np.zeros(T), np.zeros(T); np.add.at(p, g, kar); np.add.at(c, g, prim); np.add.at(r, g, z[:, 9]); L.append(dict(sym=s, k=k, t=int(k[0] == "e"), u=q["u"], kod=kod.get(k, []), kat=sec.get(k, []), n=len(z), p=p, c=c, r=r, isl=z, g=g, kar=kar, prim=prim, ilk=int(gx[0]), kap=self.kap[s]))
        self.L = L; self.P = np.array([x["p"] for x in L]).T; self.C = np.array([x["c"] for x in L]).T; self.R = np.array([x["r"] for x in L]).T

    def olcu(self, x, a=0, b=None):
        """tek strateji ya da kombinasyon (gunluk p, c): kar, gereken, dusus, kazanan/kaybeden gun"""
        p, c = x if isinstance(x, tuple) else (x["p"], x["c"]); p, c = p[a:b], c[a:b]; e = np.r_[0, np.cumsum(p)]; dd = np.maximum.accumulate(e) - e; kz, ky = p[p > 0], -p[p < 0]
        return dict(kar=e[-1], gerek=float(gerek(p, c)), gerek1=float(gerek(p, c, 1.0)), dd=dd.max(), kz=kz.sum(), ky=ky.sum(), nkz=len(kz), nky=len(ky), okz=kz.mean() if len(kz) else 0, oky=ky.mean() if len(ky) else 0, kotu=ky.max() if len(ky) else 0)
