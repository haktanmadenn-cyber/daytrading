# -*- coding: utf-8 -*-
"""Samurai v1.1 sayfasinin verisi (docs/v11/veri): butun stratejiler gereken en az parayla bastan, once KAR'a gore kombinasyon listeleri. Son rakamlar burada ikinci kez, aramadan bagimsiz hesaplanir.
python bot/v11/yap.py HAM_KLASOR [CIKTI]"""
import json, os, sys, time
import numpy as np
from kombi import *
from detay_yaz import kisa, vir, KURAL_BAS
KOK = os.path.abspath(os.path.join(BU, "..", "..")); GRUP = {"hepsi": "Bütün hisseler", "enaz1": "En az 1 yeni hisse", "yeni": "Sadece yeni hisseler"}; EN_AZ_ISLEM, KAPSAM = 20, 75; PAR = {"G": "14:00 sınırı", "D": "dar bölge", "Y": "yapışık bölge", "U": "yön uyumu", "A": "0,5 ATR uzak", "V": "dünün VWAP’ı", "H": "HY"}


def ozet(H, M, u, t26):
    """M: (P, C, P2, C2). kombinasyonun butun rakamlari: kar, gereken, bugunku fiyatla 1'er kontrat, dusus, kazanan/kaybeden gun sayisi ve ortalamasi, en kotu gun, kazanilan/kaybedilen, 2026 kari, en iyi 5 gunun payi"""
    q = tuple(m[:, u].sum(1) for m in M[:4]); p = q[0]; o = H.olcu(q); return [round(o["kar"]), round(o["gerek"]), round(M[4][u].sum()), round(o["dd"]), o["nkz"], o["nky"], round(o["okz"]), round(o["oky"]), round(o["kotu"]), round((o["kz"] + 1) / (o["ky"] + 1), 2), round(p[t26:].sum()), round(100 * np.sort(p)[-5:].sum() / max(o["kar"], 1))]


def takim(H, M, u, B): return max(int(B / H.olcu(tuple(m[:, u].sum(1) for m in M[:4]))["gerek"] + 1e-4), 1) if B else 1      # butceyle kac takim (yuvarlanmamis gereken para ile)


