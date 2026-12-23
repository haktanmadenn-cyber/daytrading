# -*- coding: utf-8 -*-
"""KONUM: 2,8 yillik testteki BUTUN ayarlarin (23 hisse x 17.776 strateji x 7 filtre) tek tek ozeti; siralamada yer bulmak icin.
Her ayar iki kez sayilir: bull (her gun) ve bear (sadece ayi gunleri, MA 30/20/3, panelle ayni). Olcu: her isleme 100 $ prim, gunluk.
Ayrica butun ayarlardan rastgele cekilen 2'li-5'li kombinasyonlar (1 kontrat olcusu): kar icin en az 1 islem yapmis ayarlardan,
kar/dusus ve kar/gereken para icin en az 60 gun islem yapmis ayarlardan (listelerimizin sarti).
Yeni test yapmaz; uzun taramanin gun gun sonuclarini okur. Kurallara dokunmaz.
Kullanim: python bot/konum.py NPZ_KLASOR GUNLUK_KLASOR CIKTI_KLASOR"""
import os, sys, json, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from multiprocessing import Pool
import numpy as np
import pandas as pd
from uzun_ma_opt import durum as ma_durum

FIYAT = {"COIN": 360, "MSTR": 335, "AMD": 420, "GOOGL": 147, "GLD": 60, "AVGO": 225, "MU": 720, "NVDA": 109, "TQQQ": 75, "META": 300, "TSLA": 281, "MSFT": 228, "AMZN": 176, "SNDK": 340, "TSM": 805,
         "AAPL": 118, "FCX": 87, "IWM": 47, "PLTR": 393, "QQQ": 188, "SLV": 22, "SPY": 111, "UNG": 11}       # ilk 15 paneldeki; gerisi son 10 seansin medyani
ORNEK, CEKIM, PARCA = 1500, 1_000_000, 4000


def sembol(a):
    f, gunluk, cikti, tum = a
    sym = os.path.basename(f).split("_")[0]; t0 = time.time(); z = np.load(f); gl = [str(x) for x in z["gunler"]]; R = z["R"]; NS, NF, G = R.shape
    dj = json.load(open(os.path.join(gunluk, f"{sym}.json"))); g = pd.DataFrame(dj["gun"], columns=dj["kolon"]).set_index("tarih")
    st = pd.Series(ma_durum(g.c.values, 30, 20, 3), index=g.index).reindex(gl).fillna(2).astype(int).values
    ay = np.array([x[:7] for x in gl]); bas = np.flatnonzero(np.r_[True, ay[1:] != ay[:-1]]); x = np.arange(G, dtype=np.float64); x = (x - x.mean()) / x.std()
    O = {k: np.zeros((2, NS, NF), t) for k, t in (("top", np.float32), ("dd", np.float32), ("r2", np.float16), ("gun", np.uint16), ("art", np.uint16), ("zay", np.uint8), ("kay", np.float16), ("t26", np.float32))}
    m26 = np.array([x_ >= "2026" for x_ in gl])
    for fi in range(NF):
        r = R[:, fi, :].astype(np.float32) * 100
        for ti in (0, 1):
            rm = r if ti == 0 else np.where(st[None, :] == 1, r, 0)
            eq = np.cumsum(rm, 1, dtype=np.float64); top = eq[:, -1]
            O["top"][ti, :, fi] = top; O["dd"][ti, :, fi] = (eq - np.maximum.accumulate(np.maximum(eq, 0), 1)).min(1)
            sd = eq.std(1); kor = np.where(sd > 0, (eq @ x) / G / np.maximum(sd, 1e-12), 0); O["r2"][ti, :, fi] = kor ** 2 * np.sign(top)
            O["gun"][ti, :, fi] = (rm != 0).sum(1); O["art"][ti, :, fi] = (rm > 0).sum(1); A = np.add.reduceat(rm, bas, axis=1)
            O["zay"][ti, :, fi] = (A < 0).sum(1); O["kay"][ti, :, fi] = A.min(1); O["t26"][ti, :, fi] = rm[:, m26].sum(1)
    np.savez_compressed(os.path.join(cikti, f"{sym}.npz"), g=np.array([G, int((st == 1).sum())]), **O)
    # rastgele kombinasyonlar icin ornek seriler: iki havuz (en az 1 / en az 60 gun islem yapmis ayarlar)
    rng = np.random.default_rng(int.from_bytes(sym.encode(), "little") % 2 ** 32); ix = {d: i for i, d in enumerate(tum)}; yer = np.array([ix[d] for d in gl]); S = np.zeros((2, 2, ORNEK, len(tum)), np.float32); say = np.zeros((2, 2), np.int64)
    for hi, en_az in enumerate((1, 60)):
        for ti in (0, 1):
            c = np.argwhere(O["gun"][ti] >= en_az); say[hi, ti] = len(c)
            if len(c):
                c = c[rng.integers(0, len(c), ORNEK)]; r = R[c[:, 0], c[:, 1], :].astype(np.float32) * 100; S[hi, ti][:, yer] = r if ti == 0 else np.where(st[None, :] == 1, r, 0)
    np.save(f"/tmp/ornek_{sym}.npy", S); np.save(f"/tmp/sayi_{sym}.npy", say)
    print(sym, NS, NF, G, "ayi gunu", int((st == 1).sum()), f"{time.time() - t0:.0f} sn", flush=True)
    return sym


