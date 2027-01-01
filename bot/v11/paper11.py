# -*- coding: utf-8 -*-
"""SAMURAI v1.1 PAPER BOT. Kullanicinin kendi Alpaca PAPER hesabinda uc vade gunu kuralini yan yana dener: her kuraldan bir kombinasyon (paper11.json), her stratejide 1 kontrat.
  normal : o gunun en yakin vadesi alinir (vade gunuyse o aksam biten opsiyon)
  atla   : hissenin vade gununde hic islem acilmaz
  sonraki: vade gunu gelen sinyalde bir sonraki vade alinir
Eski paper botundan (alpaca_paper.py, 4'lu #2) ayri calisir: kendi kaydi ve kendi emir adlari (v11-...) var, digerinin emirlerine dokunmaz.
Kayit: her alis ve satista docs/v11/veri/paper.json (ana dal), arada bes dakikada bir v11-paper dali (site her seferinde yeniden kurulmasin). Is yeniden baslarsa ikisinden yeni olani okur.
Sinyal: canli testle ayni motor (bot/ticker/motor.py). 1 Ocak 2027'den beri butun borsalarin anlik verisi (SIP) ve gercek opsiyon teklifi (OPRA); abonelik biterse eski ucretsiz yonteme doner (16 dakikadan eskisi SIP, sonrasi IEX). Her dakika bakilir.
Giris: mum kapaninca. Cikis: motor cikis dedigi dakikada, yoksa gun sonu. Alpaca vade gunu biten opsiyonda alimi 15:15'te (SPY, QQQ, IWM 15:30) keser, 15:30'dan (15:45) sonra pozisyonu kendisi kapatir: bot ondan once cikar.
Her alis ve satista o anki alis-satis teklifi de yazilir, gercek fark olculsun diye.
Kullanim: python bot/v11/paper11.py --dakika 325  |  --kuru (emir yok)  |  --prova 2026-12-28 --cikti d.json (gecmis gunu dakika dakika oynatir, emir yok)  |  --prova baglanti (hesap ve kontrat sorgulari calisiyor mu, emir yok)"""
import argparse, copy, json, os, subprocess, sys, tempfile, time, traceback
from datetime import date, datetime, timedelta, timezone
from multiprocessing import get_context
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.abspath(os.path.join(BU, "..", "..")); sys.path.insert(0, os.path.join(KOK, "bot", "izle")); sys.path.append(os.path.join(KOK, "bot"))
import izle as Z
import canli_veri as CV
os.environ["IGNE"] = str(Z.CIKIS)                           # v1.1'in cikisi: mumun fitilli kapanip kapanmayacagi o anda bilinemez, test de bot da ayni kurali kullanir
from izle import T, V4, M, veri, duz, ma_durum, np, pd, requests
NY = T.NY
PAPER = "https://paper-api.alpaca.markets"                  # SADECE paper. Gercek hesap adresi bu dosyada yok.
AYAR, DURUM = os.path.join(BU, "paper11.json"), os.path.join(KOK, "docs", "v11", "veri", "paper.json")
GEC = 3                                                     # sinyal bu kadar dakikadan eskiyse girilmez (kacan yazilir)
GENIS = ("SPY", "QQQ", "IWM")                               # vade gunu son alim 15:30, zorla satis 15:45 olanlar
yaz = lambda *a: print(f"{pd.Timestamp.now(tz=NY):%H:%M:%S}", *a, flush=True)
oku = lambda f, v=None: json.load(open(f, encoding="utf-8")) if os.path.exists(f) else v
dk_ = lambda s: int(s[:2]) * 60 + int(s[3:5]); sa_ = lambda d: f"{d // 60:02d}:{d % 60:02d}"
OT = requests.Session(); KURU = False; DAL = "v11-paper"


# ---------- veri (istek siniri kuyruguna girmez: dakikada 2-3 istek)
def veri_al(yol, p):
    for d in range(3):
        try:
            r = OT.get(T.VERI_URL + yol, params=p, timeout=12)
            if r.status_code == 200: return r.json()
            if r.status_code not in (429, 500, 502, 503, 504): raise RuntimeError(f"veri {r.status_code}: {r.text[:160]}")
        except requests.RequestException as e: yaz("baglanti", type(e).__name__)
        time.sleep(1.5 + d)
    raise RuntimeError("veri alinamadi: " + yol)


