"""Căutătorul de surse (Radar 3.0): găsește singur site-uri noi, verifică dacă se pot citi legal și le propune. Nu pornește nimic fără acordul tău.

De unde află de ele:
1. magazinele care își scriu site-ul în titlurile de pe OLX (de obicei second-hand și amanet: adesea au prețuri mai bune pe site);
2. programele 2Performant la care nu ești înscris (acolo există și feed oficial);
3. lista de mână `radar/surse.txt`, adunată din cercetare.

La fiecare site, cel mult 10 cereri, cu pauze și cu numele botului: robots.txt, prima pagină, termenii, sitemap-ul, trei pagini de produs.
Se oprește la 401/403/429 și la verificările anti-robot. „Nu am găsit o interdicție” nu înseamnă „am voie”: propunerea spune ce am citit, iar hotărârea e a ta."""
from __future__ import annotations

import json
import re
import time
import unicodedata
import zlib
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests

from . import crawler
from .sources import by_host

SCHEMA = """CREATE TABLE IF NOT EXISTS source_finds(domain TEXT PRIMARY KEY, country TEXT, kind TEXT, topics TEXT, origin TEXT, status TEXT DEFAULT '', score INTEGER DEFAULT 0, facts TEXT DEFAULT '{}',
  found INTEGER, checked INTEGER DEFAULT 0, told INTEGER DEFAULT 0, decision TEXT DEFAULT '');"""
LIST = Path(__file__).with_name("surse.txt")
DAY = 86400
READY, CUSTOM, ASK, BAN, SHUT, DEAD = "se poate citi", "cere un cititor nou", "cere acord scris", "interzis de termeni", "refuză roboții", "nu răspunde"
AGAIN = {READY: 90, CUSTOM: 90, ASK: 180, BAN: 365, SHUT: 120, DEAD: 30}           # peste câte zile merită verificat din nou
COUNTRY = {"RO": "România", "DE": "Germania", "FR": "Franța", "IT": "Italia", "ES": "Spania", "PL": "Polonia", "AT": "Austria", "NL": "Olanda", "BE": "Belgia", "BG": "Bulgaria", "HU": "Ungaria", "CZ": "Cehia"}
# Hotărâri luate deja, din termeni sau după un refuz: nu se mai întreabă și nu se ocolesc.
CLOSED = frozenset("""facebook.com vinted.ro vinted.com publi24.ro lajumate.ro okazii.ro kleinanzeigen.de mobile.de elicitatii.anaf.ro anaf.ro emag.ro evomag.ro pcgarage.ro merkandi.com merkandi.ro wallapop.com leboncoin.fr
compari.ro trendyol.com storia.ro masterbid.ro dasweltauto.ro flip.ro anuntul.ro zoll-auktion.de markt.de yellowstore.ro autoline.ro astegiudiziarie.it posta-romana.ro interlink.ro powerlaptop.ro bricomix.ro atvrom.ro moto24.ro
electronicmarket.ro altex.ro decathlon.ro autonom.ro btleasing.ro renewauto.ro autoklass.ro lensun.ro dedeman.ro bikestylish.ro biciclop.eu openlane.eu autobid.de ecarstrade.com carmarket.ayvens.com
instagram.com tiktok.com youtube.com whatsapp.com google.com apple.com samsung.com mi.com""".split())
TERMS = re.compile(r"termeni|conditii|regulament|terms|\bagb\b|nutzungsbeding|conditions|\bcgu\b|\bcgv\b|condizioni|condiciones|aviso-?legal|voorwaarden|regulamin|podmink|aszf|feltetel|uslov|\blegal\b", re.I)
ROBOT = (r"(?:robot\w*|scrap(?:e|ing|er|ers|ping)\b|web ?scrap\w*|crawl\w*|spider\w*|data ?mining|harvest\w*|(?:mijloace|programe|sisteme|instrumente|procese|metode|software|extrager\w*|descarcar\w*|colectar\w*) (?:\w+ ){0,2}automat\w*|"
         r"automated (?:\w+ )?(?:means|tools?|systems?|programs?|process\w*|quer\w*|access|scripts?|software)|automatisiert\w*|auslesen|(?:extraction|collecte) (?:\w+ )?(?:automatis\w*|systematique)|procedes? automatis\w*|moissonnage|"
         r"(?:mezzi|sistemi|strumenti) automat\w*|estrazion\w* (?:\w+ )?(?:automatic\w*|sistematic\w*)|medios automat\w*|extraccion (?:\w+ )?automat\w*|zautomatyzowan\w*|geautomatiseerd\w*)")
