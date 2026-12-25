# -*- coding: utf-8 -*-
"""docs/ticker/veri/*.json -> liste.json: sayfanin karsilastirma tablosu ve kategorilerin sinav karnesi"""
import glob, json, os
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "ticker", "veri")
KAT = ["kar", "istikrar", "basari", "denge", "guven", "saglam", "kucuk", "yildiz"]


def main():
    out, S = [], {k: {x: [] for x in KAT + ["_"]} for k in ("bull", "bear")}
    for f in sorted(glob.glob(os.path.join(K, "*.json"))):
        if os.path.basename(f) == "liste.json":
            continue
        d = json.load(open(f, encoding="utf-8")); z = {k: d.get(k) for k in ("sym", "ad", "tarih", "gun", "kontrat", "hareket", "kapsama", "hata")}; z["uyari"] = [x[0] for x in d.get("uyari", [])]
        for k in ("bull", "bear"):
            for x in d.get("sinav", []):
                if x[k]["_"][0] is not None:
                    S[k]["_"].append((x[k]["_"][0], x[k]["_"][1] / 100))
                for q in KAT:
                    if q in x[k]:
                        S[k][q].append((x[k][q][1], float(x[k][q][1] > 0)))
            L = (d.get("kategori") or {}).get(k, {}).get("kar") or []
            if L:
                s = d["strateji"][L[0]]; e = [x[k]["kar"][1] for x in d.get("sinav", []) if "kar" in x[k]]; z[k] = {"u": s["u"], "top": s["top"], "t26": s["t26"], "kaz": s["kaz"], "sinav": e}
        out.append(z)
    karne = {k: {q: [round(sum(a for a, _ in v) / len(v)), round(100 * sum(b for _, b in v) / len(v)), len(v)] for q, v in S[k].items() if v} for k in S}   # kategori -> [sonraki yari yil ortalama $, % karda, sinav sayisi]; _ = rastgele ayar
    json.dump({"karne": karne, "degerler": out}, open(os.path.join(K, "liste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print(len(out), "deger listede")


if __name__ == "__main__":
    main()
