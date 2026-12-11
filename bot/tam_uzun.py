# -*- coding: utf-8 -*-
"""UZUN TAM TARAMA (Subat 2024 -> bugun): 17.776 giris stratejisi x 7 filtre, temel cikis (SL/TP yok).
Yeni: veri kalitesi kontrolu (supheli opsiyon gunleri disarida), dusuk hacim kapisi, asiri yatay (testere 3 oy) kapisi.
Cikti (sembol basina npz): gunluk prime gore getiri (float16), strateji metrikleri, aylik getiriler, gun kalitesi.
Kullanim: python bot/tam_uzun.py --sembol MSFT --bas 2024-02-01 --cikti uzun"""
import os, sys, json, argparse, time, math
from datetime import datetime, timedelta, timezone, date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import canli
import vwap as VW

T, V4, NY = canli.T, canli.V4, canli.NY
FILTRE = ["Yok", "14:00 sonrası girme", "VWAP 0,5–1σ'da girme", "14:00 + VWAP 0,5–1σ", "14:00 + VWAP 0–1σ",
          "Düşük hacim + aşırı yatay kapalı", "14:00 + VWAP 0,5–1σ + düşük hacim/yatay kapalı"]
PERIYOT = [20, 10, 8, 6, 5, 2]
MIN_P0 = 0.05
HACIM_ORAN = 0.5         # son 30 dk hisse hacmi, ayni saatin son 20 gun medyaninin yarisindan azsa: dusuk hacim
GEC_ACILIS_DK = 60       # opsiyon verisi acilistan 60 dk+ sonra basliyorsa: supheli gun
DUSUK_OPS_HACIM = 0.15   # gunun opsiyon hacmi, sembol medyaninin %15'inden azsa: supheli gun
ISTEK_BEKLE = float(os.environ.get("ISTEK_BEKLE", "0"))

_orj_get = T.api_get


def yavas_get(yol, params):            # paralel islerde Alpaca dakika sinirini asmamak icin
    r = _orj_get(yol, params)
    if ISTEK_BEKLE:
        time.sleep(ISTEK_BEKLE)
    return r


T.api_get = yavas_get
V4.T.api_get = yavas_get


def strateji_listesi():
    return [(tf, y, cfg) for tf in T.TF_LISTESI for (y, cfg) in T.cfg_listesi()]


def dusuk_hacim(D):
    """Dakika bazli: son 30 dk hacmi < ayni dakikanin onceki 20 gun medyani * HACIM_ORAN."""
    gun_ix = D.gun.astype(int)
    ng = gun_ix.max() + 1
    dk = (D.dk - 570).astype(int)
    ok = (dk >= 0) & (dk < 390)
    V = np.full((ng, 390), np.nan)
    V[gun_ix[ok], dk[ok]] = D.v[ok]
    V0 = np.nan_to_num(V)
    cs = np.cumsum(V0, 1)
    V30 = cs - np.concatenate([np.zeros((ng, 30)), cs[:, :-30]], 1)
    V30[np.isnan(V)] = np.nan
    base = np.full_like(V30, np.nan)
    for g in range(20, ng):
        base[g] = np.nanmedian(V30[g - 20:g], 0)
    oran = V30 / base
    out = np.zeros(len(D.c), bool)
    o = oran[gun_ix[ok], dk[ok]]
    out[np.flatnonzero(ok)] = np.isfinite(o) & (o < HACIM_ORAN)
    return out


def kapilar(D, M30, gun0):
    W = VW.vwap_seti(D, M30)
    z = np.where(W["sig"] > 0, (D.c - W["vw"]) / np.where(W["sig"] > 0, W["sig"], 1), np.nan)
    gec = D.dk >= VW.SAAT_ESIK
    darL, darS = (z >= 0.5) & (z < 1), (-z >= 0.5) & (-z < 1)
    genL, genS = (z >= 0) & (z < 1), (-z >= 0) & (-z < 1)
    R = V4.rejim_hesapla(D, M30, gun0)
    K = V4.dakika_kapilari(D, M30, R)
    hy = dusuk_hacim(D) | K["Testere (3 oy)"]
    return [None, (gec, gec), (darL, darS), (gec | darL, gec | darS), (gec | genL, gec | genS),
            (hy, hy), (gec | darL | hy, gec | darS | hy)], float(np.mean(hy))


