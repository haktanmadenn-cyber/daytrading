# -*- coding: utf-8 -*-
"""Son 1 yilin en hareketli, hacimli ve kontrati ucuz ABD hisseleri ve endeks fonlari (opsiyonu olanlar). Sadece okur, aktif.json yazar.
1) opsiyonu olan ~6.000 sembolun 1 yillik gunluk mumu: siradan bir gunde % kac oynuyor, gunde kac $'lik islem goruyor
2) en hareketli ve hacimlilerde: en yakin vadenin ATM kontrati son 20 seansta kac $, gunde kac kontrat isliyor, hangi siklikta vade var"""
import os, re, json, time
from datetime import datetime, timedelta, timezone, date
import numpy as np
import requests
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
O = requests.Session(); O.headers.update({"APCA-API-KEY-ID": os.environ["ALPACA_KEY"].strip(), "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"].strip()})
VERI, PAPER, ARA, son_ = "https://data.alpaca.markets", "https://paper-api.alpaca.markets", 60 / float(os.environ.get("DK_ISTEK", "40")), [0.0]
ETF = re.compile(r"\bETFs?\b|\bETN\b|iShares|SPDR|ProShares|Direxion|Vanguard|VanEck|Invesco|WisdomTree|Grayscale|Global X|T-Rex|GraniteShares|Defiance|Tradr|Leverage Shares|YieldMax|Roundhill|KraneShares|ARK |United States (Oil|Natural)|Bitwise|Volatility Shares|\b[23]X\b", re.I)
SABIT = "SPY QQQ IWM DIA SMH SOXX XLF XLE XLK XBI KRE ARKK EEM EWZ EWY FXI KWEB GDX GDXJ SLV GLD USO UNG IBIT ETHA TQQQ SQQQ SOXL SOXS TNA TZA SPXL UVXY LABU YINN NUGT JNUG BOIL KOLD URA XOP XLU XLV XLI XRT ITB".split()
zs = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")


def al(url, p):
    for d in range(8):
        t = max(son_[0] + ARA, time.monotonic()); time.sleep(max(0, t - time.monotonic())); son_[0] = t
        try:
            r = O.get(url, params=p, timeout=60)
        except requests.RequestException as e:
            print("baglanti", type(e).__name__, flush=True); time.sleep(4 + 3 * d); continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(8 + 6 * d); continue
        if r.status_code != 200:
            raise RuntimeError(f"{r.status_code} {r.text[:160]}")
        return r.json()
    raise RuntimeError("ulasilamadi")


def barlar(yol, syms, tf, bas, bit, ek=None):
    top, tok = {}, None
    while True:
        p = {"symbols": ",".join(syms), "timeframe": tf, "start": bas, "end": bit, "limit": 10000, **(ek or {})}
        if tok: p["page_token"] = tok
        j = al(VERI + yol, p)
        for s, l in (j.get("bars") or {}).items(): top.setdefault(s, []).extend(l)
        tok = j.get("next_page_token")
        if not tok: return top


