# -*- coding: utf-8 -*-
"""Listelerdeki kari tek bir isleme yaslanan stratejiler. Panelin kendi islemleri ve kendi olcusu (her isleme 100 $): en buyuk islemin toplam kara orani.
docs/gecmis/veri -> docs/veri/tek.json  {kod: yuzde}. Hicbir listeyi ve kurali degistirmez, sayfalar sadece isaret koyar. python3 bot/izle/tek.py"""
import json, os
V = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs"); oku = lambda *a: json.load(open(os.path.join(V, *a), encoding="utf-8"))
if __name__ == "__main__":
    L = oku("gecmis", "veri", "liste.json"); out = {}; fark = []
    for z in L["strateji"]:
        r = []
        for q in oku("gecmis", "veri", z["kod"] + ".json")["i"]:
            p0, p1 = q[5], q[6]
            if p0 is None or p1 is None or p0 < .05: continue
            r.append(((max(p1 - .02, 0) - (p0 + .02)) * 100 - .1) / p0)
        t = sum(r); fark.append((abs(t - z["y"]), z["kod"], round(t), z["y"])); out[z["kod"]] = round(100 * max(r) / z["y"]) if z["y"] > 0 else None
    print("panel kariyla en buyuk farklar", sorted(fark)[-6:]); print({k: v for k, v in sorted(out.items(), key=lambda a: -(a[1] or 0)) if v and v >= 40})
    json.dump(out, open(os.path.join(V, "veri", "tek.json"), "w"), separators=(",", ":"))
