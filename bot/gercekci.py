# -*- coding: utf-8 -*-
"""Izlenen Bull/Bear stratejilerinin islem islem dokumu (2,8 yil) + gercekcilik olcumleri.
Her islem icin: giris/cikis dakikasi, strike, prim, primin kac dakika eski oldugu ve
sinyalden 1/5/15/30 dakika SONRA olusan ilk prim (gecikmeli emir ne oderdi).
Bolunmeli hisselerde sinyaller iki kez hesaplanir: ham (botun yaptigi) ve bolunmeye gore duzeltilmis.
Kullanim: python bot/gercekci.py --sembol MSTR --bb docs/veri/bullbear.json --cikti gercek"""
import os, sys, json, argparse
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tam_uzun as TU
from tam_uzun import FILTRE, strateji_listesi, gun_kalitesi
from uzun_ma_opt import durum as ma_durum
from hy_karsilastir import kapilar
from tp_karsilastir import UZUN
from vwap_karsilastir import vwap_kapilari, VAR
import gunluk_cek
import vwap as VW

T, V4, NY = TU.T, TU.V4, TU.NY
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = {f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk": i for i, (tf, y, cfg) in enumerate(S)}
GEC = [1, 5, 15, 30]
DK = 60 * 10 ** 9
KATSAYI = np.array([1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 25])


def filtre_coz(ad):
    """canli filtre adi -> (uzun filtre no, vwap varyant no)"""
    if ad in UZUN:
        return FILTRE.index(UZUN[ad]), 0
    if ad == "VWAP uyumlu (Call üstte, Put altta)":
        return FILTRE.index("Yok"), VAR.index("+ yön uyumu")
    for vi, v in enumerate(VAR):
        if vi and ad.endswith(" " + v):
            return FILTRE.index(UZUN[ad[:-len(v) - 1]]), vi
    raise KeyError(ad)


def sonraki(seri, t):
    """t aninda ya da sonrasindaki ilk islem fiyati (yoksa gunun son fiyati)."""
    if seri is None or len(seri[0]) == 0:
        return None
    i = int(np.searchsorted(seri[0], t, side="left"))
    return float(seri[1][min(i, len(seri[0]) - 1)])


def eskilik(seri, t):
    if seri is None or len(seri[0]) == 0:
        return None
    i = int(np.searchsorted(seri[0], t, side="right")) - 1
    return int((t - seri[0][i]) // DK) if i >= 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True); ap.add_argument("--bb", required=True); ap.add_argument("--cikti", default="gercek")
    a = ap.parse_args(); sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    TU.canli.anahtar()
    BB = [b for b in json.load(open(a.bb, encoding="utf-8")) if b["sembol"] == sym]
    istek = {}
    for b in BB:
        fi, vi = filtre_coz(b["filtre"])
        istek.setdefault((AD[b["strateji"]], fi, vi), []).append(b["no"])
    print(sym, len(istek), "ayri strateji", flush=True)
    bas_tarih = date.fromisoformat(os.environ.get("BAS_TARIH", "2024-02-01"))
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    bas = datetime.combine(bas_tarih, datetime.min.time(), timezone.utc) - timedelta(days=150)
    V4.AKTIF_SYM[0] = sym
    df = T.hisse_cek(sym, bas, bit); D = T.Dakika(df)
    bugun = pd.Timestamp.now(tz=NY).date()
    agun = [g for g in sorted(D.gun_no) if bas_tarih <= g < bugun]
    gun0, ngun = D.gun_no[agun[0]], len(agun)
    ops = V4.opsiyon_gunleri(sym, D, agun)
    kal = gun_kalitesi(ops, agun, D)
    gl = [str(g) for g in agun]
    # bolunmeye gore duzeltilmis gunluk kapanislar ve bolunme katsayisi
    G = pd.DataFrame(gunluk_cek.cek(sym, datetime(2023, 1, 1, tzinfo=timezone.utc)), columns=["tarih", "o", "h", "l", "c", "v"]).set_index("tarih")
    rejim = pd.Series(ma_durum(G.c.values, 30, 20, 3), index=G.index).reindex(gl).fillna(2).astype(int).tolist()
    katsayi = np.ones(len(D.c))
    kat_gun = {}
    for g, ix in D.gun_no.items():
        r = D.gun_acilis[ix] / float(G.o.get(str(g), D.gun_acilis[ix]))
        k = float(KATSAYI[np.argmin(np.abs(np.log(KATSAYI / r)))])
        kat_gun[ix] = k
    katsayi = np.array([kat_gun[x] for x in D.gun])
    bolunme = [(str(D.gun_ad[i]), kat_gun[i - 1] / kat_gun[i]) for i in sorted(kat_gun) if i - 1 in kat_gun and kat_gun[i - 1] != kat_gun[i]]
    print(sym, "bolunmeler", bolunme, flush=True)
    varyant = [("ham", D, np.ones(len(D.c)))]
    if (katsayi != 1).any():
        d2 = df.copy()
        for k in ("o", "h", "l", "c", "vw"):
            d2[k] = d2[k].values / katsayi
        d2["v"] = d2["v"].values * katsayi
        varyant.append(("duz", T.Dakika(d2), katsayi))
    out = []
    for vad, Dv, kat in varyant:
        M30 = T.Mumlar(Dv, 30)
        taban, hy = kapilar(Dv, M30, gun0)
        VK = vwap_kapilari(Dv, M30)
        for tf in sorted({S[s][0] for (s, _, _) in istek}):
            M = M30 if tf == 30 else T.Mumlar(Dv, tf)
            A = T.Adimlar(Dv, tf, M, M30); C = T.Cizgiler(M, A)
            i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
            for (s, fi, vi), nolar in istek.items():
                if S[s][0] != tf:
                    continue
                Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, S[s][1], S[s][2])
                kL, kS = taban[fi]
                if fi in (5, 6):
                    kL, kS = kL | hy, kS | hy
                if VK[vi] is not None:
                    kL, kS = kL | VK[vi][0], kS | VK[vi][1]
                kap = None if not (kL.any() or kS.any()) else (kL[A.e], kS[A.e])
                isl = V4.simule4(A, Dv, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap)
                isl = [(q[0], q[1], q[2], q[3], q[4], q[5] * kat[int(q[3])], q[6] * kat[int(q[4])], q[7], q[8], q[9]) for q in isl]
                X = V4.degerlendir4(isl, D, ops, gun0, ngun)
                sat, eksik = [], 0
                if X is not None:
                    for k in range(len(X["yon"])):
                        d = int(X["gun"][k] - gun0)
                        if d < 0 or d >= ngun:
                            continue
                        if not X["gecerli"][k]:
                            eksik += 1
                            continue
                        g = agun[d]
                        seri = ops.get(X["gun"][k], {}).get(("C" if X["yon"][k] > 0 else "P", float(X["strike"][k])))
                        t0, t1 = int(D.t[X["gdk"][k]]), int(D.t[X["cdk"][k]])
                        dk0, dk1 = int(D.dk[X["gdk"][k]]), int(D.dk[X["cdk"][k]])
                        ek = []
                        for u in GEC:
                            son = 958 if u < 15 else 945
                            ek += [sonraki(seri, t0 + u * DK), sonraki(seri, t0 + (min(dk1 + u, son) - dk0) * DK)]
                        sat.append([d, int(X["yon"][k]), dk0, dk1, round(float(X["strike"][k]), 2), int(X["gun_sonu"][k]),
                                    round(float(X["p0"][k]), 3), round(float(X["p1"][k]), 3), eskilik(seri, t0), eskilik(seri, t1)]
                                   + [None if e is None else round(e, 3) for e in ek]
                                   + [round(float(X["gf"][k]), 2), round(float(X["cf"][k]), 2)])
                out.append({"nolar": nolar, "varyant": vad, "eksik": eksik, "islem": sat})
                print(" ", vad, nolar, len(sat), "islem", eksik, "opsiyon fiyati yok", flush=True)
    json.dump({"sym": sym, "gunler": gl, "rejim": rejim, "gecerli": [int(kal[g][0]) for g in agun], "vade": [str(V4.OPSMETA.get((sym, D.gun_no[g]), (None,))[0]) for g in agun],
               "bolunme": bolunme, "gec": GEC,
               "kolon": ["gun", "yon", "giris_dk", "cikis_dk", "strike", "gun_sonu", "p0", "p1", "eski0", "eski1", "p0_1", "p1_1", "p0_5", "p1_5", "p0_15", "p1_15", "p0_30", "p1_30", "hisse0", "hisse1"],
               "stratejiler": out}, open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