NEVER = (r"(?:interzi[sc]\w*|nu (?:este|sunt|e|se|aveti|ai) (?:permis\w*|admis\w*|voie|dreptul|permite)|prohibit\w*|forbid\w*|not (?:be )?(?:permitted|allowed|used?)|may not|must not|shall not|not to|untersagt|verboten|nicht (?:gestattet|erlaubt|zulassig)|"
         r"interdi\w*|vietat\w*|non (?:e )?(?:consentit\w*|permess\w*)|prohibid\w*|no (?:esta )?permitid\w*|zabroni\w*|zakaz\w*|niet toegestaan)")
CONSENT = (r"(?:fara (?:\w+ ){0,3}(?:acord\w*|consimtamant\w*|permisiun\w*|autorizati\w*)|without (?:\w+ ){0,5}(?:consent|permission|authori[sz]ation|approval)|ohne (?:\w+ ){0,5}(?:zustimmung|genehmigung|einwilligung|erlaubnis)|"
           r"sans (?:\w+ ){0,5}(?:autorisation|accord|consentement)|senza (?:\w+ ){0,5}(?:autorizzazione|consenso)|sin (?:\w+ ){0,5}(?:autorizacion|consentimiento|permiso)|bez (?:\w+ ){0,4}(?:zgody|zezwolenia)|zonder (?:\w+ ){0,5}toestemming)")
SITE = re.compile(r"(?<![@\w.-])((?:[a-z0-9][a-z0-9-]{1,40}\.)+(?:ro|com|eu|shop|store|net))(?![\w-])", re.I)
WORTH = {"second-hand": 30, "amanet": 30, "resigilate": 30, "lichidări": 30, "licitații": 30, "anunțuri": 25, "refurbished": 20, "magazin": 10}


