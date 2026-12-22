# -*- coding: utf-8 -*-
"""Ayri testler sayfasinin (docs/deney/index.html) ozet dosyasi. Sadece docs/deney/veri icine yazar; mevcut panel ve listelere dokunmaz.
--sec: yeni kombinasyonlari bir kez secer ve dondurur (kombi_yeni.json). Normal calisma: butun sonuclari dunku seansa kadar gunceller."""
import os, sys, json, glob, itertools, collections
import numpy as np
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs"); V = os.path.join(KOK, "deney", "veri"); KUR = 51.2
SECIM_SON, BOLUNME, YENI = "2026-12-10", "2026-11-20", "2026-12-11"
KESIM = {"A": SECIM_SON, "B": "2025-12-31", "C": "2026-06-30"}
KON = dict(MU=720, AMD=420, COIN=360, MSTR=335, AVGO=225, GOOGL=147, TQQQ=75, GLD=60)          # panelde kullanilan fiyatlar
oku = lambda *p: json.load(open(os.path.join(KOK, *p), encoding="utf-8"))
net = lambda a, b: (max(b - .02, 0) - (a + .02)) * 100 - .10


def yukle(ad):
    D = {}
    for f in glob.glob(os.path.join(V, f"isl_{ad}", "*.json")):
        d = json.load(open(f))
        for s in d["strateji"]:
            D[s["id"]] = {**s, "sym": d["sym"], "gl": d["gunler"], "rj": d["rejim"]}
    return D


M, Y = yukle("mevcut"), yukle("yeni"); HEP = {**M, **Y}
gun = sorted({g for x in HEP.values() for g in x["gl"]}); gi = {g: i for i, g in enumerate(gun)}; gun = np.array(gun); N = len(gun)
P = collections.defaultdict(list)
for x in HEP.values():
    for q in x["isl"]["baz"]:
        if BOLUNME <= x["gl"][q[0]] <= "2026-12-21":
            P[x["sym"]].append(q[5] * 100)
for x in HEP.values():                                      # yeterli yeni islem yoksa 2026 ortancasi
    if len(P[x["sym"]]) < 5:
        P[x["sym"]] = [q[5] * 100 for q in x["isl"]["baz"] if x["gl"][q[0]] >= "2026"]
FY = {**{k: int(round(float(np.median(v)))) for k, v in P.items()}, **KON}
ay = np.array([g[:7] for g in gun]); AY = sorted(set(ay)); aix = np.array([AY.index(a) for a in ay]); CA = {}


HAF = [i for i in range(N) if i == N - 1 or np.datetime64(gun[i + 1]) - np.datetime64(gun[i]) > np.timedelta64(2, "D")]      # her haftanin son seansi


def islem(x, v="baz"):
    for q in x["isl"]["baz" if v == "vwap" else v]:
        if x["taraf"] == "bear" and x["rj"][q[0]] != 1:
            continue
        yield x["gl"][q[0]], q[1], q[2], q[5], (q[10] if v == "vwap" and q[10] is not None else q[6])


def seri(k, v="baz", usd=False):
    if (k, v, usd) not in CA:
        x = HEP[k]; a = np.zeros(N); c = np.zeros(N)
        for g, _, _, p0, p1 in islem(x, v):
            a[gi[g]] += net(p0, p1) if usd else net(p0, p1) / p0; c[gi[g]] += 1
        CA[(k, v, usd)] = (a if usd else a * FY[x["sym"]] / 100, c, a)
    return CA[(k, v, usd)]


def dus(v):
    e = np.cumsum(v); return float((e - np.maximum.accumulate(np.maximum(e, 0))).min()) if len(e) else 0.0


def olc(uy, bas="0", bit="9", usd=False):
    m = (gun >= bas) & (gun <= bit); v = sum(seri(u, usd=usd)[0] for u in uy)[m]
    a = np.bincount(aix[m], weights=v, minlength=len(AY))[np.unique(aix[m])]
    return {"kar": round(float(v.sum())), "dusus": round(dus(v)), "zarar_ay": int((a < 0).sum()), "ay": int(len(a)), "islem": int(sum(seri(u)[1] for u in uy)[m].sum())}


def gerek(uy, dd):
    return round((sum(FY[HEP[u]["sym"]] for u in uy) + 1.5 * abs(dd)) * KUR / 1000)


