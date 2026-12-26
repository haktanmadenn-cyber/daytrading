# -*- coding: utf-8 -*-
"""SAMURAI TICKER TARAMASI: bir deger girilir; kume tablosundaki butun unsurlar (17.776 tunel ayari x 68 filtre) Subat 2024'ten bugune gercek opsiyon fiyatiyla denenir,
bull (her gun) ve bear (sadece ayi gunleri) icin kategorilerin en iyileri cikar. Emir gondermez; panele, listelere ve botlara dokunmaz.
Kullanim: python bot/ticker/tara.py --sembol SOFI --cikti docs/ticker/veri"""
import argparse, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import motor as M, tk_sec as SC, fiyat
from motor import KI, T

SEMBOL = re.compile(r"^[A-Z]{1,5}(\.[A-Z])?$")
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def isim(sym):
    try:
        for a in json.load(open(os.path.join(KOK, "docs", "ticker", "semboller.json"), encoding="utf-8")):
            if a[0] == sym:
                return a[1], a[2]
    except OSError:
        pass
    return "", ""


def seriler(dg, o, kontrat):
    """kombinasyon hesabi icin: kategori birincilerinin ve sinavda secilenlerin gun gun sonucu (her islem 100 $)"""
    en = {k: {kt: L[0] for kt, L in o["kategori"][k].items() if L} for k in ("bull", "bear")}; sn = {x["kesim"]: {k: {kt: v[2] for kt, v in x[k].items() if kt != "_"} for k in ("bull", "bear")} for x in o["sinav"]}
    s = {}
    for i in sorted({i for d in [en, *sn.values()] for k in d.values() for i in k.values()}):
        v = dg.seri(*divmod(int(i[1:]), M.NF), int(i[0] == "e")); j = np.flatnonzero(v); s[i] = [j.tolist(), [round(float(x), 1) for x in v[j]]]
    return {"gun": dg.gl, "kontrat": kontrat, "en": en, "sinav": sn, "s": s}


