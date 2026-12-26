# -*- coding: utf-8 -*-
"""Kategorilerin en iyileri: bull (her gun) ve bear (sadece ayi gunleri) ayri. Ayrica durust sinav: gecmis bir tarihte ayni kuralla secseydik sonrasi ne olurdu."""
import numpy as np
import motor as M
from motor import S, NF, FIL, PARCA, KI, NM, T, V4

EN = (60, 30)              # 716 gunde en az islem gunu (bull, bear); kisa gecmiste oransal
KAT = ["kar", "istikrar", "basari", "denge", "guven", "saglam", "kucuk", "yildiz"]
KESIM = ["2025-06-30", "2025-12-31", "2026-06-30"]


def aile(s):
    tf, y, cfg = S[s]; c = tuple(cfg); return (y, tf, c[:1] if y in ("tek", "m2") else c[:3])


def sira(x):
    o = np.argsort(-x, kind="stable"); r = np.empty(len(x)); r[o] = np.arange(1, len(x) + 1); return r


def puanla(R, t, G):
    """-> (uygun ayarlarin sirasi, kategori -> puan)"""
    z = R[:, :, t, :].reshape(-1, NM); a = lambda k: z[:, KI[k]]; en = max(12, EN[t] * G / 716)
    say = a("gun") >= en; u = np.flatnonzero(say & (a("top") > 0)); b = lambda k: z[u, KI[k]].astype(np.float64)
    if not len(u):
        return u, {}, z, say
    kaz = b("kazgun") / b("gun"); P = {"kar": b("top"), "istikrar": b("r2"), "basari": kaz, "denge": -(sira(b("top")) + sira(b("r2")) + sira(kaz)), "guven": b("top") / np.maximum(b("dd"), 100),
        "saglam": b("top") - b("ilk5"), "kucuk": np.where(b("usd") > 0, b("usd") / (b("primtop") / np.maximum(b("islem"), 1) + 1.5 * b("usd_dd")), -1), "yildiz": b("p10") + b("p5") + b("p3")}
    az = P["kar"] < np.median(P["kar"])                             # bu uc kategoride kâr, kârda kalan ayarlarin ust yarisinda olmali: 2,8 yilda 9 $ kazanan "en basarili" sayilmaz
    for k in ("istikrar", "basari", "yildiz"):
        P[k] = np.where(az, -1e9, P[k])
    return u, P, z, say


def ilkler(u, p, n=5, seri=None):
    """en iyi n; ayni ailenin (yontem, mum, RSI) ve gun gun neredeyse ayni sonucu verenlerin kopyalari atlanir"""
    out, gor, eski = [], set(), []
    for i in np.argsort(-p, kind="stable")[:20000]:
        if p[i] < -1e8:
            break
        s = int(u[i]) // NF; a = aile(s)
        if a in gor:
            continue
        if seri is not None:
            v = seri(int(u[i]))
            if any(np.corrcoef(v, x)[0, 1] > 0.9 for x in eski):
                gor.add(a); continue
            eski.append(v)
        gor.add(a); out.append(int(u[i]))
        if len(out) >= n:
            break
    return out


def unsur(i):
    """kullanicinin kume tablosundaki unsurlar"""
    s, f = divmod(i, NF); tf, y, c = S[s]
    if y == "tek": rsi, gir, cik = [c[0]], 55, 55
    elif y == "m1": rsi, gir, cik = list(c), 55, 55
    elif y == "m2": rsi, gir, cik = [c[0]], c[3], c[1]
    else: rsi, (cik, _, gir) = list(c[:3]), T.KARMA_SETLERI[c[3]]
    return {"y": V4.YK[y], "rsi": [int(x) for x in rsi], "gir": gir, "cik": cik, "mum": tf, "f": "".join(FIL[f])}


def r_(x, k=0):
    x = float(x); return None if not np.isfinite(x) else (round(x, k) if k else int(round(x)))


def ayrinti(dg, i, t, z):
    s, f = divmod(i, NF); a = dg.dok(s, f); g = a["gun"]; m = (a["gec"] == 1) & (dg.gix[g] >= 0)
    if t:
        m &= dg.ayi[g] == 1
    a = {k: v[m] for k, v in a.items()}; v = np.zeros(dg.G); d = dg.gix[a["gun"]]; np.add.at(v, d, a["r"]); k = lambda n: float(z[i, KI[n]]); yil = {}
    for x, q in zip(dg.gl, v):
        yil[x[:4]] = yil.get(x[:4], 0) + q
    eq = np.cumsum(v); hafta = list(range(4, dg.G, 5)) + ([dg.G - 1] if (dg.G - 1) % 5 != 4 else []); islem = k("islem")
    assert abs(v.sum() - k("top")) < 0.6 + 1e-3 * abs(k("top")), (i, t, v.sum(), k("top"))
    ks = [dg.ks[x] for x in a["gun"]]; ham = dg.D.c[a["gdk"]] * dg.kat[a["gdk"]]; ax = [T_yaz(dg, a, j, ks[j], ham[j]) for j in range(max(0, len(d) - 12), len(d))]
    return {"i": i, "t": t, "u": unsur(i), "top": r_(k("top")), "t25": r_(k("top25")), "t26": r_(k("top") - k("top25")), "yil": {y: r_(q) for y, q in yil.items()}, "gun": int(k("gun")), "islem": int(islem), "kaz": r_(100 * k("kazgun") / max(k("gun"), 1)),
            "r2": r_(max(k("r2"), 0), 2), "dd": r_(k("dd")), "kotuay": r_(k("kotuay")), "zay": int(k("zay")), "usd": r_(k("usd")), "usd_dd": r_(k("usd_dd")), "ilk5": r_(k("ilk5")), "p10": r_(100 * k("p10")), "p5": r_(100 * k("p5")), "p3": r_(100 * k("p3")),
            "kontrat": r_(k("primtop") / max(islem, 1)), "tutma": r_(k("tutma") / max(islem, 1)), "call": r_(100 * k("call") / max(islem, 1)), "ucuz": r_(100 * k("ucuzn") / max(islem, 1)), "ucuzkar": r_(k("ucuzkar")),
            "kap": r_(100 * islem / max(k("sinyal"), 1)), "tek": r_(100 * v.max() / v.sum()) if v.sum() > 0 else 0, "eq": [r_(eq[h]) for h in hafta], "son": ax}