ops_al = CV.opra(lambda yol, p: veri_al(yol, p))             # opsiyon teklifi: once OPRA, olmazsa eski yaklasik teklif


def barlar(sem, feed, a, b):
    """cok hisse, tek istek: {hisse: dakika tablosu}"""
    o, token = {s: [] for s in sem}, None
    while True:
        p = {"symbols": ",".join(sem), "timeframe": "1Min", "start": T.zs(a), "end": T.zs(b), "limit": 10000, "adjustment": "raw", "feed": feed}; p.update({"page_token": token} if token else {}); j = veri_al("/v2/stocks/bars", p)
        for s, l in (j.get("bars") or {}).items(): o[s] += l
        token = j.get("next_page_token")
        if not token: break
    out = {}
    for s, l in o.items():
        if not l: out[s] = None; continue
        d = pd.DataFrame(l); d["t"] = pd.to_datetime(d["t"], utc=True); d = d.drop_duplicates("t").set_index("t").sort_index().reindex(columns=["o", "h", "l", "c", "v", "n", "vw"]).astype(float).fillna(0.0); d.index = d.index.tz_convert(NY); k = d.index.hour * 60 + d.index.minute; out[s] = d[(k >= 570) & (k < 960)]
    return out


def bugunku(sem, g, s):
    """bugunun tamamlanmis dakikalari: butun borsalar, anlik. Olmazsa SIP (16 dakikadan eski) + IEX (hacmi SIP'e olceklenir)"""
    V = CV.bugun(barlar, sem, g, s)
    if V is not None: return {x: V.get(x) for x in sem}
    bas = pd.Timestamp(f"{g} 09:30", tz=NY).tz_convert("UTC"); su = s.tz_convert("UTC"); sin = su - pd.Timedelta(minutes=16); sip = barlar(sem, "sip", bas, sin) if sin > bas else {}; iex = barlar(sem, "iex", bas, su); out = {}
    for x in sem:
        a, b = sip.get(x), iex.get(x); b = None if b is None else b[b.index < s.floor("min")]
        if a is None or not len(a): out[x] = b; continue
        if b is None or not len(b): out[x] = a; continue
        ort = b.index.intersection(a.index); k = a.loc[ort, "v"].sum() / max(b.loc[ort, "v"].sum(), 1) if len(ort) else 1.0; ek = b[b.index > a.index[-1]].copy(); ek["v"] *= k; ek["n"] *= k; out[x] = pd.concat([a, ek])
    return out


def son_islem(sem):
    j = veri_al("/v2/stocks/trades/latest", {"symbols": ",".join(sem), "feed": "sip" if CV.DURUM["tam"] else "iex"}).get("trades") or {}; return {s: (pd.Timestamp(x["t"]).tz_convert(NY).floor("min"), float(x["p"])) for s, x in j.items() if x.get("p")}


# ---------- sinyal: canli testin motoru, opsiyon fiyati olmadan
G_ = {}                                                     # hisse -> (gecmis dakikalar, gunluk, kat, ayi mi, uyeler); surecler ayrilinca ortak


