# -*- coding: utf-8 -*-
"""SINYAL BOTU: secilen tunel stratejilerinin giris ve cikislarini telefona bildirir (ntfy). EMIR GONDERMEZ, eski botlara ve panele dokunmaz.
  - Secim docs/sinyal sayfasindan yapilir; sayfa ayari depoda hazir doldurulmus bir GitHub kaydi (issue) olarak acar. Bot her dakika SADECE depo sahibinin actigi kayitlari okur ve kapatir.
  - Telefon kanali (ntfy) adi sadece GitHub Secret'ta durur (NTFY_KONU).
  - Kurallar panelle ayni (aday + filtre + ayi gunu). Fiyat: butun borsalar, gecikmesiz (canli_veri.py); abonelik yoksa 16 dakikadan eskisi butun borsalar, son 16 dakika ucretsiz IEX.
  - Giris: mum kapaninca. Cikis: fiyat cikis cizgisine deginca (her dakika) ya da 15:40 NY. T mumu istisnasi canlida bilinemedigi icin yok.
  - Bot durdurulsa ya da secim degisse de acik sinyalin cikisi bildirilir.
Kullanim: python bot/sinyal.py --dakika 325 | --sina 8 (gecmis seanslarda motorla karsilastir) | --duman 1027 (gecici kanal, bugunun o saati gibi)"""
import os, sys, json, time, argparse, subprocess, traceback, secrets
from datetime import datetime, timedelta, timezone
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import requests
import canli, pozisyonlar as PZ, anlik_paper as B, canli_veri as CV

T, V4, VW, NY = canli.T, canli.V4, canli.VW, canli.NY
KOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DURUM = os.path.join(KOK, "docs", "sinyal", "veri", "durum.json"); LISTE = os.path.join(KOK, "docs", "sinyal", "veri", "liste.json")
SAYFA = "https://haktanmadenn-cyber.github.io/daytrading/sinyal/"
KONU = os.environ.get("NTFY_KONU", "").strip()
SON_GIRIS, ZORLA, GEC = 930, 940, 4
YARIM = {"2026-12-24", "2027-11-26", "2028-07-03", "2028-11-24"}   # NYSE yarim gunleri: kapanis 13:00 NY
AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
HIST, S = {}, []                                             # sembol -> gecmis dakikalar; strateji listesi (cocuk surecler fork ile gorur)


# ---------- strateji listesi
def liste():
    S_, _, K = PZ.izlenenler(); C = json.load(open(canli.ADAY_DOSYA, encoding="utf-8")); yil = 0
    for s in S_:
        a = C[s["sym"]][s["aday"]]
        if s["no"]:
            s["kod"] = f"s-{s['no'][0]}"; s["isim"] = "Strateji #" + "/".join(map(str, s["no"]))
        else:
            yil += 1; s["kod"] = f"y-{yil}"; s["isim"] = f"Yıldız #{yil}"
        s.update(tf=a["tf"], yontem=a["yontem"], cfg=tuple(a["cfg"]), bear=a.get("rejim") == "ayi")
    for k in K:
        k["kod"] = f"{k['n']}-{k['ad'].split('#')[1]}"
    return S_, K