def gun_kalitesi(ops, agun, D):
    """gun -> (gecerli mi, sebep, ilk opsiyon dk, opsiyon hacmi)"""
    bilgi = {}
    for g in agun:
        depo = ops.get(D.gun_no[g], {})
        ilk, hac = None, 0.0
        for (t, c, v) in depo.values():
            if len(t):
                m = pd.Timestamp(int(t[0]), tz="UTC").tz_convert(NY)
                d = m.hour * 60 + m.minute
                ilk = d if ilk is None else min(ilk, d)
                hac += float(np.sum(v))
        bilgi[g] = [ilk, hac]
    hacimler = [h for (_, h) in bilgi.values() if h > 0]
    med = float(np.median(hacimler)) if hacimler else 0
    out = {}
    for g, (ilk, hac) in bilgi.items():
        if ilk is None or hac <= 0:
            out[g] = (False, "opsiyon verisi yok", ilk, hac)
        elif ilk > 570 + GEC_ACILIS_DK:
            out[g] = (False, f"opsiyon verisi {ilk // 60:02d}:{ilk % 60:02d}'de başlıyor", ilk, hac)
        elif med and hac < DUSUK_OPS_HACIM * med:
            out[g] = (False, f"opsiyon hacmi çok düşük (medyanın %{100 * hac / med:.0f}'i)", ilk, hac)
        else:
            out[g] = (True, "", ilk, hac)
    return out


def metrikler(Rv, gunler_v, n, w, pos, neg, hold, giris, prim):
    """Rv: NS x NF x G (gecerli gunler). Donus: metrik dizisi NS x NF x K ve kolon adlari."""
    NSx, NFx, G = Rv.shape
    kol, M = [], []
    def ekle(ad, a):
        kol.append(ad); M.append(a.astype(np.float32))
    top = Rv.sum(-1)
    ekle("n", n); ekle("kaz", np.where(n > 0, w / np.maximum(n, 1), np.nan)); ekle("top", top)
    ekle("rr", np.where((neg < 0) & (w > 0) & (n - w > 0), (pos / np.maximum(w, 1)) / (-neg / np.maximum(n - w, 1)), np.nan))
    ekle("hold", np.where(n > 0, hold / np.maximum(n, 1), np.nan)); ekle("giris", np.where(n > 0, giris / np.maximum(n, 1), np.nan))
    ekle("prim", np.where(n > 0, prim / np.maximum(n, 1), np.nan))
    ort, sd = Rv.mean(-1), Rv.std(-1)
    ekle("t", np.where(sd > 0, ort / np.maximum(sd, 1e-12) * math.sqrt(G), 0))
    eq = np.cumsum(Rv, -1, dtype=np.float32)
    x = np.arange(G, dtype=np.float32); xm = x - x.mean()
    cov = (eq * xm).sum(-1) / G
    r2 = np.where(eq.std(-1) > 0, (cov / (xm.std() * np.maximum(eq.std(-1), 1e-12))) ** 2, 0) * np.sign(top)
    ekle("r2", r2)
    pk = np.maximum.accumulate(np.maximum(eq, 0), -1)
    ekle("dd", (pk - eq).max(-1))
    srt = np.sort(Rv, -1)
    ekle("top2", srt[:, :, -2:].sum(-1))
    for P in PERIYOT:
        nb = G // P
        if nb == 0:
            for a in ("nb", "karli", "med", "seri", "kotu"):
                ekle(f"{a}{P}", np.zeros((NSx, NFx)))
            continue
        B = Rv[:, :, :nb * P].reshape(NSx, NFx, nb, P).sum(-1)
        k = B > 0
        ekle(f"nb{P}", np.full((NSx, NFx), nb)); ekle(f"karli{P}", k.sum(-1)); ekle(f"med{P}", np.median(B, -1))
        # en uzun art arda karli donem serisi
        seri = np.zeros((NSx, NFx), np.int32); cur = np.zeros((NSx, NFx), np.int32)
        for b in range(nb):
            cur = np.where(k[:, :, b], cur + 1, 0); seri = np.maximum(seri, cur)
        ekle(f"seri{P}", seri); ekle(f"kotu{P}", B.min(-1))
    return np.stack(M, -1), kol


YON = [False]          # --yon: long islemleri ayrica kaydet (short = toplam - long)


