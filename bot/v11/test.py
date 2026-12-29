# -*- coding: utf-8 -*-
"""SAMURAI v1.1 - BASTAN TEST. Bir hissenin butun stratejileri islem islem yeniden oynatilir (ticker motoru, duzeltilmis opsiyon fiyati, gercek kontrat).
Cikti (hisse basina): islem listeleri, gunluk 5 dakikalik hisse yolu (grafik icin), kosul kupu (hangi sartta tunel kazaniyor; secilmemis ayarlarla).
Panele, eski listelere, botlara dokunmaz. python bot/v11/test.py --sembol AMD --cikti cik"""
import os, sys, json, time, argparse
from datetime import date
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); sys.path.insert(0, os.path.join(KOK, "bot", "ticker"))
import numpy as np
import pandas as pd
import motor as M, tk_sec as SC, fiyat, veri
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import toplu
from motor import KI, NF, T
SON = date.fromisoformat(os.environ["V11_SON"]) if os.environ.get("V11_SON") else date(2026, 12, 24)                         # canli takip 28 Aralik'ta basladi; v1.1 testi ondan once biter. Haftalik detay yenilemesi V11_SON ile son gune kadar alir
KUTU = "!#$%&()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]^_`abcdefghijklmnopqrstuvwxyz{|}~"