def _sinyal(a):
    sym, b, g, kes, kap = a
    try:
        h, G, kat, ayi, uy = G_[sym]; V4.AKTIF_SYM[0] = sym; veri.KAT[sym] = kat; duz.GUNLUK[sym] = G; t0 = pd.Timestamp(f"{g} 09:30", tz=NY); b = b[b.index <= t0 + pd.Timedelta(minutes=kes)]
        if not len(b): return sym, None, None
        fy = float(b.c.iloc[-1])
        if kes < kap:                                       # kapanisa kadar son fiyatla doldur (canli testteki gibi): acik islem boyle anlasilir
            i = pd.date_range(t0 + pd.Timedelta(minutes=kes + 1), t0 + pd.Timedelta(minutes=kap), freq="1min"); ek = pd.DataFrame({k: fy for k in ("o", "h", "l", "c", "vw")}, index=i); ek["v"] = 0.0; ek["n"] = 0.0; b = pd.concat([b, ek[b.columns]])
        D = T.Dakika(pd.concat([h, b])); gn = D.gun_no[g]; dg = M.Deger(sym, D, [g], {gn: {}}, {gn: np.array([])}, [1], [ayi]); O = {}
        for u, (t, i) in uy.items():
            if t and not ayi: continue
            q = dg.dok(*divmod(i, M.NF)); L = []
            for j in range(len(q["gi"])):
                e0, e1 = int(q["gdk"][j]), int(q["cdk"][j])                       # cikis cizgisi mum basinda bellidir: fiyat degdigi dakika kesinlesir, mumun kapanmasi beklenmez
                if q["gun"][j] != 0 or D.dk[e0] - 570 > kes: continue
                L.append((int(q["yon"][j]), int(D.dk[e0]) + 1, None if D.dk[e1] - 570 > kes else int(D.dk[e1]) + 1, round(float(D.c[e0] * D.kat[e0]), 4)))      # yon, giris dakikasi (mum kapanisi), cikis dakikasi, giristeki hisse fiyati
            if L: O[u] = L
        return sym, O, fy
    except Exception: return sym, None, traceback.format_exc()[-700:]


def sinyaller(B, g, kes, kap, isci=4):
    M.kutuphane(); L = [(s, b, g, kes, kap) for s, b in B.items() if b is not None and len(b)]; O, F = {}, {}
    with get_context("fork").Pool(min(isci, max(len(L), 1))) as p:
        for s, o, f in p.imap_unordered(_sinyal, L):
            if isinstance(f, str): yaz(s, "sinyal hatasi", f); continue
            if o is not None: O.update(o); F[s] = f
    return O, F


def gun_hazirla(ay, g):
    """gunun basinda: gecmis dakikalar, gunluk mumlar, rejim"""
    U = {}; G_.clear()
    for k in ay["kombi"]:
        for u in k["uye"]: U.setdefault(u.split(":")[0], {})[u] = (int(u.split(":")[1][0] == "e"), int(u.split(":")[1][1:]))
    bit = datetime(g.year, g.month, g.day, 4, tzinfo=timezone.utc)
    for sym, uy in U.items():
        h = Z.hisse(sym, bit); h = h[h.index.date < g]; duz.GUNLUK.pop(sym, None); G = duz.gunluk(sym); G = G[G.index <= str(g)]; kat = veri.kat_bul(veri.gunluk_ham(sym), G.c); s = G.c.copy()
        if str(g) not in s.index: s.loc[str(g)] = np.nan
        G_[sym] = (h, G, kat, int(ma_durum(s.values, 30, 20, 3)[-1]) == 1, uy)
    return {s: int(v[3]) for s, v in G_.items()}


# ---------- kontrat
VADE = {}


def vadeler(sym, g, f):
    if (sym, g) not in VADE:
        j = ops_al(f"/v1beta1/options/snapshots/{sym}", {"feed": "indicative", "limit": 1000, "type": "call", "expiration_date_gte": str(g), "expiration_date_lte": str(g + timedelta(days=14)), "strike_price_gte": round(f * .97 - 1, 2), "strike_price_lte": round(f * 1.03 + 1, 2)})
        v = sorted({k[len(sym):len(sym) + 6] for k, x in (j.get("snapshots") or {}).items() if (x.get("latestQuote") or {}).get("ap")})
        if not v: return []
        VADE[(sym, g)] = [datetime.strptime(x, "%y%m%d").date() for x in v]
    return VADE[(sym, g)]


