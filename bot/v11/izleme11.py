# -*- coding: utf-8 -*-
"""SAMURAI v1.1 IZLEME BOTU: izleme listesine (docs/sinyal) eklenen v1.1 strateji ve kombinasyonlarinin giris ve cikislarini telefona bildirir (ntfy). EMIR GONDERMEZ.
v1.0'in sinyal botundan (bot/sinyal.py) ayri calisir, ona ve paper botlara dokunmaz.
  - Secim: sayfa tek bir GitHub kaydi acar ("Sinyal ayari..."). v1.0 botu icindeki "sec"i, bu bot "sec11"i okur. Sadece depo sahibinin actigi kayitlar sayilir; kod listeye karsi denetlenir.
  - Telefon kanalinin adi sadece GitHub Secret'ta (NTFY_KONU). Loglara yazilmaz.
  - Sinyal: canli testin ve v1.1 paper botunun motoru (paper11.sinyaller). Giris mum kapaninca, cikis cizgiye ilk degmede.
  - Isi elle acan insan oldugu icin gun sonu 15:40 NY (23:40 TR kis), son giris 15:30. Vade gunu biten opsiyonda paper botuyla ayni saatler.
  - Secim degisse de bot durdurulsa da acik sinyalin cikisi bildirilir.
Kullanim: python bot/v11/izleme11.py --dakika 325  |  --prova 2026-12-30 --sec "n|CRCL:u38829" --cikti d.json (gecmis gunu dakika dakika oynatir, bildirim gitmez)  |  --duman (gecici kanalla bildirim ve kontrat fiyati denemesi)"""
import argparse, json, os, re, secrets, subprocess, sys, time, traceback
from datetime import date, datetime
BU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BU)
import paper11 as P
sys.path.insert(0, os.path.join(BU, "..")); import canli_veri as CV
from paper11 import NY, KOK, oku, sa_, dk_, np, pd, requests, Z
yaz = P.yaz; DOCS = os.path.join(KOK, "docs"); DURUM = os.path.join(DOCS, "v11", "veri", "izleme.json"); SAYFA = "https://haktanmadenn-cyber.github.io/daytrading/sinyal/"
KONU = os.environ.get("NTFY_KONU", "").strip(); GEC = 3; EN_COK = 20
KURAL = {"n": ("", "O gün biteni al"), "atla": ("atla", "Vade günü işlem açma"), "sonraki": ("sonraki", "Sonraki vadeyi al")}
AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
AD = {}                                                     # kural -> {strateji: kisa ad}


def adlari_oku():
    for r, (k, _) in KURAL.items():
        x = oku(os.path.join(DOCS, "v11", "veri", k, "strateji.json")); i, j = x["alan"].index("k"), x["alan"].index("a"); AD[r] = {z[i]: z[j] for z in x["s"]}


def temiz(L):
    """kayittan gelen secim guvenilmeyen metindir: sadece listelerde olan stratejiler ve sade adlar gecer"""
    o, gor = [], set()
    for q in L if isinstance(L, list) else []:
        if not isinstance(q, dict): continue
        r, _, u = str(q.get("k", ""))[:120].partition("|"); U = u.split("+")
        if r not in KURAL or not 1 <= len(U) <= 5 or len(set(U)) != len(U) or any(a not in AD[r] for a in U): continue
        k = f"{r}|{'+'.join(U)}"
        if k in gor: continue
        gor.add(k); o.append({"k": k, "ad": re.sub(r"[^0-9A-Za-zÇĞİÖŞÜçğıöşü #'’·.,/-]", "", str(q.get("ad", "")))[:40].strip() or "v1.1"})
    return o[:EN_COK]


uyeler = lambda q: q["k"].split("|")[1].split("+")


# ---------- bildirim
def gonder(baslik, metin, etiket, oncelik=4, konu=None):
    if not (konu or KONU): return False
    for i in range(4):
        try:
            r = requests.post("https://ntfy.sh/", json={"topic": konu or KONU, "title": baslik, "message": metin, "tags": [etiket], "priority": oncelik, "click": SAYFA}, timeout=10)
            if r.ok: return True
            yaz("ntfy cevap", r.status_code)
        except requests.RequestException as e: yaz("ntfy", type(e).__name__)      # hata metni kanal adini icerebilir, yazma
        time.sleep(3 * (i + 1))
    return False


