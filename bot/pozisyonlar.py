# -*- coding: utf-8 -*-
"""Pozisyon sayfasinin (docs/pozisyonlar.html) tek veri dosyasini yazar: docs/veri/pozisyonlar.json
Sadece okur: gun_*.json (canli sanal defter), gecmis/ (replay), bullbear/yildizlar/portfoy/ikili listeleri, paper_durum.json.
Strateji hesaplamaz, emir gondermez, diger dosyalara dokunmaz.
Acik pozisyonlarin primi her calismada 'iz' olarak eklenir (15 dakikalik prim yolu).
Kullanim: python bot/pozisyonlar.py"""
import os, json, glob, re

KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "veri")
CIKTI = os.path.join(KOK, "pozisyonlar.json")
KOLON = ["gun", "sym", "yon", "strike", "vade", "giris", "cikis", "p0", "p1", "net", "strateji", "aday_sayisi", "replay", "adaylar"]      # adaylar: izlemedigimiz pozisyonu acan aday numaralari (grafigi icin)


def oku(ad, yoksa=None):
    p = os.path.join(KOK, ad)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else yoksa


def kisalt(ad):
    """'Y2 · RSI 9 · Aday 52.5 · Onay 57.5 · 30 dk' -> 'Y2 · RSI 9 · 52,5/57,5 · 30 dk'"""
    m = re.match(r"Y2 · RSI (\S+) · Aday (\S+) · Onay (\S+) · (\d+) dk", ad)
    if m:
        r = f"Y2 · RSI {m[1]} · {m[2]}/{m[3]} · {m[4]} dk"
    else:
        m = re.match(r"Y1 · Aday (\S+) · Radar (\S+) · Onay (\S+) · (\d+) dk", ad)
        r = f"Y1 · RSI {m[1]}/{m[2]}/{m[3]} · {m[4]} dk" if m else ad
    return r.replace(".", ",")


def izlenenler():
    """Izledigimiz stratejiler: (sembol, aday, filtre) basina tek kayit; hangi listelerde ve kombinasyonlarda oldugu."""
    S, ix = [], {}

    def al(sym, aday, filtre, ad, taraf):
        k = (sym, aday, filtre)
        if k not in ix:
            ix[k] = len(S)
            S.append({"sym": sym, "aday": aday, "f": filtre, "ad": kisalt(ad), "kisa": None, "t": taraf, "l": [], "no": [], "bt": None})
        return ix[k]

    for b in oku("bullbear.json", []):
        s = S[al(b["sembol"], b["aday"], b["filtre"], b["strateji"], b["taraf"])]
        s["no"].append(b["no"])
        if b["liste"] not in s["l"]:
            s["l"].append(b["liste"])
        s["bt"] = [round(b["bt"]["toplam"]), b["bt"]["kaz"]]
    for y in oku("yildizlar.json", []):
        s = S[al(y["sembol"], y["aday"], y["filtre"], y["strateji"], "yildiz")]
        s["l"].append("⭐ Yıldız")
    K = []
    ayar = oku("paper_ayar.json", {})
    for ad, d in (("ikili.json", oku("ikili.json")), ("portfoy.json", oku("portfoy.json"))):
        if not d:
            continue
        for u in d["uyeler"].values():
            S[al(u["sembol"], u["aday"], u["filtre"], u["strateji"], u["taraf"])]["kisa"] = u["kisa"]
        for p in d["portfoyler"]:
            n = len(p["uyeler"])
            uy = [ix[(d["uyeler"][k]["sembol"], d["uyeler"][k]["aday"], d["uyeler"][k]["filtre"])] for k in p["uyeler"]]
            K.append({"ad": f"{n}'{ {2: 'li', 3: 'lü', 4: 'lü', 5: 'li'}[n] } #{p['sira']}", "n": n, "u": uy,
                      "paper": ad == "portfoy.json" and ayar.get("portfoy_sira") == p["sira"]})
    for s in S:
        s["kisa"] = s["kisa"] or f"{s['sym']} {s['ad'].split(' · ')[0]} {s['ad'].split(' · ')[1]}"
    return S, ix, K


