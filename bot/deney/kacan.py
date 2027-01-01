# -*- coding: utf-8 -*-
"""Sinyal botu neden sinyal kacirir / yanlis verir? Her mum kapanisinda botun o anki verisi (SIP 16 dk oncesine kadar + IEX) ile tam veri (SIP) ayni karari veriyor mu? Sadece okur."""
import os, sys, time, json
from datetime import datetime, timedelta, timezone, date
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, pandas as pd, sinyal as Q
from sinyal import T, V4, NY, canli, S, KOMBI
IX, SP = {}, {}


def karis(s, kd, son_eksik=0):
    P = SP[s]; I = IX.get(s); kp = P.index.hour * 60 + P.index.minute; P = P[kp <= kd - 17]
    if I is None or not len(I): return P
    ki = I.index.hour * 60 + I.index.minute; I = I[ki < kd - son_eksik]
    if not len(P): return I
    o = I.index.intersection(P.index); r = P.loc[o, "v"].sum() / max(I.loc[o, "v"].sum(), 1) if len(o) else 1.0; ek = I[I.index > P.index[-1]].copy(); ek["v"] *= r; ek["n"] *= r
    return pd.concat([P, ek])


def tek(a):
    s, g, kd, ix = a; k = SP[s].index.hour * 60 + SP[s].index.minute; o = {}
    for ad, b in (("tam", SP[s][k < kd]), ("bot", karis(s, kd)), ("bot1", karis(s, kd, 1))):
        r = Q.hesap(s, g, ix, b, kd) if len(b) else {}; o[ad] = {i: (q["giris"][0] if q["giris"] and q["giris"][1] == kd else 0) for i, q in r.items()}
    return s, kd, o


def ayrinti(s, g, kd, i):
    x = S[i]; k = SP[s].index.hour * 60 + SP[s].index.minute
    for ad, b in (("tam", SP[s][k < kd]), ("bot", karis(s, kd)), ("bot son dakika eksik", karis(s, kd, 1))):
        df = pd.concat([Q.HIST[s], b]); D = T.Dakika(df); M30 = T.Mumlar(D, 30); M = M30 if x["tf"] == 30 else T.Mumlar(D, x["tf"]); A = T.Adimlar(D, x["tf"], M, M30); L = T.cizgi_seti(T.Cizgiler(M, A), x["yontem"], x["cfg"]); tp = T.TAMPON * A.atr[-1]
        kp = Q.kapi(x["f"], df, D, A, M30, g, canli.kesim_dk(30, kd)); print("   ", ad, "kapanis", round(float(D.c[-1]), 3), "call icin ustu", round(float(L[0][-1] + tp), 3), "put icin alti", round(float(L[1][-1] - tp), 3), "filtre kapali mi", None if kp is None else (bool(kp[0][-1]), bool(kp[1][-1])), "son mumlar", b["c"].tail(3).round(3).tolist(), flush=True)


if __name__ == "__main__":
    n = int(sys.argv[1]); canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); sy = sorted({x["sym"] for x in S}); bit = datetime(2027, 1, 1, 12, tzinfo=timezone.utc); HAM = {s: T.hisse_cek(s, bit - timedelta(days=canli.GECMIS_GUN + 50), bit) for s in sy}
    SEC = {i for k in KOMBI if k["kod"] in ("4-2", "5-1", "2-1") for i in k["u"]}; print("secili", [S[i]["kisa"] for i in sorted(SEC)]); R = []
    for g in sorted({x for x in HAM["AMD"].index.date})[-n:][::-1]:
        t0 = time.time(); z = pd.Timestamp(f"{g} 09:30", tz=NY).tz_convert("UTC"); IX.clear(); IX.update(Q.cek(sy, "iex", z, z + pd.Timedelta(minutes=391)))
        for s in sy:
            h = HAM[s]; Q.HIST[s] = h[(h.index.date < g) & (h.index.date >= g - timedelta(days=canli.GECMIS_GUN))]; x = h[h.index.date == g]; k = x.index.hour * 60 + x.index.minute; SP[s] = x[(k >= 570) & (k < 960)]
        rj = {s: canli.gunluk_rejim(Q.HIST[s], g) for s in sy}; son = 750 if str(g) in Q.YARIM else 930; is_ = {}
        for i, x in enumerate(S):
            if x["bear"] and rj[x["sym"]] != "ayi": continue
            ad = x["tf"] if x["tf"] <= 180 else 30
            for kd in range(570 + ad, son + 1, ad): is_.setdefault((x["sym"], kd), []).append(i)
        if str(g) == "2026-12-31":
            for i in sorted(SEC):
                if S[i]["sym"] == "COIN": print("COIN 13:30", S[i]["kisa"]); ayrinti("COIN", g, 810, i)
        if str(g) == "2026-12-30":
            for i in sorted(SEC):
                if S[i]["sym"] == "COIN": print("COIN 30 Aralik 10:30", S[i]["kisa"]); ayrinti("COIN", g, 630, i)
        with ProcessPoolExecutor(4, mp_context=mp.get_context("fork")) as H:
            for s, kd, o in H.map(tek, [(s, g, kd, ix) for (s, kd), ix in is_.items()]):
                for i in is_[(s, kd)]:
                    a, b, c = (o[q].get(i, 0) for q in ("tam", "bot", "bot1"))
                    if a or b or c:
                        R.append((str(g), i, s, kd, a, b, c))
                        if i in SEC and (a != b or a != c): print("  SECILI FARK", g, S[i]["kisa"], f"{kd // 60}:{kd % 60:02d}", "tam", a, "bot", b, "son dk eksik", c, flush=True)
        print("GUN", g, round(time.time() - t0), "sn", len(R), flush=True)
    for ad, K in (("SECILI", SEC), ("HEPSI", set(range(len(S))))):
        for q, j in (("bot", 5), ("son dk eksik", 6)):
            V = [r for r in R if r[1] in K]; t = [r for r in V if r[4]]; print("SONUC", ad, q, "tam veride sinyal", len(t), "yakalanan", sum(r[4] == r[j] for r in t), "kacan", sum(r[4] != r[j] for r in t), "yanlis", sum(bool(r[j]) and r[j] != r[4] for r in V), "gun", n, flush=True)
    V = {(r[0], r[2], r[3], r[4]) for r in R if r[4]}; print("SONUC essiz hisse-an", len(V), "kacan", len({(r[0], r[2], r[3], r[4]) for r in R if r[4] and r[4] != r[5]}))
