#!/usr/bin/env python3
"""
Radar Deals: scanează automat OLX (și Autovit) și trimite pe Telegram
doar anunțurile mult sub prețul pieței. Se controlează din Telegram (/ajutor).

  python scanner.py            # o scanare
  python scanner.py --loop 15  # pe PC: scanează la fiecare 15 minute
  python scanner.py --test     # mesaj de test pe Telegram
"""
import argparse
import json
import os
import random
import re
import statistics
import sys
import time
import unicodedata
import urllib.robotparser
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state.json"
CONFIG_FILE = ROOT / "config.yaml"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)")
AD_LINK = {
    "olx.ro": re.compile(r"/d/oferta/[^?#]+\.html"),
    "autovit.ro": re.compile(r"/(autoturisme|motociclete|autoutilitare)/anunt/[^?#]+\.html"),
    "licitatii-insolventa.ro": re.compile(r"/[a-z-]+/[^/?#]+/[^/?#]+_i\d+"),
}
PRICE_RE = re.compile(r"(\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+)(?:[.,]\d{1,2})?\s*(lei|ron|€|eur)", re.I)
MAX_ALERTS_PER_RUN = 12

HELP = """📘 RADAR DEALS – cum îl controlezi

Scannerul caută singur, la fiecare 20 de minute. Tu primești aici doar chilipirurile.

🔍 CĂUTĂRI
/lista – ce caută acum
/cauta bicicleta cube – adaugă o căutare a ta
/cauta iphone 15 max 2500 – cu preț maxim (lei)
/sterge 3 – șterge căutarea nr. 3 din /lista

⚙️ SETĂRI
/prag 30 – alertă doar la 30%+ sub piață (acum: {pct}%)
/zona pitesti 50 – oraș + rază în km (acum: {zona})
/zona tara – toată țara
/pilot off – oprește căutările automate (pornești cu /pilot on)
/pauza și /porneste – oprești sau pornești alertele
/top – top 10 oferte de azi

📒 JURNAL DE PROFIT
/cumparat 2500 iPhone 15 Pro – notezi o cumpărare
/vandut 1 3100 – notezi vânzarea produsului nr. 1
/profit – cât ai câștigat

🧮 CALCULATOR (paleți, resigilate, licitații)
/pret bormasina bosch gsr 18v – cât se vinde pe OLX
/palet 5200 + lista de produse (un produs pe rând) – profitul estimat al unui palet
  sau atașezi fișierul CSV/TXT cu legenda „/palet 5200”

🛒 MAGAZINE
/feed LINK – adaugi un feed 2Performant (oferte automate în canal)
👍/👎 sub alerte – scannerul învață ce e fals
/status – ultima scanare

ℹ️ Comenzile se aplică la următoarea scanare (max. 20 de minute).
🔥 = mult sub piață · 🔥🔥 = SUPER DEAL · ⚡ = vânzare urgentă
🟢 se vinde repede · 🟡 normal · 🟠 mai greu
În fiecare seară (~20:00) primești TOP 10 al zilei."""


# ---------------- utilitare ----------------
def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def slug(text):
    t = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def load_state():
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    for k, v in {"seen": {}, "prices": {}, "custom": [], "settings": {}, "cursor": 0}.items():
        st.setdefault(k, v)
    return st


def save_state(st):
    for k in list(st["seen"]):
        st["seen"][k] = st["seen"][k][-1500:]
    for k, v in st["prices"].items():
        if isinstance(v, list):
            st["prices"][k] = v[-300:]
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def site_of(url):
    host = urlparse(url).netloc.lower()
    return next((s for s in AD_LINK if host.endswith(s)), None)


_robots = {}


def allowed_by_robots(url):
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(requests.get(base + "/robots.txt", headers={"User-Agent": UA}, timeout=20).text.splitlines())
        except Exception:
            rp = None
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch("*", url)


def parse_price(text, eur_rate):
    m = PRICE_RE.search(text or "")
    if not m:
        return None
    n = int(re.sub(r"\D", "", m.group(1)))
    return round(n * eur_rate) if m.group(2).lower() in ("€", "eur") else n


def robust_median(vals):
    """Mediană fără extreme (scoate 10% de jos și de sus), ca să nu strice media accesoriile sau prețurile absurde."""
    v = sorted(vals)
    k = len(v) // 10
    v = v[k:len(v) - k] if len(v) - 2 * k >= 3 else v
    return statistics.median(v)


def fmt(n):
    return f"{int(n):,}".replace(",", ".")


# ---------------- citirea paginilor ----------------
def parse_listings(html, page_url, eur_rate):
    pat = AD_LINK.get(site_of(page_url))
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        if not pat or not pat.search(a["href"]):
            continue
        url = urljoin(page_url, a["href"]).split("?")[0].split("#")[0]
        if url in seen:
            continue
        card, node = None, a
        for _ in range(12):
            node = node.parent
            if node is None:
                break
            links = {urljoin(page_url, x["href"]).split("?")[0] for x in node.find_all("a", href=True) if pat.search(x["href"])}
            if len(links) > 1:
                break
            if PRICE_RE.search(node.get_text(" ", strip=True)):
                card = node
                break
        if card is None:
            continue
        text = card.get_text(" | ", strip=True)
        price = parse_price(text, eur_rate)
        if not price:
            continue
        title_el = card.find(["h4", "h6", "h3", "h2", "h1"]) or a
        title = title_el.get_text(" ", strip=True) or a.get_text(" ", strip=True)
        m = re.search(r"([A-ZĂÂÎȘȚ][\w\-ăâîșțĂÂÎȘȚ ,]+?)\s+-\s+(Azi|Ieri|Reactualizat|\d{1,2} \w+)", text)
        seen.add(url)
        kmm = re.search(r"(\d{1,3}(?:[ .\u00a0]\d{3})+|\d{4,7})\s*km\b", text)
        km = int(re.sub(r"\D", "", kmm.group(1))) if kmm else None
        # anul de fabricație: întâi forma „2018 - 150.000 km”, apoi orice an, dar nu din data anunțului
        y = re.search(r"\b(19[89]\d|20[0-3]\d)\s*-\s*[\d .]+\s*km", text) or re.search(
            r"\b(19[89]\d|20[0-3]\d)\b",
            re.sub(r"\d{1,2}\s+(ianuarie|februarie|martie|aprilie|mai|iunie|iulie|august|septembrie|octombrie|noiembrie|decembrie)\s+\d{4}", "", text, flags=re.I))
        out.append({"url": url, "title": title[:140], "price": price, "location": m.group(1).strip() if m else "",
                    "year": y.group(1) if y else "", "km": km,
                    "promoted": bool(re.search(r"\b(promovat|top ad|evidențiat)\b", text, re.I))})
    return out