def plain(s: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", s.replace("ß", "ss")) if not unicodedata.combining(c)).lower().split())


def body(html: str) -> str:
    h = re.sub(r"<(script|style|noscript|svg)\b[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    return unescape(re.sub(r"<[^>]+>", " ", h))


def judge_terms(text: str) -> tuple:
    """(verdict, fraza): ce spun termenii despre citirea cu programe. Gol când nu scriu nimic despre asta; clauzele despre drepturi de autor nu sunt despre noi."""
    worst = ("", "")
    for s in re.split(r"(?<=[.;!?])\s+|\s•\s", " ".join(text.split())):
        t = plain(s)
        if len(t) < 30 or not (m := re.search(ROBOT, t)):
            continue
        near = t[max(0, m.start() - 260):m.end() + 260]
        if re.search(CONSENT, near):
            worst = worst if worst[0] == BAN else (ASK, s[:240])
        elif re.search(NEVER, near):
            worst = (BAN, s[:240])
    return worst


def closed(domain: str) -> bool:
    return any(domain == d or domain.endswith("." + d) for d in CLOSED) or by_host(domain) is not None


def compare_prices(domain, urls, market, pause, session, sleep, most=12) -> list:
    """[comparate, sub prețul cerut pe OLX, cu câștig după costuri], din cel mult 12 produse. Un magazin frumos, dar mai scump decât OLX, nu e o sursă."""
    out = [0, 0, 0]
    for u in sample(urls, most):
        sleep(pause)
        try:
            code, h = crawler.get(u, domain, session)
        except (requests.RequestException, ValueError, zlib.error):
            continue
        p = crawler.product(h) if code == 200 else None
        if p and p["stock"] and (got := market(p["name"], p["price"], p["currency"])):
            out = [out[0] + 1, out[1] + (got[0] > 0), out[2] + (got[1] > 0)]
    return out


def examine(domain: str, session=requests, sleep=time.sleep, market=None) -> dict:
    """Ce am putut afla despre un site, din câteva pagini publice. market(nume, preț, monedă) → (cu cât % sub OLX, câștig net) sau None."""
    x, pause = {"status": DEAD}, 1.5
    try:
        rb = crawler.load_robots(domain, session)
        base, rules, pause = rb["base"], rb["rules"], max(1.5, min(10.0, rb["delay"]))
        if not crawler.allowed(rules, base + "/"):
            return {**x, "status": SHUT, "why": "robots.txt interzice tot site-ul"}
        sleep(pause)
        code, home = crawler.get(base + "/", domain, session)
        if code != 200:
            return {**x, "why": f"prima pagină răspunde cu {code}"}
        x.update(status=CUSTOM, rss=bool(re.search(r"application/(?:rss|atom)\+xml", home, re.I)), api=bool(re.search(r'href=["\'][^"\']*(?:developer|/api\b|api\.)', home, re.I)))
        words = plain(body(home))
        x["hints"] = [w for w, rx in (("second-hand", r"second[ -]?hand|utilizate|gebraucht|occasion|usato|segunda mano|uzywan"), ("resigilate", r"resigilat|outlet|b-?ware|destockage|ricondizionat"), ("lichidări", r"lichidar|restposten|clearance|liquidation"),
                                      ("licitații", r"licitati|auktion|auction|encheres|aste online|subasta|licytacj"), ("amanet", r"\bamanet")) if re.search(rx, words)]
        links = {urljoin(base, unescape(u)) for u, label in re.findall(r'<a\b[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.{0,160}?)</a>', home, re.S | re.I) if TERMS.search(plain(re.sub(r"<[^>]+>", " ", label)) + " " + u.lower())}
        for u in sorted((u for u in links if crawler.same_site(u, domain) and crawler.allowed(rules, u)), key=len)[:2]:
            sleep(pause)
            code, h = crawler.get(u, domain, session)
            if code == 200 and len(t := body(h)) > 1500:
                x["terms"] = u
                verdict, says = judge_terms(t)
                if verdict:
                    x.update(status=verdict, why=says)
                    return x
        d = crawler.discover(domain, session, sleep, max_maps=3)
        x["pages"] = len(d["urls"])
        for u in sample([u for u, _ in d["urls"]]):
            sleep(pause)
            code, h = crawler.get(u, domain, session)
            if p := crawler.product(h) if code == 200 else None:
                x.update(status=READY, currency=p["currency"], ean=bool(p["ean"]), sample=p["name"][:80])
                if market:
                    x["cmp"] = compare_prices(domain, [u for u, _ in d["urls"]], market, pause, session, sleep)
                break
    except crawler.Blocked as e:
        x.update(status=SHUT, why=str(e)[:90])
    except (requests.RequestException, ValueError, zlib.error) as e:
        x["why"] = x.get("why") or (str(e)[:90] if isinstance(e, ValueError) and not isinstance(e, requests.RequestException) else type(e).__name__)
    return x


def sample(urls: list, n=3) -> list:
    """Câteva pagini care par de produs: nu cele mai noi (adesea articole), ci din toată lista, cu „produs” în adresă sau cu nume lung."""
    good = [u for u in urls if not crawler.NOT_PRODUCT.search(urlsplit(u).path)] or urls
    good.sort(key=lambda u: (not re.search(r"/(?:produs|product|produkt|prodotto|producto|p|pd)[/s-]|-\d{3,}", u, re.I), -min(60, len(urlsplit(u).path))))
    good = good[:max(n, len(good) // 2)]
    return list(dict.fromkeys(good[len(good) * k // n] for k in range(n))) if good else []


def rate(row: dict, x: dict) -> int:
    """0–100: cât de util pare pentru revânzare. Dacă am putut compara prețuri, ele hotărăsc; altfel, felul magazinului. Nu e o promisiune de profit."""
    if x["status"] not in (READY, CUSTOM):
        return 0
    n, below, gain = x.get("cmp") or (0, 0, 0)
    if n >= 4:
        return min(100, round(15 + 45 * below / n + 60 * min(1, 3 * gain / n)))
    kind = max([WORTH.get(k, 10) for k in [row["kind"], *x.get("hints", [])]], default=10)
    return min(100, kind + 15 * (x["status"] == READY) + 5 * bool(x.get("ean")) + 10 * (row["country"] == "RO") + 5 * bool(x.get("rss") or x.get("api")))


# ---------- candidații ----------
def add(db, domain: str, country="RO", kind="magazin", topics="", origin="", now=None) -> bool:
    d = crawler.clean_domain(domain)
    if not d or closed(d):
        return False
    return db.c.execute("INSERT OR IGNORE INTO source_finds(domain, country, kind, topics, origin, found) VALUES(?,?,?,?,?,?)", (d, country, kind, topics, origin, int(now or time.time()))).rowcount > 0


def from_list(db, now=None) -> int:
    return sum(add(db, d, c, k, t, "cercetare", now) for d, c, k, t in (line.split("|") for line in LIST.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"))


def from_titles(db, days=3, now=None, least=2) -> int:
    """Magazinele care își scriu site-ul în titlul anunțului. Cel puțin două anunțuri, ca o greșeală de scriere să nu devină sursă."""
    from . import topics
    seen = {}
    for title, search in db.c.execute("SELECT title, search FROM listings WHERE source='olx.ro' AND last_seen>=?", (int(now or time.time()) - days * DAY,)):
        for h in SITE.findall(title or ""):
            seen.setdefault(h.lower().removeprefix("www."), []).append(topics.of(search or "", title))
    return sum(add(db, h, "RO", "second-hand", max(set(t), key=t.count), f"site scris în {len(t)} anunțuri OLX", now) for h, t in seen.items() if len(t) >= least)


def from_programs(db, programs, now=None) -> int:
    """Programele de afiliere la care nu ești înscris: au și feed oficial. `programs`: [(domeniu, categorie)]."""
    return sum(add(db, h, "RO", "magazin", cat, "program 2Performant", now) for h, cat in programs if h)


def step(db, n=1, session=requests, sleep=time.sleep, now=None, market=None) -> list:
    """Verifică următorii n candidați: întâi cei noi, apoi cei vechi cărora le-a venit rândul."""
    now, out = int(now or time.time()), []
    for r in db.c.execute("SELECT * FROM source_finds WHERE decision<>'nu' ORDER BY checked>0, CASE kind WHEN 'magazin' THEN 1 ELSE 0 END, checked, found").fetchall():
        if len(out) >= n:
            break
        if r["checked"] and now - r["checked"] < AGAIN.get(r["status"], 90) * DAY:
            continue
        x = examine(r["domain"], session, sleep, market if r["country"] == "RO" else None)
        db.c.execute("UPDATE source_finds SET status=?, score=?, facts=?, checked=? WHERE domain=?", (x["status"], rate(dict(r), x), json.dumps(x, ensure_ascii=False), now, r["domain"]))
        out.append((r["domain"], x["status"]))
    return out


# ---------- propunerile ----------
def proposals(db, limit=5, fresh=True) -> list:
    return [dict(r) for r in db.c.execute(f"SELECT * FROM source_finds WHERE status=? AND decision='' {'AND told=0' if fresh else ''} ORDER BY score DESC, domain LIMIT ?", (READY, limit))]


def line(r: dict) -> str:
    x = json.loads(r["facts"] or "{}")
    have = [f"{x['pages']} de pagini" if x.get("pages", 0) >= 20 else "", "preț" if r["status"] == READY else "", "cod de bare" if x.get("ean") else "", "RSS" if x.get("rss") else "", "API" if x.get("api") else ""]
    terms = "termenii citiți, fără interdicție pentru programe" if x.get("terms") else "termenii nu i-am găsit: uită-te tu înainte"
    n, below, gain = x.get("cmp") or (0, 0, 0)
    test = (f"\n   Prețuri: {below} din {n} produse comparate costă mai puțin decât se cere pe OLX" + (f", {gain} cu câștig după costuri" if gain else ", dar niciunul destul cât să câștigi acum") if n else "\n   Prețuri: nu am putut compara niciun produs cu OLX")
    return f"<b>{r['domain']}</b> · {r['kind']} · {COUNTRY.get(r['country'], r['country'])}{test}\n   Cum l-am aflat: {r['origin']}\n   Are: {', '.join(h for h in have if h) or 'pagini publice'} · robots.txt permite · {terms}"


def summary(db) -> str:
    n = {r[0]: r[1] for r in db.c.execute("SELECT status, COUNT(*) FROM source_finds WHERE checked>0 GROUP BY status")}
    wait = db.c.execute("SELECT COUNT(*) FROM source_finds WHERE checked=0").fetchone()[0]
    return " · ".join([f"{k}: {n[k]}" for k in (READY, CUSTOM, ASK, BAN, SHUT, DEAD) if n.get(k)] + ([f"la rând: {wait}"] if wait else [])) or "încă nu am verificat niciun site"


def decide(db, domain: str, yes: bool):
    db.c.execute("UPDATE source_finds SET decision=? WHERE domain=?", ("da" if yes else "nu", domain))
