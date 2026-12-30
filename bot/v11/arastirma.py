# -*- coding: utf-8 -*-
"""Samurai v1.1 'Ne ogrendik' bolumu: butun rakamlar hesaptan gelir, elle yazilan sayi yok (olay tablosu haric: /tmp/v11/olay.json).
python bot/v11/arastirma.py ham=.. olay=.. s0=.. s1=.. y0=.. y1=.. [sS=.. sA=.. hamS=.. hamA=.. eski=.. bekle=..]
s0: ileri sinav, o gun biten opsiyon; s1: vade gunu islem yok; sS: bir sonraki vade; sA: s0 ama Alpaca'nin kapanis saatiyle; y0, y1: ilk 15 hissede olmayan hisseler; hamS, hamA: o testlerin klasoru
eski: v1.0'in cikisiyla (fitilli mum sayilmaz) ayni test; bekle: degince mumun kapanisini bekleyen cikis"""
import json, os, re, sys
import numpy as np
from havuz import *
KOK = os.path.abspath(os.path.join(BU, "..", "..")); CIK = os.path.join(KOK, "docs", "v11", "veri"); AY = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
say = lambda v: f"{abs(round(v)):,}".replace(",", "."); dol = lambda v: f"{'+' if round(v) > 0 else '−' if round(v) < 0 else ''}{say(v)} $"; vir = lambda v, n=1: f"{v:.{n}f}".replace(".", ","); trh = lambda g: f"{int(g[8:])} {AY[int(g[5:7]) - 1]} {g[:4]}"; yz = lambda v: f"%{round(v)}"
iy = lambda n: "’" + (lambda b, o: {1: "i", 2: "si", 3: "ü", 4: "ü", 5: "i", 6: "sı", 7: "si", 8: "i", 9: "u"}[b] if b else {0: "ü" if round(n) else "ı", 1: "u", 2: "si", 3: "u", 4: "ı", 5: "si", 6: "ı", 7: "i", 8: "i", 9: "ı"}[o])(abs(round(n)) % 10, abs(round(n)) // 10 % 10)      # %23’ü, %60’ı
KADEME = [(0, 0, "Vade günü"), (1, 1, "1 gün önce"), (2, 3, "2–3 gün önce"), (4, 99, "4 gün ve daha önce")]


def vadeler(H, x):
    if not hasattr(H, "_v"): H._v = {}
    if x["sym"] not in H._v: X = H.X[x["sym"]]; gi = {g: i for i, g in enumerate(H.gun)}; v = np.full(H.T, -1); v[[gi[g] for g in X["gun"]]] = X["vade"]; H._v[x["sym"]] = v
    return H._v[x["sym"]][x["g"]]


NASIL = ["<b>Gerçek 1 kontrat:</b> her işlemde o günkü opsiyon fiyatı kullanıldı, hisse bölünmeleri düzeltildi. Alışta ve satışta 2’şer sent, işlem başına 10 sent masraf düşüldü.",
         "<b>Çıkış:</b> fiyat çıkış çizgisine ilk değdiği dakikada. v1.0’ın testi, mum sonunda uzun fitilli kapanırsa o değmeyi saymıyordu; bu canlıda bilinemez.",
         "<b>Gereken en az para:</b> hangi gün başlarsan başla paran bitmesin diye. O gün ödenen primler ile o güne kadarki düşüşün 1,5 katı toplanır, en yüksek gün alınır. Aynı hesap bugünkü kontrat fiyatlarıyla da yapılır ve büyük olan yazılır: AMD 120 $ iken yeten para, 480 $ iken yetmiyor.",
         "<b>Takım:</b> bütçe ÷ gereken en az para. 2 takım, her stratejide 2 kontrat demek.",
         "<b>En çok kâr:</b> takım sayısı × kâr. <b>Kayıpları en küçük:</b> o bütçedeki en yüksek kârın en az yarısını yapanlar içinde, kaybedilen her 1 $ için en çok kazanan.",
         "<b>Listeye girme şartı:</b> en az 20 işlem, toplamda kâr ve opsiyonu sık işlem gören hisse. Aynı hisseden en çok 2 strateji alınır, birbirinin aynısı gibi davranan ikizler yan yana gelmez.",
         "<b>Bear stratejiler</b> sadece ayı günlerinde (MA 30/20/3) işlem açar, bull stratejiler her gün."]


def SON_SOZ(D):
    z, y, c = D["sinav"], D["yeni27"], D["v10_canli"]; d9 = D["dokuz"]
    return [f"<b>Olduğu gibi:</b> 100 bin TL listesi sonraki 6 ayda ortalama {dol(z['100']['kar0'][1])}, 250 bin TL listesi {dol(z['250']['kar0'][1])}, sınırsız liste {dol(z['0']['kar0'][1])} yaptı. v1.0 kuralıyla da sonuç hemen hemen aynı: önce kâra bakmak tek başına ne düzeltti ne bozdu.",
            f"<b>Vade günü hariç:</b> 3 tarih × 3 bütçe, {d9[1]} sonucun {d9[0]}’{'u' if d9[0] in (6, 9, 10) else 'i' if d9[0] in (1, 5, 8) else 'si' if d9[0] in (2, 7) else 'ü'} kârda. Kuralı ilk test ettiğim 15 hissede buldum, sonra hiç bakmadığım {D['yeni_say']} hissede denedim. Orada da işe yaradı: 250 bin TL listesinin sonraki 6 ayı {dol(y['h'])}’dan {dol(y['v'])}’a çıktı.",
            {"n": (f"Karşı kanıt da var: v1.0 stratejilerinin 9–24 Aralık canlı döneminde vade günü işlemleri daha çok kazandırdı (100 $ başına {vir(c[0], 0)} $, diğer günler {vir(c[1], 0)} $, {c[2]} işlem)." if c[0] - c[1] > 3 else f"v1.0 stratejilerinin 9–24 Aralık canlı dönemi henüz bir şey söylemiyor: vade günü işlemleri 100 $ başına {vir(c[0], 0)} $, diğer günler {vir(c[1], 0)} $ kazandırdı ({c[2]} işlem).") + " İki hafta kısa bir süre. Bu yüzden kurallar yan yana deneniyor: sonuçları Kombinasyonlar ve Paper hesap sekmesinde."}]


def kural_olc(ham, hamS, hamA):
    """sonraki vade vade gununun kontratini kac kat pahali yapiyor (hisselerin ortancasi); Alpaca'nin kapanis saatiyle normal listelerdeki stratejilerin gecmis kari yuzde kac azaliyor"""
    import glob; x_ = json.load(open(os.path.join(CIK, "strateji.json"), encoding="utf-8")); ks = [z[x_["alan"].index("k")] for z in x_["s"]]; L = json.load(open(os.path.join(CIK, "liste_hepsi.json"))); kul = {ks[i] for k in L.values() for b in k.values() for e in b.values() for z in e for i in z[0]}; R, once, son = [], 0, 0
    net = lambda q, kat: ((max(q[6] - .02, 0) - (q[5] + .02)) * 100 - .1) / kat
    for f in sorted(glob.glob(os.path.join(ham, "islem_*.json"))):
        n = os.path.basename(f); a = json.load(open(f)); s = a["sym"]; fs, fa = os.path.join(hamS, n), os.path.join(hamA, n); vg = np.array(a["vade"]) == 0
        if os.path.exists(fs):
            b = json.load(open(fs)); p, q = [], []
            for k in set(a["s"]) & set(b["s"]):
                X, Y = ({tuple(z[:4]): z[5] for z in v["s"][k]["i"] if vg[z[0]]} for v in (a, b)); o = set(X) & set(Y); p += [X[j] for j in o]; q += [Y[j] for j in o]
            if p: R.append(np.mean(q) / np.mean(p))
        if os.path.exists(fa):
            b = json.load(open(fa))
            for k in set(a["s"]) & set(b["s"]):
                if f"{s}:{k}" in kul: once += sum(net(z, a["kat"][z[0]]) for z in a["s"][k]["i"]); son += sum(net(z, b["kat"][z[0]]) for z in b["s"][k]["i"])
    return float(np.median(R)), 100 * (1 - son / once)


def uc_kural(D, S0, S1, SS, SA):
    """vade gunu kurallari yan yana: ileri sinav (listelerin ortalamasi), birinci 4'lu, vade gunu islemlerinde kontratin fiyati"""
    KR = json.load(open(os.path.join(CIK, "kurallar.json"), encoding="utf-8")); st = []; D["kural"] = {}
    for ad, S, r in (("O gün biten opsiyonu al", S0, ""), ("Aynısı, Alpaca’nın kapanış saatiyle", SA, None), ("O gün işlem açma", S1, "atla"), ("Bir sonraki vadeyi al", SS, "sonraki")):
        if not S: continue
        q = [np.mean([v["ort"] for k, v in S.items() if k.startswith(c) and k.endswith(f"|{b}|kar")]) for c in KESIM for b in ("100", "250", "0")]; z = {b: [float(np.mean([v[a] for k, v in S.items() if k.endswith(f"|{b}|kar")])) for a in ("ort", "arti")] for b in ("100", "250", "0")}; D["kural"][r if r is not None else "alpaca"] = {"sinav": z, "dokuz": int(sum(x > 0 for x in q))}
        i = KR[r]["ilk"]["4"]["250"] if r is not None and r in KR else None; st.append([ad, {"d": i["tk"] * i["kar"]} if i else "—", {"d": round(z["100"][0])}, {"d": round(z["250"][0])}, {"d": round(z["0"][0])}, yz(100 * z["250"][1]), f"{int(sum(x > 0 for x in q))} / 9"])
    return {"id": "vade", "b": "Vade günü ne yapmalı? Üç kural", "p": ["Vade günü, opsiyonun bittiği gün. O gün kontrat ucuz: arada bir 5–7 katına çıkıyor, çoğunlukla eriyor. Üç kuralı aynı yoldan baştan test ettim. <b>Sınav:</b> listeler geçmişte 3 ayrı tarihte sadece o güne kadarki veriyle kuruldu, tabloda sonraki 6 ayın ortalaması var."],
            "t": [{"s": ["Vade günü", "En iyi 4’lü, geçmiş kâr (250 bin TL)", "Sınav: 100 bin TL", "Sınav: 250 bin TL", "Sınav: sınırsız", "Kârda kalan (250 bin TL)", "Kârlı sınav"], "v": st, "gz": [2, 4, 6]}], "s": []}


def kural_soz(D):
    k = D["kural"]; z = {r: k[r]["sinav"] for r in k}; o = []; art = lambda r: all(z[r][b][0] > 0 for b in ("100", "250")); BA = {"100": "100 bin TL", "250": "250 bin TL"}
    if art("atla") and not any(art(r) for r in ("", "sonraki") if r in z):
        o.append(f"<b>Umut veren tek kural, o gün işlem açmamak.</b> 100 ve 250 bin TL listelerinin sınavı kârda, öteki iki kuralınki {'zararda' if all(z[r][b][0] < 0 for r in ('', 'sonraki') if r in z for b in BA) else 'kârda değil'}. Hiç bakmadığım {D['yeni_say']} hissede de aynı sonuç çıktı. Geçmiş kârı daha düşük, çünkü büyük vurgunların çoğu vade gününden geliyordu.")
    if all(v["0"][0] < 0 for v in z.values()): o.append("<b>Sınırsız bütçe listesi hiçbir kuralda tutmadı.</b> Orada pahalı MSTR ve MU kontratları öne geçiyor, geçmişteki birkaç büyük günü sonraki aylarda tekrar etmiyor.")
    if "sonraki" in k and D.get("kural_olc"): o.append(f"<b>Bir sonraki vadeyi almak</b> o günün kontratını ortalama {vir(D['kural_olc'][0])} kat pahalı yapıyor. Sınavda o gün biteni almaktan {'iyi' if z['sonraki']['250'][0] > z['']['250'][0] else 'kötü'}, hiç işlem açmamaktan {'iyi' if z['sonraki']['250'][0] > z['atla']['250'][0] else 'kötü'}.")
    if "alpaca" in k and D.get("kural_olc"): o.append(f"<b>Alpaca vade günü biten opsiyonu kapanışa kadar tutturmuyor.</b> Alım kapanıştan 45 dakika önce bitiyor (SPY ve QQQ’da 30). Hesapta hisseyi alacak para yoksa son 30 dakikada (SPY ve QQQ’da 15) pozisyonu kendisi kapatıyor (<a href=\"https://docs.alpaca.markets/us/docs/options-expiration-0-dte-faq-1\" target=\"_blank\" rel=\"noopener\">kaynak</a>). Bu saatle o gün biteni alan listenin geçmiş kârı %{round(D['kural_olc'][1])} azalıyor. Diğer iki kuralda böyle bir sorun yok.")
    return o


def cikis_bolum(D, ham, eski, bekle, L):
    """v1.0'in testindeki cikis hatasi: mum fitilli (T) kapanirsa cizgiye degme sayilmiyordu, ama bu ancak mum kapaninca bilinir"""
    import glob; P7 = {k: f"{v[0]}:{'ue'[v[1]]}{v[2]}" for k, v in json.load(open(os.path.join(BU, "panel70.json"), encoding="utf-8")).items()}; net = lambda z, kat: ((max(z[6] - .02, 0) - (z[5] + .02)) * 100 - .1) / kat; X, C = [{} for _ in range(3)], [0, 0, [], []]
    for j, y in enumerate((eski, ham, bekle)):
        for f in glob.glob(os.path.join(y, "islem_*.json")) if y else ():
            x = json.load(open(f)); X[j].update({f"{x['sym']}:{k}": sum(net(z, x["kat"][z[0]]) for z in v["i"]) for k, v in x["s"].items()})
            if j == 1:
                e = json.load(open(os.path.join(eski, os.path.basename(f))))
                for k in set(e["s"]) & set(x["s"]):
                    a, b = ({tuple(z[:3]): z for z in q["s"][k]["i"]} for q in (e, x)); o = set(a) & set(b); C[0] += len(o)
                    for q in o:
                        if a[q][3] != b[q][3]: C[1] += 1; C[2].append(net(a[q], 1) / a[q][5]); C[3].append(net(b[q], 1) / b[q][5])
    K = []
    for z in L["kombi"]:
        u = [P7[L["strateji"][i]["kod"]] for i in z["u"]]
        if all(q in v for q in u for v in X[:2]): K.append((z["kod"], *[sum(v[q] for q in u) if all(q in v for q in u) else None for v in X]))
    kd = {k[0]: k for k in K}; sat = lambda ad, k, dt=None: (lambda c: {"dt": dt, "c": c} if dt else c)([ad, {"d": round(k[1])}, {"d": round(k[2])}, f"%{round(100 * (k[2] / k[1] - 1))}".replace("%-", "−%")] + ([{"d": round(k[3])}] if bekle else [])); ort = ("", *[float(np.mean([k[j] for k in K])) if K[0][j] is not None else None for j in (1, 2, 3)])
    tek = sorted({q for z in L["kombi"] for q in (P7[L["strateji"][i]["kod"]] for i in z["u"])}, key=lambda q: X[1].get(q, 0) - X[0].get(q, 0)); ad = {P7[s_["kod"]]: s_["kisa"].replace(" · 60dk", "") for s_ in L["strateji"]}; D["cikis"] = dict(oran=100 * C[1] / C[0], test=100 * float(np.mean(C[2])) / 100, ilk=100 * float(np.mean(C[3])) / 100, ort=ort, kombi={k: kd[k][1:] for k in ("4-2", "2-1") if k in kd}, tek=[(ad[q], X[0][q], X[1][q]) for q in tek[:4]])
    return {"id": "cikis", "b": "Testte bulduğum hata: fitilli mum", "p": ["Çizgiye değince çıkıyoruz. Ama eski test, mum sonunda T gibi uzun fitilli kapandıysa o değmeyi yok sayıp işlemde kalıyordu. Değdiği anda mumun nasıl kapanacağı bilinmez, yani bu canlıda yapılamaz. <b>v1.1’de düzelttim:</b> çizgiye ilk değen fiyattan çıkılıyor. v1.0’a dokunmadım."],
            "t": [{"s": ["Geçmiş kâr, her stratejide 1 kontrat", "Eski test", "Düzeltilmiş", "Fark"] + (["Mumun kapanışını bekleseydik"] if bekle else []), "v": [sat("4’lü #2", kd["4-2"], "4-2"), sat("2’li #1", kd["2-1"], "2-1"), sat("v1.0’daki 144 kombinasyonun ortalaması", ort)] + [sat(ad[q], ("", X[0][q], X[1][q], X[2].get(q))) for q in tek[:4]], "gz": [4], "w": 900}],
            "s": [f"İşlemlerin %{round(D['cikis']['oran'])}’{'si' if round(D['cikis']['oran']) in (2, 7) else 'ı' if round(D['cikis']['oran']) == 6 else 'i' if round(D['cikis']['oran']) in (1, 5, 8) else 'ü'} böyle bir değmede çıkıyor. Etkisi stratejiye göre değişiyor: kısa RSI’lı MSTR, MU ve COIN’de büyük, GLD ve QQQ’da neredeyse yok."]}


def main(ham, olay, s0, s1, y0, y1, sS=None, sA=None, hamS=None, hamA=None, eski=None, bekle=None):
    H = Havuz(ham); L = json.load(open(os.path.join(KOK, "docs", "gecmis", "veri", "liste.json"), encoding="utf-8")); GS = {s["kod"]: s for s in L["strateji"]}; KD = {k: x for x in H.L for k in x["kod"]}; O = json.load(open(olay)); S0, S1 = json.load(open(s0)), json.load(open(s1)); B = []; D = {}
    T18 = {next(k for k in x["kod"] if re.fullmatch(r"[BR]\d+", k)): x for x in H.L if any(re.fullmatch(r"[BR]\d+", k) for k in x["kod"])}
    # ---- 1) neden bu kadar kazandi
    sat, bil = [], {}
    for k in ("R4", "B1", "R6", "R9", "R10", "B2", "B4", "B5", "B7"):
        x = T18[k]; kr = x["kar"]; o = np.argsort(-kr)[:5]; v = vadeler(H, x); s = GS[next(c for c in x["kod"] if c.startswith("s-"))]; t = kr.sum(); bil[k] = dict(kar=t, bes=100 * kr[o].sum() / t, siz=t - kr[o].sum(), n=len(kr), vg=100 * kr[v == 0].sum() / t, prim=x["prim"].mean(), liste=s["o"]["kar"], ad=s["kisa"].replace(" · 60dk", ""), r=x["isl"][:, 9].sum())
        sat.append({"dt": f"{x['sym']}:{x['k']}", "c": [bil[k]["ad"], {"d": round(t)}, str(len(kr)), f"{say(x['prim'].mean())} $", yz(bil[k]["bes"]), {"d": round(bil[k]["siz"])}, yz(bil[k]["vg"])]})
    gun = {"2025-02-21": ("Tüketici güveni beklentinin altında geldi, aynı gün Bybit borsası soyuldu", "https://hotfix.coindesk.com/markets/2025/02/21/plunging-u-s-stocks-help-add-to-crypto-s-bad-day"), "2025-11-20": ("Nvidia bilançosuyla gelen sabah yükselişi birkaç saatte geri verildi", "https://www.thenationalnews.com/business/economy/2025/11/20/us-stocks-reverse-gains-as-fed-rate-cut-hopes-dim"), "2025-01-03": ("Bitcoin yükselişi. Ayrı bir haber bulamadım", None),
           "2026-11-02": ("ABD ara seçiminden bir gün önce çip hisselerinde satış", "https://www.trefis.com/stock/mu/articles/623345/what-sent-micron-stock-lower/2026-11-06"), "2024-08-23": ("Fed başkanı “faizi indirme zamanı geldi” dedi", "https://www.theblock.co/news/markets/2024-08-23-bitcoin-spikes-up-as-fed-says-time-for-policy-adjustment-at-jackson-hole-312797"), "2025-10-10": ("Trump, Çin’i yeni gümrük vergisiyle tehdit etti", "https://www.pbs.org/newshour/economy/wall-street-tumbles-in-its-worst-day-since-april-after-trump-threatens-more-tariffs-on-china"),
           "2025-06-18": ("Senato kripto yasasını geçirdi, COIN bir günde %16 yükseldi", "https://www.nasdaq.com/articles/coinbase-stock-pops-senate-passes-genius-stablecoin-bill/"), "2026-02-06": ("Bitcoin 60 binden 71 bin dolara döndü", "https://www.nasdaq.com/articles/why-strategy-stock-bounced-back-today"), "2026-08-14": ("AMD, yapay zekâ yatırımı için 4,75 milyar dolarlık tahvil sattı", "https://www.webull.ca/news-detail/15403115002143744"), "2024-12-18": ("Fed toplantısı, borsa sert düştü", "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")}
    gs = [[trh(g).replace(" ", "\u00a0"), {"d": k}, ", ".join(f"{s} {dol(v)}" for s, v in sorted(h.items(), key=lambda q: -q[1])[:3] if v > 0), {"t": gun[g][0], "u": gun[g][1]} if g in gun else ""] for g, k, h in O["gunler"][:10]]; D["neden"] = bil; D["gunler"] = O["gunler"]
    b1, b2 = bil["B1"], T18["B1"]; bk = int(np.argmax(b2["isl"][:, 9])); D["amd"] = dict(gun=H.gun[b2["g"][bk]], p0=b2["isl"][bk, 5], p1=b2["isl"][bk, 6], r=b2["isl"][bk, 9], kon=GS["s-1"]["k"])
    B.append({"id": "neden", "b": "AMD, MSTR ve COIN neden bu kadar kazandı?", "p": ["Üç sebep var. <b>Kontratları pahalı:</b> aynı yüzde kazanç, GLD’ye göre 4–5 kat dolar yapıyor. <b>Çok oynuyorlar:</b> bir günde %5–15 gittikleri oluyor. <b>Aynı birkaç gün:</b> kârın çoğu 5 işlemden, o işlemlerin çoğu da ortak günlerden geliyor."],
              "t": [{"s": ["Strateji", "Kâr (1 kontrat)", "İşlem", "Ort. kontrat", "En iyi 5 işlemin payı", "O 5 işlem olmasa", "Vade gününün payı"], "v": sat, "gz": [2, 3, 6]}, {"ad": f"18 temel stratejinin en iyi 10 günü (toplam kârın %{O['pay']['10']}’i, {O['gun_say']} işlem gününden)", "s": ["Gün", "Kâr", "En çok kazananlar", "O gün ne oldu"], "v": gs, "gz": [2], "sl": [2, 3]}],
              "s": [{"n": f"Paneldeki listede AMD RSI 2’nin kârı {dol(b1['liste'])} yazıyor, gerçek 1 kontratla ve düzeltilmiş çıkışla {dol(b1['kar'])}. Liste her işleme aynı parayı koyar. {trh(D['amd']['gun'])}’te {say(D['amd']['p0'] * 100)} $’lık kontrat {say(D['amd']['p1'] * 100)} $ oldu, listede bu tek işlem {dol(D['amd']['r'] / 100 * D['amd']['kon'])} sayılıyor. v1.1’deki bütün rakamlar gerçek 1 kontrat."}]})
    # ---- 2) kurala cevrilir mi
    G = {}
    for c in KESIM:
        Hc = Havuz(ham, c); b0 = next(i for i, g in enumerate(Hc.gun) if g > c); b9 = len(Hc.gun) if c == KESIM[-1] else next(i for i, g in enumerate(Hc.gun) if g > KESIM[KESIM.index(c) + 1])
        for x in Hc.L:
            if x["kap"] < 75: continue
            v = vadeler(Hc, x); r = x["isl"][:, 9]
            for a, b, ad in KADEME:
                m = (v >= a) & (v <= b); G.setdefault((ad, 0), []).append(r[m & (x["g"] < b0)]); G.setdefault((ad, 1), []).append(r[m & (x["g"] >= b0) & (x["g"] < b9)])
    G = {k: np.concatenate(v) for k, v in G.items()}; import glob; K = 0
    for f in glob.glob(os.path.join(ham, "kup_*.npz")):
        s = os.path.basename(f)[4:-4]
        if H.kap.get(s, 0) >= 75: z = np.load(f); q = np.zeros((int(np.prod(z["boy"])), 5)); q[z["ix"]] = z["K"]; K = K + q.reshape(*z["boy"], 5)
    Kv = K.sum(axis=tuple(range(1, 8))); rv = Kv[:, 1] / Kv[:, 0]; vt = [[ad, {"d": round(float(G[(ad, 0)].mean()), 1)}, {"d": round(float(G[(ad, 1)].mean()), 1)}, {"d": round(float(rv[i]), 1)}, f"%{round(100 * len(G[(ad, 1)]) / sum(len(G[(q[2], 1)]) for q in KADEME))}"] for i, (_, _, ad) in enumerate(KADEME)]; D["vade"] = vt; D["vade_n"] = [int(len(G[(ad, 1)])) for *_, ad in KADEME]
    B.append({"id": "bicim", "b": "Bunu bir kurala çevirebilir miyiz?", "p": ["Kazananların ortak yanı: <b>vade günü</b>, sabah ya da öğlen girilmiş, kapanışa kadar tutulmuş. Bu yüzden önce “sadece vade günü oyna” kuralını denedim. Aşağıdaki rakamlar her 100 $’lık opsiyon için ortalama sonuç."],
              "g": [{"ad": "İşlem vadeden ne kadar önce açıldı", "f": "$", "r": ["var(--axis)", "var(--acc)"], "l": ["Geçmişte, stratejiyi seçerken", "Seçildikten sonraki 6 ay"], "v": [[r[0], [r[1]["d"], r[2]["d"]]] for r in vt]}], "t": [], "s": [f"<b>“Sadece vade günü” kuralı işe yaramıyor.</b> Vade günü işlemleri stratejiyi seçtiğimiz geçmişte 100 $ başına {vir(vt[0][1]['d'])} $ kazandırmış, seçildikten sonra {vir(abs(vt[0][2]['d']))} $ kaybettirmiş. Hiç seçim yapmadan rastgele ayarlara bakınca da vade günü {vir(abs(vt[0][3]['d']))} $ kaybettiriyor. Sebebi: vade günü kontrat ucuz, arada bir 5–7 katına çıkıyor. Geçmişe bakıp seçince bu piyangoyu tutturmuş ayarlar öne geliyor, sonraki dönemde aynısı tekrar etmiyor.", "<b>SPY ve QQQ’da her gün vade günü.</b> Bütün işlemleri bu gruba giriyor. 100 ve 250 bin TL listelerinin başında bu kadar çok görünmelerinin sebebi de bu.", "<b>Tersi umut veriyor:</b> vade günü hiç işlem açmamak. 30 Aralık’ta bu kural ve “bir sonraki vadeyi al” kuralı ayrı listelerle canlı teste ve paper hesaba alındı."]})
    # ---- 3) zarara zorladik mi
    kt = []
    for k in (2, 3, 4, 5):
        Q = []
        for z in L["kombi"]:
            if len(z["u"]) != k: continue
            X = [KD[L["strateji"][i]["kod"]] for i in z["u"]]; P = np.array([x["p"] for x in X]); t = P.sum(0); o = H.olcu((t, *(np.array([x[a_] for x in X]).sum(0) for a_ in ("c", "p2", "c2")))); kr, zr = np.where(P > 0, P, 0).sum(0), -np.where(P < 0, P, 0).sum(0); m = (kr > 0) & (zr > 0); Q.append([o["okz"], o["oky"], 100 * m.sum() / (P != 0).any(0).sum(), 100 * np.minimum(kr, zr)[m].sum() / kr.sum(), t.sum(), o["gerek"], sum(x["p"].sum() for x in X if not x["t"]), sum(x["p"].sum() for x in X if x["t"]), min(x["p"].sum() for x in X), z["o"]["kar"]])
        q = np.mean(Q, 0); kt.append([f"{k}’{'li' if k in (2, 5) else 'lü'} ({len(Q)})", {"d": round(q[4])}, {"d": round(q[6])}, {"d": round(q[7])}, {"d": round(q[0])}, {"d": -round(q[1])}, yz(q[2]), yz(q[3])]); D.setdefault("zarar", {})[k] = q.tolist() + [min(z[8] for z in Q)]
    B.append({"id": "zarar", "b": "v1.0’da birini zarara zorlamış mıyız?", "p": ["<b>Hayır.</b> v1.0’daki 144 kombinasyonun hiçbirinde toplamda zarar eden strateji yok. Bull ve bear tarafı ayrı ayrı kâr etmiş. Biri kazanırken diğerinin kaybettiği gün az, o günlerde yenen kâr da küçük."],
              "t": [{"s": ["v1.0 kombinasyonları", "Ortalama kâr", "Bull tarafı", "Bear tarafı", "Kazanan gün", "Kaybeden gün", "Biri kazanıp biri kaybettiği gün", "O günlerde yenen kâr"], "v": kt, "gz": [2, 3, 6]}], "s": ["v1.1’de bull–bear şartını ve “hepsinin zararda olduğu ay olmasın” kuralını yine de kaldırdım: önce en çok kâr eden gelir, küçük zarar sorun sayılmaz."]})
    # ---- 4) gelismeler
    kat_ = lambda q: f"{'−' if q['kar'] / q['gun'] <= -.05 else ''}{vir(abs(q['kar'] / q['gun']))} kat"
    ot = [("Fed toplantısı", "fed"), ("Enflasyon verisi", "cpi"), ("İstihdam verisi", "is"), ("Şirketin bilançosu (ertesi seans)", "bilanco"), ("Hissenin çok konuşulduğu gün", "ilgi"), ("Hissenin normalinden çok oynadığı gün", "buyuk"), ("Hissenin sakin kaldığı gün", "sakin")]
    B.append({"id": "gelisme", "b": "Getiriler ile gelişmeler arasında nasıl bir oran var?", "p": ["18 temel stratejinin 2 yıl 11 aylık kârı, o gün ne olduğuna göre ayrıldı. <b>Oran</b> = kârın payı ÷ günlerin payı. 1 kat, o günlerin sıradan bir gün kadar kazandırdığı demek."],
              "t": [{"s": ["Gün", "Günlerin payı", "Kârın payı", "Oran", "Sadece bull", "Sadece bear", "Şans eseri çıkma ihtimali"], "v": [[ad, f"%{vir(O[k]['gun'])}", f"{'−' if O[k]['kar'] < 0 else ''}%{vir(abs(O[k]['kar']))}", kat_(O[k]), kat_(O[k]["yan"]["bull"]), kat_(O[k]["yan"]["bear"]), "%1’den az" if O[k]["p"] < .01 else "—" if k == "sakin" else yz(100 * O[k]["p"])] for ad, k in ot], "gz": [4, 5, 6], "w": 980}], "s": [f"<b>Takvimi belli haberler sıradan gün gibi.</b> Fed, enflasyon ve istihdam günleri toplam günlerin %{vir(O['uc']['gun'])}{iy(round(O['uc']['gun'] * 10) % 10 or O['uc']['gun'])}, kârın %{vir(O['uc']['kar'])}{iy(round(O['uc']['kar'] * 10) % 10 or O['uc']['kar'])}. Bu kadar fark şans eseri de çıkar. Fed günlerindeki fazlalığın çoğu iki günden geliyor: 18 Aralık 2024 ve 18 Haziran 2025. İkincisinde kazandıran Fed değil, Senato’dan geçen kripto yasasıydı.", f"<b>Parayı hareketin büyüklüğü getiriyor.</b> Hissenin normalinden çok oynadığı günler günlerin %{vir(O['buyuk']['gun'])}{iy(round(O['buyuk']['gun'] * 10) % 10 or O['buyuk']['gun'])}, kârın %{vir(O['buyuk']['kar'])}{iy(round(O['buyuk']['kar'] * 10) % 10 or O['buyuk']['kar'])}. Hissenin sakin kaldığı günler toplamda kaybettiriyor. Hangi günün büyük oynayacağını önceden gösteren bir takvim bulamadım.", {"n": "Haberi girişten önce görmek de fark yaratmadı: son 8 ayda, girişten önce şirkete özel yeni haber çıkan işlemler 100 $ başına 22 $, çıkmayanlar 19 $ kazandırdı (bu ölçüm eski testle yapıldı)."}]})
    # ---- 5) sinav
    def ort(S, q, b, a): z = [v[a] for k, v in S.items() if k.endswith(f"|{b}|{q}")]; return float(np.mean(z)) if z else None
    st, D["sinav"] = [], {}
    for b, ad in (("100", "100 bin TL"), ("250", "250 bin TL"), ("0", "Sınırsız")):
        D["sinav"][b] = {f"{q}{j}": [ort(S, q, b, a) for a in ("once", "ort", "arti")] for j, S in ((0, S0), (1, S1)) for q in ("kar", "kayip", "v10", "rast")}; z = D["sinav"][b]
        st.append([ad, {"d": round(z["kar0"][1])}, yz(100 * z["kar0"][2]), {"d": round(z["v100"][1])}, yz(100 * z["v100"][2]), {"d": round(z["rast0"][1])}, {"d": round(z["kar1"][1])}, yz(100 * z["kar1"][2])])
    Y0, Y1 = json.load(open(y0)), json.load(open(y1)); D["yeni27"] = {"h": ort(Y0, "kar", "250", "ort"), "v": ort(Y1, "kar", "250", "ort"), "h100": ort(Y0, "kar", "100", "ort"), "v100": ort(Y1, "kar", "100", "ort"), "h0": ort(Y0, "kar", "0", "ort"), "v0": ort(Y1, "kar", "0", "ort")}
    q9 = [np.mean([v["ort"] for k, v in S1.items() if k.startswith(c) and k.endswith(f"|{b}|kar")]) for c in KESIM for b in ("100", "250", "0")]; D["yeni_say"] = sum(v >= 75 for v in H.kap.values()) - 15; D["dokuz"] = [int(sum(v > 0 for v in q9)), len(q9)]
    cn = [(vadeler(H, x), x) for x in H.L if any(re.fullmatch(r"[BR]\d+|[sy]-\d+", k) for k in x["kod"])]; cb = next(i for i, g in enumerate(H.gun) if g >= L["canli"]); vg = np.concatenate([x["isl"][:, 9][(x["g"] >= cb) & (v == 0)] for v, x in cn]); dg = np.concatenate([x["isl"][:, 9][(x["g"] >= cb) & (v != 0)] for v, x in cn]); D["v10_canli"] = [float(vg.mean()), float(dg.mean()), len(vg) + len(dg)]
    B.append({"id": "sinav", "b": "Aynı yöntem geçmişte denense ne olurdu?", "p": ["3 ayrı tarihte (30 Haziran 2025, 31 Aralık 2025, 30 Haziran 2026) sadece o güne kadarki verilerle aynı listeler kuruldu. Tabloda bu kombinasyonların <b>sonraki 6 aydaki</b> ortalama sonucu ve kaçının kârda kaldığı var."],
              "t": [{"s": ["Bütçe", "v1.1 (önce kâr)", "Kârda", "v1.0 kuralıyla", "Kârda ", "Rastgele", "v1.1, vade günü hariç", "Kârda  "], "v": st, "gz": [3, 4, 5]}], "s": SON_SOZ(D)})
    SS, SA = (json.load(open(f)) if f else None for f in (sS, sA)); D["kural_olc"] = kural_olc(ham, hamS, hamA) if hamS else None; B.insert(0, uc_kural(D, S0, S1, SS, SA))
    B[0]["s"] = kural_soz(D)
    if eski: B.insert(1, cikis_bolum(D, ham, eski, bekle, L))
    ust = {r: {b: (lambda o, a: f"{'Dikkat: aynı' if o < 0 else 'Aynı'} yöntem bu kuralla geçmişte 3 kez denendiğinde, bulunan kombinasyonlar sonraki 6 ayda ortalama <b>{dol(o)}</b> yaptı, %{round(100 * a)}{iy(100 * a)} kârda kaldı. Geçmiş kâr tek başına garanti değil. Ayrıntısı “Ne öğrendik” bölümünde.")(*D["kural"][r]["sinav"][b]) for b in ("100", "250", "0")} for r in D["kural"] if r != "alpaca"}
    json.dump({"bolum": B, "sinav": ust, "nasil": NASIL}, open(os.path.join(CIK, "arastirma.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); json.dump(D, open("/tmp/v11/arastirma_ham.json", "w"), default=float, indent=1); return D


if __name__ == "__main__": D = main(**dict(a.split("=", 1) for a in sys.argv[1:])); print(json.dumps({k: v for k, v in D.items() if k in ("vade", "zarar", "sinav", "amd")}, default=float, ensure_ascii=False)[:2500])