def parse_autovit(html, eur_rate):
    """Autovit pune lista de anunțuri ca date JSON în pagină: o citim direct, e mai precis."""
    soup = BeautifulSoup(html, "html.parser")
    nd = soup.find("script", id="__NEXT_DATA__")
    if not nd or not nd.string:
        return []
    try:
        urql = json.loads(nd.string)["props"]["pageProps"]["urqlState"]
    except Exception:
        return []
    out = []
    for v in urql.values():
        try:
            data = json.loads(v["data"]) if isinstance(v.get("data"), str) else (v.get("data") or {})
            edges = data["advertSearch"]["edges"]
        except Exception:
            continue
        for e in edges:
            n = e.get("node") or {}
            try:
                amt = n["price"]["amount"]
                price = float(amt["units"])
                if amt.get("currencyCode", "EUR").upper() == "EUR":
                    price *= eur_rate
            except Exception:
                continue
            params = {p.get("key"): p.get("value") for p in n.get("parameters") or []}
            yr = params.get("first_registration_year") or params.get("year") or next(
                (v for k, v in params.items() if k and "year" in k and v), "")
            if not yr:
                m_ = re.search(r"\b(19[89]\d|20[0-3]\d)\b", " ".join(str(n.get(k) or "") for k in ("title", "shortDescription")))
                yr = m_.group(1) if m_ else ""
            loc = n.get("location") or {}
            city = ((loc.get("city") or {}).get("name") or "")
            out.append({"url": n.get("url", "").split("?")[0], "title": (n.get("title") or "")[:140], "price": round(price),
                        "location": city, "year": str(yr or ""),
                        "km": params.get("mileage"), "promoted": bool(n.get("isPremiumTopAd"))})
    return [a for a in out if a["url"]]


def get_listings(html, url, eur_rate):
    if site_of(url) == "autovit.ro":
        ads = parse_autovit(html, eur_rate)
        if ads:
            return ads
    return parse_listings(html, url, eur_rate)


def fetch(url):
    r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30)
    r.raise_for_status()
    return r.text


def build_url(search, settings):
    if search.get("url"):
        return search["url"]
    if search.get("autovit"):
        return "https://www.autovit.ro/autoturisme/" + search["autovit"].strip("/")
    zona = settings.get("zona", "")
    raza = int(settings.get("raza_km", 50))
    path = f"https://www.olx.ro/oferte/{slug(zona) + '/' if zona else ''}q-{slug(search['q'])}/"
    params = ["search%5Border%5D=created_at:desc"]
    if zona:
        params.append(f"search%5Bdist%5D={raza}")
    if search.get("min_price"):
        params.append(f"search%5Bfilter_float_price:from%5D={int(search['min_price'])}")
    if search.get("max_price"):
        params.append(f"search%5Bfilter_float_price:to%5D={int(search['max_price'])}")
    return path + "?" + "&".join(params)


# ---------------- Telegram ----------------
TOKEN = os.environ.get("TELEGRAM_TOKEN")


def tg(method, **data):
    if not TOKEN:
        return {}
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}", json=data, timeout=35).json()
        if not r.get("ok"):
            log(f"Telegram {method} a refuzat: {r.get('error_code')} {r.get('description')}")
        return r
    except Exception as e:
        log("Eroare Telegram:", e)
        return {}


def send(st, text, buttons=None):
    chat = os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")
    if not TOKEN or not chat:
        log("(Telegram nesetat) " + text.replace("\n", " | "))
        return
    data = {"chat_id": chat, "text": text[:4000], "disable_web_page_preview": False}
    if buttons:
        data["reply_markup"] = buttons
    tg("sendMessage", **data)


WELCOME = """👋 Bun venit pe Oferte Radar România!

Aici primești cele mai bune oferte și reduceri reale din România: electronice, scule, casă, sport, auto și bunuri din licitații.

🔎 Un sistem automat verifică non-stop prețurile și păstrează doar reducerile adevărate, nu „reduceri” umflate.
🏛 Postăm și licitații din insolvență, unde bunurile pornesc des sub prețul pieței.
🔔 Activează notificările ca să prinzi ofertele înainte să dispară."""


def post_channel(st, text, daily_limit=None, kind="licitatii"):
    """Publică în canalul public, dacă botul e admin. Respectă o limită pe zi."""
    ch = st.get("channel") or {}
    if not TOKEN or not ch.get("id"):
        return False
    if daily_limit is not None:
        d = today()
        if st.get("ch_day") != d:
            st["ch_day"], st["ch_count"], st["ch_counts"] = d, 0, {}
        cnt = st.setdefault("ch_counts", {})
        if cnt.get(kind, 0) >= daily_limit:
            return False
        cnt[kind] = cnt.get(kind, 0) + 1
        st["ch_count"] = sum(cnt.values())
    r = tg("sendMessage", chat_id=ch["id"], text=text[:4000], disable_web_page_preview=False)
    return bool(r.get("ok"))


def auction_priority(a):
    """Întâi licitațiile cu reducere anunțată și vehiculele/IT-ul ușor de revândut, apoi cele mai ieftine."""
    t = a["title"].lower()
    score = 0
    m = re.search(r"(\d{2})\s*%", t)
    if m or "redus" in t:
        score += 50 + (int(m.group(1)) if m else 0)
    if any(w in t for w in ("dacia", "autoturism", "auto", "laptop", "calculator", "utilaj", "stivuitor", "scule", "duba", "autoutilitar")):
        score += 30
    return (-score, a["price"])


def publish_auctions(st, cfg, pool):
    limit = int(cfg.get("defaults", {}).get("canal_licitatii_pe_zi", 5))
    if not st.get("channel") or not pool:
        return
    seen, uniq = set(), []
    for a in sorted(pool, key=auction_priority):
        if a["url"] not in seen:
            seen.add(a["url"])
            uniq.append(a)
    # răspândim postările: cel mult una pe scanare, ca să nu apară toate odată
    a = uniq[0]
    ok = post_channel(st, f"🏛 Licitație din insolvență\n\n{a['title']}\n💰 Preț de pornire: {fmt(a['price'])} lei\n\n"
                          f"Detalii și condiții de participare:\n{a['url']}", daily_limit=limit)
    if ok:
        st.setdefault("ch_posted", []).append(a["url"])
        st["ch_posted"] = st["ch_posted"][-2000:]


