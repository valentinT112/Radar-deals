"""Pas 1: accesul tehnic la fiecare marketplace (robots.txt, anti-bot, pagina publică de căutare).
Nu ocolește nimic: o singură cerere pe pagină, User-Agent declarat. Afișează doar coduri și reguli publice."""
import re
import sys

import requests

sys.path.insert(0, "poc")
from access_check import allowed, rules_for_ua  # noqa: E402

UA = "Mozilla/5.0 (compatible; RadarDealsPoC/0.2; +https://github.com/valentinT112/Radar-deals)"
SITES = {
    "olx.ro": ("https://www.olx.ro", "/oferte/q-iphone-15/"),
    "vinted.ro": ("https://www.vinted.ro", "/catalog?search_text=iphone%2015"),
    "facebook.com/marketplace": ("https://www.facebook.com", "/marketplace/bucharest/search?query=iphone%2015"),
    "publi24.ro": ("https://www.publi24.ro", "/anunturi/?q=iphone+15"),
    "okazii.ro": ("https://www.okazii.ro", "/cautare/iphone+15.html"),
    "autovit.ro": ("https://www.autovit.ro", "/autoturisme/dacia"),
    "ebay.com": ("https://www.ebay.com", "/sch/i.html?_nkw=iphone+15"),
    "ebay.de": ("https://www.ebay.de", "/sch/i.html?_nkw=iphone+15"),
    "kleinanzeigen.de": ("https://www.kleinanzeigen.de", "/s-iphone-15/k0"),
    "wallapop.com": ("https://es.wallapop.com", "/app/search?keywords=iphone%2015"),
    "leboncoin.fr": ("https://www.leboncoin.fr", "/recherche?text=iphone%2015"),
}
H = {"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8"}
for name, (base, path) in SITES.items():
    print(f"\n===== {name}")
    try:
        r = requests.get(base + "/robots.txt", headers=H, timeout=25)
        txt = r.text if r.ok and "<html" not in r.text[:300].lower() else ""
        rules = rules_for_ua(txt)
        ok, rule = allowed(rules, path.split("#")[0])
        blanket = any(k == "disallow" and v in ("/", "/*") for k, v in rules)
        print(f"robots.txt HTTP {r.status_code} | reguli *: {len(rules)} | interzis tot: {blanket} | calea de căutare {path} permisă: {ok} ({rule})")
        ai = re.findall(r"(?im)^user-agent:\s*(\S+)", txt)
        print("  user-agents numiți:", sorted(set(ai))[:25])
    except Exception as e:
        print("robots ERR", e)
    try:
        p = requests.get(base + path, headers=H, timeout=25, allow_redirects=True)
        body = p.text[:200000]
        flags = {k: bool(re.search(v, body, re.I)) for k, v in {
            "captcha/challenge": r"captcha|challenge-platform|just a moment|datadome|px-captcha|perimeterx|access denied|are you a robot|robot check",
            "login": r"log in to continue|conectează-te|you must log in|einloggen|connexion requise",
            "json-ld": r"application/ld\+json", "next_data": r"__NEXT_DATA__|__NUXT__|window\.__INITIAL_STATE__",
            "preturi_vizibile": r"\d[\d.\s]*\s?(lei|€|eur|\$)"}.items()}
        print(f"pagină căutare HTTP {p.status_code}, {len(p.text)} B, final={p.url[:70]}, server={p.headers.get('server','')}, "
              f"cf={'cf-ray' in p.headers}, datadome={'x-datadome' in str(p.headers).lower() or 'datadome' in p.headers.get('set-cookie','').lower()} | {flags}")
    except Exception as e:
        print("pagină ERR", e)