def kontrat(sym, vade, tip, f):
    """giris fiyatina en yakin kullanim fiyati -> (kontrat adi, alis teklifi, satis teklifi)"""
    b = max(1.5, f * .03); j = ops_al(f"/v1beta1/options/snapshots/{sym}", {"feed": "indicative", "limit": 200, "type": "call" if tip == "C" else "put", "expiration_date": str(vade), "strike_price_gte": round(f - b, 2), "strike_price_lte": round(f + b, 2)})
    A = [(abs(int(o[-8:]) / 1000 - f), o, float(q.get("bp") or 0), float(q["ap"])) for o, x in (j.get("snapshots") or {}).items() for q in [x.get("latestQuote") or {}] if q.get("ap")]; return min(A)[1:] if A else None


def teklif(occ, al=None):
    q = (((al or ops_al)("/v1beta1/options/quotes/latest", {"symbols": occ, "feed": "indicative"}).get("quotes") or {}).get(occ)) or {}; return float(q.get("bp") or 0), float(q.get("ap") or 0)


# ---------- emir
def api(yontem, yol, **kw):
    r = OT.request(yontem, PAPER + yol, timeout=15, **kw)
    try: return r.status_code, r.json()
    except Exception: return r.status_code, {"metin": r.text[:200]}


def emir(occ, taraf, adet, ad, bekle=12):
    """market emri; dolana kadar kisa sure bekler. donus: kayit (durum: filled / rejected / ...)"""
    try: b, a = teklif(occ)
    except Exception: b, a = 0.0, 0.0
    o = {"zaman": f"{pd.Timestamp.now(tz=NY):%H:%M:%S}", "alis": b, "satis": a, "fark": round(a - b, 2) if a and b else None}
    if KURU: o.update(durum="kuru", fiyat=a if taraf == "buy" else b); return o
    try: k, h = api("POST", "/v2/orders", json={"symbol": occ, "qty": str(adet), "side": taraf, "type": "market", "time_in_force": "day", "client_order_id": ad})
    except requests.RequestException as e: k, h = 0, f"client_order_id? baglanti {type(e).__name__}"; time.sleep(2)      # emir gitmis de olabilir: adindan sor
    if k not in (200, 201) and "client_order_id" in str(h):                                       # bu emir daha once gitmis (is yeniden baslamis): eskisini sahiplen, ikinci kez alma
        k, h = api("GET", "/v2/orders:by_client_order_id", params={"client_order_id": ad}); o["eski"] = 1
    h = h if isinstance(h, dict) else {"message": str(h)}; o.update(id=h.get("id"), durum=h.get("status") or "rejected")
    if h.get("filled_avg_price"): o["fiyat"] = float(h["filled_avg_price"])
    if k not in (200, 201): o["hata"] = str(h.get("message") or h)[:200]; o["durum"] = "rejected"
    t = time.time()
    while o.get("id") and o["durum"] not in ("filled", "rejected", "canceled", "expired") and time.time() - t < bekle: time.sleep(1); dolum(o)
    yaz("EMIR", taraf, occ, ad, {x: o.get(x) for x in ("durum", "fiyat", "alis", "satis", "hata")}); return o


def dolum(o):
    k, h = api("GET", f"/v2/orders/{o['id']}")
    if k == 200:
        o["durum"] = h.get("status")
        if h.get("filled_avg_price"): o["fiyat"] = float(h["filled_avg_price"])


def cik(p, neden, ad):
    """alim dolmadiysa satis gonderilmez: emir iptal edilir. -> True: kayit kapandi"""
    a = p["al"]
    if not KURU and a.get("durum") != "filled":
        dolum(a)
        if a.get("durum") != "filled":
            api("DELETE", f"/v2/orders/{a['id']}"); time.sleep(1); dolum(a)
            if a.get("durum") != "filled": p.update(neden="alım dolmadı", kar=0.0); return True
    n = p["deneme"] = p.get("deneme", 0) + 1; p["neden"] = neden; p["sat"] = emir(p["occ"], "sell", p["adet"], f"{ad}-s{n}")
    if p["sat"]["durum"] == "rejected": return n >= 8        # bir sonraki dakika yeniden dene
    kar(p); return True


def kar(p):
    x, y = p["al"].get("fiyat"), (p.get("sat") or {}).get("fiyat")
    if x and y is not None: p["kar"] = round(((y - x) * 100 - .1) * p["adet"], 1)


