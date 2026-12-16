# -*- coding: utf-8 -*-
"""Bull listesindeki stratejiler: kendi filtresi ile ve + HY (dusuk hacim / testere varken girme) ile.
Kullanim: python bot/hy_karsilastir.py --sembol COIN --liste docs/uzun/ma_liste.json --yatay docs/uzun/yatay --etiket docs/uzun/etiket.json --cikti hy"""
import os, sys, json, argparse
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tam_uzun as TU
from tam_uzun import FILTRE, strateji_listesi, gun_kalitesi, MIN_P0, dusuk_hacim
import vwap as VW

T, V4, NY = TU.T, TU.V4, TU.NY
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = {f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk": i for i, (tf, y, cfg) in enumerate(S)}
SEC_SON = "2025-12"


def kapilar(D, M30, gun0):
    W = VW.vwap_seti(D, M30)
    z = np.where(W["sig"] > 0, (D.c - W["vw"]) / np.where(W["sig"] > 0, W["sig"], 1), np.nan)
    gec = D.dk >= VW.SAAT_ESIK
    darL, darS = (z >= 0.5) & (z < 1), (-z >= 0.5) & (-z < 1)
    genL, genS = (z >= 0) & (z < 1), (-z >= 0) & (-z < 1)
    R = V4.rejim_hesapla(D, M30, gun0)
    K = V4.dakika_kapilari(D, M30, R)
    hy = dusuk_hacim(D) | K["Testere (3 oy)"]
    yok = np.zeros(len(D.c), bool)
    taban = [(yok, yok), (gec, gec), (darL, darS), (gec | darL, gec | darS), (gec | genL, gec | genS), (yok, yok), (gec | darL, gec | darS)]
    return taban, hy


def olc(r, gl, test_m, isaret):
    sec = np.array([x[:7] <= SEC_SON for x in gl])
    eq = np.cumsum(r); x = np.arange(len(r))
    r2 = float(np.corrcoef(x, eq)[0, 1] ** 2 * np.sign(eq[-1])) if eq.std() > 0 else 0.0
    dd = float((eq - np.maximum.accumulate(np.maximum(eq, 0))).min())
    n = int((r != 0).sum())
    def kat(m):
        t = r[m]; k = int((t != 0).sum())
        return {"kar": round(float(t.sum())), "islem_gunu": k, "gun_basi": round(float(t.sum() / max(k, 1)), 1)}
    return {"toplam": round(float(r.sum())), "secim": round(float(r[sec].sum())), "test": round(float(r[~sec].sum())), "islem_gunu": n,
            "kazanma": round(100 * float((r > 0).sum() / max(n, 1)), 1), "istikrar": round(r2, 3), "dusus": round(dd),
            "testere": kat(test_m), "isaret": kat(isaret)}


def main():
    ap = argparse.ArgumentParser()
    for k in ("sembol", "liste", "yatay", "etiket"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--cikti", default="hy")
    a = ap.parse_args(); sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    TU.canli.anahtar()
    L = json.load(open(a.liste))["liste"]["Her gün (MA öncesi)"]
    istek = {}
    for ln, rows in L.items():
        if ln.startswith("_"):
            continue
        for r in rows:
            if r["sym"] == sym:
                istek.setdefault((AD[r["ad"]], FILTRE.index(r["filtre"])), []).append(ln)
    print(sym, len(istek), "strateji", flush=True)
    bas_tarih = date(2024, 2, 1)
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    bas = datetime.combine(bas_tarih, datetime.min.time(), timezone.utc) - timedelta(days=150)
    V4.AKTIF_SYM[0] = sym
    df = T.hisse_cek(sym, bas, bit); D = T.Dakika(df)
    bugun = pd.Timestamp.now(tz=NY).date()
    agun = [g for g in sorted(D.gun_no) if bas_tarih <= g < bugun]
    gun0, ngun = D.gun_no[agun[0]], len(agun)
    ops = V4.opsiyon_gunleri(sym, D, agun)
    kal = gun_kalitesi(ops, agun, D)
    gecerli = np.array([kal[g][0] for g in agun])
    M30 = T.Mumlar(D, 30)
    taban, hy = kapilar(D, M30, gun0)
    gl = [str(g) for g in agun]
    y = json.load(open(os.path.join(a.yatay, f"{sym}.json"))); Y = pd.DataFrame(y["gun"], columns=y["kolon"]).set_index("tarih").reindex(gl)
    test_m = Y.testere3.fillna(0).values >= 0.5
    E = json.load(open(a.etiket)); isaret = np.zeros(len(gl), bool)
    for x0, x1 in E.get(sym, []):
        isaret |= np.array([x0 <= x <= x1 for x in gl])
    out = []
    for tf in sorted({S[s][0] for (s, f) in istek}):
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30); C = T.Cizgiler(M, A)
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        for (s, fi), listeler in istek.items():
            if S[s][0] != tf:
                continue
            y_, cfg = S[s][1], S[s][2]
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, y_, cfg)
            tL, tS = taban[fi]
            sonuc = {}
            for ad, (kL, kS) in (("kendi", (tL, tS)), ("HY eklenmiş", (tL | hy, tS | hy))):
                if ad == "kendi" and fi in (5, 6):
                    kL, kS = tL | hy, tS | hy                          # zaten HY'li filtreler
                kap = None if not (kL.any() or kS.any()) else (kL[A.e], kS[A.e])
                X = V4.degerlendir4(V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap), D, ops, gun0, ngun)
                r = np.zeros(ngun)
                if X is not None:
                    g = np.flatnonzero(X["gecerli"]); d = (X["gun"][g] - gun0).astype(int)
                    m = (d >= 0) & (d < ngun); g, d = g[m], d[m]
                    iyi = gecerli[d]; g, d = g[iyi], d[iyi]
                    net, p0 = X["net"][g], X["p0"][g]
                    rr = np.where(p0 >= MIN_P0, net / (np.maximum(p0, MIN_P0) * 100), 0.0) * 100
                    np.add.at(r, d, rr)
                sonuc[ad] = olc(r, gl, test_m, isaret)
            out.append({"sym": sym, "ad": [k for k, v in AD.items() if v == s][0], "filtre": FILTRE[fi], "listeler": listeler,
                        "zaten_hy": fi in (5, 6), "sonuc": sonuc})
            print(" ", out[-1]["ad"], FILTRE[fi], sonuc["kendi"]["toplam"], "->", sonuc["HY eklenmiş"]["toplam"], flush=True)
    json.dump(out, open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
