"""Crawler universal: domeniu → robots.txt → sitemap → pagini de produs → JSON-LD / microdata schema.org.

Se prezintă cinstit, respectă robots.txt (și Crawl-delay) și se oprește la 401/403/429 sau la o verificare anti-robot. Nu ocolește nimic."""
from __future__ import annotations

import gzip
import ipaddress
import json
import re
import time
import zlib
from html import unescape
from urllib.parse import urljoin, urlparse

import requests

from .shopdb import day

UA = "Mozilla/5.0 (compatible; RadarDealsBot/1.0; +https://github.com/valentinT112/Radar-deals)"
MAX_URLS, MAX_BYTES = 3000, 30_000_000
# pagini care SUNT verificări anti-robot; simpla prezență a unui script Cloudflare/Incapsula într-o pagină normală nu înseamnă blocaj
CHALLENGE = re.compile(r"(<title>\s*(?:Just a moment|Attention Required|Access Denied|Pardon Our Interruption|Un moment)|cf-chl-|captcha-delivery\.com|px-captcha)", re.I)
SMALL_CHALLENGE = re.compile(r"(_Incapsula_Resource|challenge-platform|aws-waf-token|/_sec/cp_challenge)", re.I)


def is_challenge(text):
    head = text[:3000].lower()
    if "<html" not in head and "<!doctype html" not in head and "<head" not in head:
        return False                                   # robots.txt, sitemap: nu sunt pagini de verificare
    return bool(CHALLENGE.search(text[:20000]) or (len(text) < 8000 and SMALL_CHALLENGE.search(text)))


NOT_PRODUCT = re.compile(r"(image|categor|brand|blog|cms|search|article|store|magazin(?:e|ul)?[-_/]|page)", re.I)


class Blocked(RuntimeError):
    """Site-ul nu vrea roboți: ne oprim."""


def clean_domain(text):
    """Domeniu public valid sau None (fără IP-uri, porturi, localhost)."""
    h = urlparse(text if "//" in text else "//" + text.strip()).netloc.lower().removeprefix("www.")
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}", h) or h.endswith((".local", ".internal", ".test")):
        return None
    try:
        ipaddress.ip_address(h)
        return None
    except ValueError:
        return h


def host(url):
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def same_site(url, domain):
    p = urlparse(url)
    h = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and not p.port and (h == domain or h.endswith("." + domain))


def get(url, domain, session=requests):
    """Cerere care urmează redirecționările doar în interiorul aceluiași site și citește cel mult 30 MB."""
    for _ in range(5):
        if not same_site(url, domain):
            raise Blocked("redirecționare în afara site-ului")
        r = session.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30, allow_redirects=False, stream=True)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
            url = urljoin(url, r.headers["location"])
            continue
        break
    else:
        raise ValueError("prea multe redirecționări")
    if r.status_code in (401, 403, 429):
        raise Blocked(f"HTTP {r.status_code}")
    body = b""
    for chunk in r.iter_content(65536):
        body += chunk
        if len(body) > MAX_BYTES:
            raise ValueError("fișier prea mare")
    if body[:2] == b"\x1f\x8b":
        body = zlib.decompressobj(31).decompress(body, MAX_BYTES)
    text = body.decode("utf-8", "replace")
    if is_challenge(text):
        raise Blocked("verificare anti-robot")
    return r.status_code, text


# ---------------- robots.txt ----------------
def parse_robots(txt):
    """(reguli pentru „*”, crawl-delay, sitemap-uri). Regulile pentru numele nostru au prioritate, dacă există."""
    groups, agents, body, maps = {}, [], False, []
    for line in txt.splitlines():
        line = line.split("#")[0].strip()
        if ":" not in line:
            continue
        k, v = (x.strip() for x in line.split(":", 1))
        k = k.lower()
        if k == "sitemap":
            maps.append(v)
        elif k == "user-agent":
            if body:
                agents, body = [], False
            agents.append(v.lower())
            groups.setdefault(v.lower(), [])
        elif agents:
            body = True
            for a in agents:
                groups[a].append((k, v))
    g = groups.get("radardealsbot", groups.get("*", []))
    delay = next((float(v) for k, v in g if k == "crawl-delay" and re.fullmatch(r"\d+(\.\d+)?", v)), 0.0)
    return [(k, v) for k, v in g if k in ("allow", "disallow") and v], delay, maps


def allowed(rules, url):
    p = urlparse(url)
    path = (p.path or "/") + ("?" + p.query if p.query else "")
    best = None
    for k, pat in rules:
        rx = re.escape(pat.rstrip("$")).replace(r"\*", ".*") + ("$" if pat.endswith("$") else "")
        if re.match(rx, path) and (best is None or len(pat) > len(best[1]) or (len(pat) == len(best[1]) and k == "allow")):
            best = (k, pat)
    return best is None or best[0] == "allow"