sayi = lambda v: f"{v:.2f}".replace(".", ",")
tr_saat = lambda t: t.tz_convert("Europe/Istanbul").strftime("%H:%M")
kon = lambda p: f"{p['sym']} {'Call' if p['yon'] > 0 else 'Put'}" + (f" {int(p['occ'][-8:]) / 1000:g}".replace(".", ",") if p.get("occ") else "")


def bildir(L, tur):
    """ayni kontratin ayni anda gelen sinyalleri tek bildirim"""
    G = {}
    for p in L: G.setdefault((p["sym"], p["yon"], p.get("occ"), p.get("neden")), []).append(p)
    for V in G.values():
        p = V[0]; ad = list(dict.fromkeys(a for q in V for a in q["adlar"])); bas = ", ".join(ad[:2]) + (f" +{len(ad) - 2}" if len(ad) > 2 else ""); st = "Samurai v1.1 · " + ", ".join(dict.fromkeys(q["kisa"] for q in V)); son = "\nKural: " + ", ".join(dict.fromkeys(KURAL[q["r"]][1] for q in V)) + (f"\n{', '.join(ad)}" if len(ad) > 2 else "")
        if tur == "gir":
            v = date.fromisoformat(p["vade"]) if p.get("vade") else None; fi = f"Prim {sayi(p['p0'])} $, vade {v.day} {AYLAR[v.month - 1]}" if p.get("occ") else "Kontrat fiyatı alınamadı, fiyata en yakın kullanım fiyatını seç" + (f". Vade {v.day} {AYLAR[v.month - 1]}" if v else "")
            ok = gonder(f"{bas} · AL {kon(p)}", f"{st}\n{fi}\nHisse {sayi(p['h0'])} $, saat {p['saat0']}{son}", "green_circle" if p["yon"] > 0 else "red_circle")
        else:
            f = round((p["p1"] - p["p0"]) * 100) if p.get("p0") and p.get("p1") is not None else None; s = f"Prim {sayi(p['p0'])} → {sayi(p['p1'])} $ ({'+' if f >= 0 else '−'}{abs(f)} $)" if f is not None else "Prim fiyatı alınamadı"
            ok = gonder(f"{bas} · SAT {kon(p)}", f"{st}\n{s}\n{p['neden']}, saat {p['saat1']}{son}", "checkered_flag", 5)
        for q in V: q["gitti_" + tur] = ok


# ---------- bir dakika
def adim(d, sec, g, s, O, F, kap):
    """sec: izlenen secimler (bot durduysa bos). O: motorun su ana kadarki islemleri {strateji: [(yon, giris dk, cikis dk, hisse)]}, F: son hisse fiyatlari. -> degisti mi"""
    m = s.hour * 60 + s.minute; son = 571 + kap; saat = tr_saat(s); gir, cik, kalan = [], [], []
    for p in d["acik"]:                                    # cikislar
        gn = p["sym"] in P.GENIS; zor = son - (20 if gn else 35) if p.get("vade") == str(g) else son - 20; q = next((t for t in O.get(p["u"], []) if abs(t[1] - p["mum"]) <= 1 and t[0] == p["yon"]), None); ne = None
        if m >= zor: ne = "Gün sonu, kapat"
        elif p["sym"] not in F: pass                        # veri gelmedi, bir sonraki dakikaya bak
        elif q and q[2] is not None: ne = "Fiyat çıkış çizgisine değdi"
        elif q is None and m >= p["mum"] + 19: ne = "Sinyal tam veride oluşmadı, kapat"
        if not ne: kalan.append(p); continue
        try: b = P.teklif(p["occ"])[0] if p.get("occ") else None
        except Exception as e: yaz("fiyat", p["occ"], type(e).__name__); b = None
        p.update(neden=ne, ts1=time.time(), saat1=saat, h1=F.get(p["sym"]), p1=b); cik.append(p)
    d["acik"] = kalan; d["kapali"] = (d["kapali"] + cik)[-200:]; IS = {}
    for q in sec:
        r = q["k"].split("|")[0]
        for u in uyeler(q): IS.setdefault((r, u), []).append(q["ad"])
    var = {(p["r"], p["u"], p["mum"] + k) for p in d["acik"] + d["kapali"] if p["gun"] == str(g) for k in (-1, 0, 1)}; tek = {}
    for (r, u), ad in IS.items():                           # girisler
        sym = u.split(":")[0]
        for t in O.get(u, []) if sym in F else ():
            e0 = t[1]
            if m - e0 > GEC or m < e0 or t[2] is not None or (r, u, e0) in var or m > son - 30: continue
            try: V = P.vadeler(sym, g, F[sym])
            except Exception as e: yaz("vade", sym, type(e).__name__); V = []
            v = V[0] if V else None
            if v == g and r == "atla": continue
            if v == g and r == "sonraki": v = next((x for x in V if x > g), None)
            if v == g and m >= son - (32 if sym in P.GENIS else 47): continue
            a = (sym, t[0], v)
            if a not in tek:
                try: tek[a] = P.kontrat(sym, v, "C" if t[0] > 0 else "P", t[3]) if v else None
                except Exception as e: yaz("kontrat", sym, type(e).__name__); tek[a] = None
            c = tek[a]; p = {"r": r, "u": u, "sym": sym, "yon": t[0], "mum": e0, "h0": t[3], "kisa": AD[r].get(u, u), "adlar": ad, "occ": c[0] if c else None, "vade": str(v) if v else None, "p0": c[2] if c else None, "gun": str(g), "saat0": saat, "ts0": time.time()}; gir.append(p); d["acik"].append(p)
    bildir(gir, "gir"); bildir(cik, "cik"); return bool(gir or cik)