def main():
    oz = oku("ozet.json")
    F = oz["filtreler"]
    S, ix, K = izlenenler()
    bit = {}                                            # (sembol, aday) -> [(filtre biti, strateji no)]
    for (sym, aday, f), i in ix.items():
        if f in F:
            bit.setdefault((sym, aday), []).append((F.index(f), i))
    eski = oku("pozisyonlar.json", {}) or {}
    iz = eski.get("iz", {})
    canli = sorted(glob.glob(os.path.join(KOK, "gun_*.json")))
    cgun = {os.path.basename(p)[4:14] for p in canli}
    replay = [p for p in sorted(glob.glob(os.path.join(KOK, "gecmis", "gun_*.json"))) if os.path.basename(p)[4:14] not in cgun]
    satir, son = [], None
    for dosya, rp in [(p, 1) for p in replay] + [(p, 0) for p in canli]:
        G = json.load(open(dosya, encoding="utf-8")); gun = G["tarih"]
        if not rp:
            son = G
        for sym, d in G["S"].items():
            P = {}
            for r in d.get("I", []):
                k = (r[4], r[5], r[2], r[3])
                q = P.setdefault(k, [r[6], r[7], r[8], set(), set()])
                q[4].add(r[0])
                q[3].update(i for (b, i) in bit.get((sym, r[0]), []) if (r[1] >> b) & 1)
            for r in d.get("A", []):
                k = (r[3], r[4], r[2], None)
                q = P.setdefault(k, [r[5], r[6], r[7], set(), set()])
                q[4].add(r[0])
                q[3].update(i for (b, i) in bit.get((sym, r[0]), []) if (r[1] >> b) & 1)
            for (yon, strike, giris, cikis), (p0, p1, net, st, ad) in P.items():
                if rp and not st:
                    continue
                satir.append([gun, sym, yon, strike, d.get("vade"), giris, cikis, p0, p1, net, sorted(st), len(ad), rp] + ([] if st else [sorted(ad)]))
                if cikis is None and st and p1 is not None:
                    yol = iz.setdefault(f"{gun}|{sym}|{yon}|{strike}|{giris}", [])
                    if not yol or yol[-1][0] != G["veri_son"]:
                        yol.append([G["veri_son"], p1])
    satir.sort(key=lambda z: (z[0], z[5], z[1]))
    pd_ = oku("paper_durum.json")
    cik = {"guncel": son["guncelleme"], "veri_son": son["veri_son"], "gun": son["tarih"], "tamam": son["tamam"], "gecikme_dk": oz.get("gecikme_dk", 16),
           "canli_bas": min(cgun), "kolon": KOLON, "strateji": [{k: v for k, v in s.items() if k != "aday"} for s in S], "kombi": K, "poz": satir, "iz": iz,
           "paper": pd_, "paper_ayar": {k: oku("paper_ayar.json", {}).get(k) for k in ("aktif", "portfoy_sira", "adet", "son_giris", "zorla_kapat")},
           "rejim": {s: d.get("rejim") for s, d in son["S"].items()}}
    json.dump(cik, open(CIKTI, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"pozisyonlar.json: {len(satir)} pozisyon, {sum(1 for z in satir if z[6] is None)} acik, {len(S)} izlenen strateji, {len(K)} kombinasyon, {os.path.getsize(CIKTI) // 1024} KB")
    try:                                                # hisse grafigi verisi (sayfa icin). Hata olsa da pozisyon dosyasi yazilmis olur.
        import pozisyon_grafik
        pozisyon_grafik.main()
    except BaseException as e:
        print("hisse grafigi yazilamadi:", type(e).__name__, e)


if __name__ == "__main__":
    main()