def sec():
    """Kombinasyonlari bir kez secer ve dondurur. A: su anki kombinasyonlarin stratejileri + butun donem listeleri (SNDK dahil), 10 Ara'ya kadar.
    B: sadece 2024-25'e bakan listeler, 2025 sonuna kadar. C: 2026 Haziran sonuna kadar (SNDK de var). Kural ikisinde de ayni: hicbir ay hepsi birden zararda degil, en az bir bull bir bear, ayni hisseden en cok 2."""
    S = oku("deney", "veri", "secim.json"); LY = oku("deney", "veri", "liste_yeni.json"); no = {(x["sym"], x["s"], x["f"], x["taraf"]): x["id"] for x in LY}; out = {}
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); from secim_testi import aile
    nb = {(x["sembol"], x["strateji"], x["filtre"], x["taraf"]): x["no"] for x in reversed(oku("veri", "bullbear.json"))}; mev = []
    for dos in ("portfoy.json", "ikili.json"):
        for z in oku("veri", dos)["uyeler"].values():
            i = f"E{nb[(z['sembol'], z['strateji'], z['filtre'], z['taraf'])]}"
            if i not in mev:
                mev.append(i)
    for d, bit in KESIM.items():
        U, gor = [], set()
        for i in (mev if d == "A" else []) + [no[(x["sym"], x["s"], x["f"], t)] for t in ("bull", "bear") for ol, L in S["liste"][f"{d}|{t}"].items() if ol != "SNDK en iyileri" for x in L]:
            if i not in HEP:
                print("DOKUM YOK", i); continue
            x = HEP[i]; a = (x["sym"], aile(x["s"]), x["f"], x["taraf"]) if d == "A" else (x["sym"], aile(x["s"]), x["taraf"])
            if a in gor:
                continue
            v = seri(i)[2][gun <= bit]                        # ayni hissede neredeyse ayni islemleri yapan ikizi alma (iliski > 0,9)
            if i[0] == "Y" and any(HEP[u]["sym"] == x["sym"] and HEP[u]["taraf"] == x["taraf"] and np.corrcoef(v, seri(u)[2][gun <= bit])[0, 1] > 0.9 for u in U):
                continue
            gor.add(a); U.append(i)
        m = gun <= bit; ax = np.unique(aix[m]); SR = np.stack([seri(u)[0][m] for u in U]).astype(np.float32); neg = np.stack([np.bincount(aix[m], weights=s, minlength=len(AY))[ax] for s in SR]) < 0
        T = np.array([HEP[u]["taraf"] == "bull" for u in U]); SY = np.unique([HEP[u]["sym"] for u in U], return_inverse=True)[1]; FI = np.array([FY[HEP[u]["sym"]] for u in U]); tp = SR.sum(1); H = []
        for n in (3, 4, 5):
            C = np.array(list(itertools.combinations(range(len(U)), n)), np.int16); b = T[C].sum(1); C = C[(b > 0) & (b < n)]; z = np.sort(SY[C], 1); C = C[(z[:, 2:] != z[:, :-2]).all(1)]; top = 0
            for k in range(0, len(C), 20000):
                c = C[k:k + 20000]; c = c[~neg[c].all(1).any(1)]; top += len(c)
                if not len(c):
                    continue
                e = np.cumsum(SR[c].sum(1), 1); dd = (e - np.maximum(np.maximum.accumulate(e, 1), 0)).min(1); ka = tp[c].sum(1); g = (FI[c].sum(1) + 1.5 * -dd) * KUR / 1000
                r = np.c_[ka, dd, g, np.pad(c, ((0, 0), (0, 5 - n)), constant_values=-1)]
                H.append(r[np.unique(np.r_[np.argsort(-ka)[:400], np.argsort(ka / np.minimum(dd, -1))[:200], *[np.flatnonzero(g <= s)[np.argsort(-ka[g <= s])[:400]] for s in (100, 150)]])])
            print(d, n, "havuz", len(U), top, "kombinasyon kurala uyuyor", flush=True)
        H = np.concatenate(H); ilk = []
        def ekle(R, n, etiket):                              # ayni hisse-yon setinin kucuk varyasyonlari listeyi doldurmasin
            s, g = 0, set()
            for r in R:
                uy = [U[int(i)] for i in r[3:] if i >= 0]; z = tuple(sorted((HEP[u]["sym"], HEP[u]["taraf"]) for u in uy))
                if z in g:
                    continue
                g.add(z); s += 1; ilk.append({"uy": uy, "grup": etiket, "sira": s})
                if s == n:
                    break
        kr = H[np.argsort(-H[:, 0])]
        if d == "A":
            ekle(kr[kr[:, 2] <= 100], 10, "100"); ekle(kr[kr[:, 2] <= 150], 10, "150"); ekle(kr, 10, "kar"); ekle(H[np.argsort(H[:, 0] / np.minimum(H[:, 1], -1))], 10, "oran")
        else:
            ekle(kr[kr[:, 2] <= 150], 10, "150"); ekle(kr, 10, "kar")
        out[d] = {"uye": U, "kombi": ilk}
    json.dump({"secim": "2026-12-22", "fiyat": FY, **out}, open(os.path.join(V, "kombi_yeni.json"), "w"), ensure_ascii=False, separators=(",", ":"))


