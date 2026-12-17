# -*- coding: utf-8 -*-
"""VWAP profilleri stratejileri iyilestiriyor mu?
Ornek: her sembolde 2024-25'te en iyi stratejiler (bull: her gun, bear: MA 30/20/3 ayi gunleri) + Bull/Bear canli listesi.
Her biri: kendi filtresi ve + VWAP kosullari (yon uyumu, uzaklik, egim, dunun VWAP'i). 2026 = gorulmemis test.
Kullanim: python bot/vwap_karsilastir.py --sembol MU --npz gelen --bb docs/veri/bullbear.json --gunluk docs/uzun/gunluk --cikti vw"""
import os, sys, json, glob, argparse
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tam_uzun as TU
from tam_uzun import FILTRE, strateji_listesi, gun_kalitesi, MIN_P0
from uzun_ma_opt import durum as ma_durum
from hy_karsilastir import kapilar
from tp_karsilastir import UZUN
import vwap as VW

T, V4, NY = TU.T, TU.V4, TU.NY
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
ADI = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
AD = {a: i for i, a in enumerate(ADI)}
SEC_SON = "2025-12"
UST = 30          # sembol x taraf basina 2024-25'in en iyileri
VAR = ["kendi", "+ yön uyumu", "+ VWAP'tan ≥0,5 ATR", "+ eğim ≥0,1 ATR", "+ dünün VWAP'ına ≤1 ATR", "+ uyum + eğim", "+ ≥0,5 ATR + eğim"]


def vwap_kapilari(D, M30):
    W = VW.vwap_seti(D, M30)
    c, vw, at = D.c, W["vw"], W["atr30"]
    with np.errstate(invalid="ignore", divide="ignore"):
        u = (c - vw) / at; e = W["e30"] / at; dd = (c - W["dun"]) / at
    uy = (c <= vw, c >= vw)
    uz = (u < 0.5, -u < 0.5)
    eg = (e < 0.1, -e < 0.1)
    du = (dd > 1, -dd > 1)
    return [None, uy, uz, eg, du, (uy[0] | eg[0], uy[1] | eg[1]), (uz[0] | eg[0], uz[1] | eg[1])]


def olc(r, sec):
    eq = np.cumsum(r); x = np.arange(len(r)); n = int((r != 0).sum())
    r2 = float(np.corrcoef(x, eq)[0, 1] ** 2 * np.sign(eq[-1])) if eq.std() > 0 else 0.0
    dd = float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min())
    return {"toplam": round(float(r.sum())), "secim": round(float(r[sec].sum())), "test": round(float(r[~sec].sum())),
            "islem_gunu": n, "kazanma": round(100 * float((r > 0).sum() / max(n, 1)), 1), "istikrar": round(r2, 3), "dusus": round(dd)}


