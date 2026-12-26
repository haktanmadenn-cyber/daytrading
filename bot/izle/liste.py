# -*- coding: utf-8 -*-
"""Canli oynatilacak stratejiler: yeni kombinasyon havuzunun tamami + ayri teste konan 13 yeni hissenin butun kategori birincileri. Bir kez yazilir (dondurulmus).
-> bot/izle/liste.json (motor icin), docs/izle/veri/strateji.json (sayfa icin)"""
import json, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); DOCS = os.path.join(BU, "..", "..", "docs"); sys.path.insert(0, os.path.join(BU, "..", "ticker"))
YENI = "HOOD ASTS SPCX SKHY NBIS CRWV SHOP CRCL IONQ IREN RDDT CVNA ORCL".split(); KAT = ["kar", "istikrar", "basari", "denge", "guven", "saglam", "kucuk", "yildiz"]


def main():
    import kombi as K, tk_sec as SC
    H = json.load(open(os.path.join(BU, "havuz.json"), encoding="utf-8")); S = {}; T = {}; yer = {}
    for x in H["uye"]:
        toplam = sorted(x["r"], reverse=True); n = sum(x["r"]); S[x["id"]] = {**{k: x[k] for k in ("sym", "t", "kisa", "u", "kon", "kay", "kat", "seyrek")}, "kar": round(n * x["kon"][1] / 100), "tek": round(100 * toplam[0] / n) if n > 0 else 0}; yer[(x["sym"], x["t"], x["i"])] = x["id"]
    ids = [{"id": x["id"], "sym": x["sym"], "t": x["t"], "i": x["i"]} for x in H["uye"]]
    for s in YENI:
        Q = json.load(open(os.path.join(DOCS, "ticker", "seri", f"{s}.json"), encoding="utf-8")); V = json.load(open(os.path.join(DOCS, "ticker", "veri", f"{s}.json"), encoding="utf-8")); T[s] = {"ad": V["ad"], "kontrat": V["kontrat"], "gun": V["gun"], "yuzde": [V["genel"][k]["usd"] for k in ("bull", "bear")], "k": {}}
        for t, ad in enumerate(("bull", "bear")):
            T[s]["k"][ad] = {}
            for kt in KAT:
                i = Q["en"][ad].get(kt)
                if not i: continue
                a = (s, t, int(i[1:]))
                if a not in yer:
                    r = sorted(Q["s"][i][1], reverse=True); n = sum(r); k = int(round(Q["kontrat"])); u = SC.unsur(a[2]); yer[a] = f"{s}:{i}"; S[yer[a]] = {"sym": s, "t": t, "kisa": K.kisa(s, u), "u": u, "kon": [k, k], "kay": "yeni", "kat": [kt], "seyrek": 0, "kar": round(n * k / 100), "tek": round(100 * r[0] / n) if n > 0 else 0}; ids.append({"id": yer[a], "sym": s, "t": t, "i": a[2]})
                T[s]["k"][ad][kt] = [yer[a], [x[ad][kt][3] for x in V["sinav"] if kt in x[ad]]]      # gecmis sinavi: sonraki yari yil, 1 kontrat $
    ond = lambda v: f"{v:g}".replace(".", ","); PK = {"G": "14:00", "D": "dar", "Y": "yapışık", "U": "yön", "A": "0,5 ATR", "V": "dün", "H": "HY"}; fl = lambda u: "+".join(PK[q] for q in u["f"]) or "filtresiz"      # ayni kisa adlilar ayirt edilsin
    EK = [lambda u: f"giriş {ond(u['gir'])}", lambda u: f"çıkış {ond(u['cik'])}", fl, lambda u: f"{ond(u['gir'])}/{ond(u['cik'])}", lambda u: f"giriş {ond(u['gir'])}, {fl(u)}", lambda u: f"çıkış {ond(u['cik'])}, {fl(u)}", lambda u: f"{ond(u['gir'])}/{ond(u['cik'])}, {fl(u)}"]; G = {}
    for i, x in S.items():
        if x["kay"] != "temel": G.setdefault((x["kisa"], x["t"]), []).append(i)
    for L in G.values():
        if len(L) > 1:
            f = next((f for f in EK if len({f(S[i]["u"]) for i in L}) == len(L)), EK[-1])
            for i in L: S[i]["kisa"] += f" ({f(S[i]['u'])})"
    yaz = lambda f, x: json.dump(x, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); yaz(os.path.join(BU, "liste.json"), ids); os.makedirs(os.path.join(DOCS, "izle", "veri"), exist_ok=True); yaz(os.path.join(DOCS, "izle", "veri", "strateji.json"), {"s": S, "yeni": T})
    print(len(ids), "strateji,", len({x["sym"] for x in ids}), "hisse; yeni teste konan", len({i[0] for t in T.values() for k in t["k"].values() for i in k.values()}))


if __name__ == "__main__":
    main()