# ---------------- magazine partenere (afiliere 2Performant) ----------------
def affiliate_link(cfg, shop, url):
    aff = cfg.get("afiliere", {})
    uniq = (aff.get("magazine", {}).get(shop) or {}).get("unique")
    if not aff.get("cod") or not uniq:
        return url
    return ("https://event.2performant.com/events/click?ad_type=quicklink"
            f"&aff_code={aff['cod']}&unique={uniq}&redirect_to={quote(url, safe='')}")


SHOP_PRICE = re.compile(r"(\d{1,3}(?:[.\s\u00a0]\d{3})*(?:,\d{2})|\d+\.\d{2}|\d{1,3}(?:[.\u00a0]\d{3})+|\d+)\s*(?=lei|ron)", re.I)


def ro_price(x):
    x = x.replace("\u00a0", "").replace(" ", "")
    if "," in x:                       # 1.299,99
        x = x.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", x):  # 1.299
        x = x.replace(".", "")
    try:
        return float(x)
    except ValueError:
        return None


def parse_shop(html, page_url, link_re):
    """Carduri de produs cu preț vechi și preț nou (ex. „45.00 38.25 lei”)."""
    soup = BeautifulSoup(html, "html.parser")
    pat = re.compile(link_re)
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        if not pat.search(a["href"]):
            continue
        url = urljoin(page_url, a["href"]).split("#")[0]
        if url in seen:
            continue
        node = a
        for _ in range(6):
            node = node.parent
            if node is None:
                break
            t = node.get_text(" ", strip=True)
            prices = [ro_price(x) for x in SHOP_PRICE.findall(t)]
            prices = [x for x in prices if x]
            if len(prices) < 2:
                m2 = re.search(r"(\d+[.,]\d{2})\s+(\d+[.,]\d{2})\s*lei", t, re.I)
                if m2:
                    prices = [float(x.replace(",", ".")) for x in m2.groups()]
            if len(prices) >= 2:
                old, new = max(prices[:2]), min(prices[:2])
                if 0 < new < old:
                    title = (a.get("title") or a.get_text(" ", strip=True) or "").strip()
                    if len(title) < 4:
                        h = node.find(["h2", "h3", "h4", "a"])
                        title = h.get_text(" ", strip=True) if h else ""
                    seen.add(url)
                    out.append({"url": url, "title": title[:150], "old": old, "price": new,
                                "disc": round((1 - new / old) * 100)})
                break
    return out


FEEDS_FILE = ROOT / "feeds_state.json"


def scan_feeds(cfg, st):
    """Feed-uri 2Performant (adăugate cu /feed LINK în bot): postează scăderile reale de preț."""
    import csv, io
    feeds = st.get("feeds", [])
    if not feeds or not st.get("channel"):
        return
    try:
        hist = json.loads(FEEDS_FILE.read_text(encoding="utf-8"))
    except Exception:
        hist = {}
    posted = set(st.get("ch_posted", []))
    min_drop = int(cfg.get("defaults", {}).get("feed_scadere_min", 20))
    cands = []
    for f in feeds:
        try:
            raw = requests.get(f, headers={"User-Agent": UA}, timeout=120).content.decode("utf-8", "replace")
        except Exception as e:
            log("Feed indisponibil:", e)
            continue
        rows = csv.DictReader(io.StringIO(raw))
        def col(r, *names):
            # 2Performant: „Product title”, „Marketer Link”, „Sale price”, „Old price”, „Product ID”
            for n in names:
                for k, v in r.items():
                    if k and v and n in k.lower().strip().replace(" ", "_"):
                        return v
            return ""
        n = 0
        for r in rows:
            n += 1
            title = col(r, "product_title", "title", "titlu", "nume")
            link = col(r, "marketer_link", "aff_link", "affiliate", "link")
            pid = col(r, "product_id") or link
            sp = col(r, "sale_price", "price", "pret")
            price = ro_price(sp) if sp else None
            old = col(r, "old_price", "pret_vechi", "full_price", "price_full")
            old = ro_price(old) if old else None
            if not title or not link or not price:
                continue
            h = hist.get(pid)
            ref = max(old or 0, h[0] if h else 0)
            if h:
                h[0] = max(h[0] * 0.98, price)  # „preț obișnuit” care uită încet vârfurile vechi
            else:
                hist[pid] = [old or price]
            if ref and price < ref:
                drop = round((1 - price / ref) * 100)
                if min_drop <= drop <= 80 and link not in posted:
                    cands.append((drop, title, price, ref, link))
        log(f"Feed: {n} produse citite")
    if len(hist) > 60000:
        hist = dict(list(hist.items())[-60000:])
    FEEDS_FILE.write_text(json.dumps(hist), encoding="utf-8")
    for drop, title, price, ref, link in sorted(cands, reverse=True)[:1]:
        if post_channel(st, f"🔥 -{drop}% reducere reală\n\n{title[:150]}\n💰 {price:.2f} lei (de obicei {ref:.2f} lei)\n\n👉 {link}",
                        daily_limit=int(cfg.get("defaults", {}).get("canal_feed_pe_zi", 8)), kind="feed"):
            st.setdefault("ch_posted", []).append(link)


def scan_shops(cfg, st):
    """Reduceri din magazinele la care ești afiliat → canalul public, cu linkul tău de afiliat."""
    if not st.get("channel"):
        return 0
    posted = set(st.get("ch_posted", []))
    sent = 0
    for shop in cfg.get("magazine", []) or []:
        url = shop["url"]
        if not allowed_by_robots(url):
            log(f"[{shop['name']}] robots.txt nu permite, sar.")
            continue
        try:
            items = parse_shop(fetch(url), url, shop.get("link_re", "."))
        except Exception as e:
            log(f"[{shop['name']}] nu am putut citi:", e)
            continue
        good = [i for i in items if i["disc"] >= int(shop.get("min_reducere", 25)) and i["url"] not in posted]
        good.sort(key=lambda i: -i["disc"])
        log(f"[{shop['name']}] {len(items)} produse cu reducere, {len(good)} eligibile")
        for i in good[:1]:  # una pe scanare, ca să nu inundăm canalul
            text = (f"🔥 -{i['disc']}% la {shop['name']}\n\n{i['title']}\n"
                    f"💰 {i['price']:.2f} lei (în loc de {i['old']:.2f} lei)\n\n"
                    f"👉 {affiliate_link(cfg, shop['afiliere'], i['url'])}")
            if post_channel(st, text, daily_limit=int(cfg.get("defaults", {}).get("canal_magazine_pe_zi", 6)), kind="magazine"):
                st.setdefault("ch_posted", []).append(i["url"])
                sent += 1
        time.sleep(3)
    return sent