# ---------- ayar ve kayit
def ayar_oku(son):
    """depo sahibinin actigi, icinde sec11 olan en yeni ayar kaydi. Kaydi v1.0 botu kapatir; o yuzden kapalilara da bakilir"""
    depo, tok = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (depo and tok): return None
    sahip = depo.split("/")[0]
    try: r = requests.get(f"https://api.github.com/repos/{depo}/issues", params={"state": "all", "creator": sahip, "per_page": 15, "sort": "created", "direction": "desc"}, headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}, timeout=10); r.raise_for_status(); K = r.json()
    except (requests.RequestException, ValueError) as e: yaz("ayar okunamadi", type(e).__name__); return None
    return ayar_sec(K, sahip, son)


def ayar_sec(K, sahip, son):
    iyi = None
    for x in K:
        if (x.get("user") or {}).get("login") != sahip or x.get("pull_request") or not str(x.get("title", "")).startswith("Sinyal ayarı"): continue
        z = pd.Timestamp(x["created_at"]).timestamp() * 1000 + 999
        if z <= son or iyi and z <= iyi["z"]: continue
        try:
            t = x.get("body") or ""; a = json.loads(t[t.index("{"):t.rindex("}") + 1])
            if isinstance(a.get("sec11"), list): iyi = {"z": z, "acik": bool(a.get("acik")), "sec": temiz(a["sec11"])}
        except (ValueError, AttributeError, TypeError): yaz("anlasilmayan ayar kaydi", x.get("number"))
    return iyi


def bos(): return {"ayar": {"z": 0, "acik": False, "sec": []}, "acik": [], "kapali": []}


GIZLI = [False]


def kaydet(d):
    d["guncel"] = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"); k, GIZLI[0] = CV.gizle(d); json.dump(k, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if not os.environ.get("GITHUB_ACTIONS"): return
    for _ in range(5):
        if subprocess.run("git add docs/v11/veri/izleme.json && (git diff --cached --quiet || git commit -q -m 'Samurai v1.1 izleme') && git pull -q --rebase origin main && git push -q", shell=True, cwd=KOK).returncode == 0: return
        subprocess.run("git rebase --abort", shell=True, cwd=KOK, capture_output=True); time.sleep(4)


def fiyat_ekle(B, sem, s):
    """mum yeni kapandiysa ve son dakika henuz gelmediyse son islem fiyati kapanis sayilir (paper botundaki gibi)"""
    for x, (t, f) in P.son_islem(sem).items():
        t = min(t, s.floor("min") - pd.Timedelta(minutes=1)); b = B.get(x)
        if b is not None and len(b) and t > b.index[-1]: b.loc[t, ["o", "h", "l", "c", "vw"]] = f; b.loc[t, ["v", "n"]] = 0.0