def main():
    S = oku("deney", "veri", "secim.json"); KY = oku("deney", "veri", "kombi_yeni.json"); LY = {x["id"]: x for x in oku("deney", "veri", "liste_yeni.json")}; BB = oku("veri", "bullbear.json")
    FY.update(KY["fiyat"]); CA.clear(); ad = {(x["sym"], x["s"], x["f"], x["taraf"]): x for k in S["liste"].values() for L in k.values() for x in L}
    out = {"son": str(gun[-1]), "seans": int((gun >= YENI).sum()), "fiyat": FY, "ozet5": S["ozet"], "sndk_sinav": S["sndk_sinav"], "siralama": S["siralama"], "uye": {}, "liste": {}}
    def uye(i):
        x = LY[i]; a = ad[(x["sym"], x["s"], x["f"], x["taraf"])]
        dn = lambda m: [round(float(seri(i)[2][m].sum())), int(seri(i)[1][m].sum())]
        out["uye"][i] = {"sym": x["sym"], "ad": a["ad"], "f": a["filtre"], "t": x["taraf"], "yeni": dn(gun >= YENI), "bol": dn(gun >= BOLUNME), "tB": dn(gun > KESIM["B"]), "tC": dn(gun > KESIM["C"])}
    for i in LY:
        if i in HEP:
            uye(i)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); from secim_testi import AD, FILTRE
    for i in {u for d in KESIM for k in KY[d]["kombi"] for u in k["uy"]}:
        if i not in out["uye"]:
            x = HEP[i]; out["uye"][i] = {"sym": x["sym"], "ad": AD[x["s"]], "f": FILTRE[x["f"]], "t": x["taraf"], "mevcut": 1}
    no = {(x["sym"], x["s"], x["f"], x["taraf"]): x["id"] for x in LY.values()}
    for k, L in S["liste"].items():
        out["liste"][k] = {o: [[no[(x["sym"], x["s"], x["f"], x["taraf"])], x["top"], x["kaz"]] for x in l if no[(x["sym"], x["s"], x["f"], x["taraf"])] in HEP] for o, l in L.items()}
    # mevcut kombinasyonlar: duzeltilmis veriyle ve bolunmeden beri
    nb = {(x["sembol"], x["strateji"], x["filtre"], x["taraf"]): x["no"] for x in reversed(BB)}; E = []
    for dos in ("portfoy.json", "ikili.json"):
        d = oku("veri", dos)
        for p in d["portfoyler"]:
            uy = []
            for u in p["uyeler"]:
                z = d["uyeler"][u]; uy.append(f"E{nb[(z['sembol'], z['strateji'], z['filtre'], z['taraf'])]}")
            o = olc(uy, bit=SECIM_SON); E.append({"ad": f"{len(uy)}'{ {2: 'li', 3: 'lü', 4: 'lü', 5: 'li'}[len(uy)]} #{p['sira']}", "uy": [d["uyeler"][u]["kisa"] for u in p["uyeler"]], "eski": p["bt"]["kar"], "gerek": gerek(uy, o["dusus"]), **o, "bol": olc(uy, BOLUNME, usd=True)["kar"], "yeni": olc(uy, YENI, usd=True)["kar"]})
    out["mevcut"] = E
    for d, son_ in KESIM.items():
        L = []
        for k in KY[d]["kombi"]:
            o = olc(k["uy"], bit=son_); s_ = olc(k["uy"], str(np.datetime64(son_) + 1)); e = np.cumsum(sum(seri(u)[0] for u in k["uy"]))
            L.append({"uy": k["uy"], "grup": k["grup"], "sira": k["sira"], **o, "gerek": gerek(k["uy"], o["dusus"]), "sonra": s_["kar"], "sonra_dd": s_["dusus"], "sonra_n": s_["islem"], "bol": olc(k["uy"], BOLUNME, usd=True)["kar"], "yeni": olc(k["uy"], YENI, usd=True)["kar"], "egri": [round(float(e[i])) for i in HAF]})
        out[f"kombi{d}"] = L
    out["kesim"] = KESIM; out["seans_sonra"] = {d: int((gun > x).sum()) for d, x in KESIM.items()}; out["seans_once"] = {d: int((gun <= x).sum()) for d, x in KESIM.items()}
    out["hafta"] = [str(gun[i]) for i in HAF]
    for d, son_ in KESIM.items():                            # listelerdeki stratejilerin toplu sonucu (SNDK en iyileri haric)
        for t in ("bull", "bear"):
            I = sorted({i for o, l in out["liste"][f"{d}|{t}"].items() if o != "SNDK en iyileri" for i, *_ in l}); on = [float(seri(i)[2][gun <= son_].sum()) for i in I]; so = [float(seri(i)[2][gun > son_].sum()) for i in I]; ge = int((gun > son_).sum()); og = int((gun <= son_).sum())
            out.setdefault("liste_ozet", {})[f"{d}|{t}"] = {"n": len(I), "once": round(sum(on)), "sonra": round(sum(so)), "karli": sum(x > 0 for x in so), "sndk_n": sum(HEP[i]["sym"] == "SNDK" for i in I), "sndk_karli": sum(x > 0 and HEP[i]["sym"] == "SNDK" for x, i in zip(so, I)), "sndk_sonra": round(sum(x for x, i in zip(so, I) if HEP[i]["sym"] == "SNDK")), "gun_once": og, "gun_sonra": ge}
    # ayri kurallar (izledigimiz 64 strateji, 100 $ olcusu)
    KR = {}; DN = {"y24": ("2024", "2024-12-31"), "y25": ("2025", "2025-12-31"), "y26": ("2026", "9"), "canli": ("2026-12-09", "9"), "yeni": ("2026-12-22", "9")}
    for v in ("baz", "temas", "kapanis", "b25", "b50", "b100", "vwap"):
        if v == "kapanis" and not all("kapanis" in x["isl"] for x in M.values()):
            continue
        KR[v] = {}
        for t in ("bull", "bear"):
            I = [k for k, x in M.items() if x["taraf"] == t]; s = {k: seri(k, v)[2] for k in I}; b = {k: seri(k)[2] for k in I}
            KR[v][t] = {"n": len(I), "top": round(sum(x.sum() for x in s.values())), "islem": int(sum(seri(k, v)[1].sum() for k in I)), "dusus": round(float(np.mean([dus(x) for x in s.values()]))), "iyi": int(sum(s[k].sum() > b[k].sum() + .5 for k in I)), "kotu": int(sum(s[k].sum() < b[k].sum() - .5 for k in I)),
                        "iyi_dd": int(sum(dus(s[k]) > dus(b[k]) + .5 for k in I)), **{a: round(sum(float(x[(gun >= z[0]) & (gun <= z[1])].sum()) for x in s.values())) for a, z in DN.items()}}
    out["kural"] = KR; BI = {}
    for v in ("b25", "b50", "b100"):                         # sadece bosluk sabahi acilan islemler, hisse-gun basina tek sayi
        G = collections.defaultdict(list)
        for x in M.values():
            tf = {}
            for g, yon, d0, p0, p1 in islem(x, v):
                G[(g, x["sym"], yon, d0, x["taraf"])].append((g, x["sym"], yon, d0, p0, net(p0, p1) / p0))
        B0 = {(g, x["sym"], yon, d0) for x in M.values() for g, yon, d0, _, _ in islem(x)}
        T = collections.defaultdict(list)
        for (g, s, yon, d0, _), L in G.items():
            if (g, s, yon, d0) not in B0 and d0 <= 660:
                T[(g, s)] += [q[5] for q in L]
        a = {k: float(np.mean(z)) for k, z in T.items()}; w = np.array(list(a.values())); yl = {y: [z for k, z in a.items() if k[0][:4] == y] for y in ("2024", "2025", "2026")}; srt = np.sort(w)[::-1]
        BI[v] = {"gun": len(w), "ort": round(float(w.mean()), 1), "hata": round(float(w.std() / len(w) ** .5), 1), "kaz": round(100 * float((w > 0).mean())), "yil": {y: [round(float(np.mean(z)), 1), len(z)] for y, z in yl.items()}, "en_iyi5_pay": round(100 * float(srt[:5].sum() / w.sum())) if w.sum() > 0 else None}
    out["bosluk"] = BI
    X = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(V, "iex", "*.json")))]   # anlik botun veri sinavi (deney_iex.yml)
    if X:
        out["iex"] = {"seans": X[0]["gunler"][2], "bas": X[0]["gunler"][0], "bit": X[0]["gunler"][1], **{k: sum(x["say"][v] for x in X) for k, v in (("tam", "tam"), ("ayni", "islem_ayni"), ("kacan", "islem_kacan"), ("fazla", "islem_fazla"))},
                      "yol": {y: {k: round(sum(x["ozet"][y][k] for x in X)) for k in ("n", "kazanan", "kontrat", "yuzluk")} for y in ("tam", "islem", "gec")}}
    json.dump(out, open(os.path.join(V, "ozet.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("ozet yazildi", out["son"], out["seans"], "yeni seans")


if __name__ == "__main__":
    (sec if "--sec" in sys.argv else main)()