# ---------------- calculator: cât valorează un palet / un produs pe OLX ----------------
def clean_query(name):
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", name)
    t = re.sub(r"\b\d{8,14}\b", " ", t)  # coduri EAN
    t = re.sub(r"[^\w\s\-+.]", " ", t, flags=re.UNICODE)
    words = [w for w in t.split() if len(w) > 1 and w.lower() not in ("amazon", "basics", "new", "nou", "the", "for", "with", "and", "pentru", "cu", "si")]
    return " ".join(words[:6])


def parse_manifest_line(line):
    """Acceptă: „3 x Bosch GSR 12V”, „Bosch GSR 12V;3;4059952”, „1. Bosch GSR 12V - 2 buc” sau rânduri CSV."""
    line = line.strip().strip('"')
    if not line or len(line) < 3:
        return None
    qty = 1
    fields = [f.strip().strip('"') for f in re.split(r"[;\t|]|,(?=\s*\d+\s*(?:[,;]|$))", line) if f.strip()]
    if len(fields) > 1:
        nums = [f for f in fields if re.fullmatch(r"\d{1,3}", f)]
        texts = [f for f in fields if re.search(r"[A-Za-zĂÂÎȘȚăâîșț]{3,}", f)]
        if texts:
            line = max(texts, key=len)
        if nums:
            qty = int(nums[0])
    m = re.match(r"^\s*(\d{1,3})\s*(?:x|×|buc\.?|pcs)\s+(.+)$", line, re.I)
    if m:
        qty, line = int(m.group(1)), m.group(2)
    else:
        line = re.sub(r"^\s*\d{1,3}\s*[.)\-]\s+", "", line)  # numerotare „1. ”
        m = re.search(r"[-–,]?\s*(\d{1,3})\s*(?:buc|pcs|x)\.?\s*$", line, re.I)
        if m:
            qty, line = int(m.group(1)), line[:m.start()]
    q = clean_query(line)
    return (q, max(1, min(qty, 999)), line.strip()[:60]) if len(q) >= 4 else None


def estimate_price(st, cfg, q):
    """Prețul median pe OLX în toată țara (fără extreme), cu memorie 3 zile ca să nu repet căutările."""
    cache = st.setdefault("price_cache", {})
    c = cache.get(q)
    if c and time.time() - c[2] < 3 * 86400:
        return c[0], c[1]
    url = build_url({"q": q}, {"zona": ""})
    med, n = None, 0
    try:
        if allowed_by_robots(url):
            ads = get_listings(fetch(url), url, float(cfg["defaults"].get("eur_to_lei", 5.0)))
            prices = [a["price"] for a in ads if not is_junk(a, {}, cfg["defaults"], check_promoted=False) and a["price"] >= 10]
            n = len(prices)
            if n >= 3:
                med = int(robust_median(prices))
        time.sleep(1.5)
    except Exception as e:
        log(f"[calculator] {q}: {e}")
    cache[q] = (med, n, time.time())
    if len(cache) > 1500:
        for k in sorted(cache, key=lambda k: cache[k][2])[:300]:
            cache.pop(k, None)
    return med, n


def pret_text(st, cfg, q):
    q = clean_query(q)
    if len(q) < 3:
        return "Scrie produsul, de ex: /pret bormasina bosch gsr 18v"
    med, n = estimate_price(st, cfg, q)
    link = build_url({"q": q}, {"zona": ""})
    if not med:
        return f"🔎 „{q}”: prea puține anunțuri pe OLX ({n}) ca să estimez corect.\n{link}"
    return (f"🔎 „{q}” pe OLX ({n} anunțuri)\n"
            f"💰 Preț median: {fmt(med)} lei\n"
            f"⚡ Vânzare rapidă (~-15%): {fmt(med * 0.85)} lei\n"
            f"👉 Merită dacă îl iei sub {fmt(med * 0.6)} lei (îți rămâne loc de profit + transport)\n{link}")


def palet_text(st, cfg, text):
    lines = text.splitlines()
    head = lines[0].split()
    cost = None
    if len(head) > 1:
        try:
            cost = int(re.sub(r"\D", "", head[1]))
        except ValueError:
            pass
    items = [x for x in (parse_manifest_line(l) for l in lines[1:]) if x]
    if not items:
        return ("📦 CALCULATOR PALET\nTrimite costul în lei și lista de produse, câte unul pe rând:\n\n"
                "/palet 5200\n2 x Bosch GSR 12V\nCTEK MXS 5.0\nDisc frana Brembo 09.A\n\n"
                "Sau atașează fișierul (CSV/TXT) cu legenda „/palet 5200”. Verific primele 40 de produse.")
    rows, unknown, total = [], [], 0
    for q, qty, orig in items[:40]:
        med, n = estimate_price(st, cfg, q)
        if med:
            rows.append((med * qty, qty, orig, med))
            total += med * qty
        else:
            unknown.append(orig)
    rows.sort(key=lambda r: -r[0])
    realist = total * 0.85 * 0.8   # vânzare mai rapidă + ~20% produse defecte/nevândute
    pesimist = total * 0.5
    out = [f"📦 PALET – {len(items[:40])} produse verificate" + (f" (din {len(items)})" if len(items) > 40 else ""),
           f"🟢 Optimist (preț median OLX): {fmt(total)} lei",
           f"🟡 Realist (-15% rapid, 20% defecte): {fmt(realist)} lei",
           f"🔴 Pesimist (jumătate): {fmt(pesimist)} lei"]
    if cost:
        p = realist - cost
        verdict = "✅ MERITĂ" if p > cost * 0.4 else ("🟡 La limită" if p > 0 else "❌ NU merită")
        out.append(f"\n💸 Cost palet: {fmt(cost)} lei → profit realist {'+' if p >= 0 else ''}{fmt(p)} lei "
                   f"({round(p / cost * 100)}%) · {verdict}")
        out.append("(adaugă transportul și TVA-ul la cost dacă nu sunt incluse)")
    out.append("\n💎 Cele mai valoroase:")
    out += [f"• {qty}× {orig[:40]} ≈ {fmt(med)} lei/buc" for _, qty, orig, med in rows[:10]]
    if unknown:
        out.append(f"\n❔ Fără preț pe OLX ({len(unknown)}): " + "; ".join(u[:25] for u in unknown[:8]))
    return "\n".join(out)