def dongu(dakika):
    """-> bir sonraki is baslasin mi"""
    bas = time.time(); d = oku(DURUM, bos()); hazir = None; kap = None; son_yaz = 0; bekle = 0
    while not P.devret((time.time() - bas) / 60, dakika, pd.Timestamp.now(tz=NY)):
        try:
            deg = False; a = ayar_oku(d["ayar"]["z"])
            if a:
                once = d["ayar"]; d["ayar"] = a; deg = True; n = len(a["sec"]); yaz("ayar", a["acik"], n)
                if a["acik"] and n: gonder("Samurai v1.1 izleme açık", f"{n} seçim izleniyor: {', '.join(q['ad'] for q in a['sec'][:12])}", "bell", 3)
                elif once["acik"] and once["sec"]: gonder("Samurai v1.1 izleme kapalı", "v1.1 için yeni giriş bildirimi gelmeyecek." + (" Açık sinyallerin çıkışını yine haber vereceğim." if d["acik"] else ""), "no_bell", 3)
            s = pd.Timestamp.now(tz=NY); g = s.date(); m = s.hour * 60 + s.minute; eski = [p for p in d["acik"] if p["gun"] != str(g)]
            if eski:
                for p in eski: p["neden"] = "gün değişti, çıkış bildirimi gidemedi"
                d["kapali"] = (d["kapali"] + eski)[-200:]; d["acik"] = [p for p in d["acik"] if p["gun"] == str(g)]; deg = True
            sec = d["ayar"]["sec"] if d["ayar"]["acik"] else []
            if not sec and not d["acik"]:                   # izlenecek bir sey yok: is bosuna acik kalmasin. Yeni secim yapilinca kayit isi kendisi baslatir
                bekle += 1
                if deg: kaydet(d)
                if bekle >= 3: return False
                time.sleep(20); continue
            bekle = 0
            if s.weekday() < 5 and 540 <= m < 965:
                U = sorted({u for q in sec for u in uyeler(q)} | {p["u"] for p in d["acik"]})
                if hazir != (g, U):
                    tk = Z.takvim(str(g), str(g)); kap = tk[str(g)] - 571 if str(g) in tk else None
                    if kap is not None: d["rejim"] = P.gun_hazirla({"kombi": [{"uye": U}]}, g); P.VADE.clear(); yaz("hazir", len(P.G_), "hisse", d["rejim"], "kap", kap); s = pd.Timestamp.now(tz=NY); m = s.hour * 60 + s.minute
                    hazir = (g, U)
                if kap is not None and 600 <= m <= 571 + kap - 5:
                    O, F = {}, {}
                    try:
                        sem = list(P.G_); B = CV.bugun(P.barlar, sem, g, s); tam = B is not None; B = B if tam else P.bugunku(sem, g, s)
                        if m % 5 == 0 and not tam: fiyat_ekle(B, sem, s)
                        O, F = P.sinyaller(B, g, min(m - 571, kap), kap); d.pop("hata", None)
                    except Exception as e: traceback.print_exc(); d["hata"] = {"zaman": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"), "metin": f"veri: {type(e).__name__}"}      # veri yoksa bile saati gelen cikis bildirilir
                    deg |= adim(d, sec, g, pd.Timestamp.now(tz=NY), O, F, kap)
            if deg or time.time() - son_yaz > 3600 or GIZLI[0] and not CV.gizle(d)[1]: kaydet(d); son_yaz = time.time()
        except Exception as e:
            traceback.print_exc(); d["hata"] = {"zaman": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"), "metin": type(e).__name__}
            if time.time() - son_yaz > 600: kaydet(d); son_yaz = time.time()
            time.sleep(10)
        time.sleep(max(1, 60 - pd.Timestamp.now(tz=NY).second + 4))
    return True


# ---------- denemeler
def prova(x, sec, cikti):
    """gecmis gunu botun kendi adim()'iyla dakika dakika oynatir, canli testin ayni gunuyle karsilastirir"""
    global gonder
    M = []; gonder = lambda b, t, e, o=4, konu=None: M.append([b, t]) or True; g = date.fromisoformat(x); K = oku(os.path.join(DOCS, "izle", "veri", f"gun_{x}.json")); L = temiz([{"k": k, "ad": f"v1.1 deneme {i + 1}"} for i, k in enumerate(sec.split(";"))]); yaz("secim", L)
    P.vadeler = lambda s, g_, f: [date.fromisoformat(K["S"][s]["vade"]), date(2027, 1, 15)] if s in K["S"] and K["S"][s].get("vade") else []; P.kontrat = lambda s, v, t, f: (f"{s}{v:%y%m%d}{t}{int(round(f)) * 1000:08d}", 1.0, 1.1); P.teklif = lambda o: (1.0, 1.1)
    kap = Z.takvim(x, x)[x] - 571; U = sorted({u for q in L for u in uyeler(q)}); rj = P.gun_hazirla({"kombi": [{"uye": U}]}, g); t0 = pd.Timestamp(f"{x} 09:30", tz=NY); B = P.barlar(list(P.G_), "sip", t0.tz_convert("UTC"), (t0 + pd.Timedelta(minutes=391)).tz_convert("UTC")); d = bos()
    for m in range(600, 571 + kap - 4):
        kes = m - 571; O, F = P.sinyaller({s: b[b.index <= t0 + pd.Timedelta(minutes=kes)] for s, b in B.items() if b is not None}, g, kes, kap); adim(d, L, g, t0 + pd.Timedelta(minutes=m - 570, seconds=4), O, F, kap)
    IZ = {}
    for e in (os.path.join(DOCS, "v11", "veri", k, "strateji.json") for k, _ in KURAL.values()): q = oku(e); IZ.update({z[q["alan"].index("k")]: z[q["alan"].index("iz")] for z in q["s"] if z[q["alan"].index("iz")]})
    R = [[f"{p['r']} {p['u']}", p["yon"], p["mum"], p["saat0"], p.get("saat1"), p.get("neden"), p["occ"]] for p in d["kapali"] + d["acik"]]; T = [[f"{q['k'].split('|')[0]} {u}", K["K"].get(IZ.get(u) or u), K["J"].get(IZ.get(u) or u), K["S"].get(u.split(":")[0], {}).get("vade")] for q in L for u in uyeler(q)]
    for r in R: yaz("BOT", r)
    for t in T: yaz("TEST", t)
    for b in M: yaz("BILDIRIM", b)
    json.dump({"rejim": rj, "bot": R, "test": T, "bildirim": M, "acik": len(d["acik"])}, open(cikti, "w"), ensure_ascii=False)


def duman():
    """gecici kanala bildirim gidip geri okunuyor mu, kontrat fiyati geliyor mu"""
    k = "tunel-deneme-" + secrets.token_hex(8); g = pd.Timestamp.now(tz=NY).date(); f = P.son_islem(["CRCL", "MSFT"]); V = P.vadeler("CRCL", g, f["CRCL"][1]); c = P.kontrat("CRCL", V[0], "P", f["CRCL"][1]); yaz("fiyat", f, "vade", V[:3], "kontrat", c, "teklif", P.teklif(c[0]))
    global KONU
    KONU = k; p = {"r": "atla", "u": "CRCL:u39645", "sym": "CRCL", "yon": -1, "mum": 630, "h0": f["CRCL"][1], "kisa": AD["atla"]["CRCL:u39645"], "adlar": ["v1.1 5'li #1 · 250 bin"], "occ": c[0], "vade": str(V[0]), "p0": c[2], "gun": str(g), "saat0": "18:30"}; bildir([p], "gir"); p.update(neden="Fiyat çıkış çizgisine değdi", saat1="19:12", p1=c[1]); bildir([p], "cik"); time.sleep(2)
    for x in requests.get(f"https://ntfy.sh/{k}/json", params={"poll": "1"}, timeout=10).text.splitlines(): x = json.loads(x); yaz("GELEN", x.get("title"), "|", x.get("message", "").replace("\n", " / "))
    yaz("ayar kaydi", ayar_oku(0))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dakika", type=int, default=325); ap.add_argument("--prova"); ap.add_argument("--sec", default=""); ap.add_argument("--duman", action="store_true"); ap.add_argument("--cikti", default="/tmp/prova.json"); a = ap.parse_args(); adlari_oku()
    P.KURU = True                                           # bu dosya emir fonksiyonlarini hic cagirmaz; yine de kapali dursun
    if not (a.prova or a.duman):
        if not KONU: yaz("NTFY_KONU girilmemis, bot beklemede"); sys.exit(0)
        d_ = oku(DURUM, bos())
        if not (d_["acik"] or d_["ayar"]["acik"] and d_["ayar"]["sec"] or ayar_oku(d_["ayar"]["z"])): yaz("izlenen v1.1 secimi yok"); sys.exit(0)
    Z.TU.canli.anahtar(); P.OT.headers.update(P.T.OTURUM.headers); P.veri_al = CV.opra(P.veri_al)
    if a.duman: duman()
    elif a.prova: prova(a.prova, a.sec, a.cikti)
    elif dongu(a.dakika) and os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write("devam=1\n")
