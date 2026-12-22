# -*- coding: utf-8 -*-
"""GECMIS SAYFASI VERISI (docs/gecmis): izlenen her strateji ve kombinasyonun 2,8 yillik islemleri.
Kaynak: docs/uzun/gercek ve docs/uzun/gercek_yildiz (gercekci.py dokumleri). Yeni test yapmaz, kurallara dokunmaz.
Kapsam panelin 'BT' sutunlariyla ayni: 2024-02-01 .. 2026-12-10, opsiyon verisi eksik gunler haric, bear sadece ayi gunleri.
Sonunda her rakami paneldeki BT rakamiyla karsilastirir; tutmayan varsa hata verir.
Kullanim: python bot/gecmis_veri.py"""
import os, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import defaultdict
from datetime import date
import sinyal                                                # strateji ve kombinasyon listesi, numaralar panelle ayni

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
oku = lambda *p: json.load(open(os.path.join(KOK, *p), encoding="utf-8"))
BAS, BIT = "2024-02-01", "2026-12-10"
MIN_P0 = .05                                                 # uzun taramanin kurali: giris primi 0,05 $ altindaysa islem sayilmaz
YIL_BT = {"y-1": -15, "y-2": -118, "y-3": 462, "y-4": 985, "y-5": 656, "y-6": -38}   # uzun taramadaki degerler (konum.py), denetim icin
YEDEK = {"MU": 720, "NVDA": 109, "TSM": 805}                 # bugunku ATM kontrat fiyati ($); digerleri portfoy dosyalarindan


def net(p0, p1):
    return (max(p1 - .02, 0) - (p0 + .02)) * 100 - .10