def main():
    ap = argparse.ArgumentParser()
    for k in ("sembol", "npz", "bb", "gunluk"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--cikti", default="vw")
    a = ap.parse_args(); sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    TU.canli.anahtar()
    # --- npz: 2024-25 seciminin en iyileri
    f = glob.glob(os.path.join(a.npz, "**", f"{sym}_uzun.npz"), recursive=True)[0]
    z = np.load(f); gln = [str(x) for x in z["gunler"]]; R = z["R"]
    dj = json.load(open(os.path.join(a.gunluk, f"{sym}.json")))
    g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
    st_n = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gln).fillna(2).astype(int).values
    secn = np.array([x[:7] <= SEC_SON for x in gln])
    istek = {}
    for taraf, m in (("bull", np.ones(len(gln), bool)), ("bear", st_n == 1)):
        Rm = R[:, :, secn & m].astype(np.float32).sum(2) * 100          # [NS, 7] 2024-25 kar
        nn = (R[:, :, secn & m] != 0).sum(2)
        Rm[nn < 40] = -1e9
        for k in np.argsort(Rm.ravel())[::-1][:UST]:
            s, fi = divmod(int(k), R.shape[1])
            istek.setdefault((s, fi, taraf), {"kaynak": [], "npz_toplam": None})["kaynak"].append("2024-25 en iyi")
    for b in json.load(open(a.bb, encoding="utf-8")):
        if b["sembol"] == sym:
            istek.setdefault((AD[b["strateji"]], FILTRE.index(UZUN[b["filtre"]]), b["taraf"]), {"kaynak": [], "npz_toplam": None})["kaynak"].append(f"canlı #{b['no']}")
    for (s, fi, taraf), v in istek.items():
        r = R[s, fi, :].astype(np.float64) * 100
        if taraf == "bear":
            r = np.where(st_n == 1, r, 0)
        v["npz_toplam"] = round(float(r.sum()))
    del R
    print(sym, len(istek), "strateji", flush=True)
    # --- veri
    bas_tarih = date(2024, 2, 1)
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    bas = datetime.combine(bas_tarih, datetime.min.time(), timezone.utc) - timedelta(days=150)
    V4.AKTIF_SYM[0] = sym
    df = T.hisse_cek(sym, bas, bit); D = T.Dakika(df)
    bugun = pd.Timestamp.now(tz=NY).date()
    agun = [x for x in sorted(D.gun_no) if bas_tarih <= x < bugun]
    gun0, ngun = D.gun_no[agun[0]], len(agun)
    ops = V4.opsiyon_gunleri(sym, D, agun)
    kal = gun_kalitesi(ops, agun, D)
    gecerli = np.array([kal[x][0] for x in agun])
    M30 = T.Mumlar(D, 30)
    taban, hy = kapilar(D, M30, gun0)
    VK = vwap_kapilari(D, M30)
    gl = [str(x) for x in agun]
    sec = np.array([x[:7] <= SEC_SON for x in gl])
    ayi = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values == 1
    out = []
    for tf in sorted({S[s][0] for (s, _, _) in istek}):
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30); C = T.Cizgiler(M, A)
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        for (s, fi, taraf), bilgi in istek.items():
            if S[s][0] != tf:
                continue
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, S[s][1], S[s][2])
            tL, tS = taban[fi]
            if fi in (5, 6):
                tL, tS = tL | hy, tS | hy
            sonuc, seri = {}, {}
            for vi, ad in enumerate(VAR):
                kL, kS = (tL, tS) if VK[vi] is None else (tL | VK[vi][0], tS | VK[vi][1])
                kap = None if not (kL.any() or kS.any()) else (kL[A.e], kS[A.e])
                X = V4.degerlendir4(V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap), D, ops, gun0, ngun)
                r = np.zeros(ngun)
                if X is not None:
                    gg = np.flatnonzero(X["gecerli"]); d = (X["gun"][gg] - gun0).astype(int)
                    m = (d >= 0) & (d < ngun); gg, d = gg[m], d[m]
                    iyi = gecerli[d]; gg, d = gg[iyi], d[iyi]
                    net, p0 = X["net"][gg], X["p0"][gg]
                    rr = np.where(p0 >= MIN_P0, net / (np.maximum(p0, MIN_P0) * 100), 0.0) * 100
                    np.add.at(r, d, rr)
                if taraf == "bear":
                    r = np.where(ayi, r, 0)
                sonuc[ad] = olc(r, sec)
                if any(k.startswith("canlı") for k in bilgi["kaynak"]):
                    seri[ad] = [round(float(v), 1) for v in r]
            out.append({"sym": sym, "taraf": taraf, "ad": ADI[s], "filtre": FILTRE[fi], "kaynak": bilgi["kaynak"],
                        "npz_toplam": bilgi["npz_toplam"], "sonuc": sonuc, **({"seri": seri} if seri else {})})
            print(" ", taraf, ADI[s], FILTRE[fi], "npz", bilgi["npz_toplam"], "kendi", sonuc["kendi"]["toplam"],
                  "| uyum", sonuc[VAR[1]]["toplam"], "| 0,5ATR", sonuc[VAR[2]]["toplam"], "| egim", sonuc[VAR[3]]["toplam"], flush=True)
    json.dump({"sym": sym, "gunler": gl, "varyant": VAR, "sec_son": SEC_SON, "stratejiler": out},
              open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
