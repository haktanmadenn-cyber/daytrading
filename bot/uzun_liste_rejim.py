# -*- coding: utf-8 -*-
"""Rejim oncesi listelerin (istikrarli artan / en cok kazanan / en karli / ucunde en iyi) ve sampiyonlarin
MA ve TUNEL (gunluk RSI-ABAH) rejimleriyle testi.
Kullanim: python bot/uzun_liste_rejim.py NPZ_KLASOR GUNLUK_KLASOR OZET.json GENEL.json CIKTI.json"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi
from uzun_ma_opt import durum as ma_durum
from uzun_seri import temiz

MIN_N = 100
SEC_SON = "2025-12"
AKTIF = ["SNDK", "MSTR", "COIN", "PLTR", "MU", "AMD", "TSLA", "AVGO", "NVDA"]
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
ADX = {a: i for i, a in enumerate(AD)}
TUNEL_N = [2, 3, 5, 7, 10, 14, 20, 30]
TUNEL_S = [(55, 45), (57.5, 42.5), (60, 40)]
MODLAR = ["boga+ayi", "boga", "ayi"]


def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, 1e-12))


def tunel_durum(c, n, ust, alt):
    """gunluk kapanis tunelin ustunde (RSI>ust) boga, altinda (RSI<alt) ayi, icinde kararsiz; dunku kapanista bilinen"""
    r = rsi(c, n)
    st = np.where(r > ust, 0, np.where(r < alt, 1, 2)); st[: n + 1] = 2
    return pd.Series(st, index=c.index).shift(1).fillna(2).astype(int).values


def kurallar(g):
    c = g.c
    K = {"MA 30/20/3": ma_durum(c.values, 30, 20, 3), "MA 50/20/5": ma_durum(c.values, 50, 20, 5)}
    for n in TUNEL_N:
        for u, a in TUNEL_S:
            K[f"Tünel RSI {n} · {u:g}/{a:g}"] = tunel_durum(c, n, u, a)
    return {k: pd.Series(v, index=g.index) for k, v in K.items()}


def olc(r, gl, sec):
    """r: gunluk getiri (100$ birim). toplam, secim, test, karli ay, R2, dusus, islem gunu"""
    ay = pd.Series(r, index=[x[:7] for x in gl]).groupby(level=0).sum()
    eq = np.cumsum(r); x = np.arange(len(r))
    r2 = float(np.corrcoef(x, eq)[0, 1] ** 2 * np.sign(eq[-1])) if eq.std() > 0 else 0.0
    dd = float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min())
    return {"toplam": round(float(r.sum())), "secim": round(float(r[sec].sum())), "test": round(float(r[~sec].sum())),
            "karli_ay": int((ay > 0).sum()), "ay": int((ay != 0).sum()), "r2": round(r2, 3), "dusus": round(dd), "islem_gunu": int((r != 0).sum())}


def main(klasor, gunluk, ozet, genel, cikti):
    dos = {os.path.basename(f).split("_")[0]: f for f in glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)}
    # ---- 1) listeler: tum hisseler, tum stratejiler, tum filtreler ----
    rows = []
    for sym, f in sorted(dos.items()):
        z = np.load(f); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]
        n, top, kaz, r2, dd = (M[:, :, K[k]] for k in ("n", "top", "kaz", "r2", "dd"))
        ok = (n >= MIN_N) & (top > 0)
        s_, f_ = np.nonzero(ok)
        rows.append(pd.DataFrame({"sym": sym, "s": s_, "f": f_, "top": top[ok] * 100, "kaz": kaz[ok], "r2": r2[ok], "n": n[ok], "dd": dd[ok]}))
        print(sym, int(ok.sum()), flush=True)
    U = pd.concat(rows, ignore_index=True)
    U["sira_r2"] = U.r2.rank(ascending=False); U["sira_kaz"] = U.kaz.rank(ascending=False); U["sira_top"] = U.top.rank(ascending=False)
    U["sira_uc"] = (U.sira_r2 + U.sira_kaz + U.sira_top)
    listeler = {"İstikrarlı artan (kâr eğrisi en düzgün)": U.nlargest(5, "r2"), "En çok kazanmış (kazanma oranı)": U.nlargest(5, "kaz"),
                "En kârlı (toplam kâr)": U.nlargest(5, "top"), "Üçünde birden en iyi": U.nsmallest(5, "sira_uc")}
    # ---- 2) sampiyonlar ----
    o = json.load(open(ozet))
    sam = set()
    for fi, v in o["sampiyon"].items():
        for P, L in v.items():
            for r in L:
                if r["ad"] in ADX and r["sym"] in dos:
                    sam.add((r["sym"], ADX[r["ad"]], int(fi)))
    yil = [(y["sym"], ADX[y["ad"]], int(y["f"])) for y in o["yildiz"] if y["ad"] in ADX and y["sym"] in dos]
    gen = json.load(open(genel))["liste"]
    bag = [(ADX[r["ad"]], int(r["f"])) for r in gen if r["ad"] in ADX][:60]
    # ---- 3) test ----
    istek = {}                                       # sym -> set((s, f))
    for L in listeler.values():
        for r in L.itertuples():
            istek.setdefault(r.sym, set()).add((int(r.s), int(r.f)))
    for (sy, s_, f_) in sam | set(yil):
        istek.setdefault(sy, set()).add((s_, f_))
    for sy in AKTIF:
        if sy in dos:
            for (s_, f_) in bag:
                istek.setdefault(sy, set()).add((s_, f_))
    SON = {}                                         # (sym, s, f) -> {kural|mod: olcum}
    GL = {}
    for sym, ks in sorted(istek.items()):
        z = np.load(dos[sym]); gl = [str(x) for x in z["gunler"]]; R = z["R"]
        sec = np.array([x[:7] <= SEC_SON for x in gl])
        dj = json.load(open(os.path.join(gunluk, f"{sym}.json")))
        g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
        KR = {k: v.reindex(gl).fillna(2).astype(int).values for k, v in kurallar(g).items()}
        for (s_, f_) in ks:
            r = R[s_, f_, :].astype(np.float32) * 100
            d = {"Rejimsiz|hepsi": olc(r, gl, sec)}
            for k, st in KR.items():
                for m in MODLAR:
                    msk = (st < 2) if m == "boga+ayi" else (st == (0 if m == "boga" else 1))
                    d[f"{k}|{m}"] = olc(np.where(msk, r, 0), gl, sec)
            SON[(sym, s_, f_)] = d
        GL[sym] = {k: [round(100 * float((v == j).mean()), 1) for j in range(3)] for k, v in KR.items()}
        print(sym, len(ks), "test tamam", flush=True)
    anahtar = list(next(iter(SON.values())).keys())

    def satir(sym, s_, f_):
        return {"sym": sym, "ad": AD[s_], "filtre": FILTRE[f_], "sonuc": SON[(sym, s_, f_)]}
    out = {"sec_son": SEC_SON, "kurallar": anahtar, "gun_payi": GL, "listeler": {}, "sampiyon": {}}
    for ad, L in listeler.items():
        out["listeler"][ad] = [satir(r.sym, int(r.s), int(r.f)) | {"kaz": round(100 * float(r.kaz), 1), "r2": round(float(r.r2), 3), "n": int(r.n)} for r in L.itertuples()]
    # sampiyon gruplari: kural bazinda toplam, test toplami, iyilesen sayisi
    def grup(ks):
        top = {k: {"toplam": 0, "secim": 0, "test": 0, "iyilesen_test": 0, "n": 0} for k in anahtar}
        for key in ks:
            d = SON[key]; b = d["Rejimsiz|hepsi"]
            for k in anahtar:
                t = top[k]; t["toplam"] += d[k]["toplam"]; t["secim"] += d[k]["secim"]; t["test"] += d[k]["test"]; t["n"] += 1
                t["iyilesen_test"] += int(d[k]["test"] > b["test"])
        return top
    out["sampiyon"]["Yıldız tablosu"] = {"strateji": [satir(*k) for k in yil], "grup": grup(yil)}
    out["sampiyon"]["2,8 yıllık şampiyonlar"] = {"adet": len(sam), "grup": grup(sorted(sam))}
    bk = [(sy, s_, f_) for sy in AKTIF if sy in dos for (s_, f_) in bag]
    out["sampiyon"]["Hisseden bağımsız en iyiler (9 hisse toplamı)"] = {"adet": len(bag), "grup": grup(bk),
        "strateji": [{"ad": AD[s_], "filtre": FILTRE[f_], "sonuc": {k: {m: sum(SON[(sy, s_, f_)][k][m] for sy in AKTIF if (sy, s_, f_) in SON) for m in ("toplam", "secim", "test")} for k in anahtar}} for (s_, f_) in bag[:10]]}
    out["liste_grup"] = {ad: grup([(r.sym, int(r.s), int(r.f)) for r in L.itertuples()]) for ad, L in listeler.items()}
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", {k: len(v) for k, v in out["listeler"].items()}, len(SON), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:6])
