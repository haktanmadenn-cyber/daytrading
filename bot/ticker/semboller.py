# -*- coding: utf-8 -*-
"""ABD'de opsiyonu olan butun hisse ve ETF'ler: [sembol, ad, borsa] -> docs/ticker/semboller.json (arama kutusu icin). Sadece paper adresinden okur."""
import json, os, re, sys, collections
import requests
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "ticker", "semboller.json")
B = {"APCA-API-KEY-ID": os.environ["ALPACA_KEY"].strip(), "APCA-API-SECRET-KEY": os.environ["ALPACA_SECRET"].strip()}


def main():
    j = requests.get("https://paper-api.alpaca.markets/v2/assets", params={"status": "active", "asset_class": "us_equity"}, headers=B, timeout=120).json()
    print(len(j), "varlik", collections.Counter(x for a in j for x in (a.get("attributes") or [])))
    out = []
    for a in j:
        at = set(a.get("attributes") or [])
        if not ({"has_options", "options_enabled"} & at) or not re.match(r"^[A-Z]{1,5}(\.[A-Z])?$", a["symbol"]):
            continue
        ad = re.sub(r"\s+(Common Stock|Ordinary Shares?|Class [A-Z]( Common Stock| Ordinary Shares?)?|American Depositary (Shares?|Receipts?)|ADS|ADR|Sponsored ADR)\b.*$", "", (a.get("name") or "").strip(), flags=re.I)
        out.append([a["symbol"], ad[:60].strip(" ,"), a.get("exchange") or ""])
    out.sort(); print(len(out), "opsiyonlu", out[:3])
    if len(out) > 1000:
        os.makedirs(os.path.dirname(K), exist_ok=True)
        json.dump(out, open(K, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
