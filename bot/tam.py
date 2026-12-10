# -*- coding: utf-8 -*-
"""TAM TARAMA: 17.776 giris stratejisi (2.222 RSI ayari x 8 zaman dilimi) x 5 giris filtresi.
Cikis: temel (aday cizgisi). SL yok, TP yok. Her strateji/filtre/gun icin:
  R = prime gore getiri toplami (100 $/islem birimi: 1.0 = +100 $), U = 1 kontrat $ toplami, N = islem, W = kazanan islem.
Kullanim:
  python bot/tam.py --sembol MSFT --gun 64 --cikti tam           (gecmis: son 64 islem gunu)
  python bot/tam.py --sembol MSFT --bugun --cikti tam            (gunluk: bugun, kapanistan sonra)
  --aday: v4 ile ayni secimle (her yontemden ilk 3) aday listesi de yazar (yeni semboller icin)"""
import os, sys, json, argparse, time
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli
import vwap as VW

T, V4, NY = canli.T, canli.V4, canli.NY
FILTRE = ["Yok", "14:00 sonrası girme", "VWAP 0,5–1σ'da girme", "14:00 + VWAP 0,5–1σ", "14:00 + VWAP 0–1σ"]
MIN_P0 = 0.05          # bunun altindaki kurus opsiyonlar prim getirisine katilmaz (orana bolunce patliyor)


def kapilar(D, M30):
    W = VW.vwap_seti(D, M30)
    z = np.where(W["sig"] > 0, (D.c - W["vw"]) / np.where(W["sig"] > 0, W["sig"], 1), np.nan)
    gec = D.dk >= VW.SAAT_ESIK
    darL, darS = (z >= 0.5) & (z < 1), (-z >= 0.5) & (-z < 1)
    genL, genS = (z >= 0) & (z < 1), (-z >= 0) & (-z < 1)
    return [None, (gec, gec), (darL, darS), (gec | darL, gec | darS), (gec | genL, gec | genS)]


def strateji_listesi():
    CFG = T.cfg_listesi()
    return [(tf, y, cfg) for tf in T.TF_LISTESI for (y, cfg) in CFG]


def tara(sym, gun_sayisi, bugun, aday):
    t0 = time.time()
    simdi = datetime.now(timezone.utc)
    bit = simdi - timedelta(minutes=20)
    bas = bit - timedelta(days=int(max(gun_sayisi, 1) * 1.6) + 110)
    V4.AKTIF_SYM[0] = sym
    df = T.hisse_cek(sym, bas, bit)
    D = T.Dakika(df)
    gunler = sorted(D.gun_no)
    bugun_ny = pd.Timestamp.now(tz=NY).date()
    if bugun:
        agun = [g for g in gunler if g == bugun_ny]
        if not agun:
            print(f"{sym}: bugunun verisi yok"); return None
    else:
        agun = [g for g in gunler if g < bugun_ny][-gun_sayisi:]
    gun0, ngun = D.gun_no[agun[0]], len(agun)
    test0 = int(ngun * 0.67)
    print(f"{sym}: {ngun} gun, opsiyon verisi...", flush=True)
    ops = V4.opsiyon_gunleri(sym, D, agun)
    M30 = T.Mumlar(D, 30)
    K = kapilar(D, M30)
    S = strateji_listesi()
    nf = len(FILTRE)
    R = np.zeros((len(S), nf, ngun), np.float32)
    U = np.zeros((len(S), nf, ngun), np.float32)
    N = np.zeros((len(S), nf, ngun), np.uint8)
    Wn = np.zeros((len(S), nf, ngun), np.uint8)
    sonuc, GN, GS, sidx = [], [], [], []
    s = 0
    for tf in T.TF_LISTESI:
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30)
        C = T.Cizgiler(M, A)
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        for (y, cfg) in T.cfg_listesi():
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, y, cfg)
            for fi, kp in enumerate(K):
                kap = None if kp is None else (kp[0][A.e], kp[1][A.e])
                X = V4.degerlendir4(V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap), D, ops, gun0, ngun)
                if X is None:
                    continue
                g = np.flatnonzero(X["gecerli"])
                if len(g):
                    d = (X["gun"][g] - gun0).astype(int)
                    net, p0 = X["net"][g], X["p0"][g]
                    ok = p0 >= MIN_P0
                    np.add.at(R[s, fi], d[ok], net[ok] / (p0[ok] * 100))
                    np.add.at(U[s, fi], d, net)
                    np.add.at(N[s, fi], d, 1)
                    np.add.at(Wn[s, fi], d, (net > 0).astype(np.uint8))
                if fi == 0 and aday:
                    mm = T.metrik(X, ngun, test0)
                    if mm is not None:
                        sonuc.append((y, cfg, tf, mm)); GN.append(X["gn"].astype(np.float32)); GS.append(X["gs"].astype(np.int16)); sidx.append(s)
            s += 1
        print(f"  {sym} {tf} dk tamam ({time.time() - t0:.0f} sn)", flush=True)
    out = {"R": R, "U": U, "N": N, "W": Wn, "gunler": np.array([str(g) for g in agun])}
    adaylar = None
    if aday and sonuc:
        kars, ix = V4.yontem_ozeti(sonuc, np.array(GN), np.array(GS), ngun)
        adaylar = []
        for j in ix:
            y, cfg, tf, mm = sonuc[j]
            adaylar.append({"yontem": y, "cfg": list(cfg), "tf": tf, "ad": V4.strat_ad(sym, y, cfg, tf),
                            "bt_net_gun": round(mm["net_gun"], 1), "bt_test_gun": round(mm["test_gun"], 1), "bt_n": mm["n"]})
    print(f"{sym}: bitti ({time.time() - t0:.0f} sn), islem (Yok) {int(N[:, 0].sum())}")
    return out, adaylar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True)
    ap.add_argument("--gun", type=int, default=64)
    ap.add_argument("--bugun", action="store_true")
    ap.add_argument("--aday", action="store_true")
    ap.add_argument("--cikti", default="tam")
    a = ap.parse_args()
    os.makedirs(a.cikti, exist_ok=True)
    os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    for sym in a.sembol.split(","):
        try:
            r = tara(sym, a.gun, a.bugun, a.aday)
        except Exception:
            import traceback
            traceback.print_exc(); r = None
        if not r:
            continue
        out, adaylar = r
        ad = f"{sym}_{'gun_' + str(out['gunler'][0]) if a.bugun else 'gecmis'}.npz"
        np.savez_compressed(os.path.join(a.cikti, ad), **out)
        if adaylar:
            json.dump({sym: adaylar}, open(os.path.join(a.cikti, f"aday_{sym}.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
