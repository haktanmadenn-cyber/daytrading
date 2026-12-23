# -*- coding: utf-8 -*-
"""KONUM OZETI: tunelde izledigimiz stratejiler ve kombinasyonlar, 2,8 yillik testteki BUTUN kumede kacinci sirada? (docs/konum)
Girdi: konum.py ciktisi ('konum-veri' dali) + docs/gecmis/veri (islem dokumleri). Yeni test yapmaz, kurallara dokunmaz.
Kume (strateji): 23 hisse x 17.776 strateji x 7 filtre = 2.861.936; bull her gun, bear sadece ayi gunleri. Olcu: isleme 100 $.
Kume (kombinasyon): 1) kendi 18 strateji grubumuzdan cikan butun 2'li (bull+bear) ve 3-5'liler, 2) butun ayarlardan rastgele 1'er milyon. Olcu: 1 kontrat.
Kullanim: python bot/konum_ozet.py KONUM_VERI_KLASORU"""
import os, sys, json, glob, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from tp_karsilastir import UZUN

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
oku = lambda *p: json.load(open(os.path.join(KOK, *p), encoding="utf-8"))
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi(); AD = [f"{YK[y]} · {T.cfg_ad(y, c)} · {tf} dk" for tf, y, c in S]; AIX = {a: i for i, a in enumerate(AD)}
MIN_GUN, KUTU, SERMAYE = 60, 72, 1953
YUZ = (50, 90, 99, 99.9, 99.99)
net = lambda a, b: (max(b - .02, 0) - (a + .02)) * 100 - .1
yv = lambda v, o: None if v is None or not np.isfinite(v) else round(float(v), {"kar": 0, "oran": 2, "getiri": 2, "r2": 1, "kaz": 1}[o])


def olculer(top, dd, r2, gun, art):
    """her olcu icin (deger, kumeye girer mi)"""
    y = gun >= MIN_GUN
    return {"kar": (top, np.ones(top.shape, bool)), "oran": (top / np.maximum(-dd, 1), y), "r2": (r2 * 100., y), "kaz": (100. * art / np.maximum(gun, 1), y)}


def kume(v, biz, o, agirlik=1, tavan=None):
    """v: kumedeki butun degerler. Cizim icin kutular ve yuzdelikler."""
    v = np.sort(v.astype(np.float64)); mx = max(v[-1], max(biz, default=v[-1]), v[-1] if tavan is None else tavan)
    if o == "kar":
        lo = min([np.percentile(v, .1)] + [b - .04 * (mx - b) for b in biz])
    elif o in ("oran", "getiri"):
        lo = min([np.percentile(v, .1)] + list(biz))
    else:
        lo = -100 if o == "r2" and v[0] < 0 else 0
    if o in ("r2", "kaz"):
        mx = 100
    c, _ = np.histogram(v[v >= lo], KUTU, (lo, mx))
    return {"n": int(len(v)) * agirlik, "lo": float(np.round(lo, 3)), "hi": float(np.round(mx, 3)), "c": [int(x) * agirlik for x in c], "alt": int((v < lo).sum()) * agirlik, "min": yv(v[0], o), "maks": yv(v[-1], o),
            "q": {str(p): yv(np.percentile(v, p), o) for p in YUZ}, "arti": round(float((v > 0).mean()), 4)}