def yol_yaz(x):
    """79 fiyat -> [alt, ust, iki harfli kod] (gun araligi 8100 basamak)"""
    n = len(KUTU); lo, hi = float(x.min()), float(x.max()); k = np.round((x - lo) / max(hi - lo, 1e-9) * (n * n - 1)).astype(int); return [round(lo, 3), round(hi, 3), "".join(KUTU[a // n] + KUTU[a % n] for a in k)]


def sonraki_vade(sym, V):
    """2. kural: vade gunu gelen sinyalde o gun biten yerine bir sonraki vade alinir. Diger gunler ayni kalir, gecerli gun listesi degismez"""
    D = V["D"]; H = D.ham; B = {}
    for g in V["agun"]:
        if V["vade"].get(g) == g: ix = np.flatnonzero(H.gun == D.gun_no[g]); B[g] = (float(H.l[ix].min()), float(H.h[ix].max()), float(H.o[ix[0]]))
    Y = toplu.sonraki(sym, B, V["vade"])
    for g in B:
        gn = D.gun_no[g]; v, dep = Y.get(g) or (None, {}); ks = np.array(sorted({k for (_, k), x in dep.items() if len(x[0])}), float); V["ops"][gn], V["strik"][gn], V["vade"][g] = dep, ks, v; veri.V4.OPSMETA[(sym, gn)] = (v, ks)


def alpaca_saati(sym, dg, vade):
    """Alpaca vade gunu biten opsiyonda alimi 15:15'te (genis ETF 15:30) keser, 15:30'dan (15:45) sonra pozisyonu kendisi kapatir. V11_VADE=alpaca: o gunlerde 15:25'ten (15:40) sonraki fiyat dondurulur = pozisyon o saatte kapatilmis olur"""
    n = 0
    for i, g in enumerate(dg.agun):
        if vade.get(g) != g or not dg.nk[i]: continue
        q = np.flatnonzero(dg.D.gun == dg.gun0 + i); kap = int(dg.D.dk[q[-1]]) - 570; k = kap - (19 if sym in GENIS else 34); a = int(dg.yer[i]); B = dg.P[a: a + 2 * int(dg.nk[i]) * 390].reshape(-1, 390); B[:, k + 1:] = B[:, k: k + 1]; n += 1
    return n


GENIS = ("SPY", "QQQ", "IWM")


class Test:
    def __init__(self, sym):
        V = veri.yukle(sym, SON, once=toplu.hazirla); self.sym, self.V = sym, V
        if os.environ.get("V11_VADE") == "sonraki": sonraki_vade(sym, V)
        dg = self.dg = M.Deger(sym, V["D"], V["agun"], V["ops"], V["strik"], V["gecerli"], V["ayi"])
        if dg.G < 60: raise ValueError(f"gecerli gun az: {dg.G}")
        fiyat.uygula(dg, V["ops"], V["vade"]); D = dg.D
        if os.environ.get("V11_VADE") == "alpaca": print(sym, "15:25'te kapanan vade gunu", alpaca_saati(sym, dg, V["vade"]), flush=True)
        self.isci = int(os.environ.get("ISCI", "4"))
        ilk = np.searchsorted(D.gun, dg.gun0 + np.arange(dg.ngun)); self.kat = dg.kat[ilk]                # gun -> bolunme kati (ham = duz x kat)
        self.vade = np.array([(V["vade"][g] - g).days if V["vade"].get(g) else -1 for g in V["agun"]]); G = V["gunluk"]; pc = G.c.shift(1); tr = np.maximum(G.h, pc) - np.minimum(G.l, pc)
        a = pd.DataFrame({"pc": pc, "atr": tr.rolling(20).mean().shift(1)}).reindex([str(g) for g in V["agun"]]).ffill(); self.pc, self.atr = a.pc.values, a.atr.values
        self.rej = pd.Series(veri.ma_durum(G.c.values, 30, 20, 3), index=G.index).reindex([str(g) for g in V["agun"]]).fillna(2).astype(int).values

    # ---- tek stratejinin islemleri
    def islemler(self, i, t):
        dg, D = self.dg, self.dg.D; a = dg.dok(*divmod(i, NF)); g = a["gun"]; sin = (dg.gix[g] >= 0) & ((self.V["ayi"][g] == 1) if t else True); m = sin & (a["gec"] == 1) & (a["p0"] >= .05); out = []
        if os.environ.get("V11_VADE") == "alpaca": m &= ~((self.vade[g] == 0) & (D.dk[a["gdk"]] >= (928 if self.sym in GENIS else 913)))      # son alim saati
        for j in np.flatnonzero(m):
            q, d0, d1 = int(g[j]), int(a["gdk"][j]), int(a["cdk"][j]); ks = dg.ks[q]; h0 = D.c[d0] * dg.kat[d0]
            out.append([q, int(a["yon"][j]), int(D.dk[d0]), int(D.dk[d1]), float(ks[np.argmin(np.abs(ks - h0))]), round(float(a["p0"][j]), 3), round(float(a["p1"][j]), 3), round(float(h0), 2), round(float(D.c[d1] * dg.kat[d1]), 2), round(float(a["r"][j]), 1)])
        return out, int(sin.sum())

    # ---- secim: butun ayarlar; kar ve gercek kontrat kari (bolunmeye gore) ilk 5 + kategori birincileri; G: sadece ilk G gun
    def sec(self, G):
        dg = self.dg; kg = self.kat[dg.gv]; kes = [k for k in range(1, G) if kg[k] != kg[k - 1]] + [G]; R = dg.tara(self.isci, G); usd, once = 0, 0
        for k in kes:
            u = R[:, :, :, KI["usd"]] if k == G else dg.tara(self.isci, k)[:, :, :, KI["usd"]].copy(); usd = usd + (u - once) / kg[k - 1]; once = u.copy()
        out = {}
        for t, ad in enumerate(("bull", "bear")):
            u, P, z, say = SC.puanla(R, t, G); s = {}
            if len(u):
                def seri(i, t=t, G=G): return dg.seri(*divmod(i, NF), t)[:G]
                for kt in SC.KAT:
                    if kt != "kar":
                        x = SC.ilkler(u, P[kt], 1)
                        if x: s[kt] = x
                s["kar"] = SC.ilkler(u, P["kar"], 5, seri); q = usd[:, :, t].reshape(-1)[u].astype(np.float64); s["gercek"] = SC.ilkler(u, np.where(q > 0, q, -1e9), 5, seri)
            out[ad] = {k: [int(i) for i in v] for k, v in s.items()}
        ort = {ad: [float(R[:, :, t, KI["top"]][R[:, :, t, KI["gun"]] >= 12].mean()), float(usd[:, :, t][R[:, :, t, KI["gun"]] >= 12].mean())] for t, ad in enumerate(("bull", "bear"))}; return out, ort

    # ---- kosul kupu: secilmemis (rastgele) ayarlarin islemleri, giriste bilinen sartlara gore
    def kup(self, n=1500):
        dg, D, V = self.dg, self.dg.D, self.V; rng = np.random.default_rng(11); boy = (4, 4, 6, 4, 3, 3, 6, 2); K = np.zeros((int(np.prod(boy)), 5)); GN = np.zeros((dg.ngun, 2, 4, 4)); gl = [str(g) for g in V["agun"]]
        yar = np.array([(int(g[:4]) - 2024) * 2 + (g[5:7] > "06") for g in gl]); isg = np.array([np.busday_count(g, V["vade"][g]) if V["vade"].get(g) else 0 for g in V["agun"]])
        for s in rng.choice(len(M.S), n, replace=False):
            a = dg.dok(int(s), 0); g = a["gun"]; m = (a["gec"] == 1) & (a["p0"] >= .05) & (dg.gix[g] >= 0) & np.isfinite(self.atr[g]) & (self.vade[g] >= 0)
            if not m.any(): continue
            g, y, d0, p0, r = g[m], a["yon"][m].astype(int), a["gdk"][m], a["p0"][m], a["r"][m]; e = D.dk[d0]; S = D.c[d0]; at = self.atr[g]; pa = p0 / self.kat[g]; u = r * pa      # u: 1 kontrat $ (bolunmeye gore)
            v = np.digitize(self.vade[g], [1, 2, 4]); h = np.digitize(e, [690, 780, 870]); q = np.digitize(pa / (.2493 * at * np.sqrt(isg[g] + (960 - e) / 390)), [.6, .8, 1, 1.25, 1.6]); hr = np.digitize(y * (S - self.pc[g]) / at, [0, .5, 1])
            tf = M.S[int(s)][0]; tt = 0 if tf <= 30 else 1 if tf <= 120 else 2; ix = np.ravel_multi_index((v, h, q, hr, np.full(len(g), tt), self.rej[g], yar[g], (y < 0).astype(int)), boy)
            for c, w in enumerate((np.ones(len(g)), r, r * r, r > 0, u)): K[:, c] += np.bincount(ix, w, len(K))
            for c, w in enumerate((np.ones(len(g)), r, r > 0, u)): np.add.at(GN[:, :, :, c], (g, (y < 0).astype(int), h), w)
        d = np.flatnonzero(K[:, 0]); return {"boy": boy, "ix": d.astype(np.int32), "K": K[d].astype(np.float32), "gun": np.array(gl), "GN": GN.astype(np.float32), "vade": self.vade, "rej": self.rej, "n": n}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sembol", required=True); ap.add_argument("--cikti", required=True); a = ap.parse_args(); sym = a.sembol; t0 = time.time(); X = Test(sym); dg = X.dg; os.makedirs(a.cikti, exist_ok=True)
    print(sym, "hazir", dg.G, "gun", round(time.time() - t0), "sn", flush=True); L = json.load(open(os.path.join(KOK, "bot", "izle", "liste.json"), encoding="utf-8")); en, ort = X.sec(dg.G); print(sym, "secim", round(time.time() - t0), "sn", flush=True); sn = {}
    hafif = bool(os.environ.get("V11_HAFIF")); tf = os.path.join(KOK, "docs", "ticker", "veri", f"{sym}.json")      # hafif: sinav secimleri ve kosul kupu yok, ama tarama sayfasinda gorunen butun stratejiler var
    ks = [sum(x <= k for x in dg.gl) for k in SC.KESIM] + [dg.G]
    for q, k in enumerate(() if hafif else SC.KESIM):
        if ks[q] >= 180 and ks[q + 1] - ks[q] >= 40: sn[k], ort2 = X.sec(ks[q]); ort[k] = ort2
    P7 = {k: v for k, v in json.load(open(os.path.join(KOK, "bot", "v11", "panel70.json"), encoding="utf-8")).items() if v[0] == sym}      # paneldeki 70 strateji: kod -> [hisse, taraf, sira]
    ist = {(x["t"], x["i"]) for x in L if x["sym"] == sym} | {(v[1], v[2]) for v in P7.values()}
    for s in [en, *sn.values()]:
        for t, ad in enumerate(("bull", "bear")): ist |= {(t, i) for v in s[ad].values() for i in v}
    tara = {q for ad in ("bull", "bear") for v in (json.load(open(tf, encoding="utf-8")).get("kategori", {}).get(ad, {}).values() if os.path.exists(tf) else []) for q in v}; ist |= {(int(q[0] == "e"), int(q[1:])) for q in tara}
    ekf = os.path.join(KOK, "bot", "v11", "canli_ek.json"); ek = {f"{'ue'[x['t']]}{x['i']}" for x in (json.load(open(ekf, encoding="utf-8")) if os.path.exists(ekf) else []) if x["sym"] == sym}
    for r in ("", "atla", "sonraki"):                          # v1.1 sayfasinda gorunen butun stratejiler (uc vade gunu kurali): pencerede hepsi acilsin, kurallar arasi gecilebilsin
        f = os.path.join(KOK, "docs", "v11", "veri", r, "strateji.json")
        if os.path.exists(f): x = json.load(open(f, encoding="utf-8")); j = x["alan"].index("k"); ek |= {z[j].split(":")[1] for z in x["s"] if z[j].startswith(sym + ":")}
    ist |= {(int(q[0] == "e"), int(q[1:])) for q in ek}
    S = {}
    for t, i in sorted(ist):
        z, sinyal = X.islemler(i, t); S[f"{'ue'[t]}{i}"] = {"u": SC.unsur(i), "s": sinyal, "i": z}
    # denetim: islemlerden toplanan 100 $ olcusu, motorun gunluk serisiyle ayni mi
    for t, i in sorted(ist)[:: max(1, len(ist) // 12)] if os.environ.get("V11_VADE") != "alpaca" else ():      # (alpaca saatlerinde son alimdan sonraki islemler listeden atilir, motorda durur)
        v = dg.seri(*divmod(i, NF), t).sum(); w = sum(z[9] for z in S[f"{'ue'[t]}{i}"]["i"]); assert abs(v - w) < .06 * len(S[f"{'ue'[t]}{i}"]["i"]) + .5, (t, i, v, w)
    gl = [str(g) for g in X.V["agun"]]; json.dump({"sym": sym, "gun": gl, "gecerli": dg.gecerli.tolist(), "vade": X.vade.tolist(), "kat": [round(float(k), 6) for k in X.kat], "rej": X.rej.tolist(), "en": en, "tara": sorted(tara), "ek": sorted(ek), "sinav": sn, "ort": ort, "id": {x["id"]: f"{'ue'[x['t']]}{x['i']}" for x in L if x["sym"] == sym} | {k: f"{'ue'[v[1]]}{v[2]}" for k, v in P7.items()}, "s": S}, open(os.path.join(a.cikti, f"islem_{sym}.json"), "w", encoding="utf-8"), separators=(",", ":"))
    D = dg.D; Y = []
    for i in range(dg.ngun):
        q = np.flatnonzero(D.gun == dg.gun0 + i); f = np.full(390, np.nan); f[(D.dk[q] - 570).astype(int)] = D.c[q] * dg.kat[q]; f = pd.Series(f).ffill().bfill().values; son = int(D.dk[q[-1]]) - 570; x = np.r_[D.o[q[0]] * dg.kat[q[0]], f[4::5]]; Y.append(yol_yaz(x[: son // 5 + 2]))
    json.dump({"gun": gl, "y": Y}, open(os.path.join(a.cikti, f"yol_{sym}.json"), "w", encoding="utf-8"), separators=(",", ":")); hafif or np.savez_compressed(os.path.join(a.cikti, f"kup_{sym}.npz"), **X.kup())
    print(sym, "strateji", len(S), "islem", sum(len(x["i"]) for x in S.values()), "istek", veri.SAYAC["istek"], "sure", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
