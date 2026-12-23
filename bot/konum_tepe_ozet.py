# -*- coding: utf-8 -*-
"""TEPEDEKILER: 1) bizde olmayan, birbirinin kopyasi olmayan en iyi 30 bull ve 30 bear, 2) kendi 18 stratejimizden cikan en iyi 30 kombinasyon,
3) ayni secimi gecmiste yapsaydik sinavi. Cikti: docs/konum/veri/tepe.json. Yeni test yapmaz, kurallara dokunmaz.
Kopya: ayni hissede gunluk sonuclarin korelasyonu 0,7 ve ustu (bizdekilerle ve daha ustte secilenlerle).
Kullanim: python bot/konum_tepe_ozet.py KONUM_TEPE_KLASORU TAM_VERI_KLASORU KONUM_VERI_KLASORU"""
import os, sys, json, glob, itertools, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum as ma_durum

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
oku = lambda *p: json.load(open(os.path.join(KOK, *p), encoding="utf-8"))
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
OL = ("kar", "oran", "r2", "t", "komsu", "komsut", "enkotu", "yari"); PI = {"tam": 0, "a": 1, "b": 2, "c": 3}
SINAV = {"a": ("2025-07-01", "2026-01-01"), "b": ("2026-01-01", "9999"), "c": ("2026-07-01", "9999")}
ESIK, ADET, YIL = .7, 30, ("2024", "2025", "2026")
net = lambda a, b: (max(b - .02, 0) - (a + .02)) * 100 - .1


def kisalt(tf, y, c):
    a = f"{YK[y]} · {T.cfg_ad(y, c)} · {tf} dk"
    a = re.sub(r"Aday ([\d.]+) · Radar ([\d.]+) · Onay ([\d.]+)", r"\1/\2/\3", a); return re.sub(r"Aday ([\d.]+) · Onay ([\d.]+)", r"\1/\2", a).replace(".", ",")


def norm(X):
    N = X - X.mean(1, keepdims=True); return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def ayikla(n, N, sym, adet, dolu=()):
    sec, al = list(dolu), []
    for i in range(n):
        if all(sym[i] != sym[j] or float(N[i] @ N[j]) < ESIK for j in sec):
            sec.append(i); al.append(i)
        if len(al) == adet:
            break
    return al


def olc(v, yil):
    e = np.cumsum(v); k = float(e[-1]); return {"kar": round(k), "dd": -round(float((np.maximum.accumulate(np.maximum(e, 0)) - e).max())), "y": [round(float(v[yil == y].sum())) for y in YIL], "bes": round(100 * float(np.sort(v)[::-1][:5].sum()) / k) if k > 0 else None}


