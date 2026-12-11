# -*- coding: utf-8 -*-
"""Aktif hisselerde AYLIK seri analizi: art arda karli ay yapan stratejiler ile art arda zarar eden
stratejiler arasindaki fark + gunluk grafik durumu (botu ac/kapat icin) + seri kaliciligi.
Kullanim: python bot/uzun_seri.py NPZ_KLASOR YATAY_KLASOR CIKTI.json SEMBOLLER(virgullu)"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tunel_v3 as T
from tam_uzun import FILTRE, strateji_listesi

MIN_N = 100
SERI = 5            # "seri" esigi (ay)
GUN_FI = [0, 3]      # gunluk kapi analizinde bakilan filtreler
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi(); NS = len(S)
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
P_TF = np.array([tf for (tf, y, c) in S], np.float32)
P_Y = np.array([y for (tf, y, c) in S])
P_HIZ = np.array([c[0] for (tf, y, c) in S], np.float32)                      # hizli RSI / ilk periyot
P_YAV = np.array([c[2] if y in ("m1", "m3") else c[0] for (tf, y, c) in S], np.float32)   # en yavas periyot
P_ADAY = np.array([c[1] if y == "m2" else np.nan for (tf, y, c) in S], np.float32)
P_ONAY = np.array([c[3] if y == "m2" else np.nan for (tf, y, c) in S], np.float32)


# ---------------- gunluk grafik ozellikleri ----------------
def gunluk_ozellik(yj):
    d = json.load(open(yj))
    g = pd.DataFrame(d["gun"], columns=d["kolon"]).set_index("tarih")
    o, h, l, c = g.o.values, g.h.values, g.l.values, g.c.values
    pc = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.c_[h - l, np.abs(h - pc), np.abs(l - pc)], 1)
    atr = pd.Series(tr).ewm(alpha=1 / 14, adjust=False).mean().values
    atr60 = pd.Series(atr).rolling(60, min_periods=30).mean().values
    dc = np.r_[np.nan, np.diff(c)]
    up = pd.Series(np.clip(dc, 0, None)).ewm(alpha=1 / 14, adjust=False).mean().values
    dn = pd.Series(np.clip(-dc, 0, None)).ewm(alpha=1 / 14, adjust=False).mean().values
    rsi = 100 - 100 / (1 + up / np.maximum(dn, 1e-12))
    sma20 = pd.Series(c).rolling(20).mean().values
    sma50 = pd.Series(c).rolling(50).mean().values
    def er(n):
        net = np.abs(c - pd.Series(c).shift(n).values)
        yol = pd.Series(np.abs(dc)).rolling(n).sum().values
        return net / np.maximum(yol, 1e-12)
    rng = (h - l) / c
    rng20 = pd.Series(rng).rolling(20).mean().values
    F = pd.DataFrame({
        "rsi14": rsi, "sma20_atr": (c - sma20) / atr, "sma50_ustu": (c > sma50).astype(float),
        "er10": er(10), "er20": er(20), "atr_oran": atr / atr60,
        "ret20_atr": (c - pd.Series(c).shift(20).values) / atr,
        "aralik_oran": rng / rng20, "oc_atr": np.abs(c - o) / atr}, index=g.index)
    F[np.isnan(sma50)] = np.nan
    F.loc[F.index[:60]] = np.nan
    # dun kapanisinda bilinenler -> bugune kaydir; gap bugun acilista bilinir
    Fd = F.shift(1)
    Fd["gap_atr"] = (o - pc) / np.r_[np.nan, atr[:-1]]
    Fd["gap_mutlak"] = np.abs(Fd["gap_atr"])
    return g, Fd


OZ_AD = {"rsi14": "Günlük RSI 14 (dün kapanış)", "sma20_atr": "Fiyat − 20G ort. (ATR cinsinden)", "sma50_ustu": "Fiyat 50G ortalamanın üstünde mi",
         "er10": "Trend verimi 10 gün (0=testere, 1=düz trend)", "er20": "Trend verimi 20 gün", "atr_oran": "Oynaklık: ATR14 / son 60 gün ort.",
         "ret20_atr": "20 günlük getiri (ATR cinsinden)", "aralik_oran": "Dünkü mum boyu / 20G ort.", "oc_atr": "Dünkü gövde (ATR cinsinden)",
         "gap_atr": "Açılış boşluğu (ATR, yönlü)", "gap_mutlak": "Açılış boşluğu (ATR, mutlak)"}


def temiz(o):
    if isinstance(o, dict):
        return {str(k): temiz(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [temiz(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else float(o)
    return o


def cliff(a, b):
    a = a[np.isfinite(a)]; b = b[np.isfinite(b)]
    if len(a) < 5 or len(b) < 5:
        return None
    r = pd.Series(np.r_[a, b]).rank().values
    U = r[:len(a)].sum() - len(a) * (len(a) + 1) / 2
    return round(float(2 * U / (len(a) * len(b)) - 1), 3)


def seri_hesap(pos, neg):
    nm = pos.shape[1]
    ws = np.zeros(pos.shape[0], np.int16); ls = np.zeros_like(ws); cw = np.zeros_like(ws); cl = np.zeros_like(ws)
    for m in range(nm):
        cw = np.where(pos[:, m], cw + 1, 0); cl = np.where(neg[:, m], cl + 1, 0)
        ws = np.maximum(ws, cw); ls = np.maximum(ls, cl)
    return ws, ls


def kosullu(X, sayac):
    """X: strateji x ay. Ardisik k ay arti (veya eksi) sonrasi gelecek ayin arti olma orani."""
    pos, neg = X > 0, X < 0
    nm = X.shape[1]
    rp = np.zeros(X.shape[0], np.int16); rn = np.zeros_like(rp)
    for m in range(nm - 1):
        rp = np.where(pos[:, m], rp + 1, 0); rn = np.where(neg[:, m], rn + 1, 0)
        nx = X[:, m + 1]; ok = nx != 0
        for tip, run in (("arti", rp), ("eksi", rn)):
            for k in range(1, 7):
                msk = ok & ((run == k) if k < 6 else (run >= 6))
                if msk.any():
                    s = sayac[tip][k - 1]
                    s[0] += int(msk.sum()); s[1] += int((nx[msk] > 0).sum()); s[2] += float(nx[msk].sum())
        s = sayac["taban"]; s[0] += int(ok.sum()); s[1] += int((nx[ok] > 0).sum()); s[2] += float(nx[ok].sum())


def bos_sayac():
    return {"arti": [[0, 0, 0.0] for _ in range(6)], "eksi": [[0, 0, 0.0] for _ in range(6)], "taban": [0, 0, 0.0]}


def sayac_ciz(s):
    f = lambda v: {"n": v[0], "sonraki_karli": round(100 * v[1] / max(v[0], 1), 1), "sonraki_ort": round(100 * v[2] / max(v[0], 1), 1)}
    return {"taban": f(s["taban"]), "arti": [f(v) for v in s["arti"]], "eksi": [f(v) for v in s["eksi"]]}


def main(klasor, yatay, cikti, semboller):
    semboller = semboller.split(",")
    rng = np.random.default_rng(7)
    rec = []                          # strateji kayitlari (sembol x strateji x filtre)
    ay_kayit = []                     # sembol-ay havuz kayitlari
    gun_kayit = {fi: [] for fi in GUN_FI}
    say_ham, say_fark = bos_sayac(), bos_sayac()
    oos = []
    null = {"ws": 0, "ls": 0, "ws_k": 0, "ls_k": 0, "n": 0}
    ornek = []
    for sym in semboller:
        f = glob.glob(os.path.join(klasor, "**", f"{sym}_uzun.npz"), recursive=True)
        yj = os.path.join(yatay, f"{sym}.json")
        if not f or not os.path.exists(yj):
            print(sym, "yok"); continue
        z = np.load(f[0]); K = {str(k): i for i, k in enumerate(z["kol"])}; M = z["M"]; RT = z["R"]
        gl = [str(g) for g in z["gunler"]]
        g, Fd = gunluk_ozellik(yj)
        Fg = Fd.reindex(gl)
        ay = np.array([x[:7] for x in gl]); aylar = sorted(set(ay)); nm = len(aylar)
        aix = np.array([aylar.index(a) for a in ay])
        h = nm // 2
        # ay ozellikleri (eszamanli: ayin kendisi; onceden: ay basinda bilinen)
        gg = g.reindex(gl)
        ay_oz = []
        for a in aylar:
            m = ay == a; cc = gg.c.values[m]; oo = gg.o.values[m]
            yol = np.abs(np.diff(np.r_[oo[0], cc])).sum()
            ilk = np.flatnonzero(m)[0]
            ay_oz.append({"ay": a, "getiri": (cc[-1] / oo[0] - 1) * 100, "verim": abs(cc[-1] - oo[0]) / max(yol, 1e-12),
                          "aralik": float(np.mean((gg.h.values[m] - gg.l.values[m]) / cc) * 100),
                          "trend_gun": float(np.mean(np.abs(cc / oo - 1) >= 0.015)),
                          "once_er20": Fg.er20.values[ilk], "once_rsi": Fg.rsi14.values[ilk], "once_atr": Fg.atr_oran.values[ilk],
                          "once_ret20": Fg.ret20_atr.values[ilk], "once_sma50": Fg.sma50_ustu.values[ilk]})
        ver = np.array([o["verim"] for o in ay_oz]); mgt = np.array([o["getiri"] for o in ay_oz])
        for fi in range(len(FILTRE)):
            ok = np.flatnonzero(M[:, fi, K["n"]] >= MIN_N)
            if not len(ok):
                continue
            R = RT[ok, fi, :].astype(np.float32)
            MR = np.zeros((len(ok), nm), np.float32)
            for j in range(nm):
                MR[:, j] = R[:, aix == j].sum(-1)
            pos, neg = MR > 0, MR < 0
            ws, ls = seri_hesap(pos, neg)
            top = MR.sum(-1)
            # sans (ay sirasi karistirilirsa) karsilastirmasi
            Xs = rng.permuted(MR, axis=1)
            ws0, ls0 = seri_hesap(Xs > 0, Xs < 0)
            null["n"] += len(ok); null["ws"] += int((ws >= SERI).sum()); null["ls"] += int((ls >= SERI).sum())
            null["ws_k"] += int((ws0 >= SERI).sum()); null["ls_k"] += int((ls0 >= SERI).sum())
            # sembol-ay havuz medyani -> stratejiye ozgu fark
            havuz_med = np.median(MR, 0)
            kosullu(MR, say_ham); kosullu(MR - havuz_med[None, :], say_fark)
            # strateji - ay rejimi korelasyonu
            def kor(v):
                vv = (v - v.mean()) / max(v.std(), 1e-12)
                Xc = MR - MR.mean(1, keepdims=True); sd = Xc.std(1)
                return np.where(sd > 0, (Xc * vv[None, :]).mean(1) / np.maximum(sd, 1e-12), np.nan)
            k_ver, k_mut, k_yon, k_hav = kor(ver), kor(np.abs(mgt)), kor(mgt), kor(havuz_med)
            # orneklem bolme: ilk yari seri -> ikinci yari sonuc
            ws1, ls1 = seri_hesap(pos[:, :h], neg[:, :h]); t1 = MR[:, :h].sum(-1); t2 = MR[:, h:].sum(-1)
            ws2, ls2 = seri_hesap(pos[:, h:], neg[:, h:])
            oos.append({"sym": sym, "fi": fi, "ws1": ws1, "ls1": ls1, "t1": t1, "t2": t2, "ws2": ws2, "kp2": pos[:, h:].mean(1)})
            rec.append({"sym": np.full(len(ok), sym), "s": ok, "fi": np.full(len(ok), fi), "ws": ws, "ls": ls, "top": top,
                        "kp": pos.mean(1), "nm": np.full(len(ok), nm),
                        "kaz": M[ok, fi, K["kaz"]], "rr": M[ok, fi, K["rr"]], "hold": M[ok, fi, K["hold"]], "giris": M[ok, fi, K["giris"]],
                        "prim": M[ok, fi, K["prim"]], "ay_islem": M[ok, fi, K["n"]] / nm, "dd": M[ok, fi, K["dd"]] * 100,
                        "top2_pay": np.where(top > 0, M[ok, fi, K["top2"]] / np.maximum(top, 1e-9), np.nan),
                        "kor_verim": k_ver, "kor_mutlak": k_mut, "kor_yon": k_yon, "kor_havuz": k_hav,
                        "en_iyi_ay": MR.max(1) * 100, "en_kotu_ay": MR.min(1) * 100,
                        "ilk_yari": t1 * 100, "ikinci_yari": t2 * 100})
            # sembol-ay havuz
            if fi in (0, 3):
                for j, o in enumerate(ay_oz):
                    tr = MR[:, j] != 0
                    ay_kayit.append({**o, "sym": sym, "fi": fi, "karli_pay": float(np.mean(MR[tr, j] > 0)) if tr.any() else np.nan,
                                     "medyan": float(np.median(MR[tr, j]) * 100) if tr.any() else np.nan})
            # gunluk kapi: her gun icin havuz ortalamasi ve A grubu ortalamasi
            if fi in GUN_FI:
                A = (ws >= SERI) & (ls <= 2) & (top > 0)
                Bm = (ls >= SERI) & (ws <= 2) & (top < 0)
                trd = R != 0
                ntr = trd.sum(0)
                gun_kayit[fi].append(pd.DataFrame({
                    "sym": sym, "tarih": gl,
                    "hepsi": np.where(ntr > 0, R.sum(0) / np.maximum(ntr, 1) * 100, np.nan),
                    "karli_pay": np.where(ntr > 0, (R > 0).sum(0) / np.maximum(ntr, 1), np.nan),
                    "A": np.where(trd[A].sum(0) > 0, R[A].sum(0) / np.maximum(trd[A].sum(0), 1) * 100, np.nan) if A.any() else np.nan,
                    "B": np.where(trd[Bm].sum(0) > 0, R[Bm].sum(0) / np.maximum(trd[Bm].sum(0), 1) * 100, np.nan) if Bm.any() else np.nan,
                    **{k: Fg[k].values for k in OZ_AD}}))
            # ornek en iyi seriler
            if fi in (0, 3, 6):
                for j in np.argsort(-(ws.astype(np.float32) * 1000 + top))[:5]:
                    ornek.append({"sym": sym, "f": fi, "ad": AD[ok[j]], "ws": int(ws[j]), "ls": int(ls[j]), "nm": nm, "top": round(float(top[j]) * 100),
                                  "ilk": round(float(t1[j]) * 100), "ikinci": round(float(t2[j]) * 100),
                                  "aylar": [round(float(v) * 100) for v in MR[j]]})
            del R, MR
        del RT
        print(sym, "tamam", flush=True)

    # ---------- birlestir ----------
    D = {k: np.concatenate([r[k] for r in rec]) for k in rec[0]}
    s = D["s"]
    D["tf"] = P_TF[s]; D["yontem"] = P_Y[s]; D["hiz"] = P_HIZ[s]; D["yavas"] = P_YAV[s]; D["aday"] = P_ADAY[s]; D["onay"] = P_ONAY[s]
    A = (D["ws"] >= SERI) & (D["ls"] <= 2) & (D["top"] > 0)
    B = (D["ls"] >= SERI) & (D["ws"] <= 2) & (D["top"] < 0)
    out = {"semboller": semboller, "filtreler": FILTRE, "seri_esik": SERI, "min_n": MIN_N,
           "grup": {"toplam": int(len(s)), "A": int(A.sum()), "B": int(B.sum())},
           "sans": {"ws_gercek": round(100 * null["ws"] / null["n"], 1), "ws_karisik": round(100 * null["ws_k"] / null["n"], 1),
                    "ls_gercek": round(100 * null["ls"] / null["n"], 1), "ls_karisik": round(100 * null["ls_k"] / null["n"], 1)}}
    # seri dagilimi
    out["ws_dagilim"] = {str(k): int((D["ws"] == k).sum()) for k in range(0, int(D["ws"].max()) + 1)}
    out["ls_dagilim"] = {str(k): int((D["ls"] == k).sum()) for k in range(0, int(D["ls"].max()) + 1)}
    # sayisal farklar
    say = ["kaz", "rr", "hold", "giris", "prim", "ay_islem", "dd", "top2_pay", "en_iyi_ay", "en_kotu_ay", "kp",
           "kor_verim", "kor_mutlak", "kor_yon", "kor_havuz", "tf", "hiz", "yavas", "aday", "onay"]
    fark = []
    for k in say:
        a, b, t = D[k][A].astype(np.float64), D[k][B].astype(np.float64), D[k].astype(np.float64)
        fark.append({"oz": k, "A": round(float(np.nanmedian(a)), 3) if A.any() else None, "B": round(float(np.nanmedian(b)), 3) if B.any() else None,
                     "hepsi": round(float(np.nanmedian(t)), 3), "delta": cliff(a, b)})
    out["sayisal"] = fark
    # kategorik paylar
    def kat(arr, ad):
        L = []
        for v in sorted(set(arr.tolist()), key=lambda x: str(x)):
            m = arr == v
            L.append({"deger": str(v), "hepsi": round(100 * float(m.mean()), 1), "A": round(100 * float(m[A].mean()), 1) if A.any() else None,
                      "B": round(100 * float(m[B].mean()), 1) if B.any() else None,
                      "A_orani": round(100 * float(A[m].mean()), 2), "B_orani": round(100 * float(B[m].mean()), 2), "n": int(m.sum())})
        return L
    out["kategori"] = {"sembol": kat(D["sym"], "sembol"), "yontem": kat(D["yontem"], "yontem"), "tf": kat(D["tf"].astype(int), "tf"),
                       "filtre": kat(D["fi"], "filtre")}
    # seri kaliciligi
    out["kalicilik_ham"] = sayac_ciz(say_ham); out["kalicilik_fark"] = sayac_ciz(say_fark)
    # orneklem bolme
    O = {k: np.concatenate([o[k] for o in oos]) for k in ("ws1", "ls1", "t1", "t2", "ws2", "kp2")}
    A1 = (O["ws1"] >= 3) & (O["ls1"] <= 1) & (O["t1"] > 0)
    B1 = (O["ls1"] >= 3) & (O["ws1"] <= 1) & (O["t1"] < 0)
    top50 = O["t1"] >= np.quantile(O["t1"], 0.99)
    def ozet2(m):
        return {"n": int(m.sum()), "ikinci_medyan": round(float(np.median(O["t2"][m])) * 100) if m.any() else None,
                "ikinci_karli": round(100 * float(np.mean(O["t2"][m] > 0)), 1) if m.any() else None,
                "ikinci_ws_med": float(np.median(O["ws2"][m])) if m.any() else None,
                "ikinci_karli_ay": round(100 * float(np.mean(O["kp2"][m])), 1) if m.any() else None}
    out["orneklem"] = {"hepsi": ozet2(np.ones_like(A1)), "A_ilk": ozet2(A1), "B_ilk": ozet2(B1), "ilk_en_iyi_yuzde1": ozet2(top50)}
    # ay rejimi: hangi aylarda havuz kazandi
    AY = pd.DataFrame(ay_kayit)
    rj = {}
    for fi in (0, 3):
        a = AY[AY.fi == fi].dropna(subset=["karli_pay"])
        r = {}
        for k in ("getiri", "verim", "aralik", "trend_gun", "once_er20", "once_rsi", "once_atr", "once_ret20", "once_sma50"):
            x = a[[k, "karli_pay", "sym"]].dropna()
            # sembol etkisini cikar: sembol icinde sira
            xr = x.groupby("sym")[[k, "karli_pay"]].rank(pct=True)
            r[k] = {"spearman": round(float(x[k].rank().corr(x["karli_pay"].rank())), 3),
                    "sembol_ici": round(float(xr[k].corr(xr["karli_pay"])), 3)}
        a = a.copy(); a["abs_getiri"] = a.getiri.abs()
        x = a[["abs_getiri", "karli_pay", "sym"]]; xr = x.groupby("sym")[["abs_getiri", "karli_pay"]].rank(pct=True)
        r["abs_getiri"] = {"spearman": round(float(x.abs_getiri.rank().corr(x.karli_pay.rank())), 3), "sembol_ici": round(float(xr.abs_getiri.corr(xr.karli_pay)), 3)}
        # verim beslemeleri
        a["verim_d"] = pd.qcut(a.verim, 4, labels=False)
        r["verim_dilim"] = [{"dilim": int(q), "verim_ort": round(float(b.verim.mean()), 2), "karli_pay": round(100 * float(b.karli_pay.mean()), 1),
                             "medyan": round(float(b.medyan.median())), "n": int(len(b))} for q, b in a.groupby("verim_d")]
        a["abs_d"] = pd.qcut(a.abs_getiri, 4, labels=False)
        r["hareket_dilim"] = [{"dilim": int(q), "abs_getiri": round(float(b.abs_getiri.mean()), 1), "karli_pay": round(100 * float(b.karli_pay.mean()), 1),
                               "medyan": round(float(b.medyan.median())), "n": int(len(b))} for q, b in a.groupby("abs_d")]
        rj[str(fi)] = r
    out["ay_rejim"] = rj
    out["aylar_tablo"] = AY[AY.fi == 0][["sym", "ay", "getiri", "verim", "karli_pay", "medyan"]].round(3).to_dict("records")
    # gunluk kapi (botu ac/kapat)
    gk = {}
    for fi in GUN_FI:
        G = pd.concat(gun_kayit[fi]).dropna(subset=["hepsi"])
        tab = {}
        for k in OZ_AD:
            x = G.dropna(subset=[k])
            if k == "sma50_ustu":
                q = x[k].astype(int)
            else:
                q = pd.qcut(x[k], 5, labels=False, duplicates="drop")
            rows = []
            for v, b in x.groupby(q):
                rows.append({"dilim": int(v), "aralik": [round(float(b[k].min()), 2), round(float(b[k].max()), 2)], "gun": int(len(b)),
                             "hepsi": round(float(b.hepsi.mean()), 2), "karli_pay": round(100 * float(b.karli_pay.mean()), 1),
                             "A": round(float(b.A.mean()), 2) if b.A.notna().any() else None, "B": round(float(b.B.mean()), 2) if b.B.notna().any() else None})
            tab[k] = {"ad": OZ_AD[k], "dilim": rows}
        gk[str(fi)] = {"gun": int(len(G)), "ort": round(float(G.hepsi.mean()), 2), "A_ort": round(float(G.A.mean()), 2), "B_ort": round(float(G.B.mean()), 2), "tablo": tab}
    out["gunluk_kapi"] = gk
    out["ornek"] = sorted(ornek, key=lambda r: (-r["ws"], -r["top"]))[:40]
    # A grubundan en iyi ornekler (her filtre birlikte)
    ia = np.flatnonzero(A)
    out["A_liste"] = [{"sym": str(D["sym"][i]), "f": int(D["fi"][i]), "ad": AD[int(D["s"][i])], "ws": int(D["ws"][i]), "ls": int(D["ls"][i]),
                       "top": round(float(D["top"][i]) * 100), "kp": round(100 * float(D["kp"][i])), "ilk": round(float(D["ilk_yari"][i])),
                       "ikinci": round(float(D["ikinci_yari"][i]))} for i in ia[np.argsort(-D["top"][ia])][:60]]
    json.dump(temiz(out), open(cikti, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("bitti", out["grup"])


if __name__ == "__main__":
    main(*sys.argv[1:5])