def load_robots(domain, session=requests):
    why, none = [], None
    for base in (f"https://{domain}", f"https://www.{domain}"):
        try:
            code, txt = get(base + "/robots.txt", domain, session)
        except (requests.RequestException, ValueError, zlib.error) as e:
            why.append("nu răspunde la timp" if isinstance(e, requests.Timeout) else "refuză conexiunea" if isinstance(e, requests.ConnectionError)
                       else str(e)[:60] if isinstance(e, ValueError) and not isinstance(e, requests.RequestException) else type(e).__name__)
            continue
        if code >= 500:
            raise Blocked("robots.txt indisponibil")
        if code != 200 or "<html" in txt[:300].lower():
            none = none or {"base": base, "rules": [], "delay": 0.0, "maps": []}   # fără robots.txt aici; poate e pe cealaltă adresă
            continue
        rules, delay, maps = parse_robots(txt)
        return {"base": base, "rules": rules, "delay": delay, "maps": maps}
    if none:
        return none
    raise ValueError("robots.txt: " + " / ".join(dict.fromkeys(why)))


# ---------------- sitemap ----------------
def _locs(xml):
    out = []
    for m in re.finditer(r"<(url|sitemap)>(.*?)</\1>", xml, re.S):
        loc = re.search(r"<loc>\s*(?:<!\[CDATA\[)?\s*(.*?)\s*(?:\]\]>)?\s*</loc>", m.group(2), re.S)
        lm = re.search(r"<lastmod>\s*([^<\s]+)", m.group(2))
        if loc:
            out.append((m.group(1), unescape(loc.group(1)), lm.group(1) if lm else ""))
    return out


def discover(domain, session=requests, sleep=time.sleep, max_maps=12):
    """Găsește singur sitemap-ul și întoarce {robots, urls:[(url, lastmod)]}, cele mai noi întâi."""
    rb = load_robots(domain, session)
    pause = max(1.5, rb["delay"])
    todo = [u for u in rb["maps"] if same_site(u, domain)] or [rb["base"] + p for p in
            ("/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml", "/media/sitemap/sitemap.xml", "/pub/sitemap.xml")]
    rank = lambda u: (0 if re.search(r"produ[ct]|produs", u, re.I) else 2 if NOT_PRODUCT.search(u) else 1)
    todo, seen, urls, read = sorted(dict.fromkeys(todo), key=rank), set(), {}, 0
    while todo and read < max_maps and len(urls) < MAX_URLS * 3:
        sm = todo.pop(0)
        if sm in seen or not allowed(rb["rules"], sm):
            continue
        seen.add(sm)
        read += 1
        sleep(pause)
        try:
            code, xml = get(sm, domain, session)
        except (requests.RequestException, ValueError, zlib.error):
            continue
        if code != 200:
            continue
        for kind, loc, lm in _locs(xml):
            if not same_site(loc, domain):
                continue
            if kind == "sitemap":
                if rank(loc) < 2:
                    todo.append(loc)
            elif allowed(rb["rules"], loc) and urlparse(loc).path not in ("", "/"):
                urls[loc] = lm
        todo.sort(key=rank)
    newest = sorted(urls.items(), key=lambda x: x[1], reverse=True)[:MAX_URLS]
    return {"robots": rb, "urls": newest}


# ---------------- produs ----------------
def _num(v):
    s = re.sub(r"[^\d.,]", "", str(v or ""))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", s) or ("," in s and s.rfind(",") > s.rfind(".")):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return float(s) if float(s) > 0 else None
    except ValueError:
        return None


def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def product(html):
    """{name, price, currency, ean, stock} din JSON-LD, apoi din microdata. None dacă pagina nu e un singur produs."""
    prods = []
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        raw = re.sub(r"^\s*(?:<!--|//<!\[CDATA\[)|(?:-->|//\]\]>)\s*$", "", m.group(1).strip())
        try:
            data = json.loads(raw, strict=False)
        except ValueError:
            continue
        for d in _walk(data):
            t = d.get("@type")
            t = t if isinstance(t, list) else [t]
            if any(str(x).split("/")[-1] in ("Product", "ProductGroup") for x in t) and d.get("name") and (d.get("offers") or d.get("hasVariant")):
                prods.append(d)
    if prods:
        d = prods[0]                                                # primul e produsul paginii; restul sunt recomandări
        offers = [o for o in _walk(d.get("offers") or d.get("hasVariant")) if o.get("price") or o.get("lowPrice")]
        offers = [(o, _num(o.get("price") or o.get("lowPrice"))) for o in offers]
        offers = [(o, p) for o, p in offers if p and "UnitPriceSpecification" not in str(o.get("@type"))] or \
                 [(o, p) for o, p in offers if p and "Strikethrough" not in str(o.get("priceType")) and "ListPrice" not in str(o.get("priceType"))]
        if offers:
            o, price = offers[0]
            cur = next((x["priceCurrency"] for x in _walk(d) if x.get("priceCurrency")), "")
            ean = next((re.sub(r"\D", "", str(d[k])) for k in ("gtin13", "gtin", "gtin14", "gtin12", "gtin8", "ean") if d.get(k)), "")
            av = str(o.get("availability") or "").split("/")[-1].lower()
            return {"name": unescape(str(d["name"])).strip(), "price": price, "currency": str(cur).upper() or "RON",
                    "ean": ean if len(ean) in (8, 12, 13, 14) else "", "stock": "outofstock" not in av and "discontinued" not in av}
    def prop(n):
        m = re.search(rf'itemprop=["\']{n}["\'][^>]*?content=["\']([^"\']+)', html) or re.search(rf'content=["\']([^"\']+)["\'][^>]*?itemprop=["\']{n}["\']', html)
        return unescape(m.group(1)) if m else ""
    price, name = _num(prop("price")), prop("name")
    if not name:
        m = re.search(r'property=["\']og:title["\'][^>]*content=["\']([^"\']+)', html)
        name = unescape(m.group(1)) if m else ""
    if price and name:
        return {"name": name.strip(), "price": price, "currency": (prop("priceCurrency") or "RON").upper(),
                "ean": prop("gtin13"), "stock": "outofstock" not in prop("availability").lower()}
    return None


