# -*- coding: utf-8 -*-
"""docs/ticker/veri/*.json -> liste.json (sayfanin karsilastirma tablosu)"""
import glob, json, os
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "ticker", "veri")


def main():
    out = []
    for f in sorted(glob.glob(os.path.join(K, "*.json"))):
        if os.path.basename(f) == "liste.json":
            continue
        d = json.load(open(f, encoding="utf-8")); z = {k: d.get(k) for k in ("sym", "ad", "tarih", "gun", "kontrat", "hareket", "kapsama", "hata")}; z["uyari"] = [x[0] for x in d.get("uyari", [])]
        for k in ("bull", "bear"):
            L = (d.get("kategori") or {}).get(k, {}).get("kar") or []
            if L:
                s = d["strateji"][L[0]]; e = [x[k]["kar"][1] for x in d.get("sinav", []) if "kar" in x[k]]; z[k] = {"u": s["u"], "top": s["top"], "t26": s["t26"], "kaz": s["kaz"], "sinav": e}
        out.append(z)
    json.dump(out, open(os.path.join(K, "liste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print(len(out), "deger listede")


if __name__ == "__main__":
    main()