def tara(sym, bas_tarih, aylik_sinir):
    t0 = time.time()
    simdi = datetime.now(timezone.utc)
    bit = simdi - timedelta(minutes=20)
    bas = datetime.combine(bas_tarih, datetime.min.time(), timezone.utc) - timedelta(days=150)
    V4.AKTIF_SYM[0] = sym
    df = T.hisse_cek(sym, bas, bit)
    D = T.Dakika(df)
    bugun = pd.Timestamp.now(tz=NY).date()
    agun = [g for g in sorted(D.gun_no) if bas_tarih <= g < bugun]
    if not agun:
        print(f"{sym}: gun yok"); return None
    gun0, ngun = D.gun_no[agun[0]], len(agun)
    print(f"{sym}: {ngun} gun ({agun[0]} -> {agun[-1]}), opsiyon verisi...", flush=True)
    ops = V4.opsiyon_gunleri(sym, D, agun)
    kal = gun_kalitesi(ops, agun, D)
    gecerli = np.array([kal[g][0] for g in agun])
    print(f"{sym}: gecerli gun {gecerli.sum()}/{ngun} ({time.time() - t0:.0f} sn)", flush=True)
    M30 = T.Mumlar(D, 30)
    K, hy_pay = kapilar(D, M30, gun0)
    S = strateji_listesi()
    NS_, NF_ = len(S), len(FILTRE)
    aylar = sorted({(g.year, g.month) for g in agun})
    ay_ix = np.array([aylar.index((g.year, g.month)) for g in agun])
    R = np.zeros((NS_, NF_, ngun), np.float32)
    AU = np.zeros((NS_, NF_, len(aylar)), np.float32)       # aylik 1 kontrat $
    RL = np.zeros((NS_, NF_, ngun), np.float32) if YON[0] else None     # sadece long islemler
    nL = np.zeros((NS_, NF_), np.float32); wL = np.zeros_like(nL)
    n = np.zeros((NS_, NF_), np.float32); w = np.zeros_like(n); pos = np.zeros_like(n); neg = np.zeros_like(n)
    hold = np.zeros_like(n); giris = np.zeros_like(n); prim = np.zeros_like(n); usd = np.zeros_like(n)
    gec_g = gecerli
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
                if not len(g):
                    continue
                d = (X["gun"][g] - gun0).astype(int)
                iyi = gec_g[d]
                g, d = g[iyi], d[iyi]
                if not len(g):
                    continue
                net, p0 = X["net"][g], X["p0"][g]
                ok = p0 >= MIN_P0
                r = np.where(ok, net / (np.maximum(p0, MIN_P0) * 100), 0.0)
                np.add.at(R[s, fi], d, r)
                np.add.at(AU[s, fi], ay_ix[d], net)
                if RL is not None:
                    lg = X["yon"][g] > 0
                    np.add.at(RL[s, fi], d[lg], r[lg]); nL[s, fi] += lg.sum(); wL[s, fi] += (lg & (net > 0)).sum()
                n[s, fi] += len(g); w[s, fi] += (net > 0).sum(); usd[s, fi] += net.sum()
                pos[s, fi] += r[r > 0].sum(); neg[s, fi] += r[r <= 0].sum()
                hold[s, fi] += (X["cdk"][g] - X["gdk"][g]).sum(); giris[s, fi] += D.dk[X["gdk"][g]].sum(); prim[s, fi] += (p0 * 100).sum()
            s += 1
        print(f"  {sym} {tf} dk tamam ({time.time() - t0:.0f} sn)", flush=True)
    gv = np.flatnonzero(gecerli)
    Rv = R[:, :, gv]
    Mt, kol = metrikler(Rv, None, n, w, pos, neg, hold, giris, prim)
    # orneklem disi / ici: v4 secimi 2026-09-10'dan itibaren 64 gunle yapildi
    gl = [agun[i] for i in gv]
    ici = np.array([g >= date(2026, 9, 10) for g in gl])
    yil = {str(yy): np.array([g.year == yy for g in gl]) for yy in sorted({g.year for g in gl})}
    ek = {"ornek_disi": Rv[:, :, ~ici].sum(-1), "ornek_ici": Rv[:, :, ici].sum(-1), "usd": usd}
    for yy, m in yil.items():
        ek[f"yil{yy}"] = Rv[:, :, m].sum(-1)
    out = {"R": Rv.astype(np.float16), "M": Mt, "kol": np.array(kol), "AU": AU.astype(np.float32),
           "aylar": np.array([f"{a[0]}-{a[1]:02d}" for a in aylar]), "gunler": np.array([str(g) for g in gl]),
           "kalite": np.array(json.dumps([[str(g), int(kal[g][0]), kal[g][1], -1 if kal[g][2] is None else int(kal[g][2]), float(kal[g][3])] for g in agun], ensure_ascii=False)),
           "hy_pay": np.array(hy_pay), **{k: v.astype(np.float32) for k, v in ek.items()}}
    if RL is not None:
        out["RL"] = RL[:, :, gv].astype(np.float16); out["nL"] = nL; out["wL"] = wL; out["w"] = w
    print(f"{sym}: bitti ({time.time() - t0:.0f} sn), islem (Yok) {int(n[:, 0].sum())}, kapali dakika payi (hacim/yatay) %{100 * hy_pay:.0f}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True)
    ap.add_argument("--bas", default="2024-02-01")
    ap.add_argument("--cikti", default="uzun")
    ap.add_argument("--yon", action="store_true")
    a = ap.parse_args()
    YON[0] = a.yon
    os.makedirs(a.cikti, exist_ok=True)
    os.makedirs(T.ONBELLEK, exist_ok=True)
    canli.anahtar()
    bas = date.fromisoformat(a.bas)
    for sym in a.sembol.split(","):
        try:
            r = tara(sym, bas, None)
        except Exception:
            import traceback
            traceback.print_exc(); r = None
        if r:
            np.savez_compressed(os.path.join(a.cikti, f"{sym}_uzun.npz"), **r)


if __name__ == "__main__":
    main()
