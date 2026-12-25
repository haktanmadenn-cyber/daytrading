# -*- coding: utf-8 -*-
"""Tarama istekleri. Sayfadaki 'Tara' dugmesi depoda hazir doldurulmus bir GitHub kaydi (issue) acar: 'Samurai tara: SOFI'.
SADECE depo sahibinin actigi kayitlar okunur. Kullanim: kuyruk.py al | kuyruk.py bitir '[{"no":1,"sym":["SOFI"]}]'"""
import json, os, re, sys
import requests
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "ticker")
DEPO = os.environ["GITHUB_REPOSITORY"]; SAHIP = DEPO.split("/")[0]; U = f"https://api.github.com/repos/{DEPO}"
B = {"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Accept": "application/vnd.github+json"}
SAYFA = "https://haktanmadenn-cyber.github.io/daytrading/ticker/"; BASLIK, EN_COK = "Samurai tara", 6


def ayikla(metin, gecerli):
    """metinden semboller: (taranacaklar, taninmayanlar)"""
    s = list(dict.fromkeys(re.findall(r"[A-Z]{1,5}(?:\.[A-Z])?", str(metin)[:200].upper()))); return [x for x in s if x in gecerli][:EN_COK], [x for x in s if x not in gecerli][:EN_COK]


def yaz(no, metin, kapat=False):
    requests.post(f"{U}/issues/{no}/comments", json={"body": metin}, headers=B, timeout=20)
    if kapat:
        requests.patch(f"{U}/issues/{no}", json={"state": "closed"}, headers=B, timeout=20)


def acik():
    r = requests.get(f"{U}/issues", params={"state": "open", "creator": SAHIP, "per_page": 50, "sort": "created", "direction": "asc"}, headers=B, timeout=20); r.raise_for_status()
    return [x for x in r.json() if (x.get("user") or {}).get("login") == SAHIP and not x.get("pull_request") and str(x.get("title", "")).startswith(BASLIK)]


def al():
    gecerli = {a[0] for a in json.load(open(os.path.join(K, "semboller.json"), encoding="utf-8"))}; liste, kayit = [], []; el = os.environ.get("EL", "").upper()
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":        # haftalik yenileme: taranmis butun degerler
        el = " ".join(x["sym"] for x in json.load(open(os.path.join(K, "veri", "liste.json"), encoding="utf-8"))["degerler"] if not x.get("hata")) or "AMD"
    if el:                                                       # elle baslatma: acik istekler ayri iste
        liste = [x for x in dict.fromkeys(re.findall(r"[A-Z]{1,5}(?:\.[A-Z])?", el)) if x in gecerli]
    for x in [] if el else acik():
        s, yok = ayikla(str(x["title"]).split(":", 1)[-1], gecerli)
        if not s:
            yaz(x["number"], f"{', '.join(yok) or 'Bu değer'} için ABD'de opsiyon bulunamadı, taranamıyor. Karşılığını sayfadaki aramadan bulabilirsin: {SAYFA}", True); continue
        if len(liste) + len(s) > 40:
            break
        kayit.append({"no": x["number"], "sym": s}); liste += [q for q in s if q not in liste]
        yaz(x["number"], f"Tarama başladı: {', '.join(s)}." + (f" {', '.join(yok)} bulunamadı." if yok else "") + " Bitince buraya yazacağım, genelde 5–25 dakika sürer.")
    print("liste", liste, "kayit", kayit)
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"liste={json.dumps(liste)}\nkayit={json.dumps(kayit)}\n")


def ozet(s):
    try:
        d = json.load(open(os.path.join(K, "veri", f"{s}.json"), encoding="utf-8"))
    except OSError:
        return f"**{s}**: sonuç yazılamadı, tekrar dene."
    if d.get("hata"):
        return f"**{s}**: olmadı, {d['hata']}."
    p = lambda v: f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v):,} $".replace(",", "."); out = [f"**{s}** {SAYFA}#{s}"]
    for k, e in (("bull", "🟢 En iyi Bull"), ("bear", "🔴 En iyi Bear")):
        L = d["kategori"][k]["kar"]
        if L:
            z = d["strateji"][L[0]]; u = z["u"]; say = lambda x: f"{x:g}".replace(".", ","); out.append(f"- {e}: {u['y']} · RSI {'/'.join(map(str, u['rsi']))} · giriş {say(u['gir'])} · çıkış {say(u['cik'])} · {u['mum']} dk, {p(z['top'])} (2026: {p(z['t26'])})")
        else:
            out.append(f"- {e}: çıkmadı")
    return "\n".join(out)


def bitir(kayit):
    for x in json.loads(kayit or "[]"):
        yaz(x["no"], "\n\n".join(ozet(s) for s in x["sym"]), True)
    biten = {x["no"] for x in json.loads(kayit or "[]")}         # yeni kapananlar listede bir sure daha acik gorunebiliyor
    if not os.environ.get("EL") and [x for x in acik() if x["number"] not in biten]:   # tarama sirasinda gelen yeni istekler
        r = requests.post(f"{U}/actions/workflows/ticker.yml/dispatches", json={"ref": "main"}, headers=B, timeout=20); print("yeni istek var, tekrar baslatildi", r.status_code)


if __name__ == "__main__":
    al() if sys.argv[1] == "al" else bitir(sys.argv[2])
