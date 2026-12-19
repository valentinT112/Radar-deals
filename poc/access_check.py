"""PoC pas 1: poate fi colectat legal fiecare magazin? robots.txt (reguli Google, cu *), termeni, anti-bot.
Afișează doar reguli publice și coduri HTTP."""
import re
import sys
import urllib.parse as up

import requests

UA = "Mozilla/5.0 (compatible; RadarDealsPoC/0.1; +https://github.com/valentinT112/Radar-deals)"
SHOPS = ["emag.ro", "altex.ro", "flanco.ro", "dedeman.ro", "carrefour.ro", "auchan.ro", "evomag.ro", "pcgarage.ro", "cel.ro", "vexio.ro"]
TERMS_KW = re.compile(r"[^.]{0,200}(robot|crawl|scrap|automat\w* (?:de )?(?:acces|colect|extrag|descarc|copi)|extrage\w* (?:de )?date|"
                      r"data min|spider|copiere sistematic|preluare automat|reproduce\w*[^.]{0,40}continut)[^.]{0,200}\.", re.I)


def get(url, **kw):
    return requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=25, allow_redirects=True, **kw)


def rules_for_ua(txt):
    """Reguli pentru User-agent: * (Google-style)."""
    groups, cur, active = {}, [], False
    for line in txt.splitlines():
        line = line.split("#")[0].strip()
        if not line or ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if cur and not active:
                cur = []
            active = v == "*" or active and not cur
            if v == "*":
                active = True
            continue
        if active and k in ("allow", "disallow"):
            cur.append((k, v))
            groups["*"] = cur
    return groups.get("*", [])


def allowed(rules, path):
    best = None
    for k, pat in rules:
        if not pat:
            continue
        rx = "^" + re.escape(pat).replace(r"\*", ".*").replace(r"\$", "$")
        if re.match(rx, path):
            if best is None or len(pat) > len(best[1]) or (len(pat) == len(best[1]) and k == "allow"):
                best = (k, pat)
    return best is None or best[0] == "allow", best


if __name__ == "__main__":
    for shop in SHOPS:
        base = f"https://www.{shop}"
        print(f"\n===== {shop}")
        try:
            r = get(base + "/robots.txt")
            print(f"robots.txt: HTTP {r.status_code}, {len(r.text)} B, server={r.headers.get('server','')}, cf={'cf-ray' in r.headers}")
            txt = r.text if r.ok and "<html" not in r.text[:200].lower() else ""
            rules = rules_for_ua(txt)
            sitemaps = re.findall(r"(?im)^sitemap:\s*(\S+)", txt)
            print("  reguli pentru *:", len(rules), "| sitemaps:", sitemaps[:6])
            blanket = [v for k, v in rules if k == "disallow" and v in ("/", "/*")]
            print("  interzicere totală:", bool(blanket))
            for k, v in rules[:60]:
                print(f"   {k}: {v}")
        except Exception as e:
            print("  robots ERR", e)
            rules, sitemaps = [], []
        try:
            h = get(base + "/")
            print(f"homepage: HTTP {h.status_code}, {len(h.text)} B, final={h.url[:60]}, server={h.headers.get('server','')}, "
                  f"cf={'cf-ray' in h.headers}, akamai={'akamai' in str(h.headers).lower()}, challenge={bool(re.search(r'captcha|challenge|just a moment|access denied', h.text[:5000], re.I))}")
            links = sorted(set(re.findall(r'href="([^"]*(?:termeni|conditii|terms|legal|politica)[^"]*)"', h.text, re.I)))[:8]
            print("  linkuri legale:", links)
            for l in links[:4]:
                u = up.urljoin(base + "/", l)
                try:
                    t = get(u)
                    tx = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", " ", t.text, flags=re.S)))
                    hits = TERMS_KW.findall(tx) and [m.group(0) for m in TERMS_KW.finditer(tx)]
                    print(f"  termeni {u[:90]} -> HTTP {t.status_code}, {len(tx)} car, clauze: {len(hits or [])}")
                    for x in (hits or [])[:4]:
                        print("    >>", x.strip()[:420])
                except Exception as e:
                    print("  termeni ERR", u, e)
        except Exception as e:
            print("homepage ERR", e)
