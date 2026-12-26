# -*- coding: utf-8 -*-
"""TICKER EKLENINCE: bizim 18 temel stratejiye (7 bull, 11 bear) taranan ticker'larin kategori birincileri eklenince 2'li-5'li "en"ler nasil degisiyor.
Bu dosya sayfanin verisini yazar (her stratejinin gun gun sonucu). Siralamalari, istenen sayida ticker'la, sayfanin kendisi hesaplar (docs/ticker/kombi/hesap.js); buradaki C hesabi tek ticker'lik karsilastirma tablosu icindir. Gecmis sinavi: kombi_sinav.js.
Kural (22 Aralik'taki yeni kombinasyonlarla ayni): 3'lu-5'lide hicbir ay stratejilerin hepsi birden zarar etmez (2'lide en cok 2 ay), en az 1 bull 1 bear, ayni hisseden en cok 2.
Her stratejiye 1 kontrat, panelle ayni donem ve ayni olcu; opsiyon fiyatlari duzeltilmis (fiyat.py), panelde ise eski kural duruyor.
Mevcut listelere, panele ve botlara dokunmaz. Kullanim: python bot/ticker/kombi.py [--sembol NVDA | --hepsi]   (docs/ticker/seri -> docs/ticker/kombi)"""
import argparse, ctypes, glob, itertools, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

BU = os.path.dirname(os.path.abspath(__file__)); DOCS = os.path.join(BU, "..", "..", "docs"); CIK = os.path.join(DOCS, "ticker", "kombi")
KUR, BUTCE = 51.2, {"100": 100_000, "250": 250_000, "0": None}          # TL; 0 = sinirsiz
EN = ["kar", "istikrar", "zay", "guven", "denge"]; BOY = (2, 3, 4, 5); KURAL = {2: 2, 3: 0, 4: 0, 5: 0}      # hepsinin birden zarar ettigi ay en cok
OL = ["kar", "k26", "dd", "ddy", "r2", "zay", "kotu", "hz", "gerek", "iki", "kurt", "kyok"]; O_ = {k: i for i, k in enumerate(OL)}
BIZIM23 = "QQQ,SPY,NVDA,TSLA,AAPL,AMZN,META,MSFT,GOOGL,AMD,PLTR,COIN,MSTR,SNDK,TSM,UNG,GLD,SLV,FCX,MU,AVGO,IWM,TQQQ".split(",")      # en bastan beri taradigimiz hisseler (tam.yml)
IKIZ, AYNI = 0.85, 0.98                                                   # yeni strateji bizdeki ikiziyle ayni kombinasyona girmez; birebir aynisiysa hic girmez
oku = lambda *p: json.load(open(os.path.join(DOCS, *p), encoding="utf-8"))


