# -*- coding: utf-8 -*-
"""Panelin her yerinden acilan detay penceresinin (docs/detay) verisi: her hissenin butun stratejilerinin islemleri, gunluk 5 dakikalik fiyat yolu, kod -> strateji eslemesi.
python bot/v11/detay_yaz.py HAM_KLASOR      (docs/detay/veri: v1.0'in testi, butun sayfalar)
python bot/v11/detay_yaz.py HAM_KLASOR n    (docs/detay/veri/n: v1.1'in testi, cizgiye ilk degmede cikis. "Vade gunu islem acma" kurali da bundan suzulur)
python bot/v11/detay_yaz.py HAM_KLASOR s    (docs/detay/veri/s: v1.1, vade gunu bir sonraki vadeyi al). Fiyat yolu ve kod eslemesi ortak"""
import glob, json, os, sys
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.abspath(os.path.join(BU, "..", "..")); DOCS = os.path.join(KOK, "docs"); CIK = os.path.join(DOCS, "detay", "veri")
FIL = {"G": "girişler 14:00’e kadar", "D": "dar bölgede girme", "Y": "çizgiler yapışıkken girme", "U": "çizgiler aynı yönde", "A": "çizgiden 0,5 ATR uzakta", "V": "fiyat dünün VWAP’ının doğru yanında", "H": "düşük hacimde ve testerede girme"}
oku = lambda *a: json.load(open(os.path.join(*a), encoding="utf-8")); yaz = lambda x, *a: json.dump(x, open(os.path.join(*a), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
vir = lambda x: f"{x:g}".replace(".", ","); KURAL_BAS = "2026-12-30"


KUTU = "!#$%&()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]^_`abcdefghijklmnopqrstuvwxyz{|}~"; NK = len(KUTU); IX = {c: i for i, c in enumerate(KUTU)}


def son_fiyat(z):
    """5 dakikalik fiyat yolunun (test.py: [en dusuk, en yuksek, yazi]) son noktasi"""
    lo, hi, k = z; return lo + (IX[k[-2]] * NK + IX[k[-1]]) / (NK * NK - 1) * (hi - lo)


def kisa(sym, u): return f"{sym} {'' if u['y'] == 'Y2' else u['y'] + ' '}RSI {'/'.join(map(str, u['rsi']))}" + ("" if u["mum"] == 30 else " · günlük" if u["mum"] == 390 else f" · {u['mum']}dk")


def acik(u): return f"{'Günlük' if u['mum'] == 390 else str(u['mum']) + ' dakikalık'} mum, RSI {'/'.join(map(str, u['rsi']))}, giriş {vir(u['gir'])}, çıkış {vir(u['cik'])}" + (f", süzgeç: {', '.join(FIL[q] for q in u['f'])}" if u["f"] else ", süzgeç yok")


def main(ham, kural=""):
    IK = kural in ("n", "s"); hedef = os.path.join(CIK, kural) if IK else CIK; os.makedirs(os.path.join(CIK, kural if IK else "yol"), exist_ok=True); V11 = {z[x["alan"].index("k")] for r in ("", "atla", "sonraki") for f in [os.path.join(DOCS, "v11", "veri", r, "strateji.json")] if os.path.exists(f) for x in [oku(f)] for z in x["s"]}; L = oku(DOCS, "gecmis", "veri", "liste.json"); IZ = oku(DOCS, "izle", "veri", "strateji.json")["s"]; IL = {x["id"]: f"{x['sym']}:{'ue'[x['t']]}{x['i']}" for x in oku(KOK, "bot", "izle", "liste.json")}
    ekf = os.path.join(BU, "canli_ek.json"); EK = {x["id"]: x.get("b", "2026-12-29") for x in oku(ekf)} if os.path.exists(ekf) else {}; IL.update({k: k for k in EK})      # v1.1 listeleri icin sonradan izlemeye alinanlar -> canli takibin basladigi gun
    P7 = {k: f"{v[0]}:{'ue'[v[1]]}{v[2]}" for k, v in oku(BU, "panel70.json").items()}; GS = {s["kod"]: s for s in L["strateji"]}; tersi = {}; izi = {}
    for k, a in P7.items(): tersi.setdefault(a, []).append(k)
    for i, a in IL.items(): izi.setdefault(a, []).append(i)
    bilinen, top = set(), 0
    for f in sorted(glob.glob(os.path.join(ham, "islem_*.json"))):
        X = oku(f); s = X["sym"]; al = {k for k in set(X["id"].values()) | {a.split(":")[1] for a in V11 if a.startswith(s + ":")} if k in X["s"]} if IK else set(X["id"].values()) | {f"{t}{i}" for t, ad in (("u", "bull"), ("e", "bear")) for v in X["en"][ad].values() for i in v} | set(X.get("tara", [])) | set(X.get("ek", [])); vf = os.path.join(DOCS, "ticker", "veri", f"{s}.json"); T = oku(vf) if os.path.exists(vf) else {}
        kat = [[0, X["kat"][0]]]; [kat.append([i, k]) for i, k in enumerate(X["kat"]) if k != kat[-1][1]]; S = {}
        for k in sorted(al):
            q, a = X["s"][k], f"{s}:{k}"; pk = tersi.get(a, []); iz = izi.get(a, []); g = next((GS[p] for p in pk if p in GS), None); kon = g["k"] if g else IZ[iz[0]]["kon"][0] if iz and iz[0] in IZ else T.get("kontrat") or 0
            S[k] = {"a": g["kisa"] if g else kisa(s, q["u"]), "t": int(k[0] == "e"), "x": acik(q["u"]), "k": round(kon), "i": [[*map(int, z[:4]), z[4], round(z[5], 3), round(z[6], 3), z[7], z[8]] for z in q["i"]]}
            if g: S[k]["c"] = g["sec"] if g["t"] == "yildiz" else L["canli"]
            if iz: S[k]["iz"] = iz
            if iz and IK: S[k]["ib"] = KURAL_BAS                              # bu kuralin canli takibi 30 Aralik'ta basladi
            elif a in EK and iz == [a]: S[k]["ib"] = EK[a]
            bilinen.add(a)
        y = oku(ham, f"yol_{s}.json"); assert y["gun"] == X["gun"]; yaz({"sym": s, "ad": T.get("ad"), "gun": X["gun"], "son": round(son_fiyat(y["y"][-1]) / X["kat"][-1], 4), "kat": kat, "vade": X["vade"], "s": S}, hedef, f"{s}.json"); IK or yaz({"y": y["y"]}, CIK, "yol", f"{s}.json"); top += sum(len(v["i"]) for v in S.values())
    if IK: print("v1.1", kural, "hisse", len(glob.glob(os.path.join(hedef, "*.json"))), "strateji", len(bilinen), "islem", top); return
    for f in glob.glob(os.path.join(CIK, "*.json")):                                  # bu kosuda olmayan hisselerin eski dokumu yerinde kalir
        x = os.path.basename(f)[:-5]
        if x != "kod" and not os.path.exists(os.path.join(ham, f"islem_{x}.json")): bilinen |= {f"{x}:{k}" for k in oku(f)["s"]}
    kod = {k: a for k, a in {**P7, **IL}.items() if ":" not in k and a in bilinen}; [kod.setdefault(f"s-{n}", P7[x["kod"]]) for x in L["strateji"] for n in x["no"] if x["kod"] in P7 and P7[x["kod"]] in bilinen]
    kom = {k["kod"]: {"u": [P7[L["strateji"][i]["kod"]] for i in k["u"]], "k": k["k"]} for k in L["kombi"]}; kom = {k: v for k, v in kom.items() if all(a in bilinen for a in v["u"])}
    yaz({"bas": "2026-12-28", "kod": kod, "kom": kom}, CIK, "kod.json"); print("hisse", len(glob.glob(os.path.join(CIK, "*.json"))) - 1, "strateji", len(bilinen), "islem", top, "kod", len(kod), "kombinasyon", len(kom), "/", len(L["kombi"]))


if __name__ == "__main__": main(*sys.argv[1:])