# ---------- bir dakika
def adim(ay, d, g, s, O, F, kap):
    """O: motorun su ana kadarki islemleri, F: son hisse fiyatlari. -> degisti mi"""
    deg = False
    for K in ay["kombi"]:
        R = d["kombi"].setdefault(K["kod"], {"acik": {}, "kapali": [], "kacan": []}); n = len(R["kapali"])
        for u in K["uye"]:
            try: deg |= uye_adim(ay, K, R, u, g, s, O, F, kap)
            except Exception as e: traceback.print_exc(); d["hata"] = {"zaman": f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M}", "metin": f"{K['kod']} {u}: {type(e).__name__}: {e}"[:300]}      # bir hissenin hatasi digerlerini durdurmasin
        for p in R["kapali"][max(0, n - 12):]:                 # satis emri sonradan iptal olduysa yeniden sat
            q = p.get("sat") or {}
            if (q.get("durum") in ("canceled", "expired") or q.get("durum") == "rejected" and p.get("deneme", 0) < 8) and q.get("fiyat") is None and p["anahtar"].startswith(str(g)): cik(p, p["neden"], f"v11-{K['kod']}-{p['anahtar']}".replace("|", "-").replace(":", "")); deg = True
    return deg


def uye_adim(ay, K, R, u, g, s, O, F, kap):
    m = s.hour * 60 + s.minute; deg = False; son = 570 + kap + 1                        # m: su an; son: kapanis dakikasi (960, yarim gun 780)
    sym = u.split(":")[0]; fy = F.get(sym); L = {t[1]: t for t in O.get(u, [])}                    # fy yoksa (veri gelmedi) sadece saatle kapanis yapilir
    for ak in [k for k, p in R["acik"].items() if p["uye"] == u and not k.startswith(str(g))]:            # onceki gunden kalan (is kopmus): vadesi gecmediyse hemen sat
        p = R["acik"][ak]; deg = True
        if p["vade"] < str(g): p["neden"] = "önceki günden kaldı, vadesi doldu"; tamam = True
        else: tamam = cik(p, "önceki günden kalmıştı", f"v11-{K['kod']}-{ak}".replace("|", "-").replace(":", ""))
        if tamam: R["kapali"].append({"anahtar": ak, **p}); del R["acik"][ak]
    for ak in [k for k, p in R["acik"].items() if p["uye"] == u and k.startswith(str(g))]:
        p = R["acik"][ak]; bugun_biter = p["vade"] == str(g); zor = son - (20 if sym in GENIS else 35) if bugun_biter else son - 3; q = next((L[x] for x in L if abs(x - p["e0"]) <= 1 and L[x][0] == p["yon"]), None); ne = None
        if m >= zor: ne = "gün sonu"
        elif fy is None: continue
        elif q and q[2] is not None: ne = "çıkış çizgisi"
        elif q is None and m >= p["e0"] + 19: ne = "sinyal tam veriyle kayboldu"
        if ne:
            p["hisse_cikis"] = fy; deg = True
            if cik(p, ne, f"v11-{K['kod']}-{ak}".replace("|", "-").replace(":", "")): R["kapali"].append({"anahtar": ak, **p}); del R["acik"][ak]
    for e0, t in L.items() if fy else ():
        ak = f"{g}|{u}|{sa_(e0)}"
        if t[2] is not None and m - e0 <= GEC: continue
        if any(k.rsplit("|", 1)[0] == f"{g}|{u}" and abs(dk_(k.rsplit("|", 1)[1]) - e0) <= 1 for k in [*R["acik"], *[x["anahtar"] for x in R["kapali"]], *[x["anahtar"] for x in R["kacan"]]]): continue
        kac = lambda ne: R["kacan"].append({"anahtar": ak, "uye": u, "yon": t[0], "neden": ne, "gorulen": sa_(m)}); deg = True
        if m - e0 > GEC: kac("sinyal geç göründü"); continue
        V = vadeler(sym, g, fy); v = V[0] if V else None
        if not v: kac("kontrat bulunamadı"); continue
        if v == g and K["kural"] == "atla": kac("vade günü, kural gereği pas"); continue
        if v == g and K["kural"] == "sonraki": v = next((x for x in V if x > g), None)
        if not v: kac("sonraki vade bulunamadı"); continue
        if m >= (son - (32 if sym in GENIS else 47) if v == g else son - 5): kac("Alpaca vade günü bu saatte alım kabul etmiyor" if v == g else "kapanışa az kaldı"); continue
        c = kontrat(sym, v, "C" if t[0] > 0 else "P", t[3])
        if not c or c[2] < .05: kac("kontrat bulunamadı"); continue
        a = emir(c[0], "buy", ay["adet"], f"v11-{K['kod']}-{ak}".replace("|", "-").replace(":", "") + "-a")
        if a["durum"] == "rejected":
            if m - e0 >= GEC: kac("Alpaca reddetti: " + a.get("hata", ""))
            continue                                         # yoksa bir sonraki dakika yeniden dener
        R["acik"][ak] = {"uye": u, "sym": sym, "yon": t[0], "e0": e0, "occ": c[0], "vade": str(v), "adet": ay["adet"], "hisse_giris": t[3], "al": a}
    return deg


