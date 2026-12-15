# -*- coding: utf-8 -*-
"""Rejime gore strateji secimi (ileri test).
Her gun (dunku kapanisa gore) hisse: boga-yeni, boga-oturmus, ayi-yeni, ayi-oturmus, kararsiz.
Her ay sonunda gecmise bakip her rejim icin en iyi stratejiler secilir, ertesi ay o rejim gunlerinde oynanir.
Kullanim: python bot/uzun_rejim_sec.py NPZ_KLASOR YATAY_KLASOR CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_seri import temiz

MIN_N = 60
ISINMA = 6          # ilk 6 ay sadece ogrenme
YENI = 10           # rejim degisiminden sonraki ilk 10 gun "yeni"
SEPET = 5
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi(); NS = len(S)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
DURUM = ["Boğa (yeni)", "Boğa (oturmuş)", "Ayı (yeni)", "Ayı (oturmuş)", "Kararsız"]
ND = len(DURUM)


def durumlar(yj, gl):
    d = json.load(open(yj)); g = pd.DataFrame(d["gun"], columns=d["kolon"]).set_index("tarih")
    c = g.c; s20 = c.rolling(20).mean(); s50 = c.rolling(50).mean()
    b = ((c > s50) & (s20 > s20.shift(5))).values; a = ((c < s50) & (s20 < s20.shift(5))).values
    ham = np.where(b, 0, np.where(a, 1, 2))           # 0 boga, 1 ayi, 2 kararsiz
    yas = np.zeros(len(ham), int)
    for i in range(1, len(ham)):
        yas[i] = yas[i - 1] + 1 if ham[i] == ham[i - 1] else 0
    st = np.where(ham == 0, np.where(yas < YENI, 0, 1), np.where(ham == 1, np.where(yas < YENI, 2, 3), 4))
    sd = int(st[-1])                                  # son kapanisa gore yarinin durumu
    son = {"tarih": str(g.index[-1]), "durum": DURUM[sd], "gun": int(yas[-1]) + 1}
    st = pd.Series(st, index=g.index).shift(1)        # dunku kapanista bilinen
    return st.reindex(gl).fillna(4).astype(int).values, son


def main(klasor, yatay, cikti):
    dos = sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True))
    aylar = sorted({str(g)[:7] for f in dos for g in np.load(f)["gunler"]}); NA = len(aylar)
    syms, SS, OK = [], [], []
    gun_say = np.zeros((ND,), int); gun_ort = np.zeros(ND)
    harita, simdi = {}, {}
    for f in dos:
        sym = os.path.basename(f).split("_")[0]
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        gl = [str(g) for g in z["gunler"]]
        aix = np.array([aylar.index(g[:7]) for g in gl])
        st, son = durumlar(os.path.join(yatay, f"{sym}.json"), gl)
        simdi[sym] = son
        oh = np.zeros((len(gl), ND * NA), np.float32)
        oh[np.arange(len(gl)), st * NA + aix] = 1
        ok = M[:, :, K["n"]] >= MIN_N
        R = z["R"]
        X = np.zeros((ND, NS, R.shape[1], NA), np.float32)
        for fi in range(R.shape[1]):
            r = R[:, fi, :].astype(np.float32) * 100
            r[~ok[:, fi]] = 0
            X[:, :, fi, :] = (r @ oh).reshape(NS, ND, NA).transpose(1, 0, 2)
            if fi == 0:
                for k in range(ND):
                    m = st == k
                    gun_say[k] += int(m.sum()); gun_ort[k] += float(r[ok[:, 0]][:, m].sum() / max(ok[:, 0].sum(), 1))
        harita[sym] = [{"boga": int(((st <= 1) & (aix == j)).sum()), "ayi": int((((st == 2) | (st == 3)) & (aix == j)).sum()),
                        "gun": int((aix == j).sum())} for j in range(NA)]
        syms.append(sym); SS.append(X); OK.append(ok)
        del R
        print(sym, "tamam", flush=True)
    P = np.sum(SS, 0)                                 # (ND, NS, NF, NA) tum hisseler
    TUM = P.sum(0)                                    # her gun

    def sec(skor, k):
        idx = np.argsort(-skor.ravel())[:k]
        return [np.unravel_index(i, skor.shape) for i in idx]

    GRUP2 = [[0, 1], [2, 3]]                          # boga, ayi
    GRUP4 = [[0], [1], [2], [3]]
    VAR = {
        "rejimsiz_1": "Rejim yok · o ana kadarki en iyi 1",
        "rejimsiz_5": "Rejim yok · en iyi 5 sepeti",
        "rejim_1": "Boğada boğa-1, ayıda ayı-1",
        "rejim_5": "Boğada boğa-5, ayıda ayı-5 (sepet)",
        "rejim_gelis_5": "Boğa/ayı + yeni/oturmuş ayrı, sepet 5",
        "rejim_12ay_5": "Boğa/ayı sepet 5, sadece son 12 aya bak",
        "rejim_hisse_5": "Boğa/ayı sepet 5, her hisse kendi geçmişine göre",
        "rejim_hisse_gelis_5": "Her hisse kendi geçmişi + yeni/oturmuş ayrı, sepet 5",
        "rejim_tutarli_5": "Boğa/ayı sepet 5, en çok hissede kârlı olanlar önce",
    }
    sonuc = {v: {"aylik": [], "hisse": {s: [] for s in syms}} for v in VAR}
    secimler = []
    for m in range(ISINMA - 1, NA - 1):
        nx = m + 1
        kay = {"ay": aylar[nx]}
        for v in VAR:
            top = 0.0; hs = {s: 0.0 for s in syms}
            if v.startswith("rejimsiz"):
                k = 1 if v.endswith("_1") else SEPET
                sk = TUM[:, :, :nx].sum(-1)
                pk = sec(sk, k)
                for (s, fi) in pk:
                    top += TUM[s, fi, nx] / k
                    for i, sy in enumerate(syms):
                        hs[sy] += SS[i][:, s, fi, nx].sum() / k
                if v == "rejimsiz_5":
                    kay["rejimsiz"] = [AD[s] + " · " + FILTRE[fi] for s, fi in pk]
            elif v == "rejim_tutarli_5":
                for gi, g in enumerate(GRUP2):
                    gecmis = [SS[i][g][:, :, :, :nx].sum((0, -1)) for i in range(len(syms))]
                    sk = sum((x > 0).astype(np.float32) for x in gecmis) * 1e6 + sum(gecmis)
                    pk = sec(sk, SEPET)
                    for (s, fi) in pk:
                        top += P[g][:, s, fi, nx].sum() / SEPET
                        for i, sy in enumerate(syms):
                            hs[sy] += SS[i][g][:, s, fi, nx].sum() / SEPET
                    kay["t_boga" if gi == 0 else "t_ayi"] = [AD[s] + " · " + FILTRE[fi] for s, fi in pk]
            elif v in ("rejim_hisse_5", "rejim_hisse_gelis_5"):
                for i, sy in enumerate(syms):
                    for g in (GRUP2 if v == "rejim_hisse_5" else GRUP4):
                        sk = SS[i][g][:, :, :, :nx].sum((0, -1))
                        pk = sec(sk, SEPET)
                        val = sum(SS[i][g][:, s, fi, nx].sum() for s, fi in pk) / SEPET
                        hs[sy] += val; top += val
            else:
                gr = GRUP4 if v == "rejim_gelis_5" else GRUP2
                k = 1 if v == "rejim_1" else SEPET
                bas = max(0, nx - 12) if v == "rejim_12ay_5" else 0
                for gi, g in enumerate(gr):
                    sk = P[g][:, :, :, bas:nx].sum((0, -1))
                    pk = sec(sk, k)
                    for (s, fi) in pk:
                        top += P[g][:, s, fi, nx].sum() / k
                        for i, sy in enumerate(syms):
                            hs[sy] += SS[i][g][:, s, fi, nx].sum() / k
                    if v == "rejim_5":
                        kay["boga" if gi == 0 else "ayi"] = [AD[s] + " · " + FILTRE[fi] for s, fi in pk]
            sonuc[v]["aylik"].append(round(float(top)))
            for sy in syms:
                sonuc[v]["hisse"][sy].append(round(float(hs[sy])))
        secimler.append(kay)
    # bugun icin oneri: tum aylar
    oneri = {}
    for ad_, g in (("boga", [0, 1]), ("ayi", [2, 3]), ("boga_yeni", [0]), ("boga_oturmus", [1]), ("ayi_yeni", [2]), ("ayi_oturmus", [3])):
        sk = P[g].sum((0, -1)); sk12 = P[g][:, :, :, -12:].sum((0, -1))
        L = []
        for s, fi in sec(sk, 10):
            hk = [float(SS[i][g][:, s, fi, :].sum()) for i in range(len(syms))]
            L.append({"ad": AD[s], "filtre": FILTRE[fi], "top": round(float(sk[s, fi])), "son12": round(float(sk12[s, fi])),
                      "karli_hisse": int(sum(h > 0 for h in hk)), "hisse": {syms[i]: round(hk[i]) for i in range(len(syms))}})
        oneri[ad_] = L
    # hisse bazli oneri (mavi ve turuncu yontemlerin bugunku listeleri)
    hisse_oneri = {}
    for i, sy in enumerate(syms):
        H = {}
        for ad_, g in (("boga", [0, 1]), ("ayi", [2, 3]), ("boga_yeni", [0]), ("boga_oturmus", [1]), ("ayi_yeni", [2]), ("ayi_oturmus", [3])):
            X = SS[i][g]; sk = X.sum((0, -1)); sk12 = X[:, :, :, -12:].sum((0, -1))
            ay_k = X.sum(0)                                   # (NS, NF, NA)
            L = []
            for s, fi in sec(sk, 5):
                a = ay_k[s, fi]; dolu = a != 0
                L.append({"ad": AD[s], "filtre": FILTRE[fi], "top": round(float(sk[s, fi])), "son12": round(float(sk12[s, fi])),
                          "karli_ay": int((a > 0).sum()), "ay": int(dolu.sum())})
            H[ad_] = L
        hisse_oneri[sy] = H
    # ileri test secimleri: her hisse, her ay, her durum grubu icin o aya kadarki (onceki aylar) en iyi 1
    GR = {"boga": [0, 1], "ayi": [2, 3], "boga_yeni": [0], "boga_oturmus": [1], "ayi_yeni": [2], "ayi_oturmus": [3]}
    ileri = {}
    for i, sy in enumerate(syms):
        H = {}
        for ad_, g in GR.items():
            C = np.cumsum(SS[i][g].sum(0), -1)          # (NS, NF, NA) birikimli
            L = []
            for nx in range(NA):
                if nx < ISINMA:
                    L.append(None); continue
                c = C[:, :, nx - 1]
                s_, fi = np.unravel_index(int(np.argmax(c)), c.shape)
                if c[s_, fi] <= 0:                     # gecmiste bu durumda karli strateji yok: kapali
                    L.append(None); continue
                L.append([AD[s_], FILTRE[fi], round(float(c[s_, fi]))])
            H[ad_] = L
        ileri[sy] = H
    out = {"ileri_hisse": ileri, "hisse_oneri": hisse_oneri, "aylar": aylar, "semboller": syms, "durum": DURUM, "isinma": ISINMA, "yeni_gun": YENI, "varyant": VAR,
           "sonuc": sonuc, "secimler": secimler, "oneri": oneri, "simdi": simdi, "harita": harita,
           "durum_gun": gun_say.tolist(), "durum_ort_gun": [round(gun_ort[k] / max(gun_say[k], 1), 3) for k in range(ND)]}
    for v in VAR:
        a = sonuc[v]["aylik"]
        out["sonuc"][v]["toplam"] = int(sum(a)); out["sonuc"][v]["karli_ay"] = int(sum(x > 0 for x in a)); out["sonuc"][v]["ay"] = len(a)
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", {v: (out["sonuc"][v]["toplam"], out["sonuc"][v]["karli_ay"]) for v in VAR})


if __name__ == "__main__":
    main(*sys.argv[1:4])
