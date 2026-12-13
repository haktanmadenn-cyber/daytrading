# -*- coding: utf-8 -*-
"""Secilen rejim stratejilerinin islemlerini tek tek kaydet + 30 dk mumlar (grafik ustunde gostermek icin).
Kullanim: python bot/islem_kayit.py --sembol COIN --rejim docs/uzun/rejim_sec.json --yatay docs/uzun/yatay --cikti islem"""
import os, sys, json, argparse
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import tam_uzun as TU
from tam_uzun import FILTRE, strateji_listesi, kapilar, gun_kalitesi, MIN_P0
from uzun_rejim_sec import durumlar, DURUM

T, V4, NY = TU.T, TU.V4, TU.NY
YK = {"tek": "Tek", "m1": "Y1", "m2": "Y2", "m3": "Y3"}
S = strateji_listesi()
AD = [f"{YK[y]} · {T.cfg_ad(y, cfg)} · {tf} dk" for (tf, y, cfg) in S]
LISTE = [("boga", "Turuncu · Boğa", [0, 1]), ("ayi", "Turuncu · Ayı", [2, 3]),
         ("boga_yeni", "Mavi · Boğa (yeni)", [0]), ("boga_oturmus", "Mavi · Boğa (oturmuş)", [1]),
         ("ayi_yeni", "Mavi · Ayı (yeni)", [2]), ("ayi_oturmus", "Mavi · Ayı (oturmuş)", [3])]


def sahte_utc(ts):
    """NY duvar saatini UTC gibi saniyeye cevir (grafik ekseni NY saatini gostersin)."""
    return int(pd.Timestamp(ts).tz_localize(None).value // 10**9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sembol", required=True)
    ap.add_argument("--rejim", required=True)
    ap.add_argument("--yatay", required=True)
    ap.add_argument("--cikti", default="islem")
    ap.add_argument("--bas", default="2024-02-01")
    ap.add_argument("--kac", type=int, default=1)
    a = ap.parse_args()
    sym = a.sembol
    os.makedirs(a.cikti, exist_ok=True); os.makedirs(T.ONBELLEK, exist_ok=True)
    TU.canli.anahtar()
    rj = json.load(open(a.rejim))["hisse_oneri"][sym]
    secim = {}                                           # (s, fi) -> {listeler, durumlar}
    for key, ad, dl in LISTE:
        for sira, r in enumerate(rj[key][:a.kac]):
            k = (AD.index(r["ad"]), FILTRE.index(r["filtre"]))
            e = secim.setdefault(k, {"listeler": [], "durumlar": set()})
            e["listeler"].append(f"{ad} #{sira + 1}"); e["durumlar"] |= set(dl)
    print(sym, len(secim), "strateji", flush=True)

    # --- veri (tam_uzun.tara ile ayni) ---
    from datetime import datetime, timedelta, timezone
    bas_tarih = date.fromisoformat(a.bas)
    bit = datetime.now(timezone.utc) - timedelta(minutes=20)
    bas = datetime.combine(bas_tarih, datetime.min.time(), timezone.utc) - timedelta(days=150)
    V4.AKTIF_SYM[0] = sym
    df = T.hisse_cek(sym, bas, bit)
    D = T.Dakika(df)
    bugun = pd.Timestamp.now(tz=NY).date()
    agun = [g for g in sorted(D.gun_no) if bas_tarih <= g < bugun]
    gun0, ngun = D.gun_no[agun[0]], len(agun)
    ops = V4.opsiyon_gunleri(sym, D, agun)
    kal = gun_kalitesi(ops, agun, D)
    gecerli = np.array([kal[g][0] for g in agun])
    M30 = T.Mumlar(D, 30)
    K, _ = kapilar(D, M30, gun0)
    gl = [str(g) for g in agun]
    st, _ = durumlar(os.path.join(a.yatay, f"{sym}.json"), gl)

    # --- 30 dk mumlar ---
    x = df[["o", "h", "l", "c"]].copy()
    if x.index.tz is None:
        x.index = x.index.tz_localize("UTC")
    x.index = x.index.tz_convert(NY)
    x = x[(x.index.date >= bas_tarih)].between_time("09:30", "15:59")
    b = x.resample("30min").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    mum = [[sahte_utc(t), round(float(r.o), 2), round(float(r.h), 2), round(float(r.l), 2), round(float(r.c), 2)] for t, r in b.iterrows()]

    # --- islemler ---
    out_s = []
    gerek_tf = sorted({S[s][0] for (s, fi) in secim})
    for tf in gerek_tf:
        M = M30 if tf == 30 else T.Mumlar(D, tf)
        A = T.Adimlar(D, tf, M, M30)
        C = T.Cizgiler(M, A)
        i0 = max(int(np.searchsorted(A.gun, gun0)) - 1, 0)
        for (s, fi), bilgi in secim.items():
            if S[s][0] != tf:
                continue
            y, cfg = S[s][1], S[s][2]
            Ug, Lg, Uc, Lc, Ua, La, _ = T.cizgi_seti(C, y, cfg)
            kp = K[fi]
            kap = None if kp is None else (kp[0][A.e], kp[1][A.e])
            X = V4.degerlendir4(V4.simule4(A, D, Ug, Lg, Uc, Lc, Ua, La, i0, kapali=kap), D, ops, gun0, ngun)
            L = []
            if X is not None:
                for i in np.flatnonzero(X["gecerli"]):
                    d = int(X["gun"][i] - gun0)
                    if d < 0 or d >= ngun or not gecerli[d] or X["p0"][i] < MIN_P0:
                        continue
                    t0 = pd.Timestamp(int(D.t[X["gdk"][i]]), tz="UTC").tz_convert(NY)
                    t1 = pd.Timestamp(int(D.t[X["cdk"][i]]), tz="UTC").tz_convert(NY)
                    net = float(X["net"][i]); p0 = float(X["p0"][i])
                    L.append([sahte_utc(t0), sahte_utc(t1), "C" if X["yon"][i] > 0 else "P",
                              round(float(X["gf"][i]), 2), round(float(X["cf"][i]), 2), float(X["strike"][i]),
                              round(p0, 2), round(float(X["p1"][i]), 2), round(net), round(100 * net / (p0 * 100), 1),
                              int(bool(X["gun_sonu"][i])), int(st[d]), int(st[d] in bilgi["durumlar"])])
            L.sort()
            out_s.append({"ad": AD[s], "filtre": FILTRE[fi], "listeler": bilgi["listeler"], "durumlar": sorted(bilgi["durumlar"]), "islem": L})
            print(f"  {AD[s]} · {FILTRE[fi]}: {len(L)} islem, kullanilan {sum(r[-1] for r in L)}", flush=True)
    # gunluk durum (grafikte arka plan icin)
    gd = [[sahte_utc(pd.Timestamp(g + " 09:30")), int(v)] for g, v in zip(gl, st)]
    json.dump({"sym": sym, "durum_ad": DURUM, "kolon": ["giris", "cikis", "tip", "hisse_giris", "hisse_cikis", "strike", "prim_giris", "prim_cikis", "net_usd", "yuzde", "gun_sonu", "durum", "kullanilir"],
               "mum": mum, "gun_durum": gd, "strateji": out_s}, open(os.path.join(a.cikti, f"{sym}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print(sym, "bitti", len(mum), "mum", flush=True)


if __name__ == "__main__":
    main()