def main(tepe, tam, ham):
    S = strateji_listesi(); L = oku("gecmis", "veri", "liste.json"); G = L["gun"]; F = sorted(glob.glob(os.path.join(tepe, "*.npz"))); gl = sorted({str(g) for f in F for g in np.load(f)["gunler"]}); gi = {g: i for i, g in enumerate(gl)}; ga = np.array(gl); yil = np.array([g[:4] for g in gl])
    K, SER, nb = [], [], 0
    for f in F:
        z = np.load(f); X = np.zeros((len(z["ayar"]), len(gl)), np.float32); X[:, [gi[str(g)] for g in z["gunler"]]] = z["seri"].astype(np.float32) * 100
        K += [(os.path.basename(f)[:-4],) + tuple(int(v) for v in k) + (nb + int(h), float(s)) for k, h, s in zip(z["kim"], z["hangi"], z["skor"])]; SER.append(X); nb += len(X)
    SER = np.concatenate(SER)
    # ---------- canli gunler: tam taramanin gunluk dosyalari (ilk 5 filtre); testten sonraki gunler
    CG = sorted({os.path.basename(f)[-14:-4] for f in glob.glob(os.path.join(tam, "gun", "*.npz"))}); CG = [g for g in CG if g > gl[-1]]; RJ = {g: {s: x.get("rejim") for s, x in oku("veri", f"gun_{g}.json")["S"].items()} for g in CG}
    for f in glob.glob(os.path.join(KOK, "uzun", "gunluk", "*.json")):     # canli bot o gun rejim yazmadiysa ayni MA kurali gunluk kapanistan
        s = os.path.basename(f)[:-5]; d = json.load(open(f)); c = pd.DataFrame(d["gun"], columns=d["kolon"]).set_index("tarih"); st = pd.Series(ma_durum(c.c.values, 30, 20, 3), index=c.index)
        for g in CG:
            if g in st.index and not RJ[g].get(s):
                RJ[g][s] = "ayi" if st[g] == 1 else "degil"
    depo = {}

    def canli(sym, ti, si, fi):
        if fi > 4:
            return None
        if sym not in depo:
            depo[sym] = {g: (lambda z: (z["R"][:, :, 0], z["N"][:, :, 0]))(np.load(p)) for g in CG if os.path.exists(p := os.path.join(tam, "gun", f"{sym}_gun_{g}.npz"))}
        Q = [z for g, z in depo[sym].items() if not ti or RJ[g].get(sym) == "ayi"]; return [round(100 * float(sum(z[0][si, fi] for z in Q))), int(sum(int(z[1][si, fi]) for z in Q))]

    def sirala(ti, pi, o="kar"):
        return sorted([q for q in K if q[2] == pi and q[1] == ti and q[3] == OL.index(o)], key=lambda q: -q[9])
    biz = [[], []]
    for s in L["strateji"]:
        v = np.zeros(len(gl), np.float32)
        for t in oku("gecmis", "veri", s["kod"] + ".json")["i"]:
            v[gi[G[t[0]]]] += net(t[5], t[6]) / t[5]
        biz[int(s["t"] == "bear")].append((s["sym"], v))
    aday = {}
    for ti, taraf in enumerate(("bull", "bear")):
        tum = np.sort(np.concatenate([np.load(f)["top"][ti].ravel() for f in glob.glob(os.path.join(ham, "*.npz")) if os.path.basename(f)[0] != "_"]))
        aday[taraf] = {}
        for o in ("kar", "oran"):
          Q = sirala(ti, 0, o); X = SER[[q[8] for q in Q]]; N = norm(np.concatenate([X, np.stack([v for _, v in biz[ti]])])); sy = [q[0] for q in Q] + [s for s, _ in biz[ti]]; aday[taraf][o] = []
          for i in ayikla(len(Q), N, sy, ADET, dolu=range(len(Q), len(sy))):
            q = Q[i]; v = X[i]; aday[taraf][o].append({"sym": q[0], "ad": kisalt(*S[q[6]]), "f": FILTRE[q[7]], **olc(v, yil), "gun": int((v != 0).sum()), "art": int((v > 0).sum()), "sira": int(len(tum) - np.searchsorted(tum, float(v.sum()) + .01, "right")) + 1, "canli": canli(q[0], ti, q[6], q[7])})
    # ---------- sinav: ayni secim gecmiste yapilsaydi
    sinav, olcu = [], {o: {t: [] for t in ("bull", "bear")} for o in OL}
    for w, (s, e) in SINAV.items():
        m, f = ga < s, (ga >= s) & (ga < e); r = {"sec": str(ga[m][-1]), "bas": str(ga[f][0]), "bit": str(ga[f][-1])}
        for ti, taraf in enumerate(("bull", "bear")):
            for o in OL:
                Q = sirala(ti, PI[w], o); X = SER[[q[8] for q in Q]]; sec = ayikla(len(Q), norm(X[:, m]), [q[0] for q in Q], ADET); y = X[sec][:, f].sum(1); olcu[o][taraf].append([int((y > 0).sum()), len(sec), round(float(y.mean()))])
                if o == "kar":
                    r[taraf] = olcu[o][taraf][-1]
        sinav.append(r)
    # ---------- kendi 18 grubumuzdan en iyi kombinasyonlar
    PF, IK = oku("veri", "portfoy.json"), oku("veri", "ikili.json"); U = {**IK["uyeler"], **PF["uyeler"]}; grup = sorted(U, key=lambda k: (k[0], int(k[1:]))); no2 = {n: i for i, s in enumerate(L["strateji"]) for n in s["no"]}; ui = [no2[U[k]["no"]] for k in grup]
    yl = np.array([g[:4] for g in G]); ay = np.array([g[:7] for g in G]); D = np.zeros((len(grup), len(G)))
    for i, u in enumerate(ui):
        for t in oku("gecmis", "veri", L["strateji"][u]["kod"] + ".json")["i"]:
            D[i, t[0]] += net(t[5], t[6]) / t[5]
    A = np.stack([D[:, ay == a].sum(1) for a in sorted(set(ay))], 1); KON = {k: PF["uyeler"].get(k, {}).get("kontrat") or {"AMD": 420, "MU": 720}[U[k]["sembol"]] for k in grup}
    kod = {tuple(sorted(k["u"])): k["kod"] for k in L["kombi"]}; kombi = {}
    for n in (2, 3, 4, 5):
        kon = {k: IK["uyeler"].get(k, {}).get("kontrat", KON[k]) for k in grup} if n == 2 else KON; H = []
        for c in itertools.combinations(range(len(grup)), n):
            if n == 2 and grup[c[0]][0] == grup[c[1]][0]:
                continue
            w = np.array([kon[grup[i]] for i in c]) / 100; v = w @ D[list(c)]; o = olc(v, yl); ger = float(w.sum() * 100 - 1.5 * o["dd"]); H.append({"u": [ui[i] for i in c], **o, "ger": round(ger), "zay": int((w @ A[list(c)] < 0).sum()), "kod": kod.get(tuple(sorted(ui[i] for i in c))), "_kar": float(v.sum()), "_oran": float(v.sum()) / max(-o["dd"], 1), "_getiri": float(v.sum()) / ger})
        kombi[n] = {o: [{a: b for a, b in h.items() if a[0] != "_"} for h in sorted(H, key=lambda h: -h["_" + o])[:ADET]] for o in ("kar", "oran", "getiri")}
    grp = [{"i": ui[i], **olc(D[i] * KON[k] / 100, yl)} for i, k in enumerate(grup)]
    json.dump({"canli": [CG[0], CG[-1], len(CG)], "aday": aday, "sinav": sinav, "olcu": olcu, "kombi": kombi, "grup": grp}, open(os.path.join(KOK, "konum", "veri", "tepe.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    for t in aday:
        for o, Y in aday[t].items():
            c = [a["canli"][0] for a in Y if a["canli"]]; print(t, o, len(Y), "hisse", len({a["sym"] for a in Y}), "canli toplam", sum(c), "karli", sum(x > 0 for x in c), "islemsiz", sum(1 for a in Y if a["canli"] and a["canli"][1] == 0), "ilk5 %100+", sum((a["bes"] or 0) >= 100 for a in Y), "her yil karda", sum(all(y > 0 for y in a["y"]) for a in Y))
    print("sinav", *sinav, sep="\n  "); print("olcu", *[(o, v) for o, v in olcu.items()], sep="\n  ")


if __name__ == "__main__":
    main(*sys.argv[1:4])