def bos(): return {"kombi": {}, "guncel": None}


def yukle():
    """son kayit: ana daldaki dosya ile v11-paper dalindakinden yeni olani"""
    a = oku(DURUM, bos())
    if os.environ.get("GITHUB_ACTIONS") and not KURU and Z.git("fetch", "-q", "--depth", "1", "origin", DAL).returncode == 0:
        try: b = json.loads(Z.git("show", "FETCH_HEAD:paper.json").stdout); a = max(a, b, key=lambda x: x.get("guncel") or "")
        except Exception as e: yaz("dal okunamadi", str(e)[:100])
    return a


def dala():
    """anlik durum: tek kayitlik v11-paper dali"""
    d = tempfile.mkdtemp(); json.dump(json.load(open(DURUM, encoding="utf-8")), open(os.path.join(d, "paper.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); url = Z.git("remote", "get-url", "origin").stdout.strip(); ek = Z.git("config", "--get-regexp", r"^http\..*extraheader").stdout.strip().split(" ", 1); Z.git("init", "-q", "-b", DAL, d=d)
    if len(ek) == 2: Z.git("config", ek[0], ek[1], d=d)
    Z.git("config", "user.name", "tunel-bot", d=d); Z.git("config", "user.email", "tunel-bot@users.noreply.github.com", d=d); Z.git("add", "-A", d=d); Z.git("commit", "-q", "-m", "Samurai v1.1 paper: anlik durum", d=d); r = Z.git("push", "-q", "-f", url, DAL, d=d)
    if r.returncode: yaz(DAL, "dalina yazilamadi", r.stderr[-200:])


def gizle(d, n):
    """anlik borsa teklifi ve hisse fiyati herkese acik dosyaya yazilmaz: son 16 dakikaninkiler bos birakilir, sonraki kayitta dolar. Kendi dolum fiyatimiz ve alis-satis farki (fark) kalir"""
    k = copy.deepcopy(d); k["veri"] = {True: "tam", False: "ucretsiz"}.get(CV.DURUM["tam"]); yeni = lambda z: z and f"{n - pd.Timedelta(minutes=CV.GIZLI_DK):%Y-%m-%d %H:%M:%S}" < z
    for R in k["kombi"].values():
        for a, p in [*R["acik"].items(), *[(x["anahtar"], x) for x in R["kapali"][-40:]]]:
            for o, h in ((p.get("al"), "hisse_giris"), (p.get("sat"), "hisse_cikis")):
                if o and yeni(f"{a[:10]} {o.get('zaman', '')}"): o["alis"] = o["satis"] = None; p[h] = None
    return k


def kaydet(d, ana):
    """ana: islem oldu, ana dala da yaz"""
    d["guncel"] = f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M:%S}"; os.makedirs(os.path.dirname(DURUM), exist_ok=True); json.dump(gizle(d, pd.Timestamp.now(tz=NY)), open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if not os.environ.get("GITHUB_ACTIONS") or KURU: return
    dala()
    for _ in range(4 if ana else 0):
        if subprocess.run("git add docs/v11/veri/paper.json && (git diff --cached --quiet || git commit -q -m 'Samurai v1.1 paper bot') && git pull -q --rebase origin main && git push -q", shell=True, cwd=KOK).returncode == 0: break
        subprocess.run("git rebase --abort", shell=True, cwd=KOK, capture_output=True); time.sleep(4)


def devret(gecen, dakika, s):
    """GitHub isi en cok 6 saat surer, seans 6,5 saat. Is, seansin sakin bir aninda (10:17 NY, 30 ve 45 dakikalik mumlarin kapanisina denk gelmez) devredilir; sonraki is kapanisa kadar gider"""
    m = s.hour * 60 + s.minute; hafta = s.weekday() < 5
    if hafta and (617 <= m < 624 and gecen >= 8 or 510 <= m < 520 and gecen >= 15): return True      # 08:30 NY: acilisa taze is girsin
    return gecen >= dakika and not (hafta and 624 <= m < 965 and gecen < 350)


def dongu(dakika):
    bas = time.time(); hg = None; ilk = True; d = yukle(); yaz("kayit", d.get("guncel"), {k: (len(R["acik"]), len(R["kapali"])) for k, R in d["kombi"].items()})
    while not devret((time.time() - bas) / 60, dakika, pd.Timestamp.now(tz=NY)):
        s = pd.Timestamp.now(tz=NY); g = s.date(); m = s.hour * 60 + s.minute; ay = oku(AYAR)
        if s.weekday() > 4 or m < 540 or m >= 965 or not ay.get("aktif") or str(g) < ay.get("basla", ""): time.sleep(300); continue
        try:
            if hg != g:
                tk = Z.takvim(str(g), str(g))
                if str(g) not in tk: yaz("bugun borsa kapali"); time.sleep(3600); continue
                kap = tk[str(g)] - 571; rj = gun_hazirla(ay, g); hg = g; VADE.clear(); d.update(rejim=rj, ayar=ay["kombi"], basla=ay["basla"]); yaz("hazir", rj, "kap", kap, "kuru" if KURU else "paper")
            if m < 600 or m > 571 + kap + 1: time.sleep(30 if m < 600 else 300); continue
            t0 = time.time(); O, F = {}, {}
            try:
                sem = list(G_); B = bugunku(sem, g, s)
                if m % 5 == 0:                               # mum yeni kapandiysa ve son dakika henuz gelmediyse son islem fiyati kapanis sayilir
                    for x, (t, f) in son_islem(sem).items():
                        t = min(t, s.floor("min") - pd.Timedelta(minutes=1)); b = B.get(x)
                        if b is not None and len(b) and t > b.index[-1]: b.loc[t, ["o", "h", "l", "c", "vw"]] = f; b.loc[t, ["v", "n"]] = 0.0
                O, F = sinyaller(B, g, min(m - 571, kap), kap)
            except Exception as e: traceback.print_exc(); d["hata"] = {"zaman": f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M}", "metin": f"veri: {type(e).__name__}: {e}"[:300]}      # veri yoksa bile saati gelen pozisyon kapanir
            deg = adim(ay, d, g, pd.Timestamp.now(tz=NY), O, F, kap)
            if (d.get("hata") or {}).get("zaman", "z") < f"{s - pd.Timedelta(minutes=10):%Y-%m-%d %H:%M}": d.pop("hata", None)
            if deg or ilk or m % 5 == 3:
                for R in d["kombi"].values():
                    for p in R["acik"].values():
                        try: b, a = teklif(p["occ"], veri_al); p["simdi"] = {"zaman": f"{s:%H:%M}", "alis": b, "satis": a}
                        except Exception: pass
                    for p in R["kapali"][-12:]:
                        if (p.get("sat") or {}).get("id") and p["sat"].get("fiyat") is None and not KURU: dolum(p["sat"]); kar(p)
                if not KURU:
                    k, h = api("GET", "/v2/account"); d["hesap"] = {x: h.get(x) for x in ("equity", "cash", "options_trading_level")} if k == 200 else {"hata": str(h)[:200]}
                kaydet(d, deg or ilk); ilk = False
            if m % 30 == 0: yaz("tur", round(time.time() - t0, 1), "sn", {k: (len(R["acik"]), len(R["kapali"]), len(R["kacan"])) for k, R in d["kombi"].items()})
        except Exception as e:
            traceback.print_exc(); d["hata"] = {"zaman": f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M}", "metin": f"{type(e).__name__}: {e}"[:300]}; kaydet(d, False); time.sleep(20)
        time.sleep(max(1, 60 - pd.Timestamp.now(tz=NY).second + 4))


def prova(gunler, cikti):
    """gecmis gunu dakika dakika oynatir (SIP). Her dakika sadece o ana kadarki veriyle bakilir; sonuc, gun bittikten sonraki hesapla ayni mi?"""
    ay = oku(AYAR); out = {}
    for x in gunler:
        g = date.fromisoformat(x); kap = Z.takvim(x, x)[x] - 571; rj = gun_hazirla(ay, g); t0 = pd.Timestamp(f"{g} 09:30", tz=NY); B = barlar(list(G_), "sip", t0.tz_convert("UTC"), (t0 + pd.Timedelta(minutes=391)).tz_convert("UTC")); son, _ = sinyaller(B, g, kap, kap); GR, CK = {}, {}; ts = time.time()
        for kes in range(29, kap + 1):
            O, _ = sinyaller({s: b[b.index <= t0 + pd.Timedelta(minutes=kes)] for s, b in B.items() if b is not None}, g, kes, kap)
            for u, L in O.items():
                for t in L:
                    a = (u, t[0], t[1]); GR.setdefault(a, 571 + kes)
                    if t[2] is not None: CK.setdefault(a, 571 + kes)
        yaz(x, "bitti", round(time.time() - ts), "sn"); tam = {(u, t[0], t[1]): t[2] for u, L in son.items() for t in L}
        out[x] = {"rejim": rj, "satir": [[*map(str, a), sa_(a[2]), sa_(GR[a]) if a in GR else None, sa_(CK[a]) if a in CK else None, sa_(tam[a]) if tam.get(a) else None, int(a in tam)] for a in sorted(set(GR) | set(tam), key=str)]}
        for r in out[x]["satir"]: yaz("   ", r)
    json.dump(out, open(cikti, "w"), ensure_ascii=False)


def baglanti(cikti):
    """emir gondermeden: hesap okunuyor mu, her hissenin vadeleri ve kontrati bulunuyor mu"""
    ay = oku(AYAR); k, h = api("GET", "/v2/account"); yaz("hesap", k, {x: h.get(x) for x in ("status", "equity", "options_buying_power", "options_trading_level", "trading_blocked")}); g = pd.Timestamp.now(tz=NY).date(); out = {}
    k, h = api("GET", "/v2/orders:by_client_order_id", params={"client_order_id": "v11-olmayan-emir"}); yaz("adindan emir sorma", k, str(h)[:120])
    for K in ay["kombi"]:
        for u in K["uye"]:
            sym = u.split(":")[0]; f = son_islem([sym]).get(sym, (None, None))[1]; V = vadeler(sym, g, f) if f else []; c = [kontrat(sym, v, t, f) for v in V[:2] for t in "CP"]; out[f"{K['kod']} {u}"] = [f, [str(v) for v in V[:4]], c]; yaz(K["kod"], u, f, [str(v) for v in V[:4]], c)
    json.dump(out, open(cikti, "w"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dakika", type=int, default=325); ap.add_argument("--kuru", action="store_true"); ap.add_argument("--prova"); ap.add_argument("--cikti", default="/tmp/prova.json"); a = ap.parse_args()
    Z.TU.canli.anahtar(); OT.headers.update(T.OTURUM.headers); KURU = a.kuru
    if a.prova == "baglanti": baglanti(a.cikti)
    elif a.prova: prova(a.prova.split(","), a.cikti)
    else: dongu(a.dakika)
