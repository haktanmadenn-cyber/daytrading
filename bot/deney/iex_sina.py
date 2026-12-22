# -*- coding: utf-8 -*-
"""Anlik botun VERI sinavi. Canlida son 16 dakikanin tam verisi yok, ucretsiz IEX var. Bu, sinyali ne kadar bozuyor?
Gecmis seanslarda her mum kapanisinda ayni durumu yeniden kurar ve dort yolu karsilastirir:
  tam  : butun borsalar aninda bilinseydi (motorun kendisi, 1 dk gecikmeyle)
  islem: son fiyat = IEX'teki son islem        | kota: son fiyat = IEX alis-satis ortasi
  gec  : tam veri ama 17 dakika sonra (eski paper bot gibi)
  ...1 : ustune duzeltme: kacan sinyale tam veri gelince (17 dk sonra) gec girilir, yanlis sinyal cikis cizgisine kadar tutulur
  ...2 : ayni, ama yanlis sinyal tam veri gelince kapatilir
Emir yok. Kullanim: python bot/deney/iex_sina.py --uye B2 --seans 90 --cikti KLASOR"""
import os, sys, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kibar
from datetime import datetime, timedelta, timezone
import numpy as np, pandas as pd
import anlik_paper as B
T, V4, canli, NY = B.T, B.V4, B.canli, B.NY


def iex_cek(sym, bas, bit):
    sat, tok = [], None
    while True:
        p = {"timeframe": "1Min", "start": T.zs(bas), "end": T.zs(bit), "limit": 10000, "adjustment": "raw", "feed": "iex"}
        if tok:
            p["page_token"] = tok
        j = T.api_get(f"/v2/stocks/{sym}/bars", p); sat += j.get("bars") or []; tok = j.get("next_page_token")
        if not tok:
            break
    d = pd.DataFrame(sat); d["t"] = pd.to_datetime(d["t"], utc=True); d = d.set_index("t")[["o", "h", "l", "c", "v", "n", "vw"]].astype(float); d.index = d.index.tz_convert(NY)
    dk = d.index.hour * 60 + d.index.minute
    return d[(dk >= 570) & (dk < 960)]