def T_yaz(dg, a, j, ks, ham):
    g, d0, d1 = int(a["gun"][j]), int(a["gdk"][j]), int(a["cdk"][j]); st = float(ks[np.argmin(np.abs(ks - ham))]); f = lambda d: f"{int(dg.D.dk[d]) // 60:02d}:{int(dg.D.dk[d]) % 60:02d}"
    return [str(dg.agun[g]), int(a["yon"][j]), st, f(d0), f(d1), r_(a["p0"][j], 2), r_(a["p1"][j], 2), r_(a["r"][j])]


def sinav(dg, isci):
    """KESIM tarihlerinde sadece o gune kadarki veriyle ayni kategoriler secilir; sonraki yari yil sonuclari"""
    ks = [sum(x <= k for x in dg.gl) for k in KESIM] + [dg.G]; out = []; once = None
    for q, k in enumerate(KESIM):
        G, H = ks[q], ks[q + 1]
        if G < 180 or H - G < 40:
            continue
        R = dg.tara(isci, G); R2 = dg.tara(isci, H); sonra, sonra1 = (R2[:, :, :, KI[x]] - R[:, :, :, KI[x]] for x in ("top", "usd")); del R2; sat = {"kesim": k, "gun": H - G, "bull": {}, "bear": {}}
        for t, ad in enumerate(("bull", "bear")):
            u, P, z, say = puanla(R, t, G); so = sonra[:, :, t].reshape(-1); s1 = sonra1[:, :, t].reshape(-1)      # s1: 1 kontratla gercek $
            sat[ad]["_"] = [r_(so[say].mean()) if say.any() else None, r_(100 * (so[say] > 0).mean()) if say.any() else None, int(say.sum()), r_(s1[say].mean()) if say.any() else None]
            for kt in KAT:
                if len(u):
                    i = ilkler(u, P[kt], 1)[0]; sat[ad][kt] = [r_(z[i, KI["top"]]), r_(so[i]), f"{ad[1]}{i}", r_(s1[i])]
        out.append(sat); del R, sonra, sonra1
    return out


def sec(dg, isci=4):
    R = dg.tara(isci); out = {"kategori": {"bull": {}, "bear": {}}, "strateji": {}, "genel": {}}
    for t, ad in enumerate(("bull", "bear")):
        u, P, z, say = puanla(R, t, dg.G); out["genel"][ad] = {"uygun": int(say.sum()), "karli": r_(100 * len(u) / max(int(say.sum()), 1)), "ort": r_(z[say][:, KI["top"]].mean()) if say.any() else None, "usd": r_(100 * (z[say][:, KI["usd"]] > 0).mean()) if say.any() else None, "ort_usd": r_(z[say][:, KI["usd"]].mean()) if say.any() else None}      # usd: 1 kontratla gercek $
        for kt in KAT:
            L = ilkler(u, P[kt], seri=lambda i: dg.seri(*divmod(i, NF), t)) if len(u) else []; out["kategori"][ad][kt] = [f"{ad[1]}{i}" for i in L]
            for i in L:
                k = f"{ad[1]}{i}"
                if k not in out["strateji"]:
                    out["strateji"][k] = ayrinti(dg, i, t, z)
    toplam = R[:, 0, 0, :]; out["kapsama"] = r_(100 * toplam[:, KI["islem"]].sum() / max(toplam[:, KI["sinyal"]].sum(), 1)); del R
    out["sinav"] = sinav(dg, isci); return out


def ikili(dg, a, b):
    """en karli bull ve bear birlikte (her islem 100 $)"""
    v = dg.seri(*divmod(a, NF), 0) + dg.seri(*divmod(b, NF), 1); e = np.cumsum(v); ay = np.bincount(dg.ay, v, len(dg.aylar)); return {"top": r_(e[-1]), "dd": r_((np.maximum.accumulate(np.maximum(e, 0)) - e).max()), "zay": int((ay < 0).sum()), "ay": len(ay)}
