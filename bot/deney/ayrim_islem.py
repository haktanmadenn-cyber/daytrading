# -*- coding: utf-8 -*-
"""AYRIM 2 (salt okunur arastirma): kazanan islemi kaybedenden ne ayiriyor?
Rastgele secilmis 1.200 strateji (filtresiz) icin her islemin giris anindaki kosullari: prim, vadeye kalan gun, saat, yon,
kirilim gucu (ATR), VWAP bolgesi, hacim/yatay hali. Kurallar motorla ayni, bolunmeler duzeltilmis.
Opsiyon fiyatlari onceki taramalarin onbelleginden okunur; onbellek yoksa durur (Alpaca'yi yormaz).
Kullanim: python bot/deney/ayrim_islem.py --sembol AMD --cikti cik"""
import argparse, os, sys, glob
import duz
duz.kur()
import numpy as np
import pandas as pd
from datetime import date, datetime, timedelta, timezone
import gercekci as GC
from duz import T, V4

TU, VW = GC.TU, GC.VW
ADET = {30: 400, 45: 250, 60: 200, 90: 100, 120: 80, 180: 50, 240: 80, 390: 40}
_get, SAY = T.api_get, [0]


def sayan(yol, params):
    if "option" in yol:
        SAY[0] += 1
        if SAY[0] > int(os.environ.get("EN_COK_ISTEK", "600")):
            raise SystemExit("onbellek eksik, durduruldu")
    return _get(yol, params)


T.api_get = sayan
V4.T.api_get = sayan


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sembol", required=True); ap.add_argument("--cikti", required=True); a = ap.parse_args(); sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True); TU.canli.anahtar()
    print(sym, "onbellekteki dosya", len(glob.glob(os.path.join(T.ONBELLEK, "*"))), flush=True)
    bas = date(2024, 2, 1); son = date(2026, 12, 10); bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    V4.AKTIF_SYM[0] = sym
    D = T.Dakika(T.hisse_cek(sym, datetime(2024, 2, 1, tzinfo=timezone.utc) - timedelta(days=150), bit))
    agun = [g for g in sorted(D.gun_no) if bas <= g <= son]
    gun0, ngun = D.gun_no[agun[0]], len(agun); ops = V4.opsiyon_gunleri(sym, D, agun); kal = TU.gun_kalitesi(ops, agun, D)
    print(sym, ngun, "gun, gecerli", sum(kal[g][0] for g in agun), "opsiyon istegi", SAY[0], flush=True)
    G = duz.gunluk(sym); rejim = pd.Series(GC.ma_durum(G.c.values, 30, 20, 3), index=G.index).reindex([str(g) for g in agun]).fillna(2).astype(int).values
    M30 = T.Mumlar(D, 30); K, _ = TU.kapilar(D, M30, gun0); W = VW.vwap_seti(D, M30)
    z = np.where(W["sig"] > 0, (D.c - W["vw"]) / np.where(W["sig"] > 0, W["sig"], 1), np.nan); hy = K[5][0]
    vade = np.array([(V4.OPSMETA.get((sym, D.gun_no[g]), (None,))[0] - g).days if V4.OPSMETA.get((sym, D.gun_no[g]), (None,))[0] else -1 for g in agun], np.int16)
    rng = np.random.default_rng(20261224); L = T.cfg_listesi(); secim = []
    for tf, n in ADET.items():
        k = T.TF_LISTESI.index(tf); secim += [(tf, k * len(L) + int(j)) for j in sorted(rng.choice(len(L), n, replace=False))]
    P = []
    for tf in T.TF_LISTESI:
        M = M30 if tf == 30 else T.Mumlar(D, tf); A = T.Adimlar(D, tf, M, M30); C = T.Cizgiler(M, A); i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        c, at = np.asarray(A.L["c"], float), np.asarray(A.L["atr"], float)
        for tf_, s in secim:
            if tf_ != tf:
                continue
            y, cfg = L[s % len(L)]; Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, y, cfg)
            X = V4.degerlendir4(V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0), D, ops, gun0, ngun)
            if X is None:
                continue
            g = np.flatnonzero(X["gecerli"]); d = (X["gun"][g] - gun0).astype(int); m = (d >= 0) & (d < ngun); g, d = g[m], d[m]
            m = np.array([kal[agun[q]][0] for q in d], bool); g, d = g[m], d[m]
            if not len(g):
                continue
            i, e, yo = X["gi"][g], X["gdk"][g], X["yon"][g]; cizgi = np.where(yo > 0, Ug[i], Lg[i]); aday = np.where(yo > 0, Uc[i], Lc[i])
            P.append(np.c_[np.full(len(g), s), d, yo, D.dk[e], D.dk[X["cdk"][g]], X["gun_sonu"][g], X["p0"][g], X["p1"][g], X["gf"][g], X["cf"][g],
                           yo * (c[i] - cizgi) / at[i], yo * (c[i] - aday) / at[i], yo * z[e], hy[e]].astype(np.float32))
        print(" ", tf, "dk", sum(len(p) for p in P), "islem", flush=True)
    P = np.concatenate(P)
    np.savez_compressed(os.path.join(a.cikti, f"i_{sym}.npz"), P=P, kolon=np.array(["s", "gun", "yon", "gdk", "cdk", "gunsonu", "p0", "p1", "S0", "S1", "kirilim", "aday_uzaklik", "vwap_z", "hy"]),
                        gunler=np.array([str(g) for g in agun]), vade=vade, rejim=rejim, secim=np.array([s for _, s in secim]))
    print(sym, "bitti", len(P), "islem", flush=True)


if __name__ == "__main__":
    main()
