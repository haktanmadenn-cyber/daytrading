# -*- coding: utf-8 -*-
"""Strateji x trend kurali kombinasyonlari (tek hisse).
Kurallar: her gun (MA yok), 123 MA ayari, 24 tunel (gunluk RSI) ayari; her biri boga+ayi / sadece boga / sadece ayi.
Her (strateji, filtre) icin: 2024-25'e gore en iyi kural -> 2026 sonucu; toplamda en iyi kombinasyonlar; kazanma orani artisi.
Kullanim: python bot/uzun_strateji_ma.py NPZ_KLASOR GUNLUK_KLASOR CIKTI.npz SEMBOL"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from uzun_ma_opt import durum as ma_durum, ayarlar
from uzun_liste_rejim import tunel_durum, TUNEL_N, TUNEL_S

SEC_SON = "2025-12"
MIN_GUN = 60
TOPK = 300


def kural_listesi(g):
    c = g.c
    K = [("Her gün (MA yok)", np.zeros(len(c), int))]           # 0 = boga gibi davranir; mod 'hepsi' ile kullanilir
    for (L, S, k) in ayarlar():
        K.append((f"MA {L}/{S}/{k}" if S else f"MA {L} eğimsiz", ma_durum(c.values, L, S, k)))
    for n in TUNEL_N:
        for u, a in TUNEL_S:
            K.append((f"Tünel RSI {n} · {u:g}/{a:g}", tunel_durum(c, n, u, a)))
    return K


def main(klasor, gunluk, cikti, sym):
    t0 = time.time()
    f = glob.glob(os.path.join(klasor, "**", f"{sym}_uzun.npz"), recursive=True)[0]
    z = np.load(f); gl = [str(x) for x in z["gunler"]]; R = z["R"]
    dj = json.load(open(os.path.join(gunluk, f"{sym}.json")))
    g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
    sec = np.array([x[:7] <= SEC_SON for x in gl])
    adlar, kol = [], []
    for ad, st in kural_listesi(g):
        st = pd.Series(st, index=g.index).reindex(gl).fillna(2).astype(int).values
        if ad.startswith("Her gün"):
            adlar.append(ad); kol.append(np.ones(len(gl), bool)); continue
        for mod, m in (("boğa+ayı", st < 2), ("sadece boğa", st == 0), ("sadece ayı", st == 1)):
            adlar.append(f"{ad} · {mod}"); kol.append(m)
    Mk = np.stack(kol, 1).astype(np.float32)                       # (G, K)
    Ms, Mt = Mk * sec[:, None], Mk * (~sec)[:, None]
    NS, NF = R.shape[0], R.shape[1]
    KN = len(adlar)
    # toplanacak: her (s,f) icin en iyi kural (secim donemine gore) + toplamda en iyi kombinasyonlar
    GRUPLAR = [np.array([k for k, a in enumerate(adlar) if not a.startswith("Her gün")] + [0]),
               np.array([k for k, a in enumerate(adlar) if a.endswith("sadece boğa")]),
               np.array([k for k, a in enumerate(adlar) if a.endswith("sadece ayı")])]
    en_sec = [[], [], []]; havuz = []
    for fi in range(NF):
        r = R[:, fi, :].astype(np.float32) * 100
        TS = r @ Ms; TT = r @ Mt
        Z = (r != 0).astype(np.float32); P = (r > 0).astype(np.float32)
        N = Z @ Mk; W = P @ Mk; NSec = Z @ Ms
        TOP = TS + TT
        ok = N >= MIN_GUN
        # 1) her strateji: secim donemine gore en iyi kural, mod gruplari ayri (en az 30 islem gunu secim doneminde)
        skor = np.where(ok & (NSec >= 30), TS, -1e12)
        ii = np.arange(NS)
        for gi, G in enumerate(GRUPLAR):
            sg = skor[:, G]; j = G[sg.argmax(1)]
            gecerli = skor[ii, j] > -1e11
            en_sec[gi].append(np.stack([np.full(NS, fi), ii, j, TS[ii, j], TT[ii, j], TS[:, 0], TT[:, 0],
                                        W[ii, j] / np.maximum(N[ii, j], 1), W[:, 0] / np.maximum(N[:, 0], 1), N[ii, j], N[:, 0]], 1)[gecerli])
        # 2) toplamda en iyi kombinasyonlar (her strateji icin en iyi 3 kural)
        T2 = np.where(ok, TOP, -1e12)
        jj = np.argpartition(-T2, 3, axis=1)[:, :3]
        for c in range(3):
            j2 = jj[:, c]; v = T2[ii, j2]; m = v > 0
            havuz.append(np.stack([np.full(m.sum(), fi), ii[m], j2[m], TS[ii, j2][m], TT[ii, j2][m], W[ii, j2][m] / np.maximum(N[ii, j2][m], 1),
                                   N[ii, j2][m], TS[ii[m], 0], TT[ii[m], 0], W[ii[m], 0] / np.maximum(N[ii[m], 0], 1)], 1))
        print(sym, fi, round(time.time() - t0), flush=True)
    E = [np.concatenate(x) for x in en_sec]; H = np.concatenate(havuz)
    H = H[np.argsort(-(H[:, 3] + H[:, 4]))][:TOPK * 3]
    np.savez_compressed(cikti, sym=sym, kural=np.array(adlar), E0=E[0].astype(np.float32), E1=E[1].astype(np.float32), E2=E[2].astype(np.float32), H=H.astype(np.float32),
                        kural_gun=Mk.sum(0), sec_gun=int(sec.sum()), test_gun=int((~sec).sum()))
    print(sym, "bitti", E[0].shape, H.shape, round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