def liste_yaz(S_, K):
    json.dump({"strateji": [{k: s[k] for k in ("kod", "isim", "sym", "kisa", "ad", "f", "t")} for s in S_], "kombi": [{k: x[k] for k in ("kod", "ad", "u")} for x in K]},
              open(LISTE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


# ---------- hesap (panelle ayni filtreler)
def kapi(f, tam, D, A, M30, gun, kd30):
    if f == "Yok":
        return None
    gl = sorted(set(tam.index.date)); r = tam[tam.index.date >= gl[max(0, len(gl) - canli.REJIM_GUN)]]; dk = r.index.hour * 60 + r.index.minute
    W = VW.vwap_seti(D, M30); VK = VW.kapilar(W, D); hy = None
    if "HY" in f or not (f in VK or f in canli.EK2):
        r = r[(r.index.date < gun) | (dk < kd30)]; Dr = T.Dakika(r); Mr = T.Mumlar(Dr, 30); K = V4.dakika_kapilari(Dr, Mr, V4.rejim_hesapla(Dr, Mr, Dr.gun_no.get(gun, 0)))
        h = np.searchsorted(Dr.t, D.t, side="right") - 1; es = lambda x: np.where(h >= 0, x[np.maximum(h, 0)], False)
        if f in K:
            k = es(K[f])[A.e]; return k, k
        hy = es(canli.dusuk_hacim(Dr) | K["Testere (3 oy)"])
    dar = "14:00 sonrası + VWAP 0,5–1σ arasında girme (dar ölü bölge)"; sifir = np.zeros(len(D.c), bool)

    def taban(x):
        if x == "Yok":
            return sifir, sifir
        if x == canli.EK_FILTRE[0]:
            return hy, hy
        if x == canli.EK_FILTRE[1]:
            return VK[dar][0] | hy, VK[dar][1] | hy
        return VK[x]
    if f in canli.EK2:
        b, v = next((f[:-len(v) - 1], v) for v in canli.EK2_VAR if f.endswith(" " + v)); x, y = taban(b), canli.vwap_ek_kapilari(W, D)[v]
        return (x[0] | y[0])[A.e], (x[1] | y[1])[A.e]
    x = taban(f); return x[0][A.e], x[1][A.e]


def hesap(sym, gun, ixler, bg, m, tarih=False):
    """Donus: {strateji: {giris:(yon,mum sonu,fiyat)|None, kapanan:[mum sonu], cizgi:(alt,ust,mum basi)|None, motor:[...]}}"""
    out = {}; df = pd.concat([HIST[sym], bg]); df = df[~df.index.duplicated(keep="last")]; dk = df.index.hour * 60 + df.index.minute; bugun_ = df.index.date == gun
    V4.AKTIF_SYM[0] = sym; eski, T.TMUM = T.TMUM, False
    try:
        for tf in sorted({S[i]["tf"] for i in ixler}):
            kd = canli.kesim_dk(tf, m); tam = df[~bugun_ | (dk < kd)]; D = T.Dakika(tam); g0 = D.gun_no.get(gun); bu = [i for i in ixler if S[i]["tf"] == tf]
            for i in bu:
                out[i] = {"giris": None, "kapanan": [], "cizgi": None, "motor": []}
            if g0 is not None:
                M30 = T.Mumlar(D, 30); M = M30 if tf == 30 else T.Mumlar(D, tf); A = T.Adimlar(D, tf, M, M30)
                if kd < 960:
                    A.son_mum = A.son_mum.copy(); A.son_mum[-1] = False; A.L["son_mum"][-1] = False
                C = T.Cizgiler(M, A); i0 = max(int(np.searchsorted(A.gun, g0)) - 1, 0); KP = {}
                for i in bu:
                    f = S[i]["f"]
                    if f not in KP:
                        KP[f] = kapi(f, tam, D, A, M30, gun, canli.kesim_dk(30, m))
                    ac = []; isl = V4.simule4(A, D, *T.cizgi_seti(C, S[i]["yontem"], S[i]["cfg"])[:6], i0, kapali=KP[f], acik=ac)
                    bug = [q for q in (isl or []) if D.gun[int(q[3])] == g0]; out[i]["kapanan"] = [int(D.dk[int(q[3])]) + 1 for q in bug]
                    if tarih:
                        out[i]["motor"] = [(int(q[0]), int(D.dk[int(q[3])]) + 1, int(D.dk[int(q[4])]) + 1) for q in bug]
                    if ac and D.gun[ac[0][2]] == g0 and ac[0][1] == A.N - 1:
                        out[i]["giris"] = (int(ac[0][0]), int(kd), float(ac[0][3]))
            if (bugun_ & (dk >= kd)).any():                   # olusmakta olan mumun cikis cizgileri
                D2 = T.Dakika(df); N30 = T.Mumlar(D2, 30); M2 = N30 if tf == 30 else T.Mumlar(D2, tf); A2 = T.Adimlar(D2, tf, M2, N30); C2 = T.Cizgiler(M2, A2); tp = T.TAMPON * A2.atr[-1]
                for i in bu:
                    L = T.cizgi_seti(C2, S[i]["yontem"], S[i]["cfg"]); out[i]["cizgi"] = (float(L[2][-1] - tp), float(L[3][-1] + tp), int(kd))
    finally:
        T.TMUM = eski
    return out


# ---------- veri
def cek(semboller, feed, bas, bit):
    sat, tok = {}, None
    while True:
        p = {"symbols": ",".join(semboller), "timeframe": "1Min", "start": T.zs(bas), "end": T.zs(bit), "limit": 10000, "adjustment": "raw", "feed": feed}
        if tok:
            p["page_token"] = tok
        j = T.api_get("/v2/stocks/bars", p)
        for s, b in (j.get("bars") or {}).items():
            sat.setdefault(s, []).extend(b)
        tok = j.get("next_page_token")
        if not tok:
            break
    out = {}
    for s, b in sat.items():
        d = pd.DataFrame(b); d["t"] = pd.to_datetime(d["t"], utc=True); d = d.set_index("t")[["o", "h", "l", "c", "v", "n", "vw"]].astype(float); d.index = d.index.tz_convert(NY); dk = d.index.hour * 60 + d.index.minute
        out[s] = d[(dk >= 570) & (dk < 960)]
    return out


def bugun_veri(semboller, gun, simdi):
    tam = CV.bugun(cek, semboller, gun, simdi)
    if tam is not None:
        return tam
    bas = pd.Timestamp(f"{gun} 09:30", tz=NY).tz_convert("UTC"); su = simdi.tz_convert("UTC"); sinir = su - pd.Timedelta(minutes=16)
    sip = cek(semboller, "sip", bas, sinir) if sinir > bas else {}; iex = cek(semboller, "iex", bas, su); out = {}
    for s in semboller:
        I = iex.get(s)
        if I is None or I.empty:
            continue
        I = I[I.index < simdi.floor("min")]; P = sip.get(s)
        if P is None or P.empty:
            out[s] = I; continue
        o = I.index.intersection(P.index); r = P.loc[o, "v"].sum() / max(I.loc[o, "v"].sum(), 1) if len(o) else 1.0; ek = I[I.index > P.index[-1]].copy(); ek["v"] *= r; ek["n"] *= r; out[s] = pd.concat([P, ek])
    return {s: x for s, x in out.items() if len(x)}


# ---------- bildirim
def gonder(baslik, metin, etiket, oncelik=4, konu=None):
    if not (konu or KONU):
        return False
    for i in range(4):
        try:
            r = requests.post("https://ntfy.sh/", json={"topic": konu or KONU, "title": baslik, "message": metin, "tags": [etiket], "priority": oncelik, "click": SAYFA}, timeout=10)
            if r.ok:
                return True
            print("ntfy cevap", r.status_code, flush=True)
        except requests.RequestException as e:
            print("ntfy", type(e).__name__, flush=True)          # hata metni kanal adini icerebilir, yazma
        time.sleep(3 * (i + 1))
    return False


def ayar_oku(son):
    """depo sahibinin actigi en yeni ayar kaydi (yoksa None); okunanlar kapatilir"""
    DEPO, tok = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (DEPO and tok):
        return None
    B_ = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}; U = f"https://api.github.com/repos/{DEPO}/issues"; sahip = DEPO.split("/")[0]
    try:
        r = requests.get(U, params={"state": "open", "creator": sahip, "per_page": 20}, headers=B_, timeout=10); r.raise_for_status(); K = r.json()
    except (requests.RequestException, ValueError) as e:
        print("ayar okunamadi", type(e).__name__, flush=True); return None
    iyi = None
    for x in K:
        if (x.get("user") or {}).get("login") != sahip or x.get("pull_request") or not str(x.get("title", "")).startswith("Sinyal ayarı"):
            continue
        z = pd.Timestamp(x["created_at"]).timestamp() * 1000 + 999
        try:
            t = x.get("body") or ""; a = json.loads(t[t.index("{"):t.rindex("}") + 1]); assert isinstance(a["sec"], list)
            if z > son and (iyi is None or z > iyi["z"]):
                iyi = {"z": z, "acik": bool(a.get("acik")), "sec": [str(q)[:12] for q in a["sec"]][:300]}
        except (ValueError, KeyError, AssertionError, TypeError):
            print("anlasilmayan ayar kaydi", x["number"], flush=True)
        try:
            requests.patch(f"{U}/{x['number']}", json={"state": "closed"}, headers=B_, timeout=10)
        except requests.RequestException:
            pass
    return iyi


sayi = lambda v, n=2: f"{v:.{n}f}".replace(".", ",")
strike = lambda o: f"{int(o[-8:]) / 1000:g}".replace(".", ",")
tr_saat = lambda t: t.tz_convert("Europe/Istanbul").strftime("%H:%M")
kontrat = lambda p: f"{p['sym']} {'Call' if p['yon'] > 0 else 'Put'}" + (f" {strike(p['occ'])}" if p.get("occ") else "")


def adlar(K, sec, i):
    """bu stratejiyi iceren, secilmis kombinasyonlar ve tekler"""
    return [k["ad"] for k in K if k["kod"] in sec and i in k["u"]] + ([S[i]["isim"]] if S[i]["kod"] in sec else [])


def baslik_ad(L):
    return ", ".join(L[:2]) + (f" +{len(L) - 2}" if len(L) > 2 else "")


def bildir(P, tur):
    """ayni kontrata ait sinyaller tek bildirim"""
    G = {}
    for p in P:
        G.setdefault((p["sym"], p["yon"], p.get("occ"), p.get("neden")), []).append(p)
    for (_, yon, occ, neden), L in G.items():
        ad = list(dict.fromkeys(a for p in L for a in p["adlar"])); p = L[0]; st = "Samurai · " + ", ".join(dict.fromkeys(q["kisa"] for q in L)); hep = f"\n{', '.join(ad)}" if len(ad) > 2 else ""
        if tur == "gir":
            v = datetime.strptime(occ[-15:-9], "%y%m%d") if occ else None
            ok = gonder(f"{baslik_ad(ad)} · AL {kontrat(p)}", f"{st}\nPrim {sayi(p['p0'])} $, vade {v.day} {AYLAR[v.month - 1]}\nHisse {sayi(p['h0'])} $, saat {p['saat0']}{hep}" if occ else f"{st}\nKontrat fiyatı alınamadı, en yakın vade ve fiyata en yakın kullanım fiyatını seç\nHisse {sayi(p['h0'])} $, saat {p['saat0']}{hep}", "green_circle" if yon > 0 else "red_circle")
        else:
            s = f"Prim {sayi(p['p0'])} → {sayi(p['p1'])} $ ({'+' if p['p1'] >= p['p0'] else '−'}{abs(round((p['p1'] - p['p0']) * 100))} $)" if p.get("p0") and p.get("p1") is not None else "Prim fiyatı alınamadı"
            ok = gonder(f"{baslik_ad(ad)} · SAT {kontrat(p)}", f"{st}\n{s}\n{neden}, saat {p['saat1']}{hep}", "checkered_flag", 5)
        for q in L:
            q["gitti_" + tur] = ok


# ---------- dongu
def saatler(gun):
    """(son giris mumu, zorunlu kapanis, dongu sonu) - NY dakikasi; yarim gunde kapanisa gore ayni pay (30 ve 20 dk once)"""
    return (750, 760, 765) if str(gun) in YARIM else (SON_GIRIS, ZORLA, 945)


def ny_tr(gun, dk):
    return tr_saat(pd.Timestamp(str(gun), tz=NY) + pd.Timedelta(minutes=dk))


def adim(d, K, sec, acik_mi, gun, rejim, bg, s, H, vade, onb):
    m = s.hour * 60 + s.minute; saat = tr_saat(s); son_giris, zorla_dk, _ = saatler(gun); zorla = m >= zorla_dk; izle = sorted({i for k in K if k["kod"] in sec for i in k["u"]} | {i for i, x in enumerate(S) if x["kod"] in sec}) if acik_mi else []
    izle = [i for i in izle if not S[i]["bear"] or rejim.get(S[i]["sym"]) == "ayi"]; ack = {p["i"]: p for p in d["acik"]}; is_, yeni = {}, set()
    for i in sorted(set(izle) | set(ack)):
        x = S[i]; kd = canli.kesim_dk(x["tf"], m)
        if x["sym"] not in bg or kd <= 570:
            continue
        son, evre = onb["son"].get(i, (0, -1)); e = 0 if m == kd else 1 if m < kd + 17 else 2     # mum kapandi / cizgi hazir / tam veri geldi
        if (kd, e) != (son, evre) and (i in ack or son != kd):
            is_.setdefault(x["sym"], []).append(i); onb["son"][i] = (kd, e)
            if son != kd:
                yeni.add(i)
    R = {}
    for f in [H(hesap, sy, gun, ix, bg[sy], m) for sy, ix in is_.items()]:
        R.update(f.result() if hasattr(f, "result") else f)
    for i, r in R.items():
        if r["cizgi"]:
            onb["cizgi"][i] = r["cizgi"]
    gir, cik = [], []
    for i, p in ack.items():                                  # cikislar
        r, c, b = R.get(i), onb["cizgi"].get(i), bg.get(S[i]["sym"]); neden = None
        if zorla:
            neden = "Gün sonu, kapat"
        elif c and b is not None and c[2] >= p["mum"]:
            x = b[(b.index.hour * 60 + b.index.minute) >= c[2]]
            if len(x) and ((p["yon"] > 0 and x["l"].min() <= c[0]) or (p["yon"] < 0 and x["h"].max() >= c[1])):
                neden = "Fiyat çıkış çizgisine değdi"
        if not neden and r and any(abs(k - p["mum"]) <= 2 for k in r["kapanan"]):
            neden = "Fiyat çıkış çizgisine değdi"
        if neden:
            p.update(neden=neden, ts1=time.time(), saat1=saat, dk1=m, h1=float(b["c"].iloc[-1]) if b is not None else None, p1=(B.kontrat_teklif(p["occ"])[0] if p.get("occ") else None)); cik.append(p)
    kapali = {p["i"] for p in cik}
    d["acik"] = [p for p in d["acik"] if p["i"] not in kapali]; d["kapali"] = (d["kapali"] + cik)[-200:]
    tek = {}
    for i in izle:                                            # girisler
        r = R.get(i)
        if i not in yeni or i in ack or not r or not r["giris"] or zorla or r["giris"][1] > son_giris or m - r["giris"][1] > GEC:
            continue
        yon, mum, h0 = r["giris"]; sy = S[i]["sym"]; an = f"{gun}|{S[i]['kod']}|{mum}"
        if any(p["an"] == an for p in d["kapali"]):
            continue
        if (sy, yon) not in tek:
            try:
                vade[sy] = vade.get(sy) or B.vade_bul(sy, gun); tek[(sy, yon)] = B.teklif(sy, vade[sy], "C" if yon > 0 else "P", h0) if vade[sy] else None
            except Exception as e:
                print("kontrat", sy, type(e).__name__, flush=True); tek[(sy, yon)] = None
        q = tek[(sy, yon)]; p = {"an": an, "i": i, "sym": sy, "yon": yon, "mum": mum, "h0": h0, "kisa": S[i]["kisa"], "adlar": adlar(K, sec, i), "occ": q[0] if q else None, "p0": q[2] if q else None, "gun": str(gun), "saat0": saat, "ts0": time.time()}
        gir.append(p); d["acik"].append(p)
    bildir(gir, "gir"); bildir(cik, "cik")
    return bool(gir or cik)


def oku():
    return json.load(open(DURUM, encoding="utf-8")) if os.path.exists(DURUM) else {"ayar": {"z": 0, "acik": False, "sec": []}, "acik": [], "kapali": []}


GIZLI = [False]                                              # sayfadaki kayitta henuz gizli fiyat var mi


def yaz(d):
    d["guncel"] = B.ny().tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"); k, GIZLI[0] = CV.gizle(d); json.dump(k, open(DURUM, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if os.environ.get("GITHUB_ACTIONS"):
        for _ in range(5):
            if subprocess.run("git add docs/sinyal/veri/durum.json && (git diff --cached --quiet || git commit -q -m 'Sinyal botu') && git pull -q --rebase origin main && git push -q", shell=True, cwd=KOK).returncode == 0:
                return
            time.sleep(4)


def hist_yukle(semboller, gun):
    bit = datetime(gun.year, gun.month, gun.day, 13, 0, tzinfo=timezone.utc)
    for s in semboller:
        h = T.hisse_cek(s, bit - timedelta(days=canli.GECMIS_GUN), bit); HIST[s] = h[h.index.date < gun]
    return {s: canli.gunluk_rejim(HIST[s], gun) for s in semboller}


def ozet_ad(K, sec):
    return [k["ad"] for k in K if k["kod"] in sec] + [x["isim"] for x in S if x["kod"] in sec]


def dongu(dakika):
    bas = time.time(); d = oku(); _, K = S, KOMBI; hgun, H, rejim, vade, onb, son_yaz = None, None, {}, {}, {}, 0
    while time.time() - bas < dakika * 60:
        try:
            degis = False; a = ayar_oku(d["ayar"]["z"])
            if a:
                d["ayar"] = a; L = ozet_ad(K, a["sec"]); degis = True
                gonder("Samurai sinyal botu açık" if a["acik"] and L else "Samurai sinyal botu kapalı", (f"{len(L)} seçim izleniyor: {', '.join(L[:12])}{' …' if len(L) > 12 else ''}" if a["acik"] and L else "Yeni giriş bildirimi gelmeyecek." + (" Açık sinyallerin çıkışını yine haber vereceğim." if d["acik"] else "")), "bell" if a["acik"] and L else "no_bell", 3)
            s = B.ny(); m = s.hour * 60 + s.minute; gun = s.date(); eski = [p for p in d["acik"] if p["gun"] != str(gun)]
            if eski:
                for p in eski:
                    p["neden"] = "gün değişti, çıkış bildirimi gidemedi"
                d["kapali"] = (d["kapali"] + eski)[-200:]; d["acik"] = [p for p in d["acik"] if p["gun"] == str(gun)]; degis = True
            if s.weekday() < 5 and 570 <= m < saatler(gun)[2] and ((d["ayar"]["acik"] and d["ayar"]["sec"]) or d["acik"]):
                if hgun != gun:
                    if H:
                        H.shutdown()
                    rejim = hist_yukle(sorted({x["sym"] for x in S}), gun); H = ProcessPoolExecutor(4, mp_context=mp.get_context("fork")); hgun, vade, onb = gun, {}, {"son": {}, "cizgi": {}}; d["rejim"] = rejim; s = B.ny(); degis = True
                    if str(gun) in YARIM and d.get("yarim") != str(gun) and gonder("Samurai: bugün yarım gün", f"Amerika borsası {ny_tr(gun, 780)}’de kapanıyor. Yeni giriş {ny_tr(gun, 750)}’a kadar, açık kalanların kapat bildirimi {ny_tr(gun, 760)}’ta gelir.", "alarm_clock", 4):
                        d["yarim"] = str(gun)
                sy = sorted({S[i]["sym"] for k in K if k["kod"] in d["ayar"]["sec"] for i in k["u"]} | {x["sym"] for x in S if x["kod"] in d["ayar"]["sec"]} | {p["sym"] for p in d["acik"]}); bg = bugun_veri(sy, gun, s)
                if bg:
                    degis |= adim(d, K, set(d["ayar"]["sec"]), d["ayar"]["acik"], gun, rejim, bg, s, H.submit, vade, onb)
                d.pop("hata", None)
            if degis or time.time() - son_yaz > 1800 or GIZLI[0] and not CV.gizle(d)[1]:
                yaz(d); son_yaz = time.time()
        except Exception as e:
            traceback.print_exc(); d["hata"] = {"zaman": B.ny().tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"), "metin": type(e).__name__}
            if time.time() - son_yaz > 600:
                yaz(d); son_yaz = time.time()
            time.sleep(10)
        time.sleep(max(1, 60 - B.ny().second + 4))


# ---------- sinavlar
def sina(n):
    """Botun kendi adim()'i dakika dakika gecmis seanslarda; motorun ayni gunku islemleri ve panel kayitlariyla karsilastirma"""
    global gonder
    gonderilen = []; gonder = lambda b, t, e, o=4, konu=None: gonderilen.append((b, t)) or True
    B.vade_bul = lambda s, g: g; B.teklif = lambda s, v, t, f: (f"{s}{v:%y%m%d}{t}{int(round(f)) * 1000:08d}", 1.0, 1.1); B.kontrat_teklif = lambda o: (1.0, 1.1)
    F = json.load(open(os.path.join(KOK, "docs", "veri", "ozet.json"), encoding="utf-8"))["filtreler"]; sy = sorted({x["sym"] for x in S}); hep = {x["kod"] for x in S}; T_ = [0, 0, 0, 0]
    bugun_ = B.ny().date(); bit = datetime(bugun_.year, bugun_.month, bugun_.day, 12, tzinfo=timezone.utc); HAM = {s: T.hisse_cek(s, bit - timedelta(days=canli.GECMIS_GUN + 20), bit) for s in sy}
    for gun in sorted({x for x in HAM["AMD"].index.date})[-n:]:
        G = {}
        for s in sy:
            h = HAM[s]; HIST[s] = h[(h.index.date < gun) & (h.index.date >= gun - timedelta(days=canli.GECMIS_GUN))]; x = h[h.index.date == gun]; k = x.index.hour * 60 + x.index.minute; G[s] = (x[(k >= 570) & (k < 960)], k[(k >= 570) & (k < 960)])
        rejim = {s: canli.gunluk_rejim(HIST[s], gun) for s in sy}; H = ProcessPoolExecutor(4, mp_context=mp.get_context("fork")); d = {"acik": [], "kapali": []}; onb = {"son": {}, "cizgi": {}}; gonderilen.clear(); t0 = time.time(); enuz = 0
        for m in range(585, 942):
            t1 = time.time(); adim(d, KOMBI, hep, True, gun, rejim, {s: x[k < m] for s, (x, k) in G.items()}, pd.Timestamp(f"{gun} {m // 60:02d}:{m % 60:02d}:04", tz=NY), H.submit, {}, onb); enuz = max(enuz, time.time() - t1)
        M = {}
        for f in [H.submit(hesap, s, gun, [i for i, x in enumerate(S) if x["sym"] == s], G[s][0], 960, True) for s in sy]:
            M.update(f.result())
        H.shutdown(); J = json.load(open(os.path.join(KOK, "docs", "veri", f"gun_{gun}.json"), encoding="utf-8"))["S"] if os.path.exists(os.path.join(KOK, "docs", "veri", f"gun_{gun}.json")) else {}
        for i, x in enumerate(S):
            if x["bear"] and rejim[x["sym"]] != "ayi":
                continue
            mo = [(y, g, min(c, 940)) for y, g, c in M[i]["motor"] if g <= SON_GIRIS]; bo = sorted((p["yon"], p["mum"], p["dk1"]) for p in d["kapali"] if p["i"] == i)
            e = lambda L: sorted(q[:2] for q in L); T_[0] += len(mo); ok = e(mo) == e(bo); T_[1] += len(set(e(mo)) & set(e(bo)))
            pa = sorted((r[4], int(r[2][:2]) * 60 + int(r[2][3:]) + 1) for r in J.get(x["sym"], {}).get("I", []) if r[0] == x["aday"] and (r[1] >> F.index(x["f"])) & 1 and int(r[2][:2]) * 60 + int(r[2][3:]) + 1 <= SON_GIRIS); T_[2] += len(pa); T_[3] += len(set(pa) & set(e(bo)))
            if not ok or set(pa) - set(e(bo)):
                print("  FARK", gun, x["kod"], x["kisa"], "motor", mo, "bot", bo, "panel", pa, flush=True)
            cf = [(g, c, dict((q[1], q[2]) for q in bo).get(g)) for _, g, c in mo]; kot = [z for z in cf if z[2] is not None and abs(z[2] - z[1]) > 1]
            if kot:
                print("  CIKIS FARKI", gun, x["kod"], x["kisa"], kot, flush=True)
        print("GUN", gun, "bildirim", len(gonderilen), "sure", round(time.time() - t0), "en uzun dakika", round(enuz, 1), "sn", gonderilen[:2], flush=True)
    print("SONUC motor", T_[0], "bot ayni", T_[1], "| panel", T_[2], "bot ayni", T_[3], flush=True)


def duman(hhmm):
    """butun dongu, gecici kanal, saat bugun hhmm (NY) gibi: gercek veriyle bastan sona deneme"""
    global KONU, DURUM, ayar_oku
    KONU = "tunel-deneme-" + secrets.token_hex(8); DURUM = "/tmp/sinyal_durum.json"; os.environ.pop("GITHUB_ACTIONS", None); fark = pd.Timestamp.now(tz=NY) - pd.Timestamp(f"{pd.Timestamp.now(tz=NY).date()} {hhmm // 100:02d}:{hhmm % 100:02d}", tz=NY); B.ny = lambda: pd.Timestamp.now(tz=NY) - fark
    ayar_oku = lambda son: None if son else {"z": 1, "acik": True, "sec": [x["kod"] for x in S]}; dongu(4)
    d = json.load(open(DURUM)); print("durum", {k: v for k, v in d.items() if k not in ("ayar", "acik", "kapali")}, "acik", d["acik"], "kapali", d["kapali"])
    for x in requests.get(f"https://ntfy.sh/{KONU}/json", params={"poll": "1"}, timeout=10).text.splitlines():
        x = json.loads(x); print("GELEN", x.get("title"), "|", x.get("message", "")[:200].replace("\n", " / "))


S, KOMBI = liste()

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dakika", type=int, default=325); ap.add_argument("--sina", type=int); ap.add_argument("--duman", type=int); ap.add_argument("--liste", action="store_true"); ap.add_argument("--ayar", action="store_true"); a = ap.parse_args()
    if a.liste:
        liste_yaz(S, KOMBI)
    elif a.ayar:
        x = ayar_oku(0); print("AYAR", x, ozet_ad(KOMBI, x["sec"]) if x else None)
    else:
        canli.anahtar(); os.makedirs(T.ONBELLEK, exist_ok=True); T.api_get = CV.opra(T.api_get)
        if a.duman is not None:
            duman(a.duman)
        elif a.sina:
            sina(a.sina)
        elif not KONU:
            print("NTFY_KONU girilmemis, bot beklemede")
        else:
            dongu(a.dakika)
