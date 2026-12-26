# -*- coding: utf-8 -*-
"""YENI KOMBINASYON HAVUZU: paneldeki 70 strateji (18'i kombinasyonlarda) + tarama sayfasindaki butun degerlerin 8 kategorideki bull ve bear birincileri.
Hepsinin gun gun sonucu duzeltilmis opsiyon fiyatiyla (bot/ticker/fiyat.py). Bir kez yazilir ve DONDURULUR: canli izleme bu listeyle surer, haftalik tarama yenilense de degismez.
Mevcut listelere, panele, botlara dokunmaz. Kullanim: python bot/izle/havuz.py panel70.json   (panel70: kod -> {sym, i, t, isl: [[gun, p0, p1], ...]})"""
import glob, json, os, sys
import numpy as np
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.join(BU, "..", ".."); sys.path.insert(0, os.path.join(BU, "..", "ticker"))
import kombi as K
AYNI, SEYREK = 0.98, 75


def main():
    import tk_sec as SC
    H = K.Havuz(); P = json.load(open(sys.argv[1], encoding="utf-8")); D, S = [], []; no = {s["kod"]: (k, i) for i, (k, s) in enumerate(zip(H.ad, H.s))}; kap = {}
    veri = {os.path.basename(f)[:-5]: json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(K.DOCS, "ticker", "veri", "*.json")) if not f.endswith("liste.json")}
    for s, v in veri.items(): kap[s] = v.get("kapsama") or 0
    kon = lambda s, sk: H.sem.get(s) or {2: float(sk), 3: float(sk)}; atlanan = 0
    def ekle(d, **x):
        S.append({**x, "seyrek": int(kap[x["sym"]] < SEYREK)}); D.append(d)
    for i, k in enumerate(H.ad):                                                    # 18 temel: Ticker eklenince sayfasiyla ayni seri
        s = H.s[i]; ekle(H.D[i], id=k, sym=s["sym"], t=int(k[0] == "R"), kisa=s["kisa"], kay="temel", kat=[], i=P[s["kod"]]["i"], kon=[int(H.kon[2][i]), int(H.kon[3][i])])
    for kod, p in P.items():                                                        # panelin diger stratejileri
        if kod in no: continue
        d = np.zeros(H.ng)
        for g, a, b in p["isl"]:
            j = H.ix.get(g)
            if j is not None: d[j] += K.net(a, b) / a
        if max(np.corrcoef(d, x)[0, 1] for x in D) > .995: atlanan += 1; continue      # birebir ayni sonucu veren ikinci kopya
        q = kon(p["sym"], veri[p["sym"]]["kontrat"]); ekle(d, id=kod, sym=p["sym"], t=p["t"], kisa=None, kay="panel", kat=[], i=p["i"], kon=[int(q[2]), int(q[3])])
    for f in sorted(glob.glob(os.path.join(K.DOCS, "ticker", "seri", "*.json"))):    # tarama sayfasi
        Q = json.load(open(f, encoding="utf-8")); s = Q["sym"]
        if not Q.get("kontrat"): continue
        q = kon(s, Q["kontrat"]); gx = np.array([H.ix.get(g, -1) for g in Q["gun"]]); kat = {}
        for t in ("bull", "bear"):
            for a, i in Q["en"][t].items(): kat.setdefault(i, []).append(a)
        for i, a in kat.items():
            d = np.zeros(H.ng); g, r = np.array(Q["s"][i][0], int), np.array(Q["s"][i][1]); m = gx[g] >= 0; np.add.at(d, gx[g[m]], r[m])
            if (d != 0).sum() < 20 or d.sum() <= 0: atlanan += 1; continue
            if max(np.corrcoef(d, x)[0, 1] for x in D) > AYNI: atlanan += 1; continue
            ekle(d, id=f"{s}:{i}", sym=s, t=int(i[0] == "e"), kisa=None, kay="tarama", kat=a, i=int(i[1:]), kon=[int(round(q[2])), int(round(q[3]))])
    for x in S:
        x["u"] = SC.unsur(x["i"]); x["kisa"] = x["kisa"] or K.kisa(x["sym"], x["u"])
    var = {}
    for s in {x["sym"] for x in S}:
        gs = json.load(open(os.path.join(K.DOCS, "ticker", "seri", f"{s}.json"), encoding="utf-8"))["gun"]; v = np.zeros(len(H.aylar), int)
        for g in gs:
            if g in H.ix: v[H.ay[H.ix[g]]] = 1
        var[s] = "".join(map(str, v))
    for x, d in zip(S, D):
        g = np.flatnonzero(d); x["g"] = g.tolist(); x["r"] = np.round(d[g], 2 if x["kay"] == "tarama" else 6).tolist()
    json.dump({"gun": H.gun, "var": var, "uye": S}, open(os.path.join(BU, "havuz.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print(len(S), "strateji", Counter(x["kay"] for x in S), "bull/bear", Counter(x["t"] for x in S), len(var), "hisse; atlanan", atlanan, "seyrek", sorted(s for s in var if kap[s] < SEYREK))


if __name__ == "__main__":
    main()