def orta(sym, g, m):
    """mum kapanis aninda (m:00, +2 sn) IEX alis-satis ortasi"""
    t = pd.Timestamp(f"{g} {m // 60:02d}:{m % 60:02d}:02", tz=NY).tz_convert("UTC")
    q = (T.api_get(f"/v2/stocks/{sym}/quotes", {"start": T.zs(t - pd.Timedelta(minutes=2)), "end": T.zs(t), "limit": 1, "sort": "desc", "feed": "iex"}).get("quotes") or [None])[0]
    if not q or not q.get("ap") or not q.get("bp") or q["ap"] / q["bp"] - 1 > .006:
        return None
    return (q["ap"] + q["bp"]) / 2


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--uye", required=True); ap.add_argument("--seans", type=int, default=90); ap.add_argument("--cikti", default="cik"); a = ap.parse_args()
    canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); os.makedirs(a.cikti, exist_ok=True)
    u = json.load(open(B.AYAR, encoding="utf-8"))["uyeler"][a.uye]; sym = u["sembol"]; ad = json.load(open(canli.ADAY_DOSYA, encoding="utf-8"))[sym][u["aday"]]
    bugun = pd.Timestamp.now(tz=NY).date(); bit = datetime(bugun.year, bugun.month, bugun.day, 12, tzinfo=timezone.utc)
    SIP = T.hisse_cek(sym, bit - timedelta(days=int(a.seans * 1.5) + canli.GECMIS_GUN + 5), bit); gl = sorted(set(SIP.index.date))[-a.seans:]
    IEX = iex_cek(sym, datetime(gl[0].year, gl[0].month, gl[0].day, 13, tzinfo=timezone.utc), bit)
    V4.AKTIF_SYM[0] = sym; DD = T.Dakika(SIP); ops = V4.opsiyon_gunleri(sym, DD, gl)
    out = []; say = dict(mum=0, tam=0, islem_ayni=0, islem_kacan=0, islem_fazla=0, kota_ayni=0, kota_kacan=0, kota_fazla=0, kota_istek=0, fark_islem=[], fark_kota=[])
    for g in gl:
        h = object.__new__(B.Hisse); h.uk, h.u, h.sym, h.gun = a.uye, u, sym, g; h.y, h.cfg, h.bear = ad["yontem"], tuple(ad["cfg"]), ad.get("rejim") == "ayi"
        h.hist = SIP[(SIP.index >= pd.Timestamp(g, tz=NY) - pd.Timedelta(days=canli.GECMIS_GUN)) & (SIP.index.date < g)]; h.rejim = canli.gunluk_rejim(h.hist, g); h.acik_mi = not h.bear or h.rejim == "ayi"
        S, I = SIP[SIP.index.date == g], IEX[IEX.index.date == g]
        if len(S) < 380 or not len(I):
            continue
        dS, dI = S.index.hour * 60 + S.index.minute, I.index.hour * 60 + I.index.minute; sin, ciz = {k: {} for k in ("tam", "islem", "kota")}, {}
        for m in range(600, 931, 30):
            sin["tam"][m] = h.hesap(S[dS < m], m)[0]; U, Lo = h.giris; c0 = float(S["c"][dS < m].iloc[-1])
            esk, yen = S[dS <= m - 16], I[(dI > m - 16) & (dI < m)].copy(); ort = I.index.intersection(esk.index); oran = esk.loc[ort, "v"].sum() / max(I.loc[ort, "v"].sum(), 1) if len(ort) else 1.0
            yen["v"] *= oran; yen["n"] *= oran; bA = pd.concat([esk, yen]); c1 = float(bA["c"].iloc[-1]); sin["islem"][m] = h.hesap(bA, m)[0]; sin["kota"][m] = sin["islem"][m]
            yakin = min(abs(c / x - 1) for c in (c0, c1) for x in (U, Lo) if np.isfinite(x)) < .004 or (sin["tam"][m] is None) != (sin["islem"][m] is None); say["mum"] += 1; say["fark_islem"].append(abs(c1 / c0 - 1) * 1e4)
            if yakin:
                q = orta(sym, g, m); say["kota_istek"] += 1
                if q:
                    say["fark_kota"].append([abs(q / c0 - 1) * 1e4, abs(c1 / c0 - 1) * 1e4]); t = pd.Timestamp(f"{g} {(m - 1) // 60:02d}:{(m - 1) % 60:02d}", tz=NY); bB = bA.copy()
                    if t in bB.index:
                        bB.loc[t, "c"] = q; bB.loc[t, "h"] = max(bB.loc[t, "h"], q); bB.loc[t, "l"] = min(bB.loc[t, "l"], q)
                    else:
                        bB.loc[t] = [q, q, q, q, 0.0, 0.0, q]
                    sin["kota"][m] = h.hesap(bB, m)[0]
            ciz[m] = h.hesap(S[dS <= m], m + 1)[1]
            y = lambda s: s and s[0]; t0 = y(sin["tam"][m]); say["tam"] += t0 is not None
            for k in ("islem", "kota"):
                x = y(sin[k][m])
                if t0 is not None or x is not None:
                    say[k + ("_ayni" if x == t0 else "_kacan" if x is None else "_fazla")] += 1
        # --- islemler
        lS, hS = dict(zip(dS, S["l"])), dict(zip(dS, S["h"])); lI, hI = dict(zip(dI, I["l"])), dict(zip(dI, I["h"])); cS = dict(zip(dS, S["c"])); gn = DD.gun_no[g]; ks = V4.OPSMETA.get((sym, gn), (None, []))[1]; t0g = pd.Timestamp(f"{g} 00:00", tz=NY).tz_convert("UTC").value
        fiyat = lambda s, m: T.ops_fiyat(s, t0g + m * 60_000_000_000)
        def cikis(yol, poz, m):
            cik = 940
            for j in range(m, 940):
                c = ciz.get(570 + (j - 570) // 30 * 30)
                if not c:
                    continue
                dS_ = (lS.get(j, 1e9) <= c[0]) if poz > 0 else (hS.get(j, -1) >= c[1]); dI_ = (lI.get(j, 1e9) <= c[0]) if poz > 0 else (hI.get(j, -1) >= c[1])
                if yol == "tam" and dS_:
                    return j + 1
                if yol == "gec" and dS_:
                    return min(j + 17, 940)
                if yol not in ("tam", "gec"):               # canlida: IEX'te gorulurse hemen, yoksa tam veri gelince (16 dk)
                    if dI_:
                        return min(cik, j + 1, 940)
                    if dS_:
                        cik = min(cik, j + 16)
                if cik <= j:
                    break
            return min(cik, 940)
        for yol in ("tam", "islem", "kota", "gec", "islem1", "islem2", "kota1", "kota2"):
            bos = 0; tb = yol.rstrip("12"); dz = yol[len(tb):]
            for m in range(600, 931, 30):
                s = sin["tam" if yol == "gec" else tb][m]; t = sin["tam"][m]; tur = "ayni"
                if dz and (s is None or (t is not None and t[0] != s[0])) and t is not None:
                    s, tur = t, "gec"                       # kacan sinyal: tam veri gelince gir
                elif t is None or (s is not None and t[0] != s[0]):
                    tur = "fazla"
                if s is None or m < bos or not len(ks):
                    continue
                poz, _, gf = s; ge = yol == "gec" or tur == "gec"; gir = m + (17 if ge else 0); cik = cikis("tam" if yol == "tam" else "gec" if yol == "gec" else "iex", poz, m)
                if dz == "2" and tur == "fazla":
                    cik = min(cik, m + 17)
                if ge and cik <= gir:
                    continue                                # sinyal biz gorene kadar bitmis
                bos = cik
                k = float(ks[np.argmin(np.abs(np.array(ks) - (cS.get(gir - 1, gf) if ge else gf)))]); se = ops.get(gn, {}).get(("C" if poz > 0 else "P", k)); p0, p1 = fiyat(se, gir), fiyat(se, cik)
                out.append([str(g), yol, int(h.acik_mi), int(poz), m, gir, cik, k, None if not np.isfinite(p0) else round(p0, 3), None if not np.isfinite(p1) else round(p1, 3), tur])
        print(g, h.rejim, {k: sum(x is not None for x in v.values()) for k, v in sin.items()}, flush=True)
    fi, fk = np.array(say.pop("fark_islem")), np.array(say.pop("fark_kota") or [[np.nan, np.nan]]); say["islem_hata_bp"] = [round(float(np.percentile(fi, p)), 1) for p in (50, 90, 99)]
    say["yakinda_kota_bp"] = [round(float(np.nanpercentile(fk[:, 0], p)), 1) for p in (50, 90, 99)]; say["yakinda_islem_bp"] = [round(float(np.nanpercentile(fk[:, 1], p)), 1) for p in (50, 90, 99)]
    print(json.dumps(say)); oz = {}
    for yol in ("tam", "islem", "kota", "gec", "islem1", "islem2", "kota1", "kota2"):
        q = [x for x in out if x[1] == yol and x[2] and x[8] and x[9] is not None and x[8] >= .05]; n = np.array([(max(x[9] - .02, 0) - (x[8] + .02)) * 100 - .1 for x in q]); y = np.array([v / x[8] for v, x in zip(n, q)])
        oz[yol] = {"n": len(q), "kontrat": round(float(n.sum()), 1), "yuzluk": round(float(y.sum()), 1), "kazanan": int((n > 0).sum())}
        print(yol, oz[yol], flush=True)
    json.dump({"uye": a.uye, "sym": sym, "strateji": u["strateji"], "filtre": u["filtre"], "gunler": [str(gl[0]), str(gl[-1]), len(gl)], "say": say, "ozet": oz, "isl": out}, open(os.path.join(a.cikti, f"{a.uye}.json"), "w"), separators=(",", ":"))


if __name__ == "__main__":
    main()