# ---------------- feedback 👍/👎 și jurnal de profit ----------------
def deal_buttons(st, name):
    fid = str(st.get("fb_seq", 0) + 1)
    st["fb_seq"] = int(fid)
    ctx = st.setdefault("fb_ctx", {})
    ctx[fid] = name
    if len(ctx) > 500:
        for k in list(ctx)[:-500]:
            ctx.pop(k, None)
    return {"inline_keyboard": [[{"text": "👍 Bun", "callback_data": f"fb|1|{fid}"},
                                 {"text": "👎 Fals", "callback_data": f"fb|0|{fid}"}]]}


def handle_feedback(st, cq):
    try:
        _, good, fid = cq.get("data", "").split("|")
    except ValueError:
        return
    name = st.get("fb_ctx", {}).get(fid)
    if not name:
        tg("answerCallbackQuery", callback_query_id=cq["id"], text="Mulțumesc!")
        return
    fb = st.setdefault("fb", {}).setdefault(name, {"up": 0, "down": 0})
    fb["up" if good == "1" else "down"] += 1
    adj = st["settings"].setdefault("pct_adj", {})
    msg = "Notat 👍. Caut mai multe ca asta." if good == "1" else "Notat 👎."
    tot = fb["up"] + fb["down"]
    if fb["down"] >= 3 and fb["down"] / tot >= 0.6 and adj.get(name, 0) < 20:
        adj[name] = adj.get(name, 0) + 5
        fb["up"], fb["down"] = 0, 0
        msg += f" Prea multe alerte false la „{name}”: cer de acum +{adj[name]}% reducere în plus."
    tg("answerCallbackQuery", callback_query_id=cq["id"], text=msg[:190])
    msgobj = cq.get("message") or {}
    if msgobj.get("chat", {}).get("id") and msgobj.get("message_id"):
        tg("editMessageReplyMarkup", chat_id=msgobj["chat"]["id"], message_id=msgobj["message_id"],
           reply_markup={"inline_keyboard": [[{"text": "👍 notat" if good == "1" else "👎 notat", "callback_data": "noop"}]]})


def profit_text(st):
    items = st.get("jurnal", [])
    if not items:
        return "📒 Jurnalul e gol. Scrie /cumparat 2500 iPhone 15 Pro când cumperi ceva."
    lines, total, stoc = [], 0, 0
    for i, x in enumerate(items, 1):
        if x.get("vandut"):
            p = x["vandut"] - x["cumparat"]
            total += p
            zile = max(0, round((x["t_vandut"] - x["t_cumparat"]) / 86400))
            lines.append(f"{i}. ✅ {x['ce'][:30]}: {fmt(x['cumparat'])} → {fmt(x['vandut'])} lei = {'+' if p >= 0 else ''}{fmt(p)} lei în {zile} zile")
        else:
            stoc += x["cumparat"]
            lines.append(f"{i}. 📦 {x['ce'][:30]}: cumpărat cu {fmt(x['cumparat'])} lei (în stoc)")
    return ("📒 JURNAL\n" + "\n".join(lines[-20:]) + f"\n\n💰 Profit realizat: {fmt(total)} lei\n📦 Bani în stoc: {fmt(stoc)} lei")


def handle_command(st, cfg, text):
    s = st["settings"]
    parts = text.strip().split()
    cmd, args = parts[0].lower().split("@")[0], parts[1:]
    pct = s.get("deal_pct", cfg["defaults"].get("deal_pct", 25))
    zona_txt = f"{s.get('zona') or 'toată țara'}{' + ' + str(s.get('raza_km', 50)) + ' km' if s.get('zona') else ''}"

    if cmd in ("/start", "/ajutor", "/help"):
        return HELP.format(pct=pct, zona=zona_txt)
    if cmd == "/lista":
        lines = [f"{i + 1}. {c['q']}" + (f" (max {fmt(c['max_price'])} lei)" if c.get("max_price") else "")
                 for i, c in enumerate(st["custom"])]
        auto = len(cfg.get("autopilot", [])) if s.get("pilot", True) else 0
        return ("🔍 Căutările tale:\n" + ("\n".join(lines) if lines else "(niciuna – adaugă cu /cauta)")
                + f"\n\n🤖 Pilot automat: {auto} căutări de produse care se revând bine"
                + ("\n⚡ Semnale de vânzare urgentă: active" if cfg.get("signals") else "")
                + f"\n📍 Zona: {zona_txt} · prag {pct}%")
    if cmd == "/cauta":
        if not args:
            return "Scrie ce cauți, de ex: /cauta bicicleta cube max 3000"
        maxp = None
        if "max" in [a.lower() for a in args]:
            i = [a.lower() for a in args].index("max")
            try:
                maxp = int(re.sub(r"\D", "", args[i + 1]))
            except (IndexError, ValueError):
                pass
            args = args[:i]
        q = " ".join(args)[:60]
        st["custom"].append({"q": q, "max_price": maxp})
        return f"✅ Adăugat: {q}" + (f" (max {fmt(maxp)} lei)" if maxp else "") + ". Prima scanare doar învață prețurile."
    if cmd == "/sterge":
        try:
            c = st["custom"].pop(int(args[0]) - 1)
            return f"🗑 Șters: {c['q']}"
        except Exception:
            return "Scrie numărul din /lista, de ex: /sterge 2"
    if cmd == "/prag":
        try:
            v = max(5, min(80, int(args[0])))
            s["deal_pct"] = v
            return f"✅ Alertă doar la {v}%+ sub prețul obișnuit."
        except Exception:
            return "Scrie un număr, de ex: /prag 30"
    if cmd == "/zona":
        if not args:
            return f"Zona acum: {zona_txt}. Ex: /zona pitesti 50 sau /zona tara"
        if args[0].lower() in ("tara", "țara", "romania", "toata"):
            s["zona"] = ""
            return "✅ Caut în toată țara."
        s["zona"] = slug(args[0])
        if len(args) > 1 and args[1].isdigit():
            s["raza_km"] = int(args[1])
        return f"✅ Zona: {s['zona']} + {s.get('raza_km', 50)} km."
    if cmd == "/pilot":
        on = not (args and args[0].lower() in ("off", "stop", "oprit"))
        s["pilot"] = on
        return "🤖 Pilot automat " + ("pornit." if on else "oprit. Caut doar ce adaugi tu cu /cauta.")
    if cmd == "/pauza":
        s["pauza"] = True
        return "⏸ Alerte oprite. Scrie /porneste ca să le reiei."
    if cmd == "/porneste":
        s["pauza"] = False
        return "▶️ Alerte pornite."
    if cmd == "/feed":
        if not args or not args[0].startswith("http"):
            return ("Trimite linkul feed-ului de pe 2Performant așa:\n/feed https://...\n"
                    "Îl găsești la Tools → Product feeds → feed-ul tău → Export/CSV. Poți adăuga oricâte.")
        st.setdefault("feeds", [])
        if args[0] not in st["feeds"]:
            st["feeds"].append(args[0])
        return f"✅ Feed adăugat ({len(st['feeds'])} în total). Încep să urmăresc prețurile; prima postare apare după ce văd o scădere reală."
    if cmd == "/cumparat":
        try:
            pret = int(re.sub(r"\D", "", args[0]))
            ce = " ".join(args[1:]) or "produs"
        except Exception:
            return "Scrie așa: /cumparat 2500 iPhone 15 Pro"
        st.setdefault("jurnal", []).append({"ce": ce[:60], "cumparat": pret, "t_cumparat": time.time()})
        return f"📦 Notat #{len(st['jurnal'])}: {ce} cu {fmt(pret)} lei. Când îl vinzi: /vandut {len(st['jurnal'])} PREȚ"
    if cmd == "/vandut":
        try:
            nr, pret = int(args[0]), int(re.sub(r"\D", "", args[1]))
            x = st["jurnal"][nr - 1]
        except Exception:
            return "Scrie așa: /vandut 1 3100 (numărul din /profit și prețul de vânzare)"
        x["vandut"], x["t_vandut"] = pret, time.time()
        p = pret - x["cumparat"]
        return f"✅ {x['ce']}: profit {'+' if p >= 0 else ''}{fmt(p)} lei. Vezi totul cu /profit"
    if cmd == "/profit":
        return profit_text(st)
    if cmd == "/top":
        return top_text(st, cfg) or "Încă nu am oferte azi. Revin."
    if cmd == "/status":
        return st.get("last_status", "Încă nu am rulat.")
    if cmd == "/pret":
        return pret_text(st, cfg, " ".join(args))
    if cmd == "/palet":
        return palet_text(st, cfg, text)
    return "Nu cunosc comanda. Scrie /ajutor."


