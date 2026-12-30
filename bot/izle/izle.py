# -*- coding: utf-8 -*-
"""YENI CANLI TEST (sanal): bot/izle/liste.json'daki stratejileri her seans, seans icinde 15 dakikada bir, gercek opsiyon fiyatiyla oynatir. EMIR GONDERMEZ.
Motor tarama sayfasinin motoru (bot/ticker/motor.py, duzeltilmis fiyat). Bugunun eksik dakikalari kapanisa kadar son fiyatla doldurulur, sadece TAMAMLANMIS mumlarin islemleri alinir:
boylece seans icindeki hesap ile geriye donuk hesap ayni koddan gecer. Bear stratejileri sadece ayi gunlerinde. Kaciran gun olursa sonraki calisma tamamlar.
Mevcut listelere, panele, botlara dokunmaz. Bitmis gunler docs/izle/veri (ana dal), seans ici durum izle-veri dali (site yeniden kurulmasin diye).
Kullanim: python bot/izle/izle.py --dakika 325 | --sina 2026-12-21,2026-12-22 --cikti /tmp/sina"""
import argparse, json, math, os, pickle, subprocess, sys, tempfile, time, traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from multiprocessing import get_context
BU = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.abspath(os.path.join(BU, "..", "..")); sys.path.insert(0, os.path.join(BU, "..", "ticker"))
import numpy as np
import pandas as pd
import requests
import motor as M, veri, fiyat, duz
from motor import T, V4, TU
from uzun_ma_opt import durum as ma_durum
NY, VERI, BAS = T.NY, os.path.join(KOK, "docs", "izle", "veri"), os.environ.get("IZLE_BAS") or "2026-12-28"; GECMIS = 330; ONB = T.ONBELLEK; PAPER = "https://paper-api.alpaca.markets"; GUNLUK = {}
ANA, DAL, KAYDIR = os.environ.get("IZLE_ANA") or "main", os.environ.get("IZLE_DAL") or "izle-veri", int(os.environ.get("IZLE_KAYDIR") or 0)      # sadece prova icin: baska dallara yazar, saati geri alir (saniye)
yaz = lambda *a: print(f"{pd.Timestamp.now(tz=NY):%H:%M}", *a, flush=True)
oku = lambda f, v=None: json.load(open(f, encoding="utf-8")) if os.path.exists(f) else v


CIKIS = 0                                                    # Samurai v1.1'in cikisi (motor.c IGNE): 0 = cizgiye ilk degmede cik. Eski listeler 1 ile: mum fitilli (T) kapanirsa degme sayilmaz, ama bu ancak mum kapaninca bilinir
KUTU = "!#$%&()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]^_`abcdefghijklmnopqrstuvwxyz{|}~"


