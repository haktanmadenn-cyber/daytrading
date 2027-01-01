# -*- coding: utf-8 -*-
"""COIN 31 Aralik 13:30 ve 30 Aralik 10:30: ham IEX / SIP mumlari, botun adim()'i dakika dakika (karisik veriyle), panelin motoruyla fark"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from deney.kacan import *
from deney import kacan as KC
canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); bit = datetime(2027, 1, 1, 12, tzinfo=timezone.utc); h = T.hisse_cek("COIN", bit - timedelta(days=canli.GECMIS_GUN + 50), bit)
SEC = [i for i in range(len(S)) if S[i]["sym"] == "COIN" and any(k["kod"] in ("4-2", "5-1") and i in k["u"] for k in KOMBI)]; print("SEC", SEC, [S[i]["f"] for i in SEC])
for g, kd in ((date(2026, 12, 31), 810), (date(2026, 12, 30), 630), (date(2026, 12, 29), 630)):
    z = pd.Timestamp(f"{g} 09:30", tz=NY).tz_convert("UTC"); son = z + pd.Timedelta(minutes=391)
    for f in ("iex", "sip"):
        j = T.api_get("/v2/stocks/bars", {"symbols": "COIN", "timeframe": "1Min", "start": T.zs(z + pd.Timedelta(minutes=kd - 577)), "end": T.zs(z + pd.Timedelta(minutes=kd - 566)), "limit": 100, "adjustment": "raw", "feed": f}); print("HAM", g, f, [(b["t"][11:16], b["c"], b["h"], b["l"], b["v"]) for b in j["bars"].get("COIN", [])], flush=True)
    IX.clear(); IX.update(Q.cek(["COIN"], "iex", z, son)); Q.HIST["COIN"] = h[(h.index.date < g) & (h.index.date >= g - timedelta(days=canli.GECMIS_GUN))]; x = h[h.index.date == g]; k = x.index.hour * 60 + x.index.minute; SP["COIN"] = x[(k >= 570) & (k < 960)]; print("IEX mum", len(IX["COIN"]), "SIP mum", len(SP["COIN"]), "ayni kapanis orani", round(float((IX["COIN"]["c"].reindex(SP["COIN"].index) == SP["COIN"]["c"]).mean()), 3), "hacim orani", round(float(IX["COIN"]["v"].sum() / SP["COIN"]["v"].sum()), 4), flush=True)
    for i in SEC:
        ayrinti("COIN", g, kd, i); kk = SP["COIN"].index.hour * 60 + SP["COIN"].index.minute
        for tm in (False, True):
            tam = pd.concat([Q.HIST["COIN"], SP["COIN"]]); D = T.Dakika(tam); g0 = D.gun_no.get(g); M30 = T.Mumlar(D, 30); A = T.Adimlar(D, 30, M30, M30); C = T.Cizgiler(M30, A); i0 = max(int(np.searchsorted(A.gun, g0)) - 1, 0); e, T.TMUM = T.TMUM, tm; isl = V4.simule4(A, D, *T.cizgi_seti(C, S[i]["yontem"], S[i]["cfg"])[:6], i0, kapali=Q.kapi(S[i]["f"], tam, D, A, M30, g, 960), acik=[]); T.TMUM = e; print("   MOTOR TMUM", tm, [(q[0], divmod(int(D.dk[int(q[3])]) + 1, 60), divmod(int(D.dk[int(q[4])]) + 1, 60), round(float(q[5]), 3)) for q in isl if D.gun[int(q[3])] == g0], flush=True)
    # botun kendi adimi, dakika dakika, karisik veri; son n dakika eksik
    class F0:
        def __init__(s, v): s.v = v
        def result(s): return s.v
    Q.B.vade_bul = lambda s, g_: g_; Q.B.teklif = lambda s, v, t, f: (f"{s}261231{t}00093500", .5, .56); Q.B.kontrat_teklif = lambda o: (.3, .35); Q.gonder = lambda *a, **q: True; rj = {"COIN": canli.gunluk_rejim(Q.HIST["COIN"], g)}
    for eksik in (0, 1, 2):
        d = {"acik": [], "kapali": []}; onb = {"son": {}, "cizgi": {}}
        for m in range(585, kd + 90): Q.adim(d, KOMBI, {"4-2", "5-1", "2-1"}, True, g, rj, {"COIN": karis("COIN", m, eksik)}, pd.Timestamp(f"{g} {m // 60:02d}:{m % 60:02d}:04", tz=NY), lambda f, *a: F0(f(*a)), {}, onb)
        print("   BOT son", eksik, "dk eksik:", [(p["kisa"], p["yon"], p["saat0"], p["h0"], p.get("saat1")) for p in d["kapali"] + d["acik"]], flush=True)