def process_updates(st, cfg):
    if not TOKEN:
        return
    r = tg("getUpdates", offset=st.get("tg_offset", 0), timeout=0, allowed_updates=["message", "my_chat_member", "callback_query"])
    owner = os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")
    for u in r.get("result", []):
        st["tg_offset"] = u["update_id"] + 1
        cq = u.get("callback_query")
        if cq:
            if not owner or str((cq.get("from") or {}).get("id")) == str(owner) or str(((cq.get("message") or {}).get("chat") or {}).get("id")) == str(owner):
                handle_feedback(st, cq)
            continue
        mcm = u.get("my_chat_member") or {}
        ch = mcm.get("chat") or {}
        if ch.get("type") == "channel":
            status = (mcm.get("new_chat_member") or {}).get("status")
            if status == "administrator":
                st["channel"] = {"id": ch.get("id"), "username": ch.get("username"), "title": ch.get("title")}
                link = f"t.me/{ch['username']}" if ch.get("username") else "(canal privat)"
                if owner:
                    tg("sendMessage", chat_id=owner, text=f"📢 Sunt admin în canalul „{ch.get('title')}” – {link}.\n"
                       "Voi posta acolo doar oferte din surse care permit publicarea (feed-urile de afiliat), nu anunțuri copiate de pe OLX/Autovit.")
            elif status in ("left", "kicked"):
                st.pop("channel", None)
            continue
        msg = u.get("message") or {}
        chat = str((msg.get("chat") or {}).get("id") or "")
        if not chat:
            continue
        if not owner:
            owner = st["owner"] = chat
            log("Proprietar Telegram setat.")
        if chat != str(owner):
            continue  # ignorăm pe oricine altcineva
        text = (msg.get("text") or "").strip()
        doc = msg.get("document")
        cap = (msg.get("caption") or "").strip()
        if doc and cap.lower().startswith("/palet"):
            try:
                fp = tg("getFile", file_id=doc["file_id"]).get("result", {}).get("file_path")
                raw = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{fp}", timeout=60).content
                try:
                    body = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    body = raw.decode("latin-1")
                text = cap.splitlines()[0] + "\n" + body
            except Exception as e:
                tg("sendMessage", chat_id=owner, text=f"Nu am putut citi fișierul: {e}")
                continue
        if text.startswith("/"):
            if text.lower().startswith(("/palet", "/pret")) and len(text.split()) > 1:
                tg("sendMessage", chat_id=owner, text="⏳ Verific prețurile pe OLX, durează 1–2 minute...")
            reply = handle_command(st, cfg, text)
            tg("sendMessage", chat_id=owner, text=reply)
    if st.get("channel") and not st.get("welcome_posted"):
        if post_channel(st, WELCOME):
            st["welcome_posted"] = True
            if owner:
                tg("sendMessage", chat_id=owner, text="📢 Am publicat mesajul de bun venit în canal. De acum postez acolo licitațiile din insolvență (max. 5 pe zi), iar după aprobarea la magazine și ofertele cu linkul tău de afiliat.")


# ---------------- AI opțional ----------------
def ai_review(ad, name, cfg):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or not cfg.get("ai", {}).get("enabled"):
        return None
    prompt = (f"Expert revânzare second-hand România. Căutare: {name}. Titlu: {ad['title']}. Preț: {ad['price']} lei. "
              f"Mediana căutării: {ad.get('median')} lei. Răspunde DOAR JSON: {{\"revanzare\": lei, \"scor\": 0-100, "
              "\"verdict\": \"Cumpără|Negociază|Evită\", \"motiv\": \"max 15 cuvinte\"}. Piese, defect, schimb = Evită.")
    try:
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=60,
                          headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                          json={"model": cfg["ai"].get("model", "claude-haiku-5-5"), "max_tokens": 200,
                                "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        t = r.json()["content"][0]["text"]
        return json.loads(t[t.find("{"): t.rfind("}") + 1])
    except Exception as e:
        log("AI indisponibil:", e)
        return None


# ---------------- cerere, scor, top 10 ----------------
DEMAND = {"mare": ("🟢", 1.0), "medie": ("🟡", 0.75), "mica": ("🟠", 0.5)}


def today():
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() + 2 * 3600))  # ora României (aprox.)


