# -*- coding: utf-8 -*-
"""Bir degerin tunel yontemine uygunlugu: filtresiz 17.776 ayardan rastgele 1.500'u, 1'er kontratla. Gun gun ortalama sonuc (gercek $ ve % olcusu), uc fiyat kuraliyla. Emir gondermez."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import motor as M, taze as TZ


def seriler(dg, ids):
    U, R, n, pr = np.zeros(dg.G), np.zeros(dg.G), 0, 0.
    for s in ids:
        a = dg.dok(int(s), 0); g = dg.gix[a["gun"]]; m = (a["gec"] == 1) & (g >= 0) & (a["p0"] >= .05); p0, p1 = a["p0"][m], a["p1"][m]; net = (np.maximum(p1 - .02, 0) - (p0 + .02)) * 100 - .1
        np.add.at(U, g[m], net); np.add.at(R, g[m], net / p0); n += int(m.sum()); pr += float(p0.sum())
    return U / len(ids), R / len(ids), n / len(ids), 100 * pr / max(n, 1)


def uygula(dg, ops, vade, adet=1500):
    ids = np.sort(np.random.default_rng(0).choice(len(M.S), adet, replace=False)); eski = dg.P.copy(); Pe, Px, Y = TZ.matrisler(dg, ops); J = TZ.duzelt(dg, ops, vade); out = {"gun": dg.gl, "ayi": [int(x) for x in dg.ayi[dg.gv]]}
    for t in M.T.TF_LISTESI: dg._tf(t)
    for ad, (a, b) in {"eski": (eski, eski), "duz": (J, J), "yeni": (Pe, Px)}.items():
        TZ.bagla(dg, a, b); U, R, n, pr = seriler(dg, ids); out[ad] = {"usd": [round(float(x), 2) for x in U], "yuz": [round(float(x), 2) for x in R], "islem": round(n, 1), "kontrat": round(pr)}
    return out


if __name__ == "__main__":
    import veri
    sym = os.environ["SEMBOL"]; t0 = time.time(); V = veri.yukle(sym); t1 = time.time(); dg = M.Deger(sym, V["D"], V["agun"], V["ops"], V["strik"], V["gecerli"], V["ayi"]); out = {"sym": sym, "G": dg.G, **uygula(dg, V["ops"], V["vade"])}
    os.makedirs("/tmp/sonuc", exist_ok=True); json.dump(out, open(f"/tmp/sonuc/{sym}.json", "w"), separators=(",", ":"))
    print({k: (round(sum(out[k]["usd"])), round(sum(out[k]["yuz"])), out[k]["islem"], out[k]["kontrat"]) for k in ("eski", "duz", "yeni")}, "veri", round(t1 - t0), "sn, hesap", round(time.time() - t1), "sn", flush=True)