def main(ham):
    L = oku("gecmis", "veri", "liste.json"); G = L["gun"]; BB = {b["no"]: b for b in oku("veri", "bullbear.json")}; YZ = {y["no"]: y for y in oku("veri", "yildizlar.json")}
    PF, IK = oku("veri", "portfoy.json"), oku("veri", "ikili.json"); gix = {g: i for i, g in enumerate(G)}
    Z = {}
    for f in sorted(glob.glob(os.path.join(ham, "*.npz"))):
        s = os.path.basename(f)[:-4]
        if s[0] != "_":
            z = np.load(f); Z[s] = {k: z[k] for k in z.files}; Z[s]["o"] = [olculer(*(Z[s][k][t].astype(np.float32) for k in ("top", "dd", "r2", "gun", "art"))) for t in (0, 1)]
    gec = {}                                                 # sembolun gecerli gunleri (R2 zaman ekseni icin)
    for kl in ("gercek", "gercek_yildiz"):
        for f in glob.glob(os.path.join(KOK, "uzun", kl, "*.json")):
            d = json.load(open(f, encoding="utf-8")); gec[d["sym"]] = [gix[g] for g, v in zip(d["gunler"], d["gecerli"]) if v and g in gix]
    # ---------- bizim stratejilerimiz: gunluk seri (isleme 100 $) ve olculeri
    SER, B, fark = {}, [], []
    for s in L["strateji"]:
        v = np.zeros(len(G))
        for t in oku("gecmis", "veri", s["kod"] + ".json")["i"]:
            v[t[0]] += net(t[5], t[6]) / t[5]
        SER[s["kod"]] = v; r = v[gec[s["sym"]]]; e = np.cumsum(r); x = np.arange(len(r)); ti = int(s["t"] == "bear")
        m = olculer(np.array([e[-1]]), np.array([(e - np.maximum.accumulate(np.maximum(e, 0))).min()]), np.array([np.corrcoef(e, x)[0, 1] ** 2 * np.sign(e[-1])]), np.array([(r != 0).sum()]), np.array([(r > 0).sum()]))
        flt = YZ[int(s["kod"][2:])]["filtre"] if s["t"] == "yildiz" else BB[s["no"][0]]["filtre"]; sad = YZ[int(s["kod"][2:])]["strateji"] if s["t"] == "yildiz" else BB[s["no"][0]]["strateji"]
        fi = FILTRE.index(UZUN[flt]) if flt in UZUN else None; si = AIX[sad]; q = {"kod": s["kod"], "t": s["t"], "ek": fi is None, "liste": [BB[n]["liste"] for n in s["no"]] or ["⭐ Yıldız"], "d": {}, "s": {}}
        for o, (val, _) in m.items():
            w = float(val[0])
            if fi is not None:                               # kumede birebir var: degeri oradan al, dokumle karsilastir
                w2 = float(Z[s["sym"]]["o"][ti][o][0][si, fi])
                if abs(w2 - w) > max(.02 * abs(w), {"kar": 3, "oran": .1, "r2": .6, "kaz": .6}[o]):
                    fark.append((s["isim"], o, round(w, 2), round(w2, 2)))
                w = w2
            else:
                if o == "kar":
                    w = float(BB[s["no"][0]]["bt"]["toplam"])
            q["d"][o] = yv(w, o); q["_" + o] = w; q["fi"] = fi
        B.append(q)
    TUM = [{o: np.concatenate([Z[s]["o"][t][o][0][Z[s]["o"][t][o][1]].ravel() for s in Z]) for o in ("kar", "oran", "r2", "kaz")} for t in (0, 1)]
    ST = {}
    for ti, taraf in enumerate(("bull", "bear")):
        ST[taraf] = {}; biz = [b for b in B if (b["t"] == "bear") == (ti == 1)]; sy = {b["kod"]: next(s["sym"] for s in L["strateji"] if s["kod"] == b["kod"]) for b in biz}
        for o in ("kar", "oran", "r2", "kaz"):
            so = np.sort(TUM[ti][o]); ST[taraf][o] = {"HEPSI": kume(TUM[ti][o], [b["_" + o] for b in biz], o)}
            for s in sorted(set(sy.values())):
                a, y = Z[s]["o"][ti][o]; ST[taraf][o][s] = kume(a[y], [b["_" + o] for b in biz if sy[b["kod"]] == s], o)
            for b in biz:
                w = b["_" + o]; a, y = Z[sy[b["kod"]]]["o"][ti][o]; e = 1e-6 * max(abs(w), 1); sira = {}
                sira["h"] = [int((TUM[ti][o] > w + e).sum()) + 1, len(so), round(100 * float(np.searchsorted(so, w - e)) / len(so), 5)]
                sira["s"] = [int(((a > w + e) & y).sum()) + 1, int(y.sum())]
                sira["f"] = None if b["fi"] is None else [int(((a[:, b["fi"]] > w + e) & y[:, b["fi"]]).sum()) + 1, int(y[:, b["fi"]].sum())]
                b["s"][o] = sira
    # tepede kim var: kara gore ilk 10 ve ilk 1.000'in hisse dagilimi
    BIZ = {(next(s["sym"] for s in L["strateji"] if s["kod"] == b["kod"]), AIX[(YZ[int(b["kod"][2:])] if b["t"] == "yildiz" else BB[int(b["kod"][2:])])["strateji"]], b["fi"], int(b["t"] == "bear")): b["kod"] for b in B if b["fi"] is not None}
    ust = {}
    for ti, taraf in enumerate(("bull", "bear")):
        hep = np.concatenate([Z[s]["top"][ti].ravel() for s in Z]); gun = np.concatenate([Z[s]["gun"][ti].ravel() for s in Z]); o = np.argsort(-hep, kind="stable")[:1000]; ks = list(Z); n1 = len(S) * len(FILTRE)
        say = {}
        for j in o:
            say[ks[j // n1]] = say.get(ks[j // n1], 0) + 1
        ust[taraf] = {"ilk": [{"sym": ks[j // n1], "ad": AD[(j % n1) // len(FILTRE)].replace(".", ","), "f": FILTRE[(j % n1) % len(FILTRE)], "kar": round(float(hep[j])), "gun": int(gun[j]), "biz": BIZ.get((ks[j // n1], (j % n1) // len(FILTRE), (j % n1) % len(FILTRE), ti))} for j in o[:12]],
                      "hisse": sorted(say.items(), key=lambda q: -q[1]), "tepe": {}}
        sr = np.sort(hep)
        for s in Z:                                          # her hissenin en iyi ayari (listelerimizin sarti: en az 60 gun islem)
            v = np.where(Z[s]["gun"][ti] >= MIN_GUN, Z[s]["top"][ti], -np.inf); j = int(v.argmax())
            if np.isfinite(v.max()):
                ust[taraf]["tepe"][s] = {"kar": round(float(v.max())), "ad": AD[j // len(FILTRE)].replace(".", ","), "f": FILTRE[j % len(FILTRE)], "gun": int(Z[s]["gun"][ti].ravel()[j]), "dd": round(float(Z[s]["dd"][ti].ravel()[j])), "r2": round(float(Z[s]["r2"][ti].ravel()[j]) * 100), "sira": int(len(sr) - np.searchsorted(sr, float(v.max()), "right")) + 1}
    # ---------- kombinasyonlar
    U = {**IK["uyeler"], **PF["uyeler"]}; grup = sorted(U, key=lambda k: (k[0], int(k[1:]))); no2 = {n: s for s in L["strateji"] for n in s["no"]}; gk = {k: no2[U[k]["no"]] for k in grup}
    ay = np.array([g[:7] for g in G]); D = np.stack([SER[gk[k]["kod"]] for k in grup]); A = np.stack([D[:, ay == a].sum(1) for a in sorted(set(ay))], 1)
    KON = {k: PF["uyeler"].get(k, {}).get("kontrat") or {"AMD": 420, "MU": 720}[U[k]["sembol"]] for k in grup}

    def hesap(c, kon):
        w = np.array([kon[grup[i]] for i in c], float) / 100; v = w @ D[list(c)]; e = np.cumsum(v); dd = float((e - np.maximum.accumulate(np.maximum(e, 0))).min()); m = w @ A[list(c)]
        ger = float(w.sum() * 100 - 1.5 * dd); return {"kar": float(e[-1]), "dd": dd, "oran": float(e[-1] / max(-dd, 1)), "getiri": float(e[-1] / ger), "gerek": ger, "zay": int((m < 0).sum()), "hep": int((A[list(c)] < 0).all(0).sum())}
    Kb = {k["kod"]: k for k in L["kombi"]}; uy = {}
    for p in PF["portfoyler"]:
        uy[f"{p['k']}-{p['sira']}"] = p["uyeler"]
    for p in IK["portfoyler"]:
        uy[f"2-{p['sira']}"] = p["uyeler"]
    ix = {k: i for i, k in enumerate(grup)}; KO, KS, sigan = {}, {}, {}
    for n in (2, 3, 4, 5):
        kon = {k: IK["uyeler"].get(k, {}).get("kontrat", KON[k]) for k in grup} if n == 2 else KON
        C = [c for c in itertools.combinations(range(len(grup)), n) if n > 2 or {grup[c[0]][0], grup[c[1]][0]} == {"B", "R"}]; H = [hesap(c, kon) for c in C]; yer = {c: j for j, c in enumerate(C)}
        rs = np.load(os.path.join(ham, f"_rastgele_{n}.npz")); bizim = {kod: yer[tuple(sorted(ix[u] for u in us))] for kod, us in uy.items() if kod[0] == str(n)}; KO[n] = {"bizim": {}, "rastgele": {}}
        for kod, j in bizim.items():
            KS[kod] = {"d": {o: yv(H[j][o], o) for o in ("kar", "oran", "getiri")}, "gerek": round(H[j]["gerek"]), "s": {}, "r": {}}
        for o in ("kar", "oran", "getiri"):
            v = np.array([h[o] for h in H]); so = np.sort(v); KO[n]["bizim"][o] = kume(v, [v[j] for j in bizim.values()], o)
            for kod, j in bizim.items():
                KS[kod]["s"][o] = [int((v > v[j] + 1e-9).sum()) + 1, len(v), round(100 * float(np.searchsorted(so, v[j] - 1e-9)) / len(v), 2)]
            t = np.argsort(-v)[:5]; KO[n]["bizim"][o]["ilk"] = [{"u": [U[grup[i]]["kisa"] for i in C[j]], "d": yv(v[j], o), "kar": round(H[j]["kar"]), "gerek": round(H[j]["gerek"]), "biz": next((k for k, q in bizim.items() if q == j), None)} for j in t]
        for o, a in (("kar", "akar"), ("oran", "boran"), ("getiri", "bgetiri")):
            v, u = rs[a].astype(np.float64), rs[a + "_ust"].astype(np.float64); v = v[np.isfinite(v)]; KO[n]["rastgele"][o] = kume(v, [KS[k]["d"][o] for k in bizim], o, agirlik=50, tavan=float(u[0])); KO[n]["rastgele"][o]["maks"] = yv(u[0], o)
            for kod in bizim:
                w = KS[kod]["d"][o]; ustte = int((u > w).sum()) if w >= u[-1] else int((v > w).sum()) * 50; KS[kod]["r"][o] = [ustte + 1, 1_000_000, round(100 * (1 - ustte / 1e6), 4)]
        g = np.array([h["gerek"] for h in H]); sigan[n] = [int((g <= SERMAYE).sum()), int(sum(g[j] <= SERMAYE for j in bizim.values())), round(float(np.median(g))), round(float(np.median([g[j] for j in bizim.values()])))]
    for b in B:
        for o in ("kar", "oran", "r2", "kaz"):
            b.pop("_" + o)
        b.pop("fi")
    json.dump({"test": L["test"], "kur": PF["kur"], "ayar": int(len(S) * len(FILTRE) * len(Z)), "hisse": len(Z), "islemsiz": {t: int(sum((Z[s]["gun"][i] == 0).sum() for s in Z)) for i, t in enumerate(("bull", "bear"))}, "strateji": ST, "biz": B, "ust": ust, "kombi": {str(k): v for k, v in KO.items()}, "kbiz": KS,
               "grup": [[k, U[k]["kisa"], gk[k]["kod"], KON[k]] for k in grup], "sigan": {str(k): v for k, v in sigan.items()}}, open(os.path.join(KOK, "konum", "veri", "ozet.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for k, p in {**{f"{p['k']}-{p['sira']}": p for p in PF["portfoyler"]}, **{f"2-{p['sira']}": p for p in IK["portfoyler"]}}.items():
        if abs(KS[k]["d"]["kar"] - p["bt"]["kar"]) > 10:
            fark.append((k, KS[k]["d"]["kar"], p["bt"]["kar"]))
    print("strateji", len(B), "kombinasyon", len(KS), "| tutmayan:", len(fark), *fark, sep="\n  ")
    return 1 if fark else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