def add_candidate(st, item):
    d = today()
    if st.get("top_day") != d:
        st["top_day"], st["top"], st["top_sent"] = d, [], False
    st["top"].append(item)
    st["top"] = sorted(st["top"], key=lambda x: -x["score"])[:30]


def top_text(st, cfg):
    if st.get("top_day") != today() or not st.get("top"):
        return ""
    lines = []
    for i, x in enumerate(st["top"][:10], 1):
        lines.append(f"{i}. {x['title'][:60]}\n   {fmt(x['price'])} lei · -{x['below']}% · profit ~{fmt(x['profit'])} lei {x['dem']}"
                     + (f" · {x['loc']}" if x.get("loc") else "") + f"\n   {x['url']}")
    return "🏆 TOP 10 oferte de azi\n(ordonate după profit estimat și cât de ușor se vând)\n\n" + "\n".join(lines)


def maybe_send_digest(st, cfg):
    hour_ro = (time.gmtime().tm_hour + 2) % 24
    if hour_ro >= 20 and st.get("top_day") == today() and not st.get("top_sent") and st.get("top"):
        send(st, top_text(st, cfg))
        st["top_sent"] = True


# ---------------- logica de deal ----------------
def is_junk(ad, search, defaults, check_promoted=True):
    t = ad["title"].lower()
    if any(str(w).lower() in t for w in defaults.get("exclude", []) + search.get("exclude", [])):
        return True
    if search.get("min_price") and ad["price"] < search["min_price"]:
        return True
    if search.get("max_price") and ad["price"] > search["max_price"]:
        return True
    km = ad.get("km")
    try:
        km = int(km) if km not in (None, "") else None
    except (TypeError, ValueError):
        km = None
    if km and search.get("max_km") and km > search["max_km"]:
        return True
    return check_promoted and defaults.get("skip_promoted", True) and ad["promoted"]


def plan_searches(cfg, st):
    """Căutările tale rulează mereu; pilotul automat și semnalele se rotesc ca să rămână în limita gratuită."""
    s = st["settings"]
    mine = [{"name": "Tu: " + c["q"], "q": c["q"], "max_price": c.get("max_price"), "kind": "deal"} for c in st["custom"]]
    mine += [{**x, "kind": "deal"} for x in cfg.get("searches", []) or []]
    pool = []
    if s.get("pilot", True):
        pool += [{**x, "name": x.get("name") or x.get("q") or x.get("autovit"), "kind": "deal"} for x in cfg.get("autopilot", [])]
    if s.get("zona"):  # semnalele de urgență doar în zona ta (în toată țara ar fi prea multe)
        pool += [{**x, "name": "Urgent: " + x["q"], "kind": "signal"} for x in cfg.get("signals", []) or []]
    mine += [{**x, "kind": "new"} for x in cfg.get("watch", []) or []]
    room = max(0, int(cfg["defaults"].get("max_cautari_pe_rulare", 15)) - len(mine))
    if pool and room:
        c = st["cursor"] % len(pool)
        rot = (pool[c:] + pool[:c])[:room]
        st["cursor"] = (c + len(rot)) % len(pool)
    else:
        rot = []
    return mine + rot


