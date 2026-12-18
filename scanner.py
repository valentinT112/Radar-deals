#!/usr/bin/env python3
"""
Radar Deal-uri: scanează automat căutările tale de pe OLX și Autovit
și îți trimite pe Telegram doar anunțurile mult sub prețul pieței.

Rulare:
  python scanner.py            # o scanare
  python scanner.py --loop 15  # scanează la fiecare 15 minute (pe PC)
  python scanner.py --test     # trimite un mesaj de test pe Telegram
"""
import argparse
import json
import os
import random
import re
import statistics
import sys
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state.json"
CONFIG_FILE = ROOT / "config.yaml"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDealuri/1.0 (uz personal)"

# Ce link-uri sunt anunțuri, pe fiecare site
AD_LINK = {
    "olx.ro": re.compile(r"/d/oferta/[^?#]+\.html"),
    "autovit.ro": re.compile(r"/(autoturisme|motociclete|autoutilitare)/anunt/[^?#]+\.html"),
}
PRICE_RE = re.compile(r"(\d{1,3}(?:[ .\u00a0\u202f]\d{3})+|\d+)(?:[.,]\d{1,2})?\s*(lei|ron|€|eur)", re.I)
EUR_TO_LEI = 5.0  # aproximativ; poți schimba în config.yaml


# ---------- utilitare ----------
def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load_state():
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"seen": {}, "prices": {}}


def save_state(st):
    # păstrăm doar ultimele 3000 de anunțuri văzute și 300 de prețuri pe căutare
    for k in list(st["seen"].keys()):
        st["seen"][k] = st["seen"][k][-3000:]
    for k in list(st["prices"].keys()):
        st["prices"][k] = st["prices"][k][-300:]
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def site_of(url):
    host = urlparse(url).netloc.lower()
    for s in AD_LINK:
        if host.endswith(s):
            return s
    return None


_robots = {}


def allowed_by_robots(url):
    """Respectăm regulile robots.txt ale fiecărui site."""
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = requests.get(base + "/robots.txt", headers={"User-Agent": UA}, timeout=20)
            rp.parse(r.text.splitlines())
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
    if m.group(2).lower() in ("€", "eur"):
        n = round(n * eur_rate)
    return n


# ---------- citirea paginii de căutare ----------
def parse_listings(html, page_url, eur_rate):
    """Extrage anunțurile dintr-o pagină de rezultate, fără să depindă de clasele CSS."""
    site = site_of(page_url)
    pat = AD_LINK.get(site)
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not pat or not pat.search(href):
            continue
        url = urljoin(page_url, href).split("?")[0].split("#")[0]
        if url in seen:
            continue
        # urcăm până la „cardul” anunțului: primul părinte care are un preț
        card, node = None, a
        for _ in range(8):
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
        promoted = bool(re.search(r"\b(promovat|top ad|evidențiat)\b", text, re.I))
        loc = ""
        m = re.search(r"([A-ZĂÂÎȘȚ][\w\-ăâîșțĂÂÎȘȚ ,]+?)\s+-\s+(Azi|Ieri|Reactualizat|\d{1,2} \w+)", text)
        if m:
            loc = m.group(1).strip()
        seen.add(url)
        out.append({"url": url, "title": title[:140], "price": price, "location": loc, "promoted": promoted})
    return out


def fetch(url):
    r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30)
    r.raise_for_status()
    return r.text


# ---------- AI (opțional) ----------
def ai_review(ad, search, cfg):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key or not cfg.get("ai", {}).get("enabled"):
        return None
    prompt = (
        "Ești expert în revânzare second-hand în România. Anunț găsit de scanner:\n"
        f"Căutare: {search['name']}\nTitlu: {ad['title']}\nPreț: {ad['price']} lei\n"
        f"Mediana prețurilor din căutare: {ad.get('median')} lei\nLocație: {ad.get('location')}\n"
        "Răspunde DOAR JSON: {\"revanzare\": număr lei realist, \"scor\": 0-100, \"verdict\": \"Cumpără|Negociază|Evită\", "
        "\"motiv\": \"max 15 cuvinte\"}. Fii prudent: titluri cu piese, defect, schimb sau cumpăr = Evită."
    )
    try:
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={"model": cfg["ai"].get("model", "claude-haiku-5-5"), "max_tokens": 200,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=60,
        )
        r.raise_for_status()
        txt = r.json()["content"][0]["text"]
        return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
    except Exception as e:
        log("AI indisponibil:", e)
        return None


# ---------- Telegram ----------
_chat_cache = None


def find_chat_id(tok):
    """Dacă TELEGRAM_CHAT_ID lipsește, îl găsim din ultimul mesaj trimis botului."""
    global _chat_cache
    if _chat_cache:
        return _chat_cache
    try:
        r = requests.get(f"https://api.telegram.org/bot{tok}/getUpdates", timeout=20).json()
        for u in reversed(r.get("result", [])):
            msg = u.get("message") or u.get("my_chat_member") or {}
            cid = (msg.get("chat") or {}).get("id")
            if cid:
                _chat_cache = str(cid)
                return _chat_cache
    except Exception as e:
        log("Nu am putut afla chat id:", e)
    log("Chat id necunoscut: deschide botul în Telegram și apasă Start sau scrie-i un mesaj.")
    return None