def main():
    S, K = sinyal.S, sinyal.KOMBI; BB, PF, IK, BBG = oku("veri", "bullbear.json"), oku("veri", "portfoy.json"), oku("veri", "ikili.json"), oku("uzun", "bb_gunluk.json")
    H = {}
    for kl, on in (("gercek", "s"), ("gercek_yildiz", "y")):
        for f in glob.glob(os.path.join(KOK, "uzun", kl, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            for s in d["stratejiler"]:
                if s["varyant"] == "ham":
                    for n in s["nolar"]:
                        H[(on, n)] = (d, s)
    fy = {**YEDEK, **{u["sembol"]: u["kontrat"] for u in IK["uyeler"].values()}, **{u["sembol"]: u["kontrat"] for u in PF["uyeler"].values()}}
    gunler = sorted({g for d, _ in H.values() for g in d["gunler"] if BAS <= g <= BIT}); gi = {g: i for i, g in enumerate(gunler)}
    test = sorted({g for t in BBG["tarih"].values() for g in t}); os.makedirs(os.path.join(KOK, "gecmis", "veri"), exist_ok=True)
    SL, GUN = [], []                                         # GUN[i]: {gun ix: getiri orani toplami}
    for i, x in enumerate(S):
        d, s = H[("s", x["no"][0])] if x["no"] else H[("y", int(x["kod"].split("-")[1]))]; L, o, eksik, ucuz = [], defaultdict(float), 0, 0
        for t in s["islem"]:
            g = d["gunler"][t[0]]
            if not BAS <= g <= BIT or (x["bear"] and d["rejim"][t[0]] != 1):
                continue
            if not d["gecerli"][t[0]]:
                eksik += 1; continue
            if t[6] < MIN_P0 - 1e-9:
                ucuz += 1; continue
            v = d["vade"][t[0]]; L.append([gi[g], t[1], t[2], t[3], t[4], t[6], t[7], t[18], t[19], (date.fromisoformat(v) - date.fromisoformat(g)).days if v and v != "None" else None]); o[gi[g]] += net(t[6], t[7]) / t[6]
        json.dump({"i": L}, open(os.path.join(KOK, "gecmis", "veri", f"{x['kod']}.json"), "w", encoding="utf-8"), separators=(",", ":")); GUN.append(o)
        acik = [k for k, g in enumerate(d["gunler"]) if BAS <= g <= BIT]
        SL.append({"kod": x["kod"], "isim": x["isim"], "no": x["no"], "sym": x["sym"], "kisa": x["kisa"], "ad": x["ad"], "f": x["f"], "t": x["t"], "k": fy[x["sym"]], "sec": "2026-12-10" if x["t"] == "yildiz" else "2026-12-17",
                   "bol": [[b, round(r)] for b, r in d["bolunme"] if BAS <= b <= BIT], "eksikGun": sum(1 for k in acik if not d["gecerli"][k]), "ucuz": ucuz, "ayiGun": sum(1 for k in acik if d["rejim"][k] == 1 and d["gecerli"][k]) if x["bear"] else None})

    def ozet(uy, kon):
        D, ay = defaultdict(float), defaultdict(float)
        for u, k in zip(uy, kon):
            for g, v in GUN[u].items():
                D[g] += v * k / 100; ay[gunler[g][:7]] += v * k / 100
        c = m = dd = 0
        for g in sorted(D):
            c += D[g]; m = max(m, c); dd = min(dd, c - m)
        return {"kar": round(c), "dd": round(dd), "zay": sum(v < 0 for v in ay.values()), "ay": len(ay), "kay": round(min(ay.values()))}
    for i, s in enumerate(SL):
        s["o"] = ozet([i], [s["k"]]); s["y"] = round(sum(GUN[i].values()))
    pk = {f"{p['k']}-{p['sira']}": (p, PF["uyeler"]) for p in PF["portfoyler"]} | {f"2-{p['sira']}": (p, IK["uyeler"]) for p in IK["portfoyler"]}
    KL, fark = [], []
    for k in K:
        p, U = pk[k["kod"]]; kon = []
        for u in k["u"]:                                     # her uyenin panelde kullanilan kontrat fiyati
            e = next(q for q in p["uyeler"] if (U[q]["sembol"], U[q]["no"]) == (S[u]["sym"], U[q]["no"]) and U[q]["no"] in S[u]["no"]); kon.append(U[e]["kontrat"])
        o = ozet(k["u"], kon); KL.append({"kod": k["kod"], "ad": k["ad"], "u": k["u"], "k": kon, "gerek": p["bt"]["gerek"], "o": o}); b = p["bt"]
        if abs(o["kar"] - b["kar"]) > 10 or (k["n"] > 2 and (abs(o["dd"] - b["dusus"]) > 3 or o["zay"] != b["zarar_ay"] or abs(o["kay"] - b["kotu_ay"]) > 3)):
            fark.append((k["ad"], o, {q: b[q] for q in ("kar", "dusus", "zarar_ay", "kotu_ay")}))
    for s in SL:
        for n in s["no"]:
            b = next(z for z in BB if z["no"] == n)["bt"]["toplam"]; s["bt"] = round(b)
            if abs(b - s["y"]) > max(5, .03 * abs(b)):
                fark.append((s["isim"], s["y"], b))
    fark += [(s["isim"], s["y"], YIL_BT[s["kod"]]) for s in SL if s["kod"] in YIL_BT and abs(s["y"] - YIL_BT[s["kod"]]) > 3]
    json.dump({"test": {"bas": test[0], "bit": test[-1], "gun": len(test)}, "canli": "2026-12-09", "gun": gunler, "strateji": SL, "kombi": KL}, open(os.path.join(KOK, "gecmis", "veri", "liste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("strateji", len(SL), "kombinasyon", len(KL), "islem", sum(len(json.load(open(os.path.join(KOK, "gecmis", "veri", s["kod"] + ".json")))["i"]) for s in SL), "| panelle tutmayan:", len(fark))
    for f in fark:
        print("  ", f)
    return 1 if fark else 0


if __name__ == "__main__":
    sys.exit(main())