def scan_once(cfg, st):
    defaults = cfg.get("defaults", {})
    s = st["settings"]
    eur = float(defaults.get("eur_to_lei", 5.0))
    pct_global = float(s.get("deal_pct", defaults.get("deal_pct", 25)))
    alerts, checked = 0, 0
    channel_pool = []
    deal_queue = []
    for search in plan_searches(cfg, st):
        name = search["name"]
        url = build_url(search, s)
        key = name + "|" + (s.get("zona") or "ro")
        if not site_of(url) or not allowed_by_robots(url):
            log(f"[{name}] sar peste (site nesuportat sau interzis de robots.txt)")
            continue
        try:
            ads = get_listings(fetch(url), url, eur)
        except Exception as e:
            log(f"[{name}] nu am putut citi pagina:", e)
            continue
        checked += 1
        first_time = key not in st["seen"]
        seen = set(st["seen"].setdefault(key, []))
        hist = st["prices"].setdefault(key, [])
        fresh = [a for a in ads if a["url"] not in seen]
        by_year = search.get("group_by_year")
        variants = [str(v).lower() for v in search.get("variants", [])]
        grouped = bool(by_year or variants)

        def group_of(a):
            t = a["title"].lower()
            var = next((v for v in variants if re.search(r"\b" + re.escape(v) + r"\b", t)), "standard") if variants else ""
            yr = a.get("year", "") if by_year else ""
            if by_year and not yr:
                return None
            return (yr + " " + var).strip()

        pool = hist + [a["price"] for a in ads if not is_junk(a, search, defaults, False)]
        median = robust_median(pool) if len(pool) >= 6 else None
        ymed = {}
        if grouped:
            gh = st["prices"].setdefault(key + "|grupe", {})
            for a in ads:
                g = group_of(a)
                if g and not is_junk(a, search, defaults, False) and a["url"] not in seen:
                    gh[g] = (gh.get(g, []) + [a["price"]])[-60:]
            cur = {}
            for a in ads:
                g = group_of(a)
                if g and not is_junk(a, search, defaults, False) and a["url"] in seen:
                    cur.setdefault(g, []).append(a["price"])  # anunțuri deja văzute, încă active
            ymed = {g: robust_median(gh.get(g, []) + cur.get(g, []))
                    for g in set(gh) | set(cur) if len(gh.get(g, []) + cur.get(g, [])) >= 5}
        dem_icon, dem_w = DEMAND.get(search.get("cerere", "medie"), DEMAND["medie"])
        min_profit = float(search.get("min_profit", defaults.get("min_profit", 200)))
        pct = float(search.get("deal_pct", pct_global)) + float(s.get("pct_adj", {}).get(name, 0))
        log(f"[{name}] {len(ads)} anunțuri, {len(fresh)} noi, mediană {median and round(median)}")
        new_alerts = 0
        if search["kind"] == "new":
            posted = set(st.get("ch_posted", []))
            for a in ads:
                if a["url"] not in posted and not is_junk(a, search, defaults, False):
                    channel_pool.append(a)
        for ad in fresh:
            st["seen"][key].append(ad["url"])
            if is_junk(ad, search, defaults):
                continue
            if search["kind"] == "deal":
                hist.append(ad["price"])
            if first_time or s.get("pauza") or alerts >= MAX_ALERTS_PER_RUN:
                continue
            loc = f"📍 {ad['location']}\n" if ad["location"] else ""
            if search["kind"] == "new":
                if new_alerts >= int(search.get("max_alerte", 4)):
                    continue
                new_alerts += 1
                alerts += 1
                send(st, f"🏛 {name} – anunț nou\n{ad['title']}\n💰 preț de pornire {fmt(ad['price'])} lei\n"
                         "Lipește-l în Radar Revânzare ca să vezi cât valorează.\n" + ad["url"])

                continue
            if search["kind"] == "signal":
                alerts += 1
                send(st, f"⚡ Vânzare urgentă\n{ad['title']}\n💰 {fmt(ad['price'])} lei\n{loc}{ad['url']}")
                continue
            grp = group_of(ad) if grouped else ""
            ref = ymed.get(grp) if grouped else median
            if not ref:
                continue
            below = (ref - ad["price"]) / ref * 100
            profit = ref - ad["price"]
            if below >= 20 and profit >= min_profit * 0.75 and below < 85:
                add_candidate(st, {"title": ad["title"], "price": ad["price"], "below": round(below), "profit": round(profit),
                                   "dem": dem_icon, "loc": ad["location"], "url": ad["url"], "score": profit * dem_w})
            if below < pct or profit < min_profit or below >= float(search.get("max_below", 85)):
                continue  # sub 85%: altfel e de obicei eroare de preț, piese sau țeapă
            median = ref
            ad["median"] = round(median)
            ai = ai_review(ad, name, cfg)
            if ai and ai.get("verdict") == "Evită":
                continue
            sup = "🔥🔥 SUPER DEAL" if below >= pct + 15 else "🔥 Deal"
            deal_queue.append((profit * dem_w, name, f"{sup} · {name}{' · ' + grp if grp else ''}\n{ad['title']}\n💰 {fmt(ad['price'])} lei · -{below:.0f}% față de piață ({fmt(median)} lei)\n"
                     f"📈 profit posibil ~{fmt(profit)} lei · {dem_icon} cerere {search.get('cerere', 'medie')}\n{loc}"
                     + (f"🤖 {ai.get('verdict')} · revinzi ~{ai.get('revanzare')} lei · scor {ai.get('scor')} · {ai.get('motiv', '')}\n" if ai else "")
                     + ad["url"]))
        time.sleep(random.uniform(2, 3.5))
    # trimitem cele mai bune deal-uri ale scanării: max 2 per produs, ca să încapă toate categoriile (auto, ATV etc.)
    per, sent = {}, 0
    for score, nm, text in sorted(deal_queue, key=lambda x: -x[0]):
        if sent >= int(cfg.get("defaults", {}).get("max_alerte_pe_scanare", 15)) or per.get(nm, 0) >= 2:
            continue
        per[nm] = per.get(nm, 0) + 1
        sent += 1
        send(st, text, deal_buttons(st, nm))
    alerts += sent
    publish_auctions(st, cfg, channel_pool)
    st["last_status"] = (f"🕐 Ultima scanare: {time.strftime('%d.%m %H:%M')} UTC\n{checked} căutări verificate, {alerts} alerte trimise."
                         + ("\n⏸ Alertele sunt pe pauză." if s.get("pauza") else ""))
    return alerts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=int)
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--daemon", type=int, help="rulează continuu N minute (GitHub Actions), cu scanare la fiecare 20 min")
    args = ap.parse_args()
    cfg = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    cfg.setdefault("defaults", {})
    if args.daemon:
        return daemon(cfg, args.daemon)
    while True:
        st = load_state()
        st["settings"].setdefault("zona", cfg.get("zona", "pitesti"))
        st["settings"].setdefault("raza_km", cfg.get("raza_km", 50))
        process_updates(st, cfg)
        if args.test:
            send(st, "✅ Test reușit.")
            save_state(st)
            return
        if TOKEN and (os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")) and st.get("intro_v2") is None:
            send(st, "🆕 Radar Deals v2: acum caut singur, pe pilot automat, în zona ta. Scrie /ajutor ca să vezi cum îl controlezi.")
            st["intro_v2"] = True
        if TOKEN and (os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")) and not st.get("intro_v3"):
            st["settings"]["zona"] = cfg.get("zona", "")
            send(st, "🆕 Radar Deals v3: caut în toată România, pe OLX și Autovit. Primești doar SUPER DEAL-uri (min. 30% sub piață și min. 200 lei profit) și în fiecare seară TOP 10. Scrie /ajutor.")
            st["intro_v3"] = True
        n = scan_once(cfg, st)
        maybe_send_digest(st, cfg)
        save_state(st)
        log(f"Gata: {n} alerte.")
        if not args.loop:
            break
        time.sleep(max(10, args.loop) * 60 + random.uniform(0, 60))


def git_save(msg="actualizare memorie radar"):
    """Salvează memoria în repo după fiecare scanare (doar în GitHub Actions)."""
    import subprocess
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    cmds = [["git", "add", "state.json"],
            ["git", "-c", "user.name=radar-bot", "-c", "user.email=radar-bot@users.noreply.github.com", "commit", "-qm", msg]]
    for c in cmds:
        subprocess.run(c, cwd=ROOT, capture_output=True)
    for _ in range(3):
        if subprocess.run(["git", "push", "-q"], cwd=ROOT, capture_output=True).returncode == 0:
            return
        subprocess.run(["git", "-c", "user.name=radar-bot", "-c", "user.email=radar-bot@users.noreply.github.com",
                        "pull", "-q", "--rebase", "-X", "theirs"], cwd=ROOT, capture_output=True)
    log("Nu am putut salva memoria în repo (o reîncerc la următoarea scanare).")


def daemon(cfg, minutes):
    """Rulează continuu: scanare la fiecare 20 de minute, iar între scanări răspunde la comenzi în ~20 de secunde."""
    end = time.time() + minutes * 60
    interval = int(cfg.get("defaults", {}).get("interval_minute", 20)) * 60
    next_scan = 0
    while time.time() < end:
        st = load_state()
        st["settings"].setdefault("zona", cfg.get("zona", "pitesti"))
        st["settings"].setdefault("raza_km", cfg.get("raza_km", 50))
        process_updates(st, cfg)
        if time.time() >= next_scan:
            next_scan = time.time() + interval
            n = scan_once(cfg, st)
            scan_shops(cfg, st)
            scan_feeds(cfg, st)
            maybe_send_digest(st, cfg)
            save_state(st)
            git_save()
            log(f"Gata: {n} alerte. Următoarea scanare în {interval // 60} minute.")
        else:
            save_state(st)
            time.sleep(20)
    save_state(st)
    git_save()


if __name__ == "__main__":
    sys.exit(main())
