# -*- coding: utf-8 -*-
"""v1.1 paper botunun canli veriyle davranisi: gecmis gunler dakika dakika, botun kendi bugunku() yoluyla (emir yok)"""
import json, os, sys, time
from datetime import date
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v11"))
import paper11 as P
pd, NY = P.pd, P.NY
P.Z.TU.canli.anahtar(); P.OT.headers.update(P.T.OTURUM.headers); P.KURU = True; P.CV.bugun.__defaults__ = (0, time.sleep); ay = P.oku(P.AYAR); out = {}
GK = lambda s, v, t, f: (f"{s}{v:%y%m%d}{t}{round(f)*1000:08d}", 1.0, 1.1); T_ = P.teklif
for x in sys.argv[1].split(","):
    g = date.fromisoformat(x); kap = P.Z.takvim(x, x)[x] - 571; rj = P.gun_hazirla(ay, g); P.vadeler = lambda s, g_, f: [g + P.timedelta(days=1), g + P.timedelta(days=4)]; P.kontrat = GK; P.teklif = lambda o, al=None: (1.0, 1.1); sem = list(P.G_); out[x] = {"rejim": rj}
    for tur in ("canli",):
        d = P.bos(); ts = time.time(); al = P.CV.bugun
        if tur == "ucretsiz": P.CV.bugun = lambda *a, **k: None
        for m in [q for q in range(600, 571 + kap + 2) if q % 15 in (0, 1, 7) or q > 945]:
            s = pd.Timestamp(f"{x} {m // 60:02d}:{m % 60:02d}:04", tz=NY)
            try: B = P.bugunku(sem, g, s); O, F = P.sinyaller(B, g, min(m - 571, kap), kap); P.adim(ay, d, g, s, O, F, kap)
            except Exception as e: P.traceback.print_exc(); d["hata"] = str(e)
        P.CV.bugun = al; out[x][tur] = {"veri": str(P.CV.DURUM["tam"]), "hata": d.get("hata"), "sn": round(time.time() - ts), "kombi": {k: {"acik": list(R["acik"]), "kapali": [[p["anahtar"], p["yon"], p["neden"], p["hisse_giris"], p.get("hisse_cikis")] for p in R["kapali"]], "kacan": R["kacan"]} for k, R in d["kombi"].items()}}
        print(x, tur, json.dumps(out[x][tur], ensure_ascii=False), flush=True)
    t0 = pd.Timestamp(f"{x} 09:30", tz=NY); B = P.barlar(sem, "sip", t0.tz_convert("UTC"), (t0 + pd.Timedelta(minutes=391)).tz_convert("UTC")); O, _ = P.sinyaller(B, g, kap, kap); out[x]["gun_sonu"] = O; print(x, "gun sonu", O, flush=True)
# opsiyon teklifi: OPRA geliyor mu
import importlib; P2 = importlib.reload(P); P2.OT.headers.update(P2.T.OTURUM.headers); f = P2.son_islem(["SPY"])["SPY"][1]; v = P2.vadeler("SPY", date(2027, 1, 4), f); c = P2.kontrat("SPY", v[0], "C", f); out["opsiyon"] = {"fiyat_var": bool(f), "vade": [str(a) for a in v[:3]], "kontrat": c[0], "teklif_opra": P2.teklif(c[0])[1] > 0, "teklif_eski": P2.teklif(c[0], P2.veri_al)[1] > 0}; print(out["opsiyon"])
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
