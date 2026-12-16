# -*- coding: utf-8 -*-
"""Bull/Bear canli listesindeki stratejiler x tum cikis kurallari (kar al %X, X gorunce stop Y, iz suren, zarar stop...).
Bull her gun, bear sadece MA 30/20/3 ayi gunleri. Getiri: islem basina 100 $ (prim normalize), gercek dakikalik opsiyon primi.
Kullanim: python bot/tp_karsilastir.py --sembol MU --bb docs/veri/bullbear.json --gunluk docs/uzun/gunluk --cikti tp"""
import os, sys, json, argparse
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tam_uzun as TU
from tam_uzun import FILTRE, strateji_listesi, gun_kalitesi, MIN_P0
from uzun_ma_opt import durum as ma_durum
from hy_karsilastir import kapilar
import vwap as VW

T, V4, NY = TU.T, TU.V4, TU.NY
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = {f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk": i for i, (tf, y, cfg) in enumerate(S)}
SEC_SON = "2025-12"
CIK = V4.CIKIS + [VW.VWAP_CIKIS] + VW.STOP_CIKIS
UZUN = {"Yok": "Yok", "14:00'ten sonra girme": "14:00 sonrası girme",
        "VWAP 0,5–1σ arasında girme (dar ölü bölge, saat sınırı yok)": "VWAP 0,5–1σ'da girme",
        "14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge)": "14:00 + VWAP 0,5–1σ",
        "14:00 sonrası + VWAP'a yapışık girme (ikisi)": "14:00 + VWAP 0–1σ",
        "Düşük hacim / testere (HY)": "Düşük hacim + aşırı yatay kapalı",
        "14:00 + VWAP 0,5–1σ + HY": "14:00 + VWAP 0,5–1σ + düşük hacim/yatay kapalı"}


def olc(R, sec):
    """R: [NC, ngun] -> her cikis icin olculer."""
    eq = np.cumsum(R, 1); x = np.arange(R.shape[1]); xc = x - x.mean()
    ec = eq - eq.mean(1, keepdims=True); sd = np.sqrt((ec ** 2).mean(1)) * xc.std()
    kor = np.where(sd > 0, (ec * xc).mean(1) / np.maximum(sd, 1e-12), 0)
    n = (R != 0).sum(1)
    dd = (eq - np.maximum.accumulate(np.maximum(eq, 0), 1)).min(1)
    eniyi = R.max(1)
    rnd = lambda a, k=0: [round(float(v), k) for v in a]
    return {"toplam": rnd(R.sum(1)), "secim": rnd(R[:, sec].sum(1)), "test": rnd(R[:, ~sec].sum(1)),
            "kazanma": rnd(100 * (R > 0).sum(1) / np.maximum(n, 1), 1), "istikrar": rnd(kor ** 2 * np.sign(R.sum(1)), 3),
            "dusus": rnd(dd), "zirveden": rnd(eq[:, -1] - eq.max(1)), "en_iyi_gun": rnd(eniyi), "islem_gunu": [int(v) for v in n]}


def main():
    ap = argparse.ArgumentParser()
    for k in ("sembol", "bb", "gunluk"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--cikti", default="tp")
    a = ap.parse_args(); sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    TU.canli.anahtar()
    BB = [b for b in json.load(open(a.bb, encoding="utf-8")) if b["sembol"] == sym]
    istek = {}
    for b in BB:
        istek.setdefault((AD[b["strateji"]], FILTRE.index(UZUN[b["filtre"]]), b["taraf"]), []).append(b["no"])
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
    W = VW.vwap_seti(D, M30)
    gl = [str(g) for g in agun]
    sec = np.array([x[:7] <= SEC_SON for x in gl])
    dj = json.load(open(os.path.join(a.gunluk, f"{sym}.json")))
    g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
    ayi = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values == 1
    out = []
    for tf in sorted({S[s][0] for (s, f, _) in istek}):
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30); C = T.Cizgiler(M, A)
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        for (s, fi, taraf), nolar in istek.items():
            if S[s][0] != tf:
                continue
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, S[s][1], S[s][2])
            kL, kS = taban[fi]
            if fi in (5, 6):
                kL, kS = kL | hy, kS | hy
            kap = None if not (kL.any() or kS.any()) else (kL[A.e], kS[A.e])
            X = V4.degerlendir4(V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap), D, ops, gun0, ngun)
            R = np.zeros((len(CIK), ngun))
            if X is not None:
                for k in np.flatnonzero(X["gecerli"]):
                    d = int(X["gun"][k] - gun0)
                    if d < 0 or d >= ngun or not gecerli[d] or (taraf == "bear" and not ayi[d]):
                        continue
                    p0 = float(X["p0"][k])
                    if p0 < MIN_P0:
                        continue
                    vek, yol = V4.cikis_matrisi(X, k, D, A, ops)
                    gdk = int(X["gdk"][k])
                    vwc = VW.cikis(W, D, np.arange(gdk, gdk + (len(yol) if yol is not None else 0)), yol, int(X["yon"][k]),
                                   p0, float(X["net"][k]), V4.net_v)
                    v = np.r_[vek, vwc, VW.stoplar(yol, p0, float(X["net"][k]), V4.net_v)]
                    R[:, d] += v / (p0 * 100) * 100
            m = olc(R, sec)
            b = next(b for b in BB if b["no"] == nolar[0])
            out.append({"nolar": nolar, "taraf": taraf, "sym": sym, "strateji": b["strateji"], "filtre": b["filtre"], **m})
            print(" ", taraf, b["strateji"], b["filtre"], "temel", m["toplam"][0], "en iyi", max(m["toplam"]),
                  CIK[int(np.argmax(m["toplam"]))], flush=True)
    json.dump({"cikislar": CIK, "sec_son": SEC_SON, "gunler": [gl[0], gl[-1]], "stratejiler": out},
              open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