def cek(a):
    k, syms = a; rng = np.random.default_rng(k); N = np.stack([np.load(f"/tmp/sayi_{s}.npy") for s in syms]); fy = np.array([FIYAT[s] for s in syms], np.float32); out = {}
    for hi in (0, 1):
        S = np.stack([np.load(f"/tmp/ornek_{s}.npy", mmap_mode="r")[hi] for s in syms]); p = N[:, hi].ravel() / N[:, hi].sum(); T = np.zeros((3, CEKIM), np.float32)   # kar, dusus, gereken
        for b in range(0, CEKIM, PARCA):
            q = rng.choice(len(p), (PARCA, k), p=p); si, ti = q // 2, q % 2; w = fy[si]; X = (S[si, ti, rng.integers(0, ORNEK, (PARCA, k))] * (w / 100)[:, :, None]).sum(1)
            eq = np.cumsum(X, 1); dd = (eq - np.maximum.accumulate(np.maximum(eq, 0), 1)).min(1); T[:, b:b + PARCA] = eq[:, -1], dd, w.sum(1) - 1.5 * dd
        ad = ("a", "b")[hi]; out[ad + "kar"] = T[0]; out[ad + "oran"] = T[0] / np.maximum(-T[1], 1); out[ad + "getiri"] = T[0] / T[2]
    print(k, "li rastgele tamam", {o: [round(float(v), 2) for v in np.percentile(x, [1, 50, 99, 99.99, 100])] for o, x in out.items()}, flush=True)
    return k, out


def main(klasor, gunluk, cikti):
    os.makedirs(cikti, exist_ok=True); D = sorted(glob.glob(os.path.join(klasor, "**", "*_uzun.npz"), recursive=True)); tum = sorted({str(x) for f in D for x in np.load(f)["gunler"]})
    print(len(D), "sembol", len(tum), "gun", tum[0], tum[-1], flush=True)
    with Pool(3) as p:
        syms = sorted(p.map(sembol, [(f, gunluk, cikti, tum) for f in D], chunksize=1))
    with Pool(2) as p:
        for k, o in p.imap(cek, [(k, syms) for k in (2, 3, 4, 5)]):
            np.savez_compressed(os.path.join(cikti, f"_rastgele_{k}.npz"), **{a: np.sort(v)[::50] for a, v in o.items()}, **{a + "_ust": np.sort(v)[::-1][:20000] for a, v in o.items()})
    json.dump({"sembol": syms, "gun": [tum[0], tum[-1], len(tum)], "fiyat": FIYAT, "ornek": ORNEK, "cekim": CEKIM}, open(os.path.join(cikti, "bilgi.json"), "w"))


if __name__ == "__main__":
    main(*sys.argv[1:4])