def main():
    S = {s: a for s, a, b in json.load(open(os.path.join(KOK, "docs", "ticker", "semboller.json"), encoding="utf-8"))}; simdi = datetime.now(timezone.utc) - timedelta(minutes=20); bas = simdi - timedelta(days=366); t0 = time.time(); R = []
    L = [x for x in open(os.path.join(KOK, "liste.txt")).read().split() if x in S]
    B = barlar("/v2/stocks/bars", L, "1Day", zs(bas), zs(simdi), {"adjustment": "split", "feed": "sip"})
    for s, l in B.items():
        if len(l) < 20: continue
        o, h, w, c, v = (np.array([float(b[k]) for b in l]) for k in "ohlcv"); pc = np.r_[o[0], c[:-1]]; ar = (h - w) / pc * 100; gd = np.abs(c / pc - 1) * 100; dl = v * (h + w + c) / 3
        R.append({"sym": s, "ad": S[s], "n": len(l), "fiyat": round(c[-1], 2), "aralik": round(float(np.median(ar)), 2), "aralik60": round(float(np.median(ar[-60:])), 2), "gunluk": round(float(np.mean(np.clip(gd, 0, 25))), 2), "buyuk": round(float(100 * np.mean(gd >= 3))), "yil": round(float(100 * (c[-1] / c[0] - 1))), "adet": round(float(np.mean(v)) / 1e6, 1), "dolar": round(float(np.median(dl)) / 1e6), "dolar20": round(float(np.median(dl[-20:])) / 1e6), "tek": round(float(np.mean(np.abs(c - o)) / max(np.mean(h - w), 1e-9)), 2), "gun": [b["t"][:10] for b in l[-20:]], "ac": [float(b["o"]) for b in l[-20:]]})
    hisse, fon = R, []; print(len(R), "sembol", flush=True)
    for q, r in enumerate(hisse + fon):
        s = r["sym"]
        try:
            g0, g1 = r["gun"][0], str((simdi + timedelta(days=12)).date()); K = []
            for st in ("inactive", "active"):
                tok = None
                while True:
                    p = {"underlying_symbols": s, "status": st, "expiration_date_gte": g0, "expiration_date_lte": g1, "strike_price_gte": round(min(r["ac"]) * .9, 2), "strike_price_lte": round(max(r["ac"]) * 1.1, 2), "limit": 10000}
                    if tok: p["page_token"] = tok
                    j = al(PAPER + "/v2/options/contracts", p); K += j.get("option_contracts") or []; tok = j.get("next_page_token")
                    if not tok: break
            V = sorted({k["expiration_date"] for k in K}); r["vade10"] = sum(str(simdi.date()) <= v <= str((simdi + timedelta(days=9)).date()) for v in V); r["vadeler"] = V[-6:]; sec, yan, uz = {}, {}, []
            for i, (g, ac) in enumerate(zip(r["gun"], r["ac"])):
                v = next((x for x in V if x >= g), None)
                if not v: continue
                uz.append((date.fromisoformat(v) - date.fromisoformat(g)).days)
                A = [k for k in K if k["expiration_date"] == v and str(k.get("size", "100")) == "100"]
                for t in ("call", "put"):
                    B = sorted((k for k in A if k["type"] == t), key=lambda k: abs(float(k["strike_price"]) - ac))
                    if B: sec.setdefault(B[0]["symbol"], []).append(g)
                    if i >= len(r["gun"]) - 5:
                        for k in B:
                            if abs(float(k["strike_price"]) / ac - 1) <= .06: yan.setdefault(k["symbol"], []).append(g)
            pr, hc = {}, {}; ad = sorted(sec)
            for i in range(0, len(ad), 100):
                for a, l in barlar("/v1beta1/options/bars", ad[i:i + 100], "1Hour", g0 + "T00:00:00Z", zs(simdi)).items():
                    for b in l:
                        if b["t"][:10] in sec[a] and "14" <= b["t"][11:13] <= "20": pr.setdefault((a, b["t"][:10]), []).append(b["c"])
            ad = sorted(yan)
            for i in range(0, len(ad), 100):
                for a, l in barlar("/v1beta1/options/bars", ad[i:i + 100], "1Day", r["gun"][-5] + "T00:00:00Z", zs(simdi)).items():
                    for b in l:
                        if b["t"][:10] in yan[a]: hc[b["t"][:10]] = hc.get(b["t"][:10], 0) + b["v"]
            m = [np.mean(x) * 100 for x in pr.values()]; r["kontrat"] = round(float(np.mean(m))) if m else None; r["kontrat_med"] = round(float(np.median(m))) if m else None; r["ops_hacim"] = round(float(np.median(list(hc.values())))) if hc else 0; r["uzak"] = round(float(np.mean(uz)), 1) if uz else None
            try:      # alis-satis farki: indicative son kotasyonlar (son seansin kapanisi), en yakin vadeler, fiyatin %4 cevresi
                j = al(VERI + f"/v1beta1/options/snapshots/{s}", {"feed": "indicative", "limit": 1000, "expiration_date_lte": str((simdi + timedelta(days=12)).date()), "strike_price_gte": round(r["fiyat"] * .96, 2), "strike_price_lte": round(r["fiyat"] * 1.04, 2)}); sp = []
                for a, x in (j.get("snapshots") or {}).items():
                    k = x.get("latestQuote") or {}; b_, a_ = k.get("bp"), k.get("ap")
                    if b_ and a_ and a_ > b_ > 0: sp.append((a_ - b_, (a_ - b_) / ((a_ + b_) / 2) * 100))
                r["fark"] = [round(float(np.median([x[0] for x in sp])), 2), round(float(np.median([x[1] for x in sp])), 1), len(sp)] if sp else None
            except Exception as e:
                print(s, "fark yok", str(e)[:80], flush=True)
            print(q, s, r["fiyat"], "oynama", r["aralik"], "dolar", r["dolar"], "kontrat", r["kontrat"], "ops", r["ops_hacim"], "vade10", r["vade10"], "uzak", r["uzak"], flush=True)
        except Exception as e:
            print(s, "opsiyon alinamadi:", type(e).__name__, str(e)[:120], flush=True)
    for r in R: r.pop("gun"); r.pop("ac")
    json.dump({"tarih": zs(simdi), "liste": R}, open(os.environ.get("CIKTI", "dunya.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("bitti", f"{time.time() - t0:.0f} sn")


if __name__ == "__main__":
    main()