# ---------------- pas cu pas, în fundal ----------------
def add_site(state, domain):
    state.setdefault(domain, {"status": "nou", "next": 0, "ok": 0, "alt": 0, "err": 0})


def refresh(db, state, domain, session=requests, sleep=time.sleep, now=None):
    now = now or time.time()
    s = state[domain]
    d = discover(domain, session, sleep)
    s["robots"] = d["robots"]
    if not d["urls"]:
        s.update(status="fără sitemap", next=now + 7 * 86400, map_at=int(now))
        return 0
    t = day(now)
    for u, lm in d["urls"]:
        db.c.execute("""INSERT INTO crawl_pages VALUES(?,?,?,NULL,?) ON CONFLICT(url) DO UPDATE SET
                        next_day=CASE WHEN crawl_pages.lastmod<>excluded.lastmod THEN excluded.next_day ELSE crawl_pages.next_day END,
                        lastmod=excluded.lastmod""", (u, domain, lm, t))
    keep = {u for u, _ in d["urls"]}
    for (u,) in db.c.execute("SELECT url FROM crawl_pages WHERE site=?", (domain,)).fetchall():
        if u not in keep:
            db.c.execute("DELETE FROM crawl_pages WHERE url=?", (u,))
    s.update(status="activ", map_at=int(now), next=now)
    return len(d["urls"])


def tick(db, state, on_product, budget=4, session=requests, sleep=time.sleep, now=None):
    """Un pas scurt: cel mult `budget` pagini, câte una pe site, cu pauza cerută de fiecare. Întoarce câte pagini a citit."""
    now = now or time.time()
    done = 0
    for domain, s in sorted(state.items(), key=lambda kv: kv[1].get("last", 0)):
        if done >= budget:
            break
        if s.get("off") or now < s.get("next", 0):
            continue
        try:
            if now - s.get("map_at", 0) > 86400:
                refresh(db, state, domain, session, sleep, now)
                done += budget                                      # descoperirea ajunge pentru un pas
                break
            row = db.c.execute("SELECT url FROM crawl_pages WHERE site=? AND next_day<=? ORDER BY kind IS NULL, next_day LIMIT 1", (domain, day(now))).fetchone()
            if not row:
                s["next"] = now + 3600
                continue
            s["last"], s["next"] = now, now + max(8.0, s["robots"]["delay"])
            done += 1
            code, html = get(row["url"], domain, session)
            p = product(html) if code == 200 else None
            s["ok" if p else "alt"] += 1
            s["err"] = 0
            db.c.execute("UPDATE crawl_pages SET kind=?, next_day=? WHERE url=?", ("p" if p else "n", day(now) + (1 if p else 14), row["url"]))
            if s["ok"] == 0 and s["alt"] >= 40:                      # paginile nu au date de produs: nu insistăm
                s.update(status="fără date de produs", next=now + 7 * 86400, alt=0)
            if p and p["stock"]:
                on_product(domain, row["url"], p)
        except Blocked as e:
            s["err"] = s.get("err", 0) + 1
            s.update(status=f"blochează roboții ({e})", next=now + min(30, 2 ** s["err"]) * 86400)
        except (requests.RequestException, ValueError, zlib.error) as e:
            s["err"] = s.get("err", 0) + 1
            msg = str(e)[:90] if isinstance(e, ValueError) and not isinstance(e, requests.RequestException) else type(e).__name__
            s.update(status=f"eroare: {msg}", next=now + min(86400, 300 * 2 ** s["err"]))
    return done


def report(db, state, now=None):
    n = {r[0]: r[1] for r in db.c.execute("SELECT site, COUNT(*) FROM crawl_pages GROUP BY site")}
    p = {r[0]: r[1] for r in db.c.execute("SELECT site, COUNT(*) FROM crawl_pages WHERE kind='p' GROUP BY site")}
    return "\n".join(f"• {d}: {'oprit' if s.get('off') else s['status']} · {n.get(d, 0)} pagini, {p.get(d, 0)} produse găsite"
                     for d, s in sorted(state.items())) or "Niciun site. Adaugă unul: /site altex.ro"