def yol_yaz(b):
    """gunun 5 dakikalik hisse yolu (acilis + her 5 dakikanin kapanisi), detay penceresindeki grafik icin: [alt, ust, iki harfli kod] (bot/v11/test.py ile ayni bicim)"""
    dk = b.index.hour * 60 + b.index.minute - 570; f = np.full(int(dk.max()) + 1, np.nan); f[dk] = b.c.values; f = pd.Series(f).ffill().bfill().values; x = np.r_[float(b.o.iloc[0]), f[4::5]]; n = len(KUTU); lo, hi = float(x.min()), float(x.max())
    return [round(lo, 3), round(hi, 3), "".join(KUTU[a // n] + KUTU[a % n] for a in np.round((x - lo) / max(hi - lo, 1e-9) * (n * n - 1)).astype(int))]


def yazd(f, x):
    os.makedirs(os.path.dirname(f), exist_ok=True); json.dump(x, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def takvim(a, b):
    """islem gunleri: {tarih: kapanis dakikasi (NY)}"""
    r = requests.get(PAPER + "/v2/calendar", params={"start": a, "end": b}, headers=dict(T.OTURUM.headers), timeout=30); r.raise_for_status(); return {x["date"]: int(x["close"][:2]) * 60 + int(x["close"][3:5]) for x in r.json()}


def aralik(sym, a, b):
    """a-b (UTC) arasi dakikalar, tek parca (veri.dakikalar ayni tabloyu uzun aralik icin alti parcada indirir, bir gunluk aralikta calismaz)"""
    satir, token = [], None
    while True:
        p = {"timeframe": "1Min", "start": T.zs(a), "end": T.zs(b), "limit": 10000, "adjustment": "raw", "feed": "sip"}; p.update({"page_token": token} if token else {}); j = T.api_get(f"/v2/stocks/{sym}/bars", p); satir += j.get("bars") or []; token = j.get("next_page_token")
        if not token: break
    if not satir: return None
    df = pd.DataFrame(satir); df["t"] = pd.to_datetime(df["t"], utc=True); df = df.drop_duplicates("t").set_index("t").sort_index().reindex(columns=["o", "h", "l", "c", "v", "n", "vw"]).astype(float).fillna(0.0); df.index = df.index.tz_convert(NY); dk = df.index.hour * 60 + df.index.minute; return df[(dk >= 570) & (dk < 960)].copy()


def hisse(sym, bit):
    """gecmis dakikalar: onbellekten, eksigi tamamlanir. bit (UTC) dahil"""
    f = os.path.join(ONB, f"izle_{sym}.pkl"); df = None; bas = datetime(bit.year, bit.month, bit.day, 4, tzinfo=timezone.utc) - timedelta(days=GECMIS)
    try: z = pickle.load(open(f, "rb")); df, ilk = z["df"], z["bas"]
    except Exception: pass
    if df is not None and len(df) and ilk <= bas + timedelta(days=12):           # ilk: istenen baslangic (yeni hisselerin gecmisi daha kisa)
        df = df[df.index <= pd.Timestamp(bit)]; son = df.index[-1].date(); y = aralik(sym, datetime(son.year, son.month, son.day, 4, tzinfo=timezone.utc), bit)
        if y is not None: df = pd.concat([df[df.index.date < son], y])
    else: df, ilk = veri.dakikalar(sym, bas, bit), bas
    if df is None or not len(df): raise ValueError("fiyat yok")
    df = df[df.index >= pd.Timestamp(bas)]; pickle.dump({"df": df, "bas": ilk}, open(f + ".yeni", "wb")); os.replace(f + ".yeni", f); return df


def indir(sym, gunler, simdi):
    """-> dict: dakikalar, gunluk, opsiyon (gun -> (vade, depo))"""
    df = hisse(sym, simdi); a = (sym, str(max(gunler)))                      # gunluk mumlar seans icinde bir kez
    if a not in GUNLUK:
        duz.GUNLUK.pop(sym, None); G = duz.gunluk(sym); GUNLUK[a] = (G, veri.kat_bul(veri.gunluk_ham(sym), G.c))
    G, veri.KAT[sym] = GUNLUK[a]; ops, ops2 = {}, {}
    for g in gunler:
        x = df[df.index.date == g]
        if not len(x): continue
        y = (float(x.l.min()), float(x.h.max()), float(x.o.iloc[0])); ops[g] = veri.ops_gun(sym, g, *y)
        if ops[g][0] == g:                                    # vade gunu: bir sonraki vadenin fiyatlari da (Samurai v1.1, 2. kural). Alinamazsa digerleri etkilenmez
            try: ops2[g] = sonraki_ops(sym, g, *y)
            except Exception as e: yaz(sym, "sonraki vade alinamadi", str(e)[:100])
    return dict(df=df, G=G, kat=veri.KAT[sym], ops=ops, ops2=ops2)


SONRA = {}


def sonraki_ops(sym, g, lo, hi, S):
    """VADE GUNU KURALI 2: vadesi bugun biten hissede BIR SONRAKI vadenin bugunku dakikalari -> (vade, depo). Kontrat adimi test ile ayni: acilisin iki yaninda da islem gormus en ince adim"""
    a = (sym, g)
    if a not in SONRA:
        gl = [g + timedelta(days=d) for d in range(1, 12) if (g + timedelta(days=d)).weekday() < 5]; ks = {round(math.floor(S / q) * q + r * q, 2) for q in V4.ADIMLAR for r in (0, 1)}; adlar = {V4.occ(sym, e, "C", k): (e, k) for e in gl for k in ks}; bul = {}
        for x, l in V4.bar_cek(adlar, g, "1Hour").items():
            if l and x in adlar: bul.setdefault(adlar[x][0], set()).add(adlar[x][1])
        for e in sorted(bul):
            q = next((q for q in V4.ADIMLAR if round(math.floor(S / q) * q, 2) in bul[e] and round(math.floor(S / q) * q + q, 2) in bul[e]), None)
            if q: SONRA[a] = (e, q); break
        if a not in SONRA: return None, {}
    e, q = SONRA[a]; ks = [float(k) for k in np.round(np.arange(math.floor(lo / q) * q, math.ceil(hi / q) * q + .01 * q, q), 2)]; adlar = {V4.occ(sym, e, t, k): (t, k) for k in ks for t in "CP"}; var = V4.bar_cek(adlar, g); dep = {}
    for x, key in adlar.items():
        l = var.get(x) or []; t = pd.to_datetime([b["t"] for b in l], utc=True).values.astype("datetime64[ns]").astype("int64") if l else np.array([], "int64"); o = np.argsort(t); dep[key] = (t[o], np.array([b["c"] for b in l], float)[o], np.array([b.get("v", 0) for b in l], float)[o])
    return (e, dep) if any(len(x[0]) for x in dep.values()) else (None, {})


def hesapla(sym, V, g, kes, kap, uyeler, cikis=(1,)):
    """g gunu, kes: son tamamlanmis dakika (0-389), kap: kapanisin son dakikasi. cikis: hangi cikis kurallariyla (motor.c IGNE). -> gunun ozeti, her cikis icin {id: islemler}"""
    V4.AKTIF_SYM[0] = sym; veri.KAT[sym] = V["kat"]; duz.GUNLUK[sym] = V["G"]; t0 = pd.Timestamp(f"{g} 09:30", tz=NY); df = V["df"]; df = df[df.index.date <= g]; b = df[df.index.date == g]; b = b[b.index <= t0 + pd.Timedelta(minutes=kes)]
    if not len(b): return None
    yol = yol_yaz(b)
    if kes < kap:                                             # kapanisa kadar son fiyatla doldur
        i = pd.date_range(t0 + pd.Timedelta(minutes=kes + 1), t0 + pd.Timedelta(minutes=kap), freq="1min"); c = float(b.c.iloc[-1]); ek = pd.DataFrame({k: c for k in ("o", "h", "l", "c", "vw")}, index=i); ek["v"] = 0.0; ek["n"] = 0.0; b = pd.concat([b, ek[b.columns]])
    D = T.Dakika(pd.concat([df[df.index.date < g], b])); gn = D.gun_no[g]; vade, dep = V["ops"].get(g) or (None, {}); son = int((t0 + pd.Timedelta(minutes=kes + 1)).tz_convert("UTC").value)
    dep = {k: tuple(np.asarray(y)[np.asarray(x[0]) < son] for y in x) for k, x in dep.items()}; ks = np.array(sorted({k for (_, k), x in dep.items() if len(x[0])}), float); V4.OPSMETA[(sym, gn)] = (vade, ks)
    s = V["G"].c.copy(); s = s[s.index <= str(g)]
    if str(g) not in s.index: s.loc[str(g)] = np.nan
    ayi = int(ma_durum(s.values, 30, 20, 3)[-1]) == 1; dg = M.Deger(sym, D, [g], {gn: dep}, {gn: ks}, [1], [ayi]); fiyat.uygula(dg, {gn: dep}, {g: vade}); C_ = [{} for _ in cikis]
    saat = lambda d: f"{int(D.dk[d]) // 60:02d}:{int(D.dk[d]) % 60:02d}"; r = lambda x: None if not np.isfinite(x) or x <= 0 else round(float(x), 2)
    for ck, u in ((c, u) for c in range(len(cikis)) for u in uyeler):
        if u["t"] and not ayi: continue
        dg.k.igne_ayar(cikis[ck]); S_, F_ = divmod(u["i"], M.NF); a = dg.dok(S_, F_); H = dg._tf(M.S[S_][0]); L = []
        for q in range(len(a["gi"])):
            e0, e1 = int(a["gdk"][q]), int(H["a"]["e"][a["ci"][q]]) if cikis[ck] == 1 else int(a["cdk"][q])
            if a["gun"][q] != 0 or D.dk[e0] - 570 > kes: continue
            y, k = int(a["yon"][q]), int(H["a"]["kix"][a["gi"][q]]); acik = D.dk[e1] - 570 > kes; p0, p1 = float(a["p0"][q]), float(a["p1"][q])
            if acik: p1 = float(dg.P[(dg.nk[0] * (y < 0) + k) * 390 + kes]) if k >= 0 else np.nan
            net = round(((max(p1 - .02, 0) - (p0 + .02)) * 100 - .1), 1) if r(p0) and r(p1) and p0 >= .05 else None; L.append([y, float(ks[k]) if k >= 0 else None, saat(e0), None if acik else saat(int(a["cdk"][q])), r(p0), r(p1), net])
        if L: C_[ck][u["id"]] = L
    dg.k.igne_ayar(1); return {"rejim": int(ayi), "vade": str(vade) if vade else None, "fiyat": round(float(b.c.iloc[-1]), 2), "ops": int(len(ks)), "yol": yol}, *C_


def _is(a):
    try:
        r, j = hesapla(*a, cikis=(1, CIKIS)), None
        if r and (a[1].get("ops2") or {}).get(a[2], (None,))[0]:          # vade gunu: ayni islemler bir de sonraki vadeyle
            try: x = hesapla(a[0], {**a[1], "ops": a[1]["ops2"]}, *a[2:], cikis=(CIKIS,)); j = x and (x[0]["vade"], x[1])
            except Exception: j = None
        return a[0], r, None, j
    except Exception: return a[0], None, traceback.format_exc()[-900:], None


def gun_yap(LS, V, g, kes, kap):
    """butun degerler, paralel"""
    S, I, K, J = {}, {}, {}, {}; M.kutuphane()                 # surecler ayrilmadan once bir kez derlensin. K: v1.1 cikisiyla; J: v1.1 cikisiyla, vade gunu olan hisselerde sonraki vadeyle
    with get_context("fork").Pool(int(os.environ.get("ISCI", "4"))) as p:
        for s, r, h, j in p.imap_unordered(_is, [(s, V[s], g, kes, kap, LS[s]) for s in LS if s in V]):
            if h: yaz(s, "hesap hatasi", h); continue
            if r: S[s], x, y = r; I.update(x); K.update(y)
            if r and j: S[s]["vade2"] = j[0]; J.update(j[1])
    return {"gun": str(g), "S": S, "I": I, "K": K, "J": J}


def hepsini_indir(LS, gunler, simdi):
    os.makedirs(ONB, exist_ok=True); T.ONBELLEK = tempfile.mkdtemp(); V = {}      # opsiyonlar her seferinde taze
    def is_(s):
        for d in range(3):
            try: return s, indir(s, gunler, simdi)
            except Exception as e: h = str(e)[:160]; time.sleep(2)
        yaz(s, "veri alinamadi", h); return s, None
    with ThreadPoolExecutor(6) as ex:
        for s, v in ex.map(is_, list(LS)):
            if v: V[s] = v
    T.ONBELLEK = ONB; return V


def toplam_ekle(TP, x):
    """bitmis gun -> her stratejinin gunluk $ sonucu (1 kontrat)"""
    n = len(TP["gun"]); TP["gun"].append(x["gun"])
    for a, X in (("s", x["I"]), ("k", x.get("K") or {}), ("j", x.get("J") or {})):      # s: eski listelerin cikisiyla, k: v1.1 cikisiyla, j: v1.1 cikisiyla ve sadece vade gunu olan hisseler, sonraki vadeyle
        for i, L in X.items():
            v = [q[6] for q in L if q[6] is not None]
            if v: TP.setdefault(a, {}).setdefault(i, []).append([n, round(sum(v), 1), len(v)])
    TP.setdefault("v", {})[str(n)] = sorted(s for s, q in x["S"].items() if q.get("vade") == x["gun"]); return TP      # v: o gun vadesi biten hisseler


def git(*a, d=KOK): return subprocess.run(["git", *a], cwd=d, capture_output=True, text=True)


def anaya(mesaj):
    git("add", "docs/izle/veri"); 
    if git("diff", "--cached", "--quiet").returncode == 0: return
    git("commit", "-q", "-m", mesaj)
    for _ in range(6):
        git("pull", "-q", "--rebase", "origin", "main")
        if git("push", "-q", *(["-f"] if ANA != "main" else []), "origin", f"HEAD:refs/heads/{ANA}").returncode == 0: return
        time.sleep(7)
    yaz("ana dala yazilamadi")


def dala(x):
    """seans ici durum: tek kayitlik izle-veri dali"""
    d = tempfile.mkdtemp(); yazd(os.path.join(d, "bugun.json"), x); url = git("remote", "get-url", "origin").stdout.strip(); ek = git("config", "--get-regexp", r"^http\..*extraheader").stdout.strip().split(" ", 1); git("init", "-q", "-b", DAL, d=d)
    if len(ek) == 2: git("config", ek[0], ek[1], d=d)
    git("config", "user.name", "tunel-bot", d=d); git("config", "user.email", "tunel-bot@users.noreply.github.com", d=d); git("add", "-A", d=d); git("commit", "-q", "-m", "Yeni canli test: seans ici durum", d=d); r = git("push", "-q", "-f", url, DAL, d=d)
    if r.returncode: yaz(DAL, "dalina yazilamadi", r.stderr[-200:])


def liste():
    LS, gor = {}, set()                                       # canli_ek: Samurai v1.1 listelerinde olup bu listede olmayan stratejiler (sadece izlenir, bu sayfanin listelerine girmez)
    for u in oku(os.path.join(BU, "liste.json")) + (oku(os.path.join(KOK, "bot", "v11", "canli_ek.json")) or []):
        if u["id"] not in gor: gor.add(u["id"]); LS.setdefault(u["sym"], []).append(u)
    return LS


def sina(gunler, cikti):
    """gecmis gunler: tam gun = tarama sayfasinin gun gun sonucu mu; ogle kesimi = tam gunun ayni ani mi"""
    LS = liste(); G = [date.fromisoformat(g) for g in gunler]; tk = takvim(gunler[0], gunler[-1]); t = time.time(); V = hepsini_indir(LS, G, datetime.now(timezone.utc) - timedelta(minutes=20)); yaz("indi", len(V), "deger", round(time.time() - t), "sn", veri.SAYAC); out = {"gun": {}, "kes": {}, "sure": {}}
    for g in G:
        kap = tk[str(g)] - 571; t = time.time(); out["gun"][str(g)] = gun_yap(LS, V, g, kap, kap); out["sure"][str(g)] = round(time.time() - t); yaz(g, "tam gun", len(out["gun"][str(g)]["I"]), "strateji islem yapti", out["sure"][str(g)], "sn")
        for k in (92, 187): out["kes"][f"{g}|{k}"] = gun_yap(LS, V, g, min(k, kap), kap)
    out["sayac"] = veri.SAYAC; yazd(os.path.join(cikti, "sina.json"), out)


def yol_tamamla(LS, simdi):
    """yol alani eklenmeden once yazilmis gunlere 5 dakikalik hisse yolunu ekler"""
    GF = [f for f in (os.path.join(VERI, f"gun_{g}.json") for g in oku(os.path.join(VERI, "toplam.json"), {"gun": []})["gun"]) if any("yol" not in v for v in (oku(f) or {"S": {}})["S"].values())]
    if not GF: return
    X = {f: oku(f) for f in GF}
    for sym in LS:
        try: df = hisse(sym, simdi)
        except Exception as e: yaz(sym, "yol icin fiyat yok", str(e)[:80]); continue
        for f, x in X.items():
            b = df[df.index.date == date.fromisoformat(x["gun"])]
            if sym in x["S"] and len(b): x["S"][sym]["yol"] = yol_yaz(b)
    git("pull", "-q", "--rebase", "origin", "main")
    for f, x in X.items(): yazd(f, x)
    anaya("Yeni canli test: gunlerin hisse yolu eklendi"); yaz("yol eklendi", len(X), "gun")


def dongu(dakika):
    os.makedirs(ONB, exist_ok=True)
    try: yol_tamamla(liste(), datetime.now(timezone.utc) - timedelta(minutes=17, seconds=KAYDIR))
    except Exception as e: yaz("yol tamamlanamadi", str(e)[:200])
    bas = time.time(); LS = liste(); ftp = os.path.join(VERI, "toplam.json"); hazir = None; hata = 0
    while time.time() - bas < dakika * 60:
        try:
            ny = pd.Timestamp.now(tz=NY) - pd.Timedelta(seconds=KAYDIR); bugun = str(ny.date()); tk = takvim(BAS, max(bugun, BAS)); TP = oku(ftp, {"bas": BAS, "gun": [], "s": {}}); simdi = datetime.now(timezone.utc) - timedelta(minutes=17, seconds=KAYDIR); vny = pd.Timestamp(simdi).tz_convert(NY); vdk, vgun = vny.hour * 60 + vny.minute, str(vny.date())
            # gun, verinin gunune gore: gece yarisindan sonraki ilk 17 dakikada veri hala dunun (29 Aralik 00:07'de o gun bos "bitti" yazilmisti)
            bitti = [g for g in tk if g not in TP["gun"] and (g < vgun or (g == vgun and vdk >= tk[g] + 2))]
            if bitti:
                git("pull", "-q", "--rebase", "origin", "main"); TP = oku(ftp, TP); bitti = [g for g in bitti if g not in TP["gun"]]
            if bitti:
                V = hepsini_indir(LS, [date.fromisoformat(g) for g in bitti], simdi); yaz("kapanan gun", bitti, len(V), "deger indi")
                if len(V) < .8 * len(LS): raise RuntimeError("degerlerin cogu inmedi")
                for g in bitti:
                    x = gun_yap(LS, V, date.fromisoformat(g), tk[g] - 571, tk[g] - 571)
                    if len(x["S"]) < .8 * len(LS): raise RuntimeError(f"{g}: sadece {len(x['S'])} degerin gunu hesaplandi, yazilmadi")
                    x["guncelleme"] = f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M}"; yazd(os.path.join(VERI, f"gun_{g}.json"), x); TP = toplam_ekle(TP, x)
                TP["guncelleme"] = f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M}"; yazd(ftp, TP); anaya(f"Yeni canli test: {', '.join(bitti)}"); dala({"gun": None}); yaz("yazildi", bitti); continue
            if bugun in tk and bugun >= BAS and bugun not in TP["gun"]:
                if vgun != bugun or vdk < 600:                 # acilistan once gecmisi indir, sonra ilk tamamlanan mumu bekle
                    if hazir != bugun and ny.hour >= 7:
                        with ThreadPoolExecutor(6) as ex: list(ex.map(lambda s: _dene(hisse, s, simdi), list(LS)))
                        hazir = bugun; yaz("gecmis hazir", veri.SAYAC)
                    time.sleep(120); continue
                t = time.time(); V = hepsini_indir(LS, [ny.date()], simdi); kap = tk[bugun] - 571; kes = min(vdk - 571, kap); x = gun_yap(LS, V, ny.date(), kes, kap); x.update(guncelleme=f"{pd.Timestamp.now(tz=NY):%Y-%m-%d %H:%M}", veri_son=f"{vny:%H:%M}"); dala(x); yaz("seans ici", vny.strftime("%H:%M"), len(x["S"]), "deger", len(x["I"]), "strateji", round(time.time() - t), "sn"); hata = 0
                s = time.time(); time.sleep(max(60, 900 - (s - 250) % 900)); continue
            time.sleep(900)
        except Exception as e:
            hata += 1; yaz("HATA", str(e)[:300]); traceback.print_exc(); time.sleep(min(60 * hata, 600))


def _dene(f, *a):
    try: f(*a)
    except Exception as e: yaz(a[0], str(e)[:120])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--dakika", type=int, default=0); ap.add_argument("--sina"); ap.add_argument("--cikti", default="/tmp/sina"); a = ap.parse_args(); TU.canli.anahtar()
    if a.sina: sina(a.sina.split(","), a.cikti)
    else: dongu(a.dakika)
