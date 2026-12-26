# -*- coding: utf-8 -*-
"""docs/ticker/veri/*.json -> liste.json: sayfanin karsilastirma tablosu ve kategorilerin sinav karnesi"""
import glob, json, os
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "ticker", "veri")
KAT = ["kar", "istikrar", "basari", "denge", "guven", "saglam", "kucuk", "yildiz"]


def olcu(q, s):
    """kategorinin kendi olcusu (sayfada kârin altinda yazar, siralamada kullanilir)"""
    return {"kar": s["top"], "istikrar": s["r2"], "basari": s["kaz"], "denge": s["kaz"], "guven": round(s["top"] / max(s["dd"], 100), 1), "saglam": s["top"] - s["ilk5"],
            "kucuk": round(s["usd"] / max(s["kontrat"] + 1.5 * s["usd_dd"], 1), 1), "yildiz": s["p10"]}[q]


def main():
    out, S = [], {k: {x: [] for x in KAT + ["_"]} for k in ("bull", "bear")}
    for f in sorted(glob.glob(os.path.join(K, "*.json"))):
        if os.path.basename(f) == "liste.json":
            continue
        d = json.load(open(f, encoding="utf-8")); z = {k: d.get(k) for k in ("sym", "ad", "tarih", "gun", "kontrat", "hareket", "kapsama", "hata")}; z["uyari"] = [x[0] for x in d.get("uyari", [])]; z["yuzde"] = [((d.get("genel") or {}).get(k) or {}).get("usd") for k in ("bull", "bear")]      # 1 kontratla kazandiran ayar yuzdesi
        for k in ("bull", "bear"):
            for x in d.get("sinav", []):
                if x[k]["_"][0] is not None:
                    S[k]["_"].append((x[k]["_"][0], x[k]["_"][1] / 100))
                for q in KAT:
                    if q in x[k]:
                        S[k][q].append((x[k][q][1], float(x[k][q][1] > 0)))
            z[k] = {}
            for q in KAT:
                L = (d.get("kategori") or {}).get(k, {}).get(q) or []
                if L:
                    s = d["strateji"][L[0]]; z[k][q] = {"u": s["u"], "top": s["top"], "o": olcu(q, s), "sinav": [x[k][q][1] for x in d.get("sinav", []) if q in x[k]]}
        out.append(z)
    karne = {k: {q: [round(sum(a for a, _ in v) / len(v)), round(100 * sum(b for _, b in v) / len(v)), len(v)] for q, v in S[k].items() if v} for k in S}   # kategori -> [sonraki yari yil ortalama $, % karda, sinav sayisi]; _ = rastgele ayar
    json.dump({"karne": karne, "degerler": out}, open(os.path.join(K, "liste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print(len(out), "deger listede")


if __name__ == "__main__":
    main()