def lib():
    so = "/tmp/samurai_kombi.so"; c = os.path.join(BU, "kombi.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(c):
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC", "-o", so + ".tmp", c, "-lm"], check=True); os.replace(so + ".tmp", so)
    L = ctypes.CDLL(so); p = np.ctypeslib.ndpointer; L.kombi.restype = None
    L.kombi.argtypes = [p(np.float64, flags="C"), p(np.float64, flags="C"), p(np.uint8, flags="C"), p(np.float64, flags="C"), ctypes.c_int, ctypes.c_int, ctypes.c_int, p(np.int32, flags="C"), p(np.int32, flags="C"), ctypes.c_int64, p(np.float64, flags="C")]
    return L


def suz(C, bull, sem):
    """en az 1 bull 1 bear, ayni hisseden en cok 2"""
    bull = np.asarray(bull, bool); sm = np.unique(sem, return_inverse=True)[1]; out = []
    for k in BOY:
        L = [c for c in C if len(c) == k]
        if not L: continue
        a = np.array(L); b = bull[a].sum(1); z = np.sort(sm[a], 1); m = (b > 0) & (b < k) & ((z[:, 2:] != z[:, :-2]).all(1) if k > 2 else True); out += [c for c, t in zip(L, m) if t]
    return out


net = lambda a, b: (max(b - .02, 0) - (a + .02)) * 100 - .1               # 1 kontratin masraf sonrasi sonucu (panelle ayni)


class Havuz:
    """temel 18 strateji: panelin uzun testindeki kurallar ve donem, fiyatlar duzeltilmis (fiyat.py), 1 kontrat bugunku fiyatla"""

    def __init__(self):
        L = oku("gecmis", "veri", "liste.json"); P, I = oku("veri", "portfoy.json")["uyeler"], oku("veri", "ikili.json")["uyeler"]; U = {**I, **P}
        self.gun = [g for g in L["gun"] if g <= L["test"]["bit"]]; self.ng = len(self.gun); self.ix = {g: i for i, g in enumerate(self.gun)}
        self.aylar = sorted({g[:7] for g in self.gun}); m = {a: i for i, a in enumerate(self.aylar)}; self.ay = np.array([m[g[:7]] for g in self.gun]); self.g26 = sum(g < "2026" for g in self.gun)
        self.ad = sorted(U, key=lambda k: (k[0], int(k[1:]))); self.U = U; no = {n: s for s in L["strateji"] for n in s["no"]}; D = np.zeros((len(self.ad), self.ng)); self.s = []
        duz = json.load(open(os.path.join(BU, "temel_duz.json"), encoding="utf-8"))["kod"]      # 18 stratejinin islemleri, duzeltilmis fiyatla (panel eski fiyatla kaliyor)
        for i, k in enumerate(self.ad):
            s = no[U[k]["no"]]; self.s.append(s)
            for gun, p0, p1 in duz[s["kod"]]:
                g = self.ix.get(gun)
                if g is not None:
                    D[i, g] += net(p0, p1) / p0
        self.D = D; self.bull = np.array([k[0] == "B" for k in self.ad])  # D: her islem 100 $
        # panelde 2'lilerle 3'lu-5'lilerin kontrat fiyati ayri gunlerde alinmisti (AMD 415 / 420 gibi); ikisi de panelle birebir tutsun
        k_ = lambda A, B: np.array([float((A.get(k) or B.get(k))["kontrat"]) for k in self.ad]); self.kon = {2: k_(I, P), 3: k_(P, I)}; self.sem = {U[k]["sembol"]: {q: v[i] for q, v in self.kon.items()} for i, k in enumerate(self.ad)}
        self.liste = {frozenset(p["uyeler"]): f"{p.get('k', 2)}-{p['sira']}" for d in ("ikili", "portfoy") for p in oku("veri", d + ".json")["portfoyler"]}
        self.hisse = [U[k]["sembol"] for k in self.ad]; self.komb = suz([c for k in BOY for c in itertools.combinations(range(len(self.ad)), k)], self.bull, self.hisse)

    def aylik(self, D):
        return np.stack([np.bincount(self.ay, d, len(self.aylar)) for d in D])


def olc(LB, D, M, yok, kon, g26, C, isci=4):
    """kon: {2: 2'lilerin, 3: digerlerinin kontrat fiyatlari}; D ve M her islem 100 $ olcusunde"""
    out = np.zeros((len(C), len(OL))); kk = np.array([len(c) for c in C], np.int32)
    for q, m in ((2, kk == 2), (3, kk > 2)):
        if m.any():
            j = np.flatnonzero(m); out[j] = olc_(LB, D * kon[q][:, None] / 100, M * kon[q][:, None] / 100, yok, kon[q], g26, [C[i] for i in j], isci)
    return out, kk


def olc_(LB, D, M, yok, kon, g26, C, isci):
    n = len(C); ix = np.full((n, 5), -1, np.int32); kk = np.zeros(n, np.int32)
    for k in BOY:
        j = [i for i, c in enumerate(C) if len(c) == k]
        if j:
            ix[j, :k] = [C[i] for i in j]; kk[j] = k
    out = np.zeros((n, len(OL))); D, M, yok, kon = (np.ascontiguousarray(x, t) for x, t in ((D, np.float64), (M, np.float64), (yok, np.uint8), (kon, np.float64)))
    def is_(a):
        b = min(a + 4000, n); q = np.zeros((b - a, len(OL))); LB.kombi(D, M, yok, kon, D.shape[1], M.shape[1], g26, np.ascontiguousarray(ix[a:b]), np.ascontiguousarray(kk[a:b]), b - a, q); out[a:b] = q
    with ThreadPoolExecutor(isci) as p:
        list(p.map(is_, range(0, n, 4000)))
    return out


def puan(en, Z, taban):
    """buyuk = iyi. istikrar ve zararli ayda kâr, bizim uygun kombinasyonlarin ortancasindan az olamaz"""
    z = lambda k: Z[:, O_[k]]; az = z("kar") < taban
    if en == "kar": return z("kar")
    if en == "istikrar": return np.where(az, -1e9, z("r2"))
    if en == "zay": return np.where(az, -1e9, -z("zay") * 1e7 + z("kar"))
    if en == "guven": return z("kar") / np.maximum(z("dd"), 100)
    s = lambda v: np.searchsorted(np.sort(-v), -v, side="left")            # kendinden iyi olanlarin sayisi: esitler ayni sirada
    return -(s(z("kar")) + s(z("r2")) + s(-z("zay"))).astype(float) + z("kar") * 1e-9      # esitlikte kari cok olan onde


def satir(C, Z, i, ad):
    z = Z[i]; f = lambda k, b=0: round(float(z[O_[k]]), b) if b else int(round(float(z[O_[k]])))
    return [[ad[j] for j in C[i]], f("kar"), f("k26"), f("dd"), f("ddy", 1), f("r2", 3), f("zay"), f("kotu"), f("hz"), f("gerek"), f("kyok")]


def uygun(Z, kk, k, b):
    return (kk == k) & (Z[:, O_["hz"]] <= KURAL[k]) & (Z[:, O_["kar"]] > 0) & ((Z[:, O_["gerek"]] * KUR <= BUTCE[b]) if BUTCE[b] else True)


def gunluk(d, b):
    """gun gun sonuc, islem olan gunler: [gun sirasi], [100 $'lik islemin sonucu]"""
    g = np.flatnonzero(d); return {"g": g.tolist(), "r": np.round(d[g], b).tolist()}


def temel_yaz(H, LB):
    """yeni ticker olmadan "en" birincileri (tablo icin) + 18 temel stratejinin gun gun sonuclari"""
    C = H.komb; M = H.aylik(H.D); Z, kk = olc(LB, H.D, M, np.zeros(M.shape, np.uint8), H.kon, H.g26, C); en, tab, say = {}, {}, {}
    for k in BOY:
        for b in BUTCE:
            j = np.flatnonzero(uygun(Z, kk, k, b)); say[f"{k}|{b}"] = len(j)
            if not len(j): continue
            tab[f"{k}|{b}"] = t = float(np.median(Z[j, 0])); Cj = [C[i] for i in j]
            for x in EN: en[f"{k}|{b}|{x}"] = satir(Cj, Z[j], int(np.argmax(puan(x, Z[j], t))), H.ad)
    uye = {k: {"sym": s["sym"], "kisa": s["kisa"], "ad": s["ad"], "f": s["f"], "t": int(k[0] == "R"), "no": H.U[k]["no"], "kod": s["kod"], "kon": [int(H.kon[2][i]), int(H.kon[3][i])], **gunluk(H.D[i], 6)} for i, (k, s) in enumerate(zip(H.ad, H.s))}
    return {"bas": H.gun[0], "bit": H.gun[-1], "gun": H.gun, "uye": uye, "en": en, "say": say, "liste": {"+".join(sorted(k)): v for k, v in H.liste.items()}}, (C, Z, kk, tab)


def kisa(sym, u):
    return f"{sym} {'' if u['y'] == 'Y2' else u['y'] + ' '}RSI {'/'.join(map(str, u['rsi']))}" + ("" if u["mum"] == 30 else " · günlük" if u["mum"] == 390 else f" · {u['mum']}dk")


def ticker(H, LB, T, sym):
    S = oku("ticker", "seri", f"{sym}.json"); V = oku("ticker", "veri", f"{sym}.json"); C0, Z0, k0, tab = T
    if V.get("hata") or not S.get("kontrat"): return {"sym": sym, "ad": V.get("ad"), "tarih": V.get("tarih"), "grup": grup(H, sym), "hata": V.get("hata") or "kontrat fiyatı yok"}
    kon = H.sem.get(sym) or {2: float(S["kontrat"]), 3: float(S["kontrat"])}; gx = np.array([H.ix.get(g, -1) for g in S["gun"]]); kat = {}
    for t in ("bull", "bear"):
        for q, i in S["en"][t].items(): kat.setdefault(i, []).append(q)
    var = np.zeros(len(H.aylar), bool); var[H.ay[gx[gx >= 0]]] = True       # bu ticker'in opsiyonu o ay islem goruyor muydu
    ids, D = [], []
    for i in kat:
        d = np.zeros(H.ng); g, r = np.array(S["s"][i][0], int), np.array(S["s"][i][1]); m = gx[g] >= 0; np.add.at(d, gx[g[m]], r[m])
        if (d != 0).sum() < 20 or d.sum() <= 0: continue
        if max(np.corrcoef(d, x)[0, 1] for x in H.D) > AYNI: continue
        ids.append(i); D.append(d)
    if not ids: return {"sym": sym, "ad": V["ad"], "tarih": V["tarih"], "grup": grup(H, sym), "hata": "kârda kalan ve bizdekilerden farklı bir strateji çıkmadı"}
    n = len(H.ad); D = np.array(D); A = np.r_[H.D, D]; R = np.corrcoef(A); M = H.aylik(A); yok = np.zeros(M.shape, np.uint8); yok[n:, ~var] = 1; ad = H.ad + ids; konA = {q: np.r_[H.kon[q], np.full(len(ids), kon[q])] for q in (2, 3)}
    B = [n + j for j, i in enumerate(ids) if i[0] == "u"]; E = [n + j for j, i in enumerate(ids) if i[0] == "e"]; C = []
    for yeni in [(b,) for b in B] + [(e,) for e in E] + [(b, e) for b in B for e in E if R[b, e] <= IKIZ]:
        izin = [i for i in range(n) if all(R[i, y] <= IKIZ for y in yeni)]
        for k in BOY:
            q = k - len(yeni)
            if k == 2 and q: C += [(i, yeni[0]) for i in izin if H.bull[i] != (yeni[0] in B)]
            elif q >= 0: C += [c + yeni for c in itertools.combinations(izin, q)]
    C = suz(C, [*H.bull, *(i[0] == "u" for i in ids)], H.hisse + [sym] * len(ids)); Z, kk = olc(LB, A, M, yok, konA, H.g26, C); en, deg = {}, {}
    for k in BOY:
        for b in BUTCE:
            a = f"{k}|{b}"; j = np.flatnonzero(uygun(Z, kk, k, b)); j0 = np.flatnonzero(uygun(Z0, k0, k, b))
            if not len(j): continue
            CU = [C[i] for i in j]; ZU = np.r_[Z[j], Z0[j0]]; t = tab.get(a, 0.0)
            for x in EN:
                p = puan(x, ZU, t); i = int(np.argmax(p[:len(j)]))
                if p[i] <= -1e8: continue
                en[f"{a}|{x}"] = satir(CU, ZU, i, ad); deg[f"{a}|{x}"] = int(not len(j0) or p[i] > p[len(j):].max() + 1e-9)
    uye = {}
    for j, i in enumerate(ids):
        s = V["strateji"][i]; t = "bull" if i[0] == "u" else "bear"; q = kat[i][0]
        uye[i] = {"sym": sym, "kisa": kisa(sym, s["u"]), "u": s["u"], "t": int(i[0] == "e"), "kat": kat[i], "kon": [int(round(kon[2])), int(round(kon[3]))], "sinav": [x[t][q][1] for x in V.get("sinav", []) if q in x[t]], **gunluk(D[j], 2)}
    return {"sym": sym, "ad": V["ad"], "tarih": V["tarih"], "kon": int(round(kon[3])), "grup": grup(H, sym), "var": "".join("01"[int(v)] for v in var), "denenen": len(C), "uye": uye, "en": en, "deg": deg}


def grup(H, sym):
    """0: kombinasyonlarimizda olan 8 hisse, 1: en bastan beri taradigimiz 23'te var ama kombinasyonlara giremedi, 2: yeni"""
    return 0 if sym in H.sem else 1 if sym in BIZIM23 else 2


def liste(T0):
    """karsilastirma tablosu: her ticker icin her "en"de degisti mi + yeni ticker'li en iyinin olculeri"""
    out = []
    for f in sorted(glob.glob(os.path.join(CIK, "*.json"))):
        b = os.path.basename(f)
        if b in ("temel.json", "liste.json", "sinav.json"): continue
        d = json.load(open(f, encoding="utf-8")); z = {k: d.get(k) for k in ("sym", "ad", "tarih", "kon", "grup", "hata") if d.get(k) is not None}
        U = d.get("uye", {}); kend = lambda k, c: round(sum(sum(U[i]["r"]) * U[i]["kon"][k[0] != "2"] / 100 for i in c[0] if i in U))      # yeni ticker'in o kombinasyondaki kendi kari
        z["en"] = {k: [d["deg"][k], *c[1:7], c[9], kend(k, c)] for k, c in d.pop("en", {}).items()}; out.append(z)
    json.dump(out, open(os.path.join(CIK, "liste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sembol"); ap.add_argument("--hepsi", action="store_true"); a = ap.parse_args(); os.makedirs(CIK, exist_ok=True); LB = lib(); H = Havuz(); T0, T = temel_yaz(H, LB)
    yaz = lambda ad, x: json.dump(x, open(os.path.join(CIK, ad + ".json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); yaz("temel", T0)
    for s in ([os.path.basename(f)[:-5] for f in sorted(glob.glob(os.path.join(DOCS, "ticker", "seri", "*.json")))] if a.hepsi else [a.sembol] if a.sembol else []):
        if not os.path.exists(os.path.join(DOCS, "ticker", "seri", f"{s}.json")): print(s, "seri yok"); continue
        t = time.time(); x = ticker(H, LB, T, s); yaz(s, x); print(s, x.get("hata") or f"{x['denenen']} kombinasyon, {sum(x['deg'].values())}/{len(x['deg'])} en degisti, {round(time.time() - t, 1)} sn", flush=True)
    liste(T0)


if __name__ == "__main__":
    main()