def telegram(text):
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if tok and not chat:
        chat = find_chat_id(tok)
    if not tok or not chat:
        log("(Telegram nesetat) " + text.replace("\n", " | "))
        return
    try:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      json={"chat_id": chat, "text": text, "disable_web_page_preview": False}, timeout=20)
    except Exception as e:
        log("Eroare Telegram:", e)


def esc(s):
    return str(s).replace("<", "‹").replace(">", "›")


# ---------- logica de deal ----------
def is_junk(ad, search, defaults):
    t = ad["title"].lower()
    bad = [w.lower() for w in (defaults.get("exclude", []) + search.get("exclude", []))]
    if any(w in t for w in bad):
        return True
    if search.get("min_price") and ad["price"] < search["min_price"]:
        return True
    if search.get("max_price") and ad["price"] > search["max_price"]:
        return True
    if defaults.get("skip_promoted", True) and ad["promoted"]:
        return True
    return False


def scan_once(cfg, st, first_run_silent=True):
    defaults = cfg.get("defaults", {})
    eur = float(defaults.get("eur_to_lei", EUR_TO_LEI))
    found = 0
    for search in cfg.get("searches", []):
        name, url = search["name"], search["url"]
        if not site_of(url):
            log(f"[{name}] site nesuportat (doar OLX și Autovit):", url)
            continue
        if not allowed_by_robots(url):
            log(f"[{name}] robots.txt nu permite acest link, îl sar:", url)
            continue
        try:
            html = fetch(url)
        except Exception as e:
            log(f"[{name}] nu am putut citi pagina:", e)
            continue
        ads = parse_listings(html, url, eur)
        if not ads:
            log(f"[{name}] 0 anunțuri citite. Dacă se repetă, site-ul și-a schimbat pagina.")
            if os.environ.get("RADAR_DEBUG"):
                (ROOT / f"debug_{re.sub(r'\W+', '_', name)}.html").write_text(html, encoding="utf-8")
            continue

        seen = set(st["seen"].get(name, []))
        hist = st["prices"].setdefault(name, [])
        fresh = [a for a in ads if a["url"] not in seen]
        clean_prices = [a["price"] for a in ads if not is_junk(a, search, {**defaults, "skip_promoted": False})]
        # mediana: istoricul + pagina curentă (ignoră extremele)
        pool = hist + clean_prices
        median = statistics.median(pool) if len(pool) >= 5 else None
        first_time = name not in st["seen"]
        pct = float(search.get("deal_pct", defaults.get("deal_pct", 25)))
        log(f"[{name}] {len(ads)} anunțuri, {len(fresh)} noi, mediană {median and round(median)} lei")

        for ad in fresh:
            st["seen"].setdefault(name, []).append(ad["url"])
            if is_junk(ad, search, defaults):
                continue
            hist.append(ad["price"])
            if first_time and first_run_silent:
                continue  # prima rulare doar învață prețurile, nu spamează
            if not median:
                continue
            below = (median - ad["price"]) / median * 100
            if below < pct:
                continue
            ad["median"] = round(median)
            ai = ai_review(ad, search, cfg)
            if ai and ai.get("verdict") == "Evită":
                continue
            found += 1
            fmt = lambda n: f"{int(n):,}".replace(",", ".")
            msg = (f"🔥 {esc(search['name'])}\n{esc(ad['title'])}\n"
                   f"💰 {fmt(ad['price'])} lei · cu {below:.0f}% sub mediană ({fmt(median)} lei)\n"
                   + (f"📍 {esc(ad['location'])}\n" if ad["location"] else "")
                   + (f"🤖 {ai.get('verdict')} · revinzi ~{ai.get('revanzare')} lei · scor {ai.get('scor')} · {esc(ai.get('motiv', ''))}\n" if ai else "")
                   + ad["url"])
            telegram(msg)
        if first_time:
            st["seen"].setdefault(name, [])
        time.sleep(random.uniform(4, 8))  # pauză politicoasă între căutări
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=int, help="minute între scanări (pentru PC)")
    ap.add_argument("--test", action="store_true", help="trimite un mesaj de test pe Telegram")
    args = ap.parse_args()
    if args.test:
        telegram("✅ Radar Deal-uri e conectat. Vei primi aici ofertele sub prețul pieței.")
        return
    cfg = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    while True:
        st = load_state()
        if os.environ.get("TELEGRAM_TOKEN") and not st.get("welcomed"):
            telegram("✅ Radar Deals e conectat. Scanez o dată pe oră și îți trimit aici doar ofertele mult sub prețul pieței.")
            st["welcomed"] = bool(os.environ.get("TELEGRAM_CHAT_ID") or _chat_cache)
        n = scan_once(cfg, st)
        save_state(st)
        log(f"Gata: {n} deal-uri trimise.")
        if not args.loop:
            break
        time.sleep(max(10, args.loop) * 60 + random.uniform(0, 60))


if __name__ == "__main__":
    sys.exit(main())
