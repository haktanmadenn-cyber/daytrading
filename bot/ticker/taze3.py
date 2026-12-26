# -*- coding: utf-8 -*-
"""Bayat fiyat sinavi, son hali. Uc fiyat kurali: eski (son islem, en cok 15 dk), duz (son islem + hissenin o andan sonraki hareketi), yeni (sinyalden sonraki ilk islem).
Her kural icin: ayarlarin yuzde kaci kazanmis (100 $'lik olcu ve 1 kontratlik gercek $), gecmis sinavi, paneldeki stratejilerin islem dokumu. Emir gondermez, panele dokunmaz."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import motor as M, tk_sec as SC, taze as TZ
from motor import KI, NF, NM
KT = ("kar", "istikrar", "basari", "denge", "guven", "saglam")


def genel(R, dg):
    out = {}
    for t, ad in enumerate(("bull", "bear")):
        z = R[:, :, t, :].reshape(-1, NM); en = max(12, SC.EN[t] * dg.G / 716); z = z[z[:, KI["gun"]] >= en]
        if not len(z): out[ad] = None; continue
        a = lambda k: z[:, KI[k]].astype(np.float64); n = a("islem")
        out[ad] = {"n": len(z), "top": SC.r_(100 * (a("top") > 0).mean()), "usd": SC.r_(100 * (a("usd") > 0).mean()), "saglam": SC.r_(100 * (a("top") - a("ilk5") > 0).mean()), "ort_top": SC.r_(a("top").mean()), "ort_usd": SC.r_(a("usd").mean()),
                   "islem_usd": round(float(a("usd").sum() / n.sum()), 2), "islem_top": round(float(a("top").sum() / n.sum()), 2), "kontrat": SC.r_(a("primtop").sum() / n.sum())}
    return out


def sinav(dg, isci):
    ks = [sum(x <= k for x in dg.gl) for k in SC.KESIM] + [dg.G]; out = []
    for q, k in enumerate(SC.KESIM):
        G, H = ks[q], ks[q + 1]
        if G < 180 or H - G < 40: continue
        R = dg.tara(isci, G); S = dg.tara(isci, H); st, su = (S[:, :, :, KI[x]] - R[:, :, :, KI[x]] for x in ("top", "usd")); sat = {"kesim": k, "gun": H - G}
        for t, ad in enumerate(("bull", "bear")):
            u, P, z, say = SC.puanla(R, t, G); a, b = st[:, :, t].reshape(-1), su[:, :, t].reshape(-1); sat[ad] = {"_": [SC.r_(a[say].mean()), SC.r_(b[say].mean()), SC.r_(100 * (b[say] > 0).mean())] if say.any() else None}
            if len(u):
                for kt in KT: i = SC.ilkler(u, P[kt], 1)[0]; sat[ad][kt] = [SC.r_(a[i]), SC.r_(b[i]), f"{ad[1]}{i}"]
        out.append(sat); del R, S
    return out


def dokum(dg, L):
    """paneldeki stratejilerin islemleri: [gun, yon, giris dk, cikis dk, giris $, cikis $]"""
    out = {}
    for kod, no, kisa, t, i, top, n in L:
        a = dg.dok(*divmod(i, NF)); g = a["gun"]; m = (a["gec"] == 1) & (dg.gix[g] >= 0)
        if t == "bear": m &= dg.ayi[g] == 1
        out[kod] = [[int(dg.gix[x]), int(y), int(dg.D.dk[p]), int(dg.D.dk[q]), round(float(u), 3), round(float(v), 3)] for x, y, p, q, u, v in zip(g[m], a["yon"][m], a["gdk"][m], a["cdk"][m], a["p0"][m], a["p1"][m])]
    return out


def uygula(dg, ops, vade, isci, L=()):
    eski = dg.P.copy(); Pe, Px, Y = TZ.matrisler(dg, ops); J = TZ.duzelt(dg, ops, vade); out = {"gl": dg.gl if L else [dg.gl[0], dg.gl[-1]]}
    for ad, (a, b) in {"eski": (eski, eski), "duz": (J, J), "yeni": (Pe, Px)}.items():
        TZ.bagla(dg, a, b); out[ad] = {"genel": genel(dg.tara(isci), dg), "sinav": sinav(dg, isci), "panel": dokum(dg, L)}
    s = np.isfinite(eski); out["yas"] = [round(float(np.mean(Y[s])), 2), SC.r_(100 * np.mean(Y[s] < 1))]; return out


if __name__ == "__main__":
    import veri
    sym = os.environ["SEMBOL"]; t0 = time.time(); V = veri.yukle(sym); t1 = time.time(); dg = M.Deger(sym, V["D"], V["agun"], V["ops"], V["strik"], V["gecerli"], V["ayi"])
    L = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "panel_str.json"))).get(sym, [])
    out = {"sym": sym, "gun": dg.G, **uygula(dg, V["ops"], V["vade"], int(os.environ.get("ISCI", "4")), L)}
    os.makedirs("/tmp/sonuc", exist_ok=True); json.dump(out, open(f"/tmp/sonuc/{sym}.json", "w"), separators=(",", ":"))
    for k in ("eski", "duz", "yeni"): print(k, out[k]["genel"], flush=True)
    print("veri", round(t1 - t0), "sn, hesap", round(time.time() - t1), "sn", flush=True)