def hazirla(V, isci):
    """V: veri.yukle ciktisi -> sayfanin okudugu sozluk"""
    sym = V["sym"]; dg = M.Deger(sym, V["D"], V["agun"], V["ops"], V["strik"], V["gecerli"], V["ayi"])
    if dg.G < 60:
        raise ValueError(f"opsiyonu düzenli işlem gören gün sayısı {dg.G}, test için az")
    fiyat.uygula(dg, V["ops"], V["vade"])                                    # son islem fiyati sinyal anina tasinir (fiyat.py)
    H = dg._tf(30); a = H["a"]; son = set(dg.gv[-20:].tolist()); f = []
    for i in range(H["m"].N):
        g, k = int(a["gun"][i]), int(a["kix"][i])
        if g in son and k >= 0:
            for t in (0, 1):
                x = dg.P[dg.yer[g] + (t * dg.nk[g] + k) * 390 + dg.dk[a["e"][i]]]
                if np.isfinite(x) and x > 0:
                    f.append(float(x) * 100)
    G = V["gunluk"]; ar = ((G.h - G.l) / G.o * 100).tail(63).mean(); vd = [(V["vade"][V["agun"][i]] - V["agun"][i]).days for i in dg.gv if V["vade"][V["agun"][i]]]; ad, borsa = isim(sym)
    o = SC.sec(dg, isci); hac = [V["kal"][V["agun"][i]][3] for i in dg.gv]
    out = {"sym": sym, "ad": ad, "borsa": borsa, "tarih": pd.Timestamp.now(tz="Europe/Istanbul").strftime("%Y-%m-%d %H:%M"), "ilk": dg.gl[0], "son": dg.gl[-1], "gun": dg.G, "atlanan": dg.ngun - dg.G, "ayi_gun": int(dg.ayi[dg.gv].sum()), "ay": len(dg.aylar),
           "fiyat": round(float(G.c.iloc[-1]), 2), "kontrat": SC.r_(np.mean(f)) if f else None, "hareket": round(float(ar), 1), "ops_hacim": SC.r_(np.median(hac)), "vade": {"ort": round(float(np.mean(vd)), 1), "sifir": SC.r_(100 * np.mean(np.array(vd) == 0)), "uzun": SC.r_(100 * np.mean(np.array(vd) > 10))},
           "deneme": len(M.S) * M.NF, "bolunme": M.duz.BOLUNME.get(sym) or [], "hafta": [dg.gl[h] for h in list(range(4, dg.G, 5)) + ([dg.G - 1] if (dg.G - 1) % 5 != 4 else [])], **o}
    b, r = (o["kategori"][k]["kar"][:1] for k in ("bull", "bear"))
    out["birlikte"] = SC.ikili(dg, int(b[0][1:]), int(r[0][1:])) if b and r else None
    u = []
    if out["gun"] < 300: u.append(["kisa", f"Geçmişi kısa: {out['gun']} gün. Sonuç az veriye dayanıyor."])
    if out["kapsama"] < 75: u.append(["sig", f"Opsiyonu sığ: 100 sinyalden {100 - out['kapsama']} tanesinde son 15 dakikada hiç işlem yok. Almak ya da satmak zor olabilir."])
    if out["kontrat"] and out["kontrat"] < 100: u.append(["ucuz", f"Kontratı ucuz, ortalama {out['kontrat']} $. 100 $ altı kontratlar geçmişte çoğu çeyrekte kaybettirdi."])
    if out["vade"]["uzun"] > 50: u.append(["aylik", "Haftalık vadesi yok ya da seyrek. En yakın aylık vade kullanıldı, kontrat daha pahalı ve daha yavaş."])
    for k, x in (("bull", "bull"), ("bear", "bear")):
        if not o["kategori"][k]["kar"]: u.append([k, f"Yeterli işlem yapan ve kârda kalan {x} ayarı çıkmadı."])
    out["uyari"] = u; return out, {"sym": sym, "ad": ad, "tarih": out["tarih"], **seriler(dg, o, out["kontrat"])}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sembol", required=True); ap.add_argument("--cikti", required=True); a = ap.parse_args(); sym = a.sembol.strip().upper(); t0 = time.time()
    if not SEMBOL.match(sym):
        sys.exit("gecersiz sembol")
    os.makedirs(a.cikti, exist_ok=True); dosya = os.path.join(a.cikti, f"{sym}.json")
    import veri
    seri = None
    try:
        out, seri = hazirla(veri.yukle(sym), int(os.environ.get("ISCI", "4")))
    except (ValueError, RuntimeError) as e:
        ad, borsa = isim(sym); mesaj = str(e); print("OLMADI", sym, mesaj, flush=True)
        if "Alpaca 4" in mesaj: mesaj = "bu sembol veri kaynağında bulunamadı"
        out = {"sym": sym, "ad": ad, "borsa": borsa, "tarih": pd.Timestamp.now(tz="Europe/Istanbul").strftime("%Y-%m-%d %H:%M"), "hata": mesaj}
    if seri:
        os.makedirs(os.path.join(a.cikti, "seri"), exist_ok=True); json.dump(seri, open(os.path.join(a.cikti, "seri", f"{sym}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(out, open(dosya, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print(sym, "yazildi", os.path.getsize(dosya) // 1024, "KB,", round(time.time() - t0), "sn", flush=True)
    for k in ("bull", "bear"):
        for kt, L in (out.get("kategori") or {}).get(k, {}).items():
            if L:
                s = out["strateji"][L[0]]; print(f"  {k:4s} {kt:9s} {M.ad(s['i'] // M.NF)} | {M.FAD[s['i'] % M.NF]} | {s['top']:+d} (26: {s['t26']:+d}) gun {s['gun']} kaz %{s['kaz']} r2 {s['r2']} dd {s['dd']} kontrat {s['kontrat']}", flush=True)
    for x in out.get("sinav", []):
        print("  sinav", x["kesim"], x["gun"], "gun", {k: {a_: b_[1] for a_, b_ in x[k].items() if a_ != "_"} | {"rastgele": x[k]["_"][0]} for k in ("bull", "bear")}, flush=True)


if __name__ == "__main__":
    main()