def canli_ek():
    """uc kuralin listelerinde olup canli testte olmayan stratejiler -> bot/v11/canli_ek.json (izle.py okur)"""
    D, cf = {}, os.path.join(BU, "canli_ek.json"); esk = {x["id"]: x.get("b", "2026-12-29") for x in json.load(open(cf))} if os.path.exists(cf) else {}      # b: o stratejinin canli takibinin basladigi gun
    for k in ("", "atla", "sonraki"):
        f = os.path.join(KOK, "docs", "v11", "veri", k, "canli_ek.json")
        if os.path.exists(f): D.update({x["id"]: {**x, "b": esk.get(x["id"], KURAL_BAS)} for x in json.load(open(f))})
    json.dump([D[k] for k in sorted(D)], open(cf, "w"), indent=0)
    for k in ("", "atla", "sonraki"):                          # strateji.json: iz = canli testteki adi (bos: canli izlenmiyor)
        f = os.path.join(KOK, "docs", "v11", "veri", k, "strateji.json")
        if not os.path.exists(f): continue
        x = json.load(open(f, encoding="utf-8")); a, b = x["alan"].index("k"), x["alan"].index("iz")
        for z in x["s"]: z[b] = z[b] or (z[a] if z[a] in D else None)
        json.dump(x, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return len(D)


def main(yol, cik=os.path.join(KOK, "docs", "v11", "veri"), vade_min=0):
    """vade_min=1: 1. kural (vade gunu islem yok). 2. kural (sonraki vade) icin yol: o kuralla yapilmis testin klasoru"""
    os.makedirs(cik, exist_ok=True); t0 = time.time(); H = Havuz(yol, vade_min=int(vade_min)); T26 = next(i for i, g in enumerate(H.gun) if g >= "2026"); T25 = next(i for i, g in enumerate(H.gun) if g >= "2025"); IL = {f"{x['sym']}:{'ue'[x['t']]}{x['i']}": x["id"] for x in json.load(open(os.path.join(KOK, "bot", "izle", "liste.json"), encoding="utf-8"))}
    S = []
    for x in H.L:
        o = H.olcu(x); p = x["p"]; k = x["kar"]; kar = max(o["kar"], 1); son = x["prim"][-20:]
        S.append(dict(k=f"{x['sym']}:{x['k']}", a=kisa(x["sym"], x["u"]), x=f"giriş {vir(x['u']['gir'])}, çıkış {vir(x['u']['cik'])}" + (", " + " + ".join(PAR[q] for q in x["u"]["f"]) if x["u"]["f"] else ""), s=x["sym"], t=x["t"], y=int(x["sym"] not in H.eski), v=int(any(q.startswith(("s-", "y-")) for q in x["kod"])), kp=round(x["kap"]), kar=round(o["kar"]), g=round(o["gerek"]), g1=round(x["bugun"]), dd=round(o["dd"]), n=x["n"], w=round(100 * (k > 0).mean()) if len(k) else 0, ok=round(o["okz"]), oy=round(o["oky"]), nk=o["nkz"], ny=o["nky"], b=round(100 * k.max() / kar) if len(k) else 0, b5=round(100 * np.sort(p)[-5:].sum() / kar), y4=round(p[:T25].sum()), y5=round(p[T25:T26].sum()), y6=round(p[T26:].sum()), pr=round(float(son.mean())) if len(son) else 0, ay=len({g[:7] for g in H.gun[x["ilk"]:]}), iz=IL.get(f"{x['sym']}:{x['k']}")))
    sira = np.argsort([-s["kar"] for s in S], kind="stable"); S = [S[i] for i in sira]; H.L = [H.L[i] for i in sira]; H.P, H.C, H.P2, H.C2 = (q[:, sira] for q in (H.P, H.C, H.P2, H.C2)); BG = np.array([x["bugun"] for x in H.L]); HM = (H.P, H.C, H.P2, H.C2, BG)
    uy = np.array([i for i, (s, x) in enumerate(zip(S, H.L)) if s["kar"] > 0 and s["n"] >= EN_AZ_ISLEM and s["kp"] >= KAPSAM]); print("strateji", len(S), "kombinasyona uygun", len(uy), "yeni hisseden", sum(S[i]["y"] for i in uy), round(time.time() - t0), "sn", flush=True)
    B = [BUT["100"], BUT["250"], 0.0]; bad = ["100", "250", "0"]; ust = dict(bas=H.gun[0], bit=H.gun[-1], gun=H.T, kur=KUR, pay=F, hisse=len(H.X), strateji=len(S), uygun=len(uy), grup=GRUP, enaz=EN_AZ_ISLEM, kapsam=KAPSAM, seyrek=sorted(s for s, v in H.kap.items() if v < KAPSAM), eski=sorted(H.eski), say={})
    for g in GRUP:
        sec = uy if g != "yeni" else np.array([i for i in uy if S[i]["y"]]); M = tuple(q[:, sec] for q in HM[:4]) + (BG[sec],); A = Arama(M[0], M[1], [S[i]["s"] for i in sec], [S[i]["y"] for i in sec], M[2], M[3]); R = A.ara(B, K=30000, gen=40000, tam=2500, enaz=int(g == "enaz1"), yaz=lambda *a: print(" ", g, *a, flush=True)); cikti = {}
        for k in R:
            cikti[k] = {}
            for b in range(3):
                cikti[k][bad[b]] = {}
                for e in ("kar", "kayip"):
                    L = ayikla(R[k][b][e], k, A.yas, 100); z = []
                    for u, puan in L:
                        o = ozet(H, M, list(u), T26); tk = takim(H, M, list(u), B[b]); olan = tk * o[0] if e == "kar" else o[9]; assert (not B[b] or o[1] <= B[b] + .6) and abs(olan - puan) <= max(3.0 * max(tk, 1), .02 * abs(puan)), (g, k, bad[b], e, u, puan, olan)
                        assert not any(A.yas[i, j] for i in u for j in u if i < j) and max([S[sec[i]]["s"] for i in u].count(S[sec[i]]["s"]) for i in u) <= 2; z.append([[int(sec[i]) for i in u], max(tk, 1), *o])
                    cikti[k][bad[b]][e] = z
        json.dump(cikti, open(os.path.join(cik, f"liste_{g}.json"), "w"), separators=(",", ":")); print(g, "yazildi", os.path.getsize(os.path.join(cik, f"liste_{g}.json")) // 1024, "KB", round(time.time() - t0), "sn", flush=True)
    # v1.0'daki 144 kombinasyon, ayni olcuyle bastan: butceye sigan her biri, kara ve kayba gore sirali
    GL = json.load(open(os.path.join(KOK, "docs", "gecmis", "veri", "liste.json"), encoding="utf-8")); P7 = {k: f"{v[0]}:{'ue'[v[1]]}{v[2]}" for k, v in json.load(open(os.path.join(BU, "panel70.json"), encoding="utf-8")).items()}; yer = {s["k"]: i for i, s in enumerate(S)}; cikti = {}
    for k in (2, 3, 4, 5):
        Z = []
        for q in GL["kombi"]:
            if len(q["u"]) == k and all(P7[GL["strateji"][i]["kod"]] in yer for i in q["u"]): u = [yer[P7[GL["strateji"][i]["kod"]]] for i in q["u"]]; Z.append((u, ozet(H, HM, u, T26), q["kod"]))
        cikti[k] = {bad[b]: {e: sorted([[u, takim(H, HM, u, B[b]), *o, kod] for u, o, kod in Z if not B[b] or o[1] <= B[b]], key=(lambda z: -z[1] * z[2]) if e == "kar" else (lambda z: -z[11])) for e in ("kar", "kayip")} for b in range(3)}
    json.dump(cikti, open(os.path.join(cik, "liste_v10.json"), "w"), separators=(",", ":")); ust["grup"] = {**GRUP, "v10": "v1.0’daki 144 kombinasyon"}; print("v1.0 kombinasyonlari", {k: len(v["0"]["kar"]) for k, v in cikti.items()})
    al = list(S[0]); json.dump({"ust": ust, "alan": al, "s": [[s[a] for a in al] for s in S]}, open(os.path.join(cik, "strateji.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    kul = {S[i]["k"] for g in GRUP for f in [json.load(open(os.path.join(cik, f"liste_{g}.json")))] for k in f.values() for b in k.values() for e in b.values() for z in e for i in z[0]}; yok = sorted(k for k in kul if k not in IL)
    json.dump([{"id": k, "sym": k.split(":")[0], "t": int(k.split(":")[1][0] == "e"), "i": int(k.split(":")[1][1:])} for k in yok], open(os.path.join(cik, "canli_ek.json"), "w"), indent=0); canli_ek(); print("listelerde gecen strateji", len(kul), "canli testte olmayan", len(yok), "| sure", round(time.time() - t0), "sn")


if __name__ == "__main__": main(*sys.argv[1:])
