#!/usr/bin/env python3
"""
Radar Deals: scanează automat OLX (și Autovit) și trimite pe Telegram
doar anunțurile mult sub prețul pieței. Se controlează din Telegram (/ajutor).

  python scanner.py            # o scanare
  python scanner.py --loop 15  # pe PC: scanează la fiecare 15 minute
  python scanner.py --test     # mesaj de test pe Telegram
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import random
import re
import statistics
import sys
import time
import unicodedata
import urllib.robotparser
import zlib
from collections import Counter
from html import escape as html_escape
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

import requests
import yaml
from bs4 import BeautifulSoup

from radar import adcheck
from radar import ai
from radar import analyze as ranalyze
from radar import anabi
from radar import appsync
from radar import arbitrage
from radar import archive as rarchive
from radar import backup as rbackup
from radar import compare
from radar import crawler as rcrawl
from radar import dealster
from radar import dashboard as rdash
from radar import eu_auctions as reu
from radar import executari
from radar import fakes
from radar import capital
from radar import carcheck
from radar import catalog
from radar import deals as rdeals
from radar import details
from radar import discover
from radar import survey
from radar import friends
from radar import generation
from radar import geo
from radar import guard
from radar import identify as rident
from radar import imob
from radar import ledger
from radar import opportunity
from radar import reports
from radar import resale
from radar import landed
from radar import lab
from radar import laptop
from radar import learning
from radar import marketprice as mprice
from radar import moto
from radar import newsletter
from radar import pagecheck
from radar import repair
from radar import topics
from radar import vehicle
from radar import wide
from radar import profitshare
from radar import public_feeds as rfeeds
from radar import scade
from radar import scoring as rscoring
from radar import shopdb
from radar import unpir
from radar import variant
from radar import twoperformant as tp2
from radar.db import DB, encrypt, decrypt
from radar.models import ago, minutes_since, normalize, polish
from radar.sources import Health, by_host
from radar import quality as rquality

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"          # copie de lucru, ignorată de git; se salvează criptat pe ramura „data”
DATA_DIR.mkdir(exist_ok=True)
STATE_FILE = DATA_DIR / "state.json"
LEGACY_STATE = ROOT / "state.json"   # format vechi, în clar (migrat automat)
DB_FILE = DATA_DIR / "radar.db"
DATA_BRANCH = "data"
DBX = None   # conexiunea SQLite, deschisă în main()/daemon()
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
MAX_READ = 40                                # pagini de anunț citite înainte de trimitere, pe scanare
RULES = "2027-01-01.14"                      # se schimbă odată cu regulile de identificare sau de preț (vezi `again`)

HELP = """📘 RADAR DEALS – cum îl controlezi

Caut singur, la fiecare 20 de minute (OLX, Autovit, insolvență, magazine) și la 2 ore în licitațiile UE (Vavato/Troostwijk). Fiecare anunț primește un Deal Score (0–100) calculat din profitul net, ROI, încrederea în preț, cerere, reducere și stare. Primești doar ce trece toate filtrele din /setari.

🔍 CĂUTĂRI
/lista – ce caută acum
/cauta bicicleta cube – adaugă o căutare
/cauta iphone 15 max 2500 – cu preț maxim (lei)
/sterge 3 – șterge căutarea nr. 3

⚙️ SETĂRI
/setari – pragurile alertelor (profit, ROI, scor, încredere, transport)
/prag 30 – reducere minimă față de mediană (acum: {pct}%)
/zona pitesti 50 · /zona tara – zona (acum: {zona})
/pilot off|on – căutările automate
/pauza · /porneste – oprești sau pornești alertele

👥 PRIETENI
/invita – link pentru un prieten (aceleași oferte, fără acces la setări)
/prieteni – cine e în bot · /scoate 1 – îl scoți

📊 REZULTATE
/top – top 10 al zilei
/stats – precizie, alerte, profit estimat vs. realizat
/dashboard – raport complet (fișier HTML)
/surse – starea fiecărei surse
/surse_noi – site-urile găsite și verificate singur de bot, din care alegi
/salvate – ofertele marcate cu ⭐

📥 ANALIZĂ MANUALĂ
/import LINK – analizez un anunț OLX/Autovit
/import 2500 iPhone 14 Pro – orice produs (Facebook, Vinted, licitații)
/pret iphone 13 128gb – cele șapte prețuri, în câte zile pleacă și încotro merge prețul
/compar iphone 15 pro 128gb – cele mai bune oferte: nou, resigilat, folosit
/evolutie iphone 13 128gb – cum s-a mișcat prețul
/subevaluate – ce apare des sub piață · /oportunitati – idei noi, cu dovezi
/laborator – reguli noi de cumpărare, încercate pe hârtie
/anunt iPhone 14 Pro 128GB, ca nou, cutie – anunț OLX gata de copiat, cu preț
/anunt 3 – anunț pentru produsul nr. 3 din jurnal, cu profitul
/palet 5200 + lista de produse (sau fișier CSV cu legenda „/palet 5200”)
/aduc 300 eur germania iphone 14 128gb – cât te costă până la tine, cu TVA, vamă și transport
/trimit 1200 300 eur germania iphone 14 – invers: cumperi aici, vinzi acolo, cu toate costurile

📒 BANII TĂI
/cumparat 2500 iPhone 15 Pro · /cost 1 45 drum · /vandut 1 3100 · /pierdut 1
/profit – jurnalul, cu profitul net · /stoc – ce ai nevândut și cât merită acum
/capital 5000 – bani liberi, blocați, câștig real · /simulare 5000 – ce ar fi făcut banii tăi
/alege 5000 – pe ce oferte de acum să pui banii · /bilant – câștigul real pe categorii și surse

💡 ÎNVĂȚARE
/propuneri – schimbări de praguri pe care le aprobi sau nu · /decizii – istoricul lor

🔘 Sub fiecare alertă: 👍 Bun · 👎 Fals (cu motiv) · ⭐ Salvez · 🛒 Cumpărat · 🙈 Ignor

🛒 MAGAZINE
/magazine – magazinele 2Performant găsite automat (/magazine 3 on|off = postare în canal)
/site magazin.ro – urmăresc singur prețurile unui magazin (/site = listă, /site magazin.ro off)
/oferte – ultimele oferte din surse publice (zboruri, jocuri, gadgeturi, Amazon)
/feed LINK – feed adăugat manual
/status – ultima scanare"""


# ---------------- utilitare ----------------
def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def pub(name) -> str:
    """Numele unei căutări pentru jurnalul public al GitHub: ale tale („Tu: …”) nu se văd."""
    return "căutare proprie" if str(name).startswith("Tu: ") else str(name)


def why(e) -> str:
    """Felul erorii și mesajul ei, fără adrese: ele pot conține căutarea ta, un link privat sau tokenul botului."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    text = "" if isinstance(e, requests.RequestException) else re.sub(r"(?:https?://|/bot|url:)\S*(?:\s/\S*)?", "…", str(e))[:140]
    return " ".join(str(x) for x in (type(e).__name__, code, text) if x)


def slug(text):
    t = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def load_state():
    st = {}
    for f in (STATE_FILE, LEGACY_STATE):
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
            break
        except Exception:
            continue
    for k, v in {"seen": {}, "prices": {}, "custom": [], "settings": {}, "cursor": 0}.items():
        st.setdefault(k, v)
    return st


def save_state(st):
    for k in list(st["seen"]):
        st["seen"][k] = st["seen"][k][-1500:]
    for k, v in st["prices"].items():
        if isinstance(v, list):
            st["prices"][k] = v[-300:]
    tmp = STATE_FILE.with_suffix(".tmp")                # scriere întreagă sau deloc: o oprire la mijloc nu strică starea
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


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
            r = requests.get(base + "/robots.txt", headers={"User-Agent": UA}, timeout=20)
            if r.status_code in (401, 403, 429) or r.status_code >= 500:
                return False                 # nu ne lasă nici regulile să le citim, sau nu știm ce permite: nu citim acum, întrebăm din nou mai târziu
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])     # 404 = site fără reguli
        except Exception:
            return False
        _robots[base] = rp
    return _robots[base].can_fetch("*", url)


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
    return f"{round(n):,}".replace(",", ".")          # rotunjit, nu tăiat: 2.022,9 lei sunt 2.023


# ---------------- citirea paginilor ----------------
def olx_state(html):
    """{cale anunț: {state, desc, business}} din datele JSON ale paginii OLX. Gol dacă structura se schimbă: restul merge ca înainte."""
    m = re.search(r'window\.__PRERENDERED_STATE__\s*=\s*("(?:[^"\\]|\\.)*")', html)
    if not m:
        return {}
    try:
        ads = json.loads(json.loads(m.group(1)))["listing"]["listing"]["ads"]
    except (ValueError, KeyError, TypeError):
        return {}
    out = {}
    for a in ads if isinstance(ads, list) else []:
        k = re.search(r"-ID([A-Za-z0-9]+)\.html", str(a.get("url") or ""))
        if k:
            out[k.group(1)] = {"state": str(a.get("itemCondition") or ""), "desc": re.sub(r"<[^>]+>", " ", str(a.get("description") or ""))[:4000], "car": vehicle.olx_params(a), "moto": moto.olx_params(a), "price": (a.get("price") or {}).get("regularPrice") or {},
                               "params": {str(p.get("key")): p.get("value") for p in a.get("params") or [] if isinstance(p, dict)}, "days": details.account_days(a.get("user")), "born": str(a.get("createdTime") or ""),
                               "who": (a.get("user") or {}).get("id") if isinstance(a.get("user"), dict) else None, "firm": bool(a.get("isBusiness"))}
    many = Counter(x["who"] for x in out.values() if x["who"])
    for x in out.values():                                   # contul rămâne doar în memorie, cât numărăm; nu se salvează
        x["sk"] = details.seller_key(x["who"])
        x["many"] = many.get(x.pop("who"), 1)
    return out


def add_state(ads, html):
    """Pune pe fiecare anunț starea (nou / resigilat / folosit / defect), din titlu, din câmpul „Stare” și din descriere."""
    info = olx_state(html)
    for a in ads:
        k = re.search(r"-ID([A-Za-z0-9]+)\.html", a["url"])
        x = info.get(k.group(1)) if k else None
        if not x:
            continue
        hard, soft = adcheck.judge(x["desc"], a["title"])
        a.update(read=bool(x["desc"].strip()), warn=soft, acc_days=x["days"], born=x["born"], bat=adcheck.battery(x["desc"]), sk=x["sk"])
        if not x["moto"] and not x["car"]:
            a["facts"], a["clash"] = details.facts(a["title"], x["desc"], x["params"])
            a["copy"] = fakes.hints(a["title"], x["desc"]) + (2 if x["many"] >= 3 and not x["firm"] else 0)      # același cont, multe anunțuri odată
        if hard:
            a["bad"] = hard
        a["defect"] = repair.check(a["title"], x["desc"])
        if x["moto"]:
            a.update({k: v for k, v in x["moto"].items() if v is not None})
            if vehicle.WRECK.search(rident.norm_text(a["title"] + " . " + x["desc"][:1500])):
                a["bad"] = a.get("bad") or "avariată, defectă sau fără acte"
        if x["price"].get("currencyCode") == "RON" and isinstance(x["price"].get("value"), (int, float)) and x["price"]["value"] > 0:
            a["price"] = round(x["price"]["value"])        # prețul declarat în datele paginii bate textul de pe card
        if x.get("car") and not x["moto"]:
            a.update({k: v for k, v in x["car"].items() if v not in (None, "")})
            vehicle.enrich(a, x["desc"])
        t = rident.norm_text(a["title"])
        # magazinele au text standard („vindem noi, resigilate…”): contează doar o afirmație clară, la început, și un titlu care nu zice „nou”
        declared = "resigilat" if compare.RENEW_DESC.search(rident.norm_text(x["desc"][:350])) and not compare.NEW.search(t) else x["state"]
        a["state"] = "defect" if hard else compare.state_of(a["title"], declared)
    return ads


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
        title_el = card.find(["h4", "h6", "h3", "h2", "h1"]) or a
        title = title_el.get_text(" ", strip=True) or a.get_text(" ", strip=True)
        # titlul nu e preț: „Opel Astra 2015 EURO 6” nu costă 2.015 euro
        rest = " | ".join(s for s in card.stripped_strings if s not in title and title not in s)
        price = parse_price(rest, eur_rate) or (None if re.search(r"(19|20)\d\d\s*euro\b", title, re.I) else parse_price(text, eur_rate))
        if not price:
            continue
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
                        "km": vehicle.real_km(params.get("mileage"), yr), "fuel": str(params.get("fuel_type") or "").lower(),
                        "hp": params.get("engine_power"), "cc": params.get("engine_capacity"), "version": params.get("version"),
                        "mk": wide.family(params.get("make"), params.get("model")),
                        "gear": {"automatic": "automata", "manual": "manuala"}.get(str(params.get("gearbox") or "").lower(), ""),
                        "ind": (n.get("priceEvaluation") or {}).get("indicator") or "", "desc": n.get("shortDescription") or "", "promoted": bool(n.get("isPremiumTopAd"))})
    return [vehicle.enrich(a, a.pop("desc")) for a in out if a["url"]]


def get_listings(html, url, eur_rate):
    if site_of(url) == "autovit.ro":
        ads = parse_autovit(html, eur_rate)
        if ads:
            return ads
    ads = parse_listings(html, url, eur_rate)
    return add_state(ads, html) if site_of(url) == "olx.ro" else ads


def fetch(url):
    r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=12)
    r.raise_for_status()
    return r.text


def build_url(search, settings):
    if search.get("url"):
        return search["url"]
    if search.get("autovit"):
        path = search["autovit"].strip("/")
        return "https://www.autovit.ro/" + (path if path.startswith("motociclete") else "autoturisme/" + path)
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


_TOPICS = {"on": None}        # subiectele din chatul privat; se verifică o dată pe pornire
_REPLY = {"thread": None}     # răspunsul la o comandă rămâne în subiectul în care ai scris-o


def tg(method, **data):
    if method == "sendMessage" and _REPLY["thread"] and "message_thread_id" not in data and not str(data.get("chat_id", "")).startswith("-"):
        data["message_thread_id"] = _REPLY["thread"]
    return _tg(method, **data)


def _tg(method, **data):
    """Apel Telegram cu reîncercare: 3 încercări la erori de rețea, respectă „retry_after” la limitare (429)."""
    if not TOKEN:
        return {}
    for k in ("text", "caption"):
        if isinstance(data.get(k), str) and len(t := polish(data[k])) <= 4096:
            data[k] = t
    for attempt in range(3):
        try:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}", json=data, timeout=35).json()
        except (requests.ConnectionError, requests.Timeout) as e:
            if attempt == 2:
                log("Eroare Telegram (după 3 încercări):", why(e))
                return {}
            time.sleep(2 * (attempt + 1))
            continue
        except Exception as e:
            log("Eroare Telegram:", why(e))
            return {}
        if r.get("error_code") == 429 and attempt < 2:
            time.sleep(min(30, int(r.get("parameters", {}).get("retry_after", 5))))
            continue
        if not r.get("ok"):
            log(f"Telegram {method} a refuzat: {r.get('error_code')} {r.get('description')}")
        return r
    return {}




def topic_id(st, key, friend=None):
    """Numărul subiectului din chatul privat; None când subiectele sunt oprite, iar mesajul merge ca înainte."""
    if _TOPICS["on"] is None:
        _TOPICS["on"] = bool((tg("getMe").get("result") or {}).get("has_topics_enabled"))
    chat = friend or os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")
    if not _TOPICS["on"] or not chat or key not in topics.TOPICS:
        return None
    ids = (st["friends"][friend] if friend else st).setdefault("topics", {})
    if key not in ids:
        name, color = topics.TOPICS[key]
        r = tg("createForumTopic", chat_id=chat, name=name, icon_color=color)
        if not r.get("ok"):
            return None
        ids[key] = r["result"]["message_thread_id"]
    return ids[key]


def pieces(text, n=3900) -> list:
    """Un mesaj prea lung pentru Telegram (4.096 de semne), împărțit între paragrafe, apoi între rânduri. Înainte se tăia și nu se vedea."""
    out = []
    while len(text) > n:
        cut = next((i for i in (text.rfind("\n\n", 0, n), text.rfind("\n", 0, n)) if i > n // 3), n)
        out.append(text[:cut].rstrip())
        text = text[cut:].lstrip("\n")
    return out + [text] if text else out


def send(st, text, buttons=None, html=False, topic="rezumat", preview=""):
    chat = os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")
    if not TOKEN or not chat:
        log("(Telegram nesetat) " + text.replace("\n", " | "))
        return
    if not html and len(text) > 4000:
        *first, text = pieces(text)
        for part in first:
            send(st, part, topic=topic)
    data = {"chat_id": chat, "text": text[:4000], "disable_web_page_preview": False}
    if html:        # nu tăiem textul: s-ar putea rupe un tag, iar Telegram ar refuza mesajul
        data.update(text=text, parse_mode="HTML", disable_web_page_preview=True)
    if preview:
        data.pop("disable_web_page_preview")
        data["link_preview_options"] = {"url": preview, "prefer_small_media": True}
    if not 8 <= ro_hour() <= 22:
        data["disable_notification"] = True            # noaptea alerta ajunge fără sunet
    share = topic not in friends.SKIP_TOPICS and bool(friends.all_of(st))
    gid = friends.new_take(st) if share and (buttons or preview) else ""      # doar la mesajele cu un singur produs
    take = st["takes"][gid] if gid else {}
    rows = list((buttons or {}).get("inline_keyboard") or [])
    if gid:
        rows = [friends.button(gid, take, str(chat))] + rows
    if rows:
        data["reply_markup"] = {"inline_keyboard": rows}
    r = _send_topic(st, topic, data)
    if not r.get("ok"):
        if gid:
            st["takes"].pop(gid, None)
        return False
    if share:
        if gid:
            take["msgs"].append([str(chat), (r.get("result") or {}).get("message_id"), rows[1:]])
        try:
            _send_friends(st, topic, data, gid, take)
        except Exception as e:                         # alerta ta a plecat deja: o problemă la un prieten nu o repetă
            log("Prieteni: eroare la trimitere", type(e).__name__)
    return True


def _send_topic(st, topic, data, friend=None):
    if (th := topic_id(st, topic, friend)) is not None:
        r = tg("sendMessage", **data, message_thread_id=th)
        if r.get("ok") or not re.search(r"thread|topic", str(r.get("description") or ""), re.I):
            return r
        (st["friends"][friend] if friend else st)["topics"].pop(topic, None)      # subiectul a fost șters: îl refacem o dată
        if (th := topic_id(st, topic, friend)) is not None:
            data = {**data, "message_thread_id": th}
    return tg("sendMessage", **data)


def _send_friends(st, topic, data, gid, take):
    """Aceeași alertă la prietenii invitați, fără butoanele care schimbă setările proprietarului."""
    for chat, f in list(friends.all_of(st).items()):
        d = {k: v for k, v in data.items() if k != "reply_markup"} | {"chat_id": chat}
        if gid:
            d["reply_markup"] = {"inline_keyboard": [friends.button(gid, take, chat)]}
        r = _send_topic(st, topic, d, chat)
        if r.get("ok") and gid:
            take["msgs"].append([chat, (r.get("result") or {}).get("message_id"), []])
        elif r.get("error_code") == 403:               # a blocat botul sau și-a șters contul
            friends.remove(st, chat)
            tell(os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner"), f"👋 {f['name']} a oprit botul, așa că l-am scos din listă.")


def tell(chat, text, **k):
    """Mesaj simplu către cineva anume, niciodată în subiectul altei conversații."""
    old, _REPLY["thread"] = _REPLY["thread"], None
    try:
        return tg("sendMessage", chat_id=chat, text=text, **k)
    finally:
        _REPLY["thread"] = old


def shop_send(st, text, *a, **k):
    return send(st, text, *a, **{"topic": "magazine", **k})


def auction_send(st, text, *a, **k):
    return send(st, text, *a, **{"topic": "licitatii", **k})


def send_deal(st, text, meta):
    """Alertă de anunț: varianta scurtă, în subiectul ei. Dacă nu se poate scurta, pleacă textul întreg."""
    where = topics.of(meta.get("n", ""), meta.get("t", ""))
    short = topics.card(text, meta)
    if short:
        r = send(st, short, deal_buttons(st, meta), html=True, topic=where, preview=meta.get("u", ""))
        if r is not False:
            return r
    return send(st, text, deal_buttons(st, meta), topic=where)


def welcome_topics(st):
    """O singură dată: face toate subiectele și explică pe scurt."""
    if st.get("topics_intro") or topic_id(st, "rezumat") is None:
        return
    for k in topics.TOPICS:
        topic_id(st, k)
    st["topics_intro"] = True
    send(st, "🗂 <b>De acum ofertele vin pe categorii</b>\n\n" + "\n".join(n for n, _ in topics.TOPICS.values()) + "\n\n🟢 Bună: calculul e sigur.\n🟡 De verificat: am mai puține anunțuri de comparat.\n\n"
         "Alertele sunt scurte. Apasă pe „Cum am calculat” ca să vezi detaliile.\nPoți opri sunetul la orice categorie: ții apăsat pe ea și alegi Mute. Între 23 și 8 alertele vin fără sunet.", html=True)


def send_document(chat, filename, content: bytes, caption=""):
    if not TOKEN or not chat:
        return {}
    try:
        return requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument", timeout=60,
                             data={"chat_id": chat, "caption": caption[:1000], **({"message_thread_id": _REPLY["thread"]} if _REPLY["thread"] else {})},
                             files={"document": (filename, content, "text/html")}).json()
    except Exception as e:
        log("Eroare Telegram document:", why(e))
        return {}


def update_eur_rate(st):
    """Cursul EUR de la BNR, o dată pe zi (audit L3). La eroare rămâne cel din config."""
    if st.get("eur_rate", {}).get("day") == today():
        return
    for name, url, rx in (("BNR", "https://curs.bnr.ro/nbrfxrates.xml", r'currency="EUR">([\d.]+)<'), ("BCE", "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", r"'RON' rate='([\d.]+)'")):
        try:
            m = re.search(rx, requests.get(url, headers={"User-Agent": UA}, timeout=20).text)
        except requests.RequestException as e:
            log(f"Cursul {name} nu e disponibil:", type(e).__name__)
            continue
        if m and 4 < float(m.group(1)) < 7:
            st["eur_rate"] = {"day": today(), "value": float(m.group(1))}
            log(f"Curs {name}: 1 EUR = {m.group(1)} lei")
            return
        log(f"Cursul {name}: pagina nu mai are formatul știut")          # înainte tăcea, iar botul lucra luni întregi cu 5,00


def eff_cfg(cfg, st):
    """Configul efectiv: config.yaml + setările schimbate din Telegram cu /setari + cursul BNR."""
    us = st.get("settings", {})
    sc = dict(cfg.get("scor") or {})
    own = dict(us.get("praguri", {}))
    if us.get("scor_versiune", 1) != rscoring.merge(sc)["versiune"]:
        own.pop("scor_min", None)                 # un prag pus pe scorul vechi nu înseamnă același lucru pe cel nou; rămâne salvat, dar nu se aplică
    sc["praguri"] = {**(sc.get("praguri") or {}), **own}
    pr = {**(cfg.get("profit") or {}), **us.get("profit", {})}
    out = {**cfg, "scor": sc, "profit": pr, "reguli": {**(cfg.get("reguli") or {}), **us.get("reguli", {})}}
    if st.get("eur_rate", {}).get("value"):
        out["defaults"] = {**cfg.get("defaults", {}), "eur_to_lei": st["eur_rate"]["value"]}
    DBX_EUR["v"] = float((out.get("defaults") or {}).get("eur_to_lei") or DBX_EUR["v"])      # înainte se punea abia la executări, deci primele pagini în euro se citeau cu 5,10
    return out


WELCOME = """👋 Bun venit pe Oferte Radar România!

Aici primești cele mai bune oferte și reduceri reale din România: electronice, scule, casă, sport, auto și bunuri din licitații.

🔎 Un sistem automat verifică non-stop prețurile și păstrează doar reducerile adevărate, nu „reduceri” umflate.
🏛 Postăm și licitații din insolvență, unde bunurile pornesc des sub prețul pieței.
🔔 Activează notificările ca să prinzi ofertele înainte să dispară."""


# etichetele țin loc de categorii în canal: apeși pe una și vezi doar postările ei
CH_TAGS = {"licitatii": "#licitatii #insolventa", "magazine": "#reduceri", "promo": "#promotii", "reduceri": "#reduceri", "feed": "#reduceri", "dealster": "#reduceri #comunitate"}


def channel_intro(st):
    """Mesajul fixat: ce găsești în canal și etichetele. O singură dată."""
    ch = st.get("channel") or {}
    if not TOKEN or not ch.get("id") or st.get("ch_intro") == 2:
        return
    r = tg("sendMessage", chat_id=ch["id"], parse_mode="HTML", link_preview_options={"is_disabled": True}, text=(
        "📡 <b>Radar Oferte &amp; Licitații</b>\n\nAdun automat, într-un singur loc:\n\n🛒 #reduceri – prețuri scăzute din magazine, comparate unde se poate\n🏷 #promotii – campanii active\n🏛 #licitatii – bunuri din insolvență\n"
        "⚖️ #executari – licitații ale executorilor judecătorești\n🚗 #auto · 🏠 #imobiliare · 🚜 #utilaje\n\nApasă pe o etichetă ca să vezi doar acea categorie.\n\n"
        "Verifică prețul și condițiile la sursă înainte să cumperi sau să participi. Postările cu #publicitate conțin linkuri de afiliat."))
    if r.get("ok"):
        st["ch_intro"] = 2
        tg("pinChatMessage", chat_id=ch["id"], message_id=r["result"]["message_id"], disable_notification=True)


def post_channel(st, text, daily_limit=None, kind="licitatii", ref="", html=False, image="", tags=""):
    """Publică în canalul public, dacă botul e admin.
    Limita zilnică se consumă doar la o postare REUȘITĂ, postările sunt răspândite între 08 și 22 (ora României),
    la cel puțin `min_gap` minute pe tip, și fiecare încercare se înregistrează (audit M1, M2)."""
    ch = st.get("channel") or {}
    if not TOKEN or not ch.get("id"):
        return False
    hour_ro = (time.gmtime().tm_hour + 2) % 24
    if not 8 <= hour_ro < 22:
        return False
    last = st.setdefault("ch_last", {})
    if time.time() - last.get(kind, 0) < int(st.get("settings", {}).get("canal_pauza_min", 90)) * 60:
        return False
    d = today()
    if st.get("ch_day") != d:
        st["ch_day"], st["ch_count"], st["ch_counts"] = d, 0, {}
    cnt = st.setdefault("ch_counts", {})
    if daily_limit is not None and cnt.get(kind, 0) >= daily_limit:
        return False
    if ref and DBX and kind in ("feed", "reduceri", "magazine", "dealster", "licitatii") and DBX.c.execute(
            "SELECT 1 FROM channel_posts WHERE ok=1 AND ref=? AND ts>=?", (ref, int(time.time()) - 14 * 86400)).fetchone():
        return False                                   # același link a mai fost în canal
    text = text.rstrip() + ("  " if text.rstrip().split("\n")[-1].startswith("#") else "\n\n") + (tags or CH_TAGS.get(kind, ""))
    if html:
        prev = {"url": image, "prefer_large_media": True, "show_above_text": True} if image else {"is_disabled": True}
        r = tg("sendMessage", chat_id=ch["id"], text=text, parse_mode="HTML", link_preview_options=prev)
    else:
        r = tg("sendMessage", chat_id=ch["id"], text=text[:4000], disable_web_page_preview=False)
    ok = bool(r.get("ok"))
    if DBX:
        DBX.log_channel(kind, ok, ref, "" if ok else str(r.get("description") or "fără răspuns"))
    if ok:
        cnt[kind] = cnt.get(kind, 0) + 1
        st["ch_count"] = sum(cnt.values())
        last[kind] = time.time()
        log(f"Canal: postare {kind} publicată ({cnt[kind]}/{daily_limit or '∞'} azi)")
    else:
        log(f"Canal: postare {kind} eșuată: {r.get('description') or 'fără răspuns'}")
    return ok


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
    ok = post_channel(st, ref=a["url"], text=f"🏛 Licitație din insolvență\n\n{a['title']}\n💰 Preț de pornire: {fmt(a['price'])} lei\n\n"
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
                    if len(title) < 4:                       # linkul e pe poză: numele e în altă ancoră sau în textul alternativ
                        names = [h.get_text(" ", strip=True) for h in node.find_all(["h2", "h3", "h4", "a"])] + [im.get("alt") or "" for im in node.find_all("img")]
                        title = next((n.strip() for n in names if len(n.strip()) >= 4 and not SHOP_PRICE.search(n)), "")
                    seen.add(url)
                    out.append({"url": url, "title": title[:150], "old": old, "price": new,
                                "disc": round((1 - new / old) * 100)})
                break
    return out


FEEDS_FILE = DATA_DIR / "feeds_state.json"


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
            log("Feed indisponibil:", why(e))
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
                        daily_limit=int(cfg.get("defaults", {}).get("canal_feed_pe_zi", 8)), kind="feed", ref=link):
            st.setdefault("ch_posted", []).append(link)


# ---------------- surse automate: 2Performant, crawler, RSS ----------------
_TP = {"cli": None}


def tp_client():
    email, pwd = os.environ.get("TWOP_EMAIL"), os.environ.get("TWOP_PASSWORD")
    if not email or not pwd:
        return None
    if _TP["cli"] is None:
        _TP["cli"] = tp2.Client(email, pwd)
    return _TP["cli"]


def shop_key(x):
    """Cheie stabilă: codul produsului din magazin (prid). unique_code diferă de la o listă la alta pentru același produs."""
    return f"tp:{x['_prog']}:" + (f"p{x['prid']}" if x.get("prid") else str(x.get("unique_code") or x.get("id")))


def declared_offer(x, prog, price, old, cond, link, min_drop=25):
    """Reducere afișată de magazin (preț vechi în listă). Nu e confirmată de istoricul nostru, deci se spune așa și rămâne în privat."""
    if not old or price < 60 or not 0 < price < old or old - price < 40:
        return None
    drop = round((1 - price / old) * 100)
    if not min_drop <= drop <= 75 or any("epuizat" in str(v).lower() for k, v in x.items() if k.startswith("custom_field")):
        return None
    if prog.get("cat") and prog["cat"] not in tp2.PROFILE or mprice.SKIP.search(rident.norm_text(str(x["title"]))):
        return None
    seen = DBX.c.execute("SELECT hist FROM shop_products WHERE pid=?", (shop_key(x) + ("" if cond == "nou" else ":r"),)).fetchone() if DBX else None
    before = [p for _, p in json.loads(seen["hist"])[:-1]] if seen else []
    if before and price >= min(before):
        return None                                   # l-am văzut deja la prețul ăsta: „reducerea” nu e nouă
    # întâi produse pe care le putem compara (cod de producător), apoi reducerea și banii economisiți
    score = drop + min(40, (old - price) / 25) + (40 if mprice.checkable(str(x["title"])) else 0) + (10 if cond == "resigilat" else 0)
    return {"pid": shop_key(x), "t": str(x["title"])[:110], "f": str(x["title"])[:240], "p": round(price, 2), "o": round(old, 2), "d": drop, "s": prog["name"], "u": link, "c": cond,
            "k": round(score), "ts": int(time.time()), "pub": bool(prog.get("public")), "img": first_image(x)}


def local_offers(title, price, shop, ean=""):
    """Același produs în celelalte magazine 2Performant, văzut în ultimele 3 zile."""
    if not DBX:
        return []
    idt, code = rident.identify(title), mprice.code_of(title)
    rows = shopdb.find(DBX, idt, ean, exclude="") if ean or idt.identifiable else []
    if code:
        rows += [{"title": r["title"], "price": r["price"], "shop": r["shop"], "state": r["state"] or "nou", "url": r["link"]} for r in DBX.c.execute(
            "SELECT * FROM shop_products WHERE last_day>=? AND REPLACE(title,'-','') LIKE ? LIMIT 50", (shopdb.day() - 3, f"%{code}%"))]
    me = mprice.shop_name(shop)
    return [r for r in rows if mprice.shop_name(r["shop"]) != me and 0.4 * price <= r["price"] <= 8 * price and mprice.same(title, r["title"])]


def market_check(st, title, price, shop, state="nou", ean="", web=True):
    """Verdictul față de piață: „bun” (clar sub toți ceilalți), „slab” (altcineva are la fel sau mai ieftin), „necunoscut”."""
    offers = local_offers(title, price, shop, ean)
    v = mprice.judge(price, state, offers)
    key = os.environ.get("BRAVE_KEY")
    if v["v"] == "slab" or not (web and key and mprice.checkable(title)):
        return v
    q = st.setdefault("web_q", {})
    if q.get("d") != today():
        q.clear()
        q["d"] = today()
    if q.get("n", 0) >= WEB_CHECKS or q.get("err", 0) >= 3:        # 30 pe zi = sub pragul gratuit de 1.000 pe lună
        return v
    q["n"] = q.get("n", 0) + 1
    try:
        found = mprice.web_offers(mprice.search(key, title), title, price, shop)
    except Exception as e:
        q["err"] = q.get("err", 0) + 1
        log("Preț piață: eroare", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))
        return v
    q["ok"] = q.get("ok", 0) + bool(found)
    return mprice.judge(price, state, offers + found)


def judged(st, x, web=True):
    """Verdictul se calculează o dată pe zi pentru fiecare ofertă din listă."""
    m = x.get("mk") or {}
    if m.get("v") in ("bun", "slab") or m.get("web") and time.time() - m["ts"] < 86400:
        return m
    x["mk"] = m = {**market_check(st, x.get("f") or x["t"], x["p"], x["s"], x["c"], web=web), "web": bool(web and os.environ.get("BRAVE_KEY"))}
    return m


def market_line(m, state="nou"):
    from html import escape
    kind = "nou" if m["basis"] == "nou" else "resigilat"
    return (f"✅ {m['save']}% sub cel mai mic preț {'pentru produsul nou ' if state == 'resigilat' and kind == 'nou' else ''}găsit în alt magazin: "
            f"{fmt(m['ref'])} lei la <a href=\"{escape(m['url'])}\">{escape(m['shop'])}</a>")


# ce te interesează întâi; numele grupei ține un singur produs din fiecare fel în mesaj
KINDS = [("scule", r"bormasin\w*|masina de (?:gaurit|insurubat)|rotopercutor\w*|polizor\w*|flex|drujb\w*|fierastrau\w*|ciocan\w*|nivela\w*|compresor\w*|surubelnit\w*|pistol\w*|slefuitor\w*|motocoas\w*|motofierastrau\w*|trusa\w*"),
         ("sudura", r"sudur\w*"), ("generator", r"generator\w*|motopomp\w*"), ("monitor", r"monitor\w*"), ("laptop", r"laptop\w*|notebook\w*|macbook\w*"),
         ("telefon", r"telefon\w*|smartphone\w*|iphone"), ("tableta", r"tablet\w*|ipad"), ("televizor", r"televizor\w*"), ("consola", r"consol\w*|playstation|xbox|nintendo"),
         ("bicicleta", r"biciclet\w*|trotinet\w*"), ("atv", r"atv\w*|motocicl\w*"), ("ceas", r"smartwatch\w*|ceas\w*"), ("audio", r"casti|boxa\w*|soundbar\w*")]
KINDS = [(n, re.compile(rf"\b(?:{rx})\b")) for n, rx in KINDS]
OFFICE = re.compile(r"\b(server\w*|epyc|xeon|multifunctional\w*|imprimant\w*|copiator\w*|touchscreen)\b")


def kind_of(title):
    """(grupa, cât de mult te interesează: 2 da, 1 poate, 0 birotică și servere)."""
    t = rident.norm_text(title)
    if OFFICE.search(t):
        return "birou", 0
    own = re.split(r"\b(?:pentru|compatibil\w*|dedicat\w*)\b", t)[0]        # „etrier pentru trotineta” e piesă, nu trotinetă
    hits = [(m.start(), n) for n, rx in KINDS if (m := rx.search(own))]
    if hits:
        return min(hits)[1], 2                       # primul cuvânt din titlu spune ce este produsul
    return next((w for w in t.split() if len(w) > 3 and w.isalpha()), "altele"), 1


def show_declared(st, per_shop=1, top=4, gap=15 * 60, unsure=3, per_kind=2):
    """Cele mai bune reduceri, judecate față de alte magazine. Cele fără termen de comparație stau separat, puține și fără laudă."""
    from html import escape
    now = time.time()
    # {produs: [când, prețul]}; se arată din nou în 7 zile doar dacă s-a ieftinit cu încă 5%
    seen = {k: v if isinstance(v, list) else [v, 0] for k, v in st.get("decl_seen", {}).items()}
    seen = st["decl_seen"] = {k: v for k, v in seen.items() if now - v[0] < 7 * 86400}
    shown_already = lambda x: x["pid"] in seen and x["p"] > 0.95 * seen[x["pid"]][1]
    best, old = {}, {x["pid"]: x["mk"] for x in st.get("decl_pool", []) if x.get("mk")}
    for x in st.get("decl_pool", []):
        if now - x["ts"] < 86400 and not pagecheck.closed(st.setdefault("pg_closed", {}), x["u"]):
            if not x.get("mk") and x["pid"] in old and best.get(x["pid"], {}).get("p") == x["p"]:
                x["mk"] = old[x["pid"]]
            best[x["pid"]] = x
    keep, per = [], {}
    for x in sorted(best.values(), key=lambda x: -x["k"]):         # cel mult 60 nearătate de magazin, ca toate să aibă loc
        per[x["s"]] = per.get(x["s"], 0) + (not shown_already(x))
        fam = (x["s"], kind_of(x["t"])[0])
        per[fam] = per.get(fam, 0) + (not shown_already(x))
        if per[x["s"]] <= 60 and per[fam] <= 10:                   # 30 de camere de marșarier la fel nu ocupă toată lista
            keep.append(x)
    st["decl_pool"] = keep[:900]
    pool = [x for x in keep if not shown_already(x)]
    last = set(st.get("decl_kinds", []))                           # ce a fost în mesajul trecut trece mai la urmă
    pool.sort(key=lambda x: (-kind_of(x["t"])[1], kind_of(x["t"])[0] in last, -x["k"]))
    if st["settings"].get("pauza") or not 8 <= ro_hour() <= 21 or now - st.get("decl_at", 0) < gap or len(pool) < 4:
        return 0
    good, open_, shops, names, kinds, tried = [], [], {}, set(), {}, 0
    for x in pool:
        n = " ".join(rident.norm_text(x["t"]).split()[:5])      # aceeași serie de produse: una singură în mesaj
        kind, liked = kind_of(x["t"])
        if shops.get(x["s"], 0) >= per_shop or kinds.get(kind, 0) >= (per_kind if liked == 2 else 1) or n in names or len(good) >= top or tried >= 14:
            continue
        known = mprice.checkable(x.get("f") or x["t"])
        if not known and len(open_) >= unsure:
            continue
        tried += known
        m = judged(st, x)
        if m["v"] == "slab":
            seen[x["pid"]] = [now, x["p"]]
            continue
        if m["v"] == "necunoscut" and len(open_) >= unsure:
            continue
        if not page_ok(st, x["u"], x["p"]):
            continue
        kinds[kind] = kinds.get(kind, 0) + 1
        shops[x["s"]] = shops.get(x["s"], 0) + 1
        names.add(n)
        (good if m["v"] == "bun" else open_).append(x)
    if not good and not open_:
        return 0
    box = lambda x: " · 📦 resigilat" if x["c"] == "resigilat" else ""
    link = lambda x: f"<a href=\"{escape(x['u'])}\">{escape(x['t'])}</a>\n🏬 {escape(mprice.shop_name(x['s']))}"
    parts = []
    if good:
        parts.append("🛍 <b>Sub prețul din alte magazine</b>\n\n" + "\n\n".join(
            f"<b>{fmt(x['p'])} lei</b>{box(x)}\n{link(x)}\n{market_line(x['mk'], x['c'])}" for x in sorted(good, key=lambda x: -x["mk"]["save"])))
    if open_:
        parts.append("❔ <b>Reduceri anunțate de magazin</b>\nPrețul e cel de pe pagină, dar n-am găsit produsul în altă parte ca să știu dacă e ieftin. Compară înainte să cumperi.\n\n" + "\n\n".join(
            f"<b>{fmt(x['p'])} lei</b>{box(x)} · preț vechi după magazin: {fmt(x['o'])}\n{link(x)}\n🔎 <a href=\"{escape(mprice.google_link(x.get('f') or x['t']))}\">Vezi prețurile pe Google</a>" for x in open_))
    if shop_send(st, "\n\n".join(parts), html=True) is False:
        return 0                                                   # netrimis: rămân în așteptare pentru scanarea următoare
    st["decl_at"], st["decl_kinds"] = int(now), list(kinds)
    seen.update({x["pid"]: [now, x["p"]] for x in good + open_})
    return len(good) + len(open_)


def channel_card(title, price, old, disc, shop, link, cond="nou", paid=True, market=None):
    """Postare scurtă pentru canal: linkul stă pe text, nu întins pe zece rânduri."""
    from html import escape
    shop = mprice.shop_name(shop)
    if market:
        return (f"🔥 {escape(title)}" + ("\n📦 Produs resigilat" if cond == "resigilat" else "") + f"\n\n💰 <b>{price:.2f} lei</b>\n{market_line(market, cond)}"
                + f"\n🏬 {escape(shop)}\n\n👉 <a href=\"{escape(link)}\">Vezi oferta</a>" + ("\n\n#publicitate – link de afiliat" if paid else ""))
    return (f"🔥 <b>-{disc}%</b> · {escape(title)}" + ("\n📦 Produs resigilat" if cond == "resigilat" else "")
            + f"\n\n💰 <b>{price:.2f} lei</b> (preț vechi afișat de magazin: {old:.2f} lei)\n🏬 {escape(shop)}\n\n👉 <a href=\"{escape(link)}\">Vezi oferta</a>"
            + ("\n\n#publicitate – link de afiliat" if paid else ""))


WEB_CHECKS = 30


def post_declared(cfg, st):
    """O reducere pe postare, prin rotație între magazine. În canal ajung doar cele confirmate ca ieftine față de alte magazine."""
    seen, turn, now = st.setdefault("decl_ch", {}), st.setdefault("decl_turn", {}), time.time()
    for k in [k for k, t in seen.items() if now - t > 14 * 86400]:
        seen.pop(k)
    pool = [x for x in st.get("decl_pool", []) if x.get("pub") and x["pid"] not in seen and now - x["ts"] < 86400]
    if now - st.get("ch_last", {}).get("reduceri", 0) < int(st.get("settings", {}).get("canal_pauza_min", 90)) * 60:
        return 0                                             # nu consumăm verificări cât timp oricum nu putem posta
    pool = [x for x in pool if mprice.checkable(x.get("f") or x["t"]) and (x.get("mk") or {}).get("v") != "slab"]
    pool.sort(key=lambda x: ((x.get("mk") or {}).get("v") != "bun", bool((x.get("mk") or {}).get("web")), turn.get(x["s"], 0), -x["k"]))
    for x in pool[:4]:
        if judged(st, x)["v"] != "bun" or not page_ok(st, x["u"], x["p"]):
            continue
        if post_channel(st, channel_card(x["t"], x["p"], x["o"], x["d"], x["s"], x["u"], x["c"], market=x["mk"]), kind="reduceri", ref=x["u"], html=True, image=x.get("img", ""),
                        daily_limit=int(cfg.get("defaults", {}).get("canal_reduceri_pe_zi", 9))):
            seen[x["pid"]] = turn[x["s"]] = now
            return 1
        return 0
    return 0


def first_image(x):
    v = x.get("structured_image_urls") or x.get("image_urls") or ""
    m = re.search(r"https?://[^\s'\",\]]+", v[0] if isinstance(v, list) and v else str(v))
    return m.group(0) if m else ""


def shop_state(x):
    """Starea unui produs din feed: titlul sau numele listei („Produse resigilate”)."""
    return "resigilat" if compare.RENEW.search(rident.norm_text(f"{x.get('title')} {x.get('_feed') or ''}")) else "nou"


def cheaper_elsewhere(d):
    """Același produs, aceeași stare, mai ieftin în alt magazin: atunci reducerea nu e cea mai bună ofertă."""
    if not DBX:
        return None
    idt = rident.identify(d["title"])
    if not d.get("ean") and not idt.identifiable:
        return None
    o = [x for x in shopdb.find(DBX, idt, d.get("ean", ""), exclude=d["pid"]) if x["state"] == d.get("state", "nou") and 0.4 * d["price"] <= x["price"] < d["price"]]
    return o[0] if o else None


def queue_drop(st, d, public):
    """Scădere confirmată de istoric. Peste 70% e probabil o greșeală de preț: doar în privat, niciodată în canal."""
    m = market_check(st, d["title"], d["price"], d["shop"], d.get("state", "nou"), d.get("ean", "")) if d["price"] >= 60 else {"v": "necunoscut"}
    better = {"price": m["ref"], "shop": m["shop"]} if m["v"] == "slab" and m["ref"] <= d["price"] else cheaper_elsewhere(d)
    d = {**d, "public": bool(public and d["drop"] <= 70 and not better), "ts": int(time.time())}
    if better:
        d["better"] = f"{better['price']:.2f} lei la {better['shop']}"
    q = [x for x in st.setdefault("shop_drops", []) if x["pid"] != d["pid"] and time.time() - x["ts"] < 2 * 86400]
    st["shop_drops"] = sorted(q + [d], key=lambda x: -x["drop"])[:100]


def scan_2performant(cfg, st):
    cli, health = tp_client(), Health(st)
    if not cli or not DBX or not health.allowed("2performant"):
        return 0
    state = st.setdefault("tp", {})
    try:
        rows, new, gone = tp2.sync(cli, state, budget=int(cfg.get("defaults", {}).get("tp_pagini_pe_scanare", 45)))
    except tp2.AuthError as e:
        health.failure("2performant", e)
        if st.get("tp_auth_day") != today():
            st["tp_auth_day"] = today()
            send(st, "⚠️ 2Performant: nu pot intra în cont. Verifică secretele TWOP_EMAIL și TWOP_PASSWORD din GitHub.")
        return 0
    except Exception as e:
        code = getattr(getattr(e, "response", None), "status_code", "")     # doar codul: adresa sau corpul pot conține date de cont
        health.failure("2performant", f"{type(e).__name__} {code}")
        log("2Performant: eroare", type(e).__name__, code)
        return 0
    health.success("2performant", len(rows))
    if new or gone:
        send(st, "🏬 2Performant\n" + "".join(f"➕ {p['name']}" + ("" if p["public"] else " – regulile lui nu acceptă clar Telegram: îl urmăresc doar pentru tine") + "\n" for p in new[:30])
             + "".join(f"➖ {n}\n" for n in gone[:30]) + "Urmăresc prețurile lor automat.")
    eur, drop_min = float(cfg["defaults"].get("eur_to_lei", 5.0)), int(cfg["defaults"].get("feed_scadere_min", 20))
    for x in rows:
        prog = state["programs"].get(x["_prog"])
        price = rcrawl._num(x.get("price"))
        if not prog or not price or not x.get("title") or not str(x.get("url") or "").startswith("http") or prog["cur"] not in ("RON", "EUR"):
            continue
        price *= eur if prog["cur"] == "EUR" else 1
        link = tp2.quicklink(x["url"], state.get("aff") or cfg.get("afiliere", {}).get("cod", ""), prog["unique"])
        cond = shop_state(x)
        d = None if x.get("_explore") else shopdb.record(DBX, shop_key(x) + ("" if cond == "nou" else ":r"), prog["name"], str(x["title"]), link,
                          round(price, 2), str(x.get("gtin") or "").strip(), min_drop=drop_min, state=cond)
        if d:
            queue_drop(st, d, prog["public"])
        old = rcrawl._num(x.get("old_price")) if x.get("old_price") not in (None, "", "None") else None
        o = declared_offer(x, prog, price, old * (eur if prog["cur"] == "EUR" else 1) if old else None, cond, link)
        if o and not d:
            st.setdefault("decl_pool", []).append(o)
    shown = show_declared(st)
    post_declared(cfg, st)
    if new or not st.get("tp_promo_at") or time.time() - st["tp_promo_at"] > 12 * 3600:
        try:
            show_promotions(cfg, st, cli, state)
        except Exception as e:
            log("2Performant promoții: eroare", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))
        st["tp_promo_at"] = int(time.time())
    shop_resale(cfg, st, rows, state)
    log(f"Reduceri afișate de magazine: {len(st.get('decl_pool', []))} în așteptare, {shown} trimise; verificări web azi {st.get('web_q', {}).get('n', 0)}, cu rezultat {st.get('web_q', {}).get('ok', 0)}" + ("" if os.environ.get("BRAVE_KEY") else " (fără cheie)"))
    log(f"2Performant: {len(state['programs'])} magazine, {len(state.get('feeds', []))} feed-uri, {len(rows)} produse citite ({sum(1 for x in rows if x.get('_explore'))} noi, dincolo de cele urmărite zilnic) din {len({x['_prog'] for x in rows})} magazine"
        + (f"; feed-uri cu erori: {state['errors']}" if state.get("errors") else ""))
    return len(rows)


def show_promotions(cfg, st, cli, state):
    """Campaniile curente ale magazinelor aprobate; fiecare o singură dată. Nu depind de istoricul de 7 zile."""
    seen, d, new = st.setdefault("promo_seen", []), today(), []
    for p in cli.promotions():
        prog = state["programs"].get(p["prog"])
        if p["id"] in seen or not prog or not p["url"].startswith("http") or (p["to"] and p["to"] < d) or (p["from"] and p["from"] > d):
            continue
        seen.append(p["id"])
        new.append((p, prog, tp2.quicklink(p["url"], state.get("aff", ""), prog["unique"])))
    st["promo_seen"] = seen[-500:]
    log(f"2Performant: {len(new)} promoții noi")
    if new and not st["settings"].get("pauza"):
        from html import escape
        shop_send(st, "🏷 <b>Promoții active la magazinele tale</b>\n" + "\n".join(
            f"• <a href=\"{escape(p['url'])}\">{escape(p['name'])}</a> – {escape(prog['name'])}" + (f", până la {p['to'][8:10]}.{p['to'][5:7]}" if len(p["to"]) == 10 else "")
            for p, prog, _ in new[:12]), html=True)
    st["promo_queue"] = (st.get("promo_queue", []) + [{"t": p["name"], "s": prog["name"], "u": link, "to": p["to"]} for p, prog, link in new if prog["public"]])[-20:]


PAGE_CHECKS = 14


def page_ok(st, link, price):
    """Prețul se vede chiar acum pe pagina magazinului? Cel mult PAGE_CHECKS pagini pe scanare."""
    pg, n = st.setdefault("pg_closed", {}), st.setdefault("pg_n", {})
    if pagecheck.closed(pg, link):
        v = "necitibil"
    elif n.get("citite", 0) >= PAGE_CHECKS:
        return None                                       # data viitoare
    else:
        n["citite"] = n.get("citite", 0) + 1
        pulse(st)
        v = pagecheck.check(pg, link, price)
    n[v] = n.get(v, 0) + 1
    return v == "ok"


def shop_resale(cfg, st, rows, state, limit=80):
    """Produse noi din magazine care costă mai puțin decât se revând pe OLX, după istoricul nostru. Fără cereri în plus."""
    if not DBX or st["settings"].get("pauza"):
        return 0
    eur, found, n = float(cfg["defaults"].get("eur_to_lei", 5.0)), [], 0
    for x in rows:
        prog, price = state["programs"].get(x["_prog"]), rcrawl._num(x.get("price"))
        key = shop_key(x)
        if not prog or not price or n >= limit or DBX.looked_recently(key):
            continue
        price *= eur if prog["cur"] == "EUR" else 1
        idt = rident.identify(str(x.get("title") or ""))
        if not 150 <= price <= 8000 or idt.accessory or idt.broken or not idt.identifiable or not idt.codes or not idt.query:
            continue
        n += 1
        DBX.looked([key])
        cond = shop_state(x)
        lst = normalize({"url": x["url"], "title": f"{x['title']} {'nou sigilat' if cond == 'nou' else 'resigilat'}", "price": round(price, 2), "location": ""}, "magazin")
        if not lst or DBX.already_alerted(lst.id, lst.price):
            continue
        an = with_history(lst, idt, [], {"title": x["title"]}, cfg, liquidity="medie", category="Magazine",
                          own=key + ("" if cond == "nou" else ":r"))
        # nou, din magazin, la sub jumătate din cât se cere pe OLX: aproape sigur alt produs (joc luat drept consolă, accesoriu)
        if an.passed and an.estimate.used >= 5 and lst.price >= 0.5 * an.estimate.median and page_ok(st, x["url"], lst.price if prog["cur"] != "EUR" else -1):
            DBX.upsert_listing(lst)
            aid = DBX.save_analysis(lst.id, "Magazine", "Magazine", lst.price, an.estimate, an.profit, an.score, rscoring.merge(cfg.get("scor"))["versiune"])
            found.append(alert_item(lst, an, "Magazine", aid, cfg, note=f"🏬 Produs {cond.upper()} din magazin, sub prețul de revânzare de pe OLX pentru aceeași stare.", shop=prog["name"]))
    for _, _, text, meta in sorted(found, key=lambda q: -q[0])[:2]:
        send_deal(st, text, meta)
        DBX.mark_alerted(meta["l"], meta["p"], meta["a"])
    return len(found)


def crawl_step(cfg, st, budget=4):
    """Rulează între scanări, câteva pagini odată, ca botul să răspundă în continuare la comenzi."""
    sites = st.setdefault("sites", {})
    sites.pop("lensun.ro", None)                               # verificare anti-robot: nu insistăm
    for d in cfg["defaults"].get("site_uri") or []:            # verificate de mână: robots.txt, termeni, preț pe pagină
        if d not in sites:
            rcrawl.add_site(sites, d)
    if not sites or not DBX:
        return 0
    eur, drop_min = float(cfg["defaults"].get("eur_to_lei", 5.0)), int(cfg["defaults"].get("feed_scadere_min", 20))
    progs = {p["host"]: p for p in st.get("tp", {}).get("programs", {}).values() if p.get("host")}

    def on_product(domain, url, p):
        if p["currency"] not in ("RON", "LEI", "EUR"):
            return
        price = p["price"] * (eur if p["currency"] == "EUR" else 1)
        prog = progs.get(domain)
        aff = st.get("tp", {}).get("aff")
        link = tp2.quicklink(url, aff, prog["unique"]) if prog and aff else url
        d = shopdb.record(DBX, f"web:{url}", domain, p["name"], link, round(price, 2), p["ean"], min_drop=drop_min)
        if d:
            queue_drop(st, d, bool(prog and aff and prog["public"]))
    before = {k: v["status"] for k, v in sites.items()}
    n = rcrawl.tick(DBX, sites, on_product, budget)
    for k, v in sites.items():
        if v["status"] != before.get(k):
            log(f"[site {k}] {v['status']}")
            send(st, f"🕸 {k}: {v['status']}" + (". Nu ocolesc blocajul; dacă magazinul e în 2Performant sau Profitshare, îl iau de acolo." if "blochează" in v["status"] else ""))
    return n


def publish_drops(cfg, st):
    """Canal: cel mult o scădere pe scanare, doar magazine afiliate. Privat: până la 5 pe scanare, fiecare o singură dată."""
    q = st.get("shop_drops", [])
    line = lambda d: (f"{d['title']}\n💰 {d['price']:.2f} lei · {d['shop']}\n📉 -{d['drop']}% față de prețul obișnuit ({d['med30']:.2f} lei); "
                      f"minimul văzut de noi în {d['days']} zile era {d['min30']:.2f} lei"
                      + ("\n📦 Produs resigilat" if d.get("state") == "resigilat" else "") + (f"\nℹ️ Mai ieftin acum: {d['better']}" if d.get("better") else "") + f"\n👉 {d['link']}")
    # fiecare scădere se verifică pe pagina magazinului; ce nu se poate citi sau are alt preț nu pleacă nicăieri
    for d in [d for d in q if not d.get("ok")]:
        d["ok"] = page_ok(st, d["link"], d["price"])
        if d["ok"] is False:
            q.remove(d)
    fresh = [d for d in q if d.get("ok") and not d.get("priv")][:5]
    if fresh and not st["settings"].get("pauza"):
        for d in fresh:
            d["priv"] = True
        shop_send(st, "🛍 Reduceri verificate pe pagina magazinului\n\n" + "\n\n".join(("⚠️ Posibilă greșeală de preț\n" if d["drop"] > 70 else "") + line(d) for d in fresh))
    pq = st.get("promo_queue", [])
    if pq and post_channel(st, f"🏷 {pq[0]['t']}\n🏬 {pq[0]['s']}" + (f"\n⏳ până la {pq[0]['to'][8:10]}.{pq[0]['to'][5:7]}" if len(pq[0]["to"]) == 10 else "")
                           + f"\n👉 {pq[0]['u']}\n\n#publicitate – link de afiliat", kind="promo", ref=pq[0]["u"], daily_limit=3):
        pq.pop(0)
    done = {r[0] for r in DBX.c.execute("SELECT ref FROM channel_posts WHERE ok=1 AND ts>=?", (int(time.time()) - 14 * 86400,))} if DBX else set()
    for d in [x for x in q if x["public"] and x.get("ok") and not x.get("posted") and x["link"] not in done and page_ok(st, x["link"], x["price"])][:1]:
        if post_channel(st, "🔥 " + line(d) + "\n\n#publicitate – link de afiliat", kind="feed", ref=d["link"],
                        daily_limit=int(cfg.get("defaults", {}).get("canal_feed_pe_zi", 8))):
            d["posted"] = True


def scan_public(st):
    state = st.setdefault("rss", {})
    n = rfeeds.collect(state, fetch, allowed_by_robots, Health(st), log)
    if n:
        log(f"RSS public: {n} oferte noi")
    if ro_hour() >= 13 and st.get("rss_day") != today() and not st["settings"].get("pauza"):
        st["rss_day"] = today()
        t = rfeeds.digest(state)
        if t:
            shop_send(st, t, html=True)


def scan_auto_sources(cfg, st):
    for name, fn in (("2Performant", lambda: scan_2performant(cfg, st)), ("RSS", lambda: scan_public(st)), ("reduceri", lambda: publish_drops(cfg, st))):
        pulse(st)
        try:
            fn()
        except Exception as e:
            log(f"{name}: eroare", why(e) if name != "2Performant" else type(e).__name__)


def site_cmd(st, args):
    sites = st.setdefault("sites", {})
    if not args:
        return "🕸 SITE-URI URMĂRITE\n" + rcrawl.report(DBX, sites)
    d = rcrawl.clean_domain(args[0])
    if not d:
        return "Scrie doar domeniul, de ex: /site altex.ro"
    src = by_host(d)
    if src:
        return f"{src.name}: nu îl citesc cu crawlerul. {src.access}"
    if len(args) > 1 and args[1].lower() in ("off", "stop"):
        if d not in sites:
            return f"{d} nu e în listă."
        sites[d]["off"] = True
        return f"⏹ Nu mai urmăresc {d}. Îl repornești cu /site {d}"
    if d not in sites and len(sites) >= 40:
        return "Ai deja 40 de site-uri. Oprește unul: /site domeniu off"
    rcrawl.add_site(sites, d)
    sites[d].pop("off", None)
    sites[d].update(status="nou", next=0, err=0, map_at=0)      # cerută din nou de om: încercăm imediat, nu după pauză
    return f"🕸 Urmăresc {d}. Îi caut singur sitemap-ul și îți scriu ce am găsit. Primele reduceri confirmate apar după cel puțin {shopdb.MIN_DAYS} zile de prețuri."


def shop_ideas():
    cli = tp_client()
    if not cli:
        return "2Performant nu e conectat."
    try:
        rows = cli.suggestions()
    except Exception as e:
        log("2Performant sugestii: eroare", type(e).__name__)
        return "Nu am putut citi lista de programe acum. Încearcă mai târziu."
    if not rows:
        return "Nu am găsit magazine noi de profil."
    return ("🏬 MAGAZINE DE PROFIL la care nu ești înscris\n(acceptă rețele sociale, au listă de produse)\n\n"
            + "\n".join(f"• {r['name']} · {r['com']:g}% · {fmt(r['n'])} produse" + (" · aprobare automată" if r["auto"] else "") for r in rows[:25])
            + "\n\nTe înscrii din 2Performant → Programe. După aprobare le preiau singur, în cel mult 2 ore.")


def magazine_cmd(st, args):
    if args and args[0].lower() in ("noi", "nou"):
        return shop_ideas()
    progs = sorted(st.get("tp", {}).get("programs", {}).items(), key=lambda x: x[1]["name"].lower())
    if not progs:
        return ("Încă nu am magazine 2Performant." if tp_client() else
                "2Performant nu e conectat. Adaugă în GitHub (Settings → Secrets → Actions) TWOP_EMAIL și TWOP_PASSWORD. Nu le trimite aici.")
    if len(args) == 2 and args[0].isdigit() and 1 <= int(args[0]) <= len(progs) and args[1].lower() in ("on", "off"):
        p = progs[int(args[0]) - 1][1]
        if args[1].lower() == "on" and p.get("social") not in (None, "yes"):
            return f"{p['name']} nu acceptă clar promovarea pe alte rețele sociale (Telegram), așa că nu postez în canal."
        p["public"] = args[1].lower() == "on"
        return f"{p['name']}: postare în canal {'pornită' if p['public'] else 'oprită'}."
    cnt = shopdb.counts(DBX) if DBX else {}
    return "🏬 MAGAZINE 2PERFORMANT\n" + "\n".join(f"{i}. {'📢' if p['public'] else '🔕'} {p['name']} · {fmt(cnt.get(p['name'], 0))} produse" for i, (_, p) in enumerate(progs, 1)) + "\n\n/magazine 3 off = nu posta în canal\n/magazine noi = magazine de profil la care te poți înscrie"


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
            log(f"[{shop['name']}] nu am putut citi:", why(e))
            continue
        good = [i for i in items if i["disc"] >= int(shop.get("min_reducere", 25)) and i["url"] not in posted and len(i["title"]) >= 4]
        good.sort(key=lambda i: -i["disc"])
        log(f"[{shop['name']}] {len(items)} produse cu reducere, {len(good)} eligibile")
        for i in good[:1]:  # una pe scanare, ca să nu inundăm canalul
            link = affiliate_link(cfg, shop["afiliere"], i["url"])
            text = channel_card(i["title"], i["price"], i["old"], i["disc"], shop["name"], link, paid=link != i["url"])
            if post_channel(st, text, daily_limit=int(cfg.get("defaults", {}).get("canal_magazine_pe_zi", 6)), kind="magazine", ref=i["url"], html=True):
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
        log("[calculator] nu am putut citi:", why(e))
    cache[q] = (med, n, time.time())
    if len(cache) > 1500:
        for k in sorted(cache, key=lambda k: cache[k][2])[:300]:
            cache.pop(k, None)
    return med, n


def compar_text(cfg, q):
    """/compar: caută acum pe OLX, adaugă istoricul din ultimele 3 zile și magazinele, apoi compară doar în aceeași stare."""
    q = " ".join(re.sub(r"[^\w\s./+-]", " ", q).split())[:80]
    idt = rident.identify(q)
    if len(q) < 3 or not idt.identifiable:
        return "Scrie marca și modelul exact, de ex: /compar iphone 15 pro 128gb"
    try:
        rows, _ = olx_comparables(cfg, q)
    except Exception as e:
        log("compar: OLX", type(e).__name__)
        rows = []
    if DBX:
        rows = rows + (alike(idt, days=3) if idt.query or catalog.keys(idt) else DBX.history_comps(q.split(), days=3)) + shopdb.find(DBX, idt)
    return compare.report(q, compare.market(idt, rows), fmt)


def price_card(cfg, q) -> str:
    """Cele șapte prețuri ale unui produs recunoscut, cu viteza de vânzare și tendința. Gol când nu știm exact ce produs e sau sunt prea puține anunțuri."""
    idt = rident.identify(q)
    if not DBX or not idt.identifiable or not catalog.keys(idt):
        return ""
    try:
        rows, link = olx_comparables(cfg, q)
    except Exception as e:
        log("/pret: OLX", type(e).__name__)
        rows, link = [], build_url({"q": q}, {"zona": ""})
    lst = normalize({"url": "https://www.olx.ro/pret", "title": q, "price": 1, "location": "", "state": idt.condition if idt.condition in compare.STATES else "folosit"}, "pret")
    an = ranalyze.analyze(lst, rows + alike(idt, days=21), cfg=cfg, max_below=1000, offers=shopdb.find(DBX, idt), gone=survey.gone_prices(DBX, idt.fingerprint)) if lst else None
    if not an or not an.prices or an.estimate.used < 4:
        return ""
    est, v, p = an.estimate, an.prices, resale.pace(DBX, topics.of("", q), idt.fingerprint)
    at = lambda price: f" · pleacă în {resale.when(price / est.median, p['x'])}" if p else ""
    tr = catalog.moved(DBX, idt.fingerprint)
    return "\n".join(x for x in [
        f"🔎 {names_pretty(idt)} · {est.used} {'de ' if est.used >= 20 else ''}anunțuri la fel, " + {"nou": "noi", "resigilat": "resigilate", "folosit": "folosite"}.get(est.basis, "în stări diferite") + f" · încredere {round(est.confidence * 100)}%", "",
        "Citite din anunțuri:", f"• cel mai mic: {fmt(v['observat_min'])} lei", f"• de obicei: {fmt(v['cerut'])} lei{at(est.median)}", f"• în medie: {fmt(v['mediu'])} lei", "",
        "Estimate:", f"• se vinde cu ~{fmt(v['tranzactionare'])} lei", f"• revânzare prudentă: {fmt(v['revanzare'])} lei{at(v['revanzare'])}", f"• repede: ~{fmt(v['lichidare'])} lei{at(resale.QUICK * est.median)}",
        f"👉 Cumpără cu cel mult {fmt(v['cumparare'])} lei, cu drum scurt inclus", "",
        f"📊 Prețul cerut {'a scăzut' if tr[0] < 0 else 'a crescut'} cu {abs(tr[0]):.0f}% în {tr[3]} zile" if tr and abs(tr[0]) >= 3 else "📊 Prețul cerut e stabil" if tr else None,
        "Nimeni nu publică prețurile de vânzare reale. Zilele vin din anunțurile dispărute, care pot fi vândute sau retrase." if p else "Nimeni nu publică prețurile de vânzare reale.", link] if x is not None)


def names_pretty(idt) -> str:
    return opportunity.pretty(idt.fingerprint) or idt.label()


def pret_text(st, cfg, q):
    raw = (DBX and catalog.by_ean(DBX, q)) or q
    q = clean_query(raw)
    if len(q) < 3:
        return "Scrie produsul, de ex: /pret bormasina bosch gsr 18v"
    if card := price_card(cfg, " ".join(raw.split())[:80]):          # textul întreg: „Ultra 2” și „Ultra” sunt produse diferite
        return card
    med, n = estimate_price(st, cfg, q)
    link = build_url({"q": q}, {"zona": ""})
    if not med:
        return f"🔎 „{q}”: prea puține anunțuri pe OLX ({n}) ca să estimez corect.\n{link}"
    return (f"🔎 „{q}” pe OLX ({n} anunțuri, nu neapărat identice)\n"
            f"💰 Preț median: {fmt(med)} lei\n"
            f"⚡ Vânzare rapidă: ~{fmt(resale.quick_price(med))} lei\n"
            f"👉 Merită dacă îl iei sub {fmt(med * 0.6)} lei (îți rămâne loc de profit + transport)\n{link}")


COND_LABEL = {"nou": "nou, sigilat", "ca_nou": "ca nou, fără urme de utilizare", "resigilat": "resigilat", "folosit": "folosit, în stare bună de funcționare",
              "defect": "defect / pentru piese", "necunoscut": "folosit, funcțional"}


def nice_price(x):
    """Preț „rotund” de anunț, puțin sub prag: 2.990, 1.490, 690, 140, 95."""
    if x < 100:
        return int(x // 5 * 5)
    v = int(x // 10 * 10)
    return v - 10 if v % 100 == 0 else v


def anunt_text(st, cfg, args):
    """/anunt TITLU [, detalii] sau /anunt N (produsul nr. N din jurnal): anunț OLX gata de copiat, cu preț din piață."""
    if not args:
        return ("📝 ANUNȚ OLX\n/anunt iPhone 14 Pro 128GB, ca nou, cutie si factura\n"
                "/anunt 3 – pentru produsul nr. 3 din jurnal (/profit), cu profitul la prețul recomandat")
    bought = None
    if len(args) == 1 and args[0].isdigit():
        j = st.get("jurnal", [])
        i = int(args[0])
        if not 1 <= i <= len(j):
            return f"Nu am produsul nr. {i} în jurnal. Vezi lista cu /profit."
        bought = j[i - 1]
        text = bought["ce"]
    else:
        text = " ".join(args)
    title_part, _, details = text.partition(",")
    idt = rident.identify(text)
    q = clean_query(title_part)
    if len(q) < 3:
        return "Scrie produsul, de ex: /anunt Bormasina Bosch GSR 18V-55, 2 acumulatori"
    try:
        comps, link = olx_comparables(cfg, q)
    except Exception as e:
        return f"Nu am putut citi OLX acum ({e}). Încearcă din nou peste câteva minute."
    lst = normalize({"url": link, "title": title_part.strip(), "price": 1}, "anunt")
    an = ranalyze.analyze(lst, comps, cfg=eff_cfg(cfg, st)) if lst else None
    est = an.estimate if an else None
    if not est or not est.median:
        return f"🔎 Prea puține anunțuri comparabile pe OLX pentru „{q}” ca să recomand un preț.\n{link}"
    cond = idt.condition
    factor = {"nou": 1.05, "resigilat": 1.0, "ca_nou": 1.0, "folosit": 0.95, "necunoscut": 0.95, "defect": 0.45}[cond]
    listed = nice_price(est.median * factor)
    floor = nice_price(est.conservative * (factor if cond == "defect" else 1))
    floor = min(floor, listed)
    title = " ".join(w if w.isupper() or any(c.isdigit() for c in w) else w.capitalize() for w in title_part.split())[:70]
    zona = (st.get("settings", {}).get("zona") or cfg.get("zona") or "").title()
    lines = [f"{title} – {COND_LABEL[cond]}.", ""]
    if details.strip():
        lines += [details.strip().rstrip(".").capitalize() + ".", ""]
    if idt.accessories:
        lines.append("Se oferă cu: " + ", ".join(idt.accessories) + ".")
    if idt.missing:
        lines.append("Nu are: " + ", ".join(idt.missing) + ".")
    lines += ["Funcționează perfect, se poate testa la predare." if cond != "defect" else "Vândut ca atare, pentru piese sau reparații.",
              f"Predare personală{' în ' + zona if zona else ''} sau livrare prin OLX (plata la primire).",
              "Răspund rapid la mesaje. Prețul e ușor negociabil la ridicare."]
    ad = "\n".join(lines)
    out = [f"📝 ANUNȚ OLX · {est.used} anunțuri comparabile · încredere {round(est.confidence * 100)}%"
           + (" ⚠️ puține date" if est.low_confidence else ""),
           f"💰 Pune-l la: {fmt(listed)} lei (mediana pieței: {fmt(est.median)} lei)",
           f"🤝 Nu coborî sub: {fmt(floor)} lei · dacă te grăbești: {fmt(nice_price(resale.quick_price(est.median) * factor))} lei"]
    if (p := resale.pace(DBX, topics.of("", title_part), idt.fingerprint) if cond != "defect" else None):
        out.append(f"⏳ La {fmt(listed)} lei pleacă în {resale.when(listed / est.median, p['x'])}; la {fmt(nice_price(est.median * 0.9))} lei, în {resale.when(0.9, p['x'])}. Peste prețul obișnuit durează de 2–3 ori mai mult.")
    if bought:
        pr = listed - bought["cumparat"]
        out.append(f"📒 Cumpărat cu {fmt(bought['cumparat'])} lei → profit ~{'+' if pr >= 0 else ''}{fmt(pr)} lei la prețul recomandat, "
                   f"{'+' if floor - bought['cumparat'] >= 0 else ''}{fmt(floor - bought['cumparat'])} lei la minim")
    out += ["", "TITLU (copiază):", title, "", "DESCRIERE (copiază):", ad, "",
            "Sfat: pune 6–8 poze la lumină naturală, prima cu produsul întreg; republică anunțul după 3–4 zile dacă nu se vinde.",
            f"Comparabile: {link}"]
    return "\n".join(out)


def palet_text(st, cfg, text):
    lines = text.splitlines()
    head = lines[0].split()
    cost = None
    if len(head) > 1:
        try:
            cost = int(re.sub(r"\D", "", head[1]))
        except ValueError:
            pass
    items = []
    for l in lines[1:]:
        x, named = parse_manifest_line(l), catalog.by_ean(DBX, l) if DBX else ""      # listele de lot au adesea doar coduri de bare
        few = re.search(r"(?<!\d)\d{1,3}(?!\d)", catalog.EAN.sub(" ", l)) if named else None
        items += [(clean_query(named), int(few[0]) if few else 1, named[:60])] if named else [x] if x else []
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
FB_ACTIONS = {"g": ("good", "👍 Bun"), "f": ("false", "👎 Fals"), "s": ("save", "⭐ Salvez"),
              "b": ("bought", "🛒 Cumpărat"), "i": ("ignore", "🙈 Ignor")}
REASONS = {"pret": "Preț estimat greșit", "fals": "Fals / suspect", "cerere": "Cerere slabă", "defect": "Produs deteriorat",
           "dublu": "Anunț duplicat", "profit": "Profit prea mic", "produs": "Produs identificat greșit", "altul": "Alt motiv"}


CALL_ACTIONS = {"c": ("would_call", "✅ Aș fi sunat"), "n": ("would_not", "❌ Nu")}


def _remember(st, meta):
    fid = str(st.get("fb_seq", 0) + 1)
    st["fb_seq"] = int(fid)
    ctx = st.setdefault("fb_ctx", {})
    ctx[fid] = meta if isinstance(meta, dict) else {"n": meta}
    if len(ctx) > 600:
        for k in list(ctx)[:-600]:
            ctx.pop(k, None)
    return fid


def deal_buttons(st, meta):
    """meta: dict cu numele căutării, id anunț, id analiză, titlu, preț, url (sau doar numele căutării)."""
    fid = _remember(st, meta)
    b = lambda k: {"text": FB_ACTIONS[k][1], "callback_data": f"fb|{k}|{fid}"}
    return {"inline_keyboard": [[b("g"), b("f"), b("s")], [b("b"), b("i")]]}


def _edit_markup(cq, rows):
    m = cq.get("message") or {}
    old = (m.get("reply_markup") or {}).get("inline_keyboard") or []
    if (tk := next((r for r in old if r and str(r[0].get("callback_data", "")).startswith("tk|")), None)) and tk not in rows:
        rec = (_TAKES.get("st") or {}).get("takes", {}).get(tk[0]["callback_data"].split("|")[-1]) or {}
        for x in rec.get("msgs", []):
            if x[0] == str((m.get("chat") or {}).get("id")) and x[1] == m.get("message_id"):
                x[2] = rows
        rows = [tk] + rows                             # „O iau eu” rămâne și după ce dai o notă ofertei
    if m.get("chat", {}).get("id") and m.get("message_id"):
        tg("editMessageReplyMarkup", chat_id=m["chat"]["id"], message_id=m["message_id"], reply_markup={"inline_keyboard": rows})


_TAKES = {"st": None}


def handle_take(st, cq, chat, name):
    """🙋 O iau eu: toți cei care au primit alerta văd cine se ocupă."""
    gid = cq.get("data", "").split("|")[-1]
    res = friends.toggle(st, gid, chat, name)
    take = (st.get("takes") or {}).get(gid) or {}
    tg("answerCallbackQuery", callback_query_id=cq["id"], text={"taken": "Notat: te ocupi tu. Ceilalți văd asta.", "freed": "Ai renunțat. E liberă din nou.",
                                                                "busy": f"Se ocupă deja {take.get('name')}."}.get(res, "Oferta e prea veche."))
    if res not in ("taken", "freed"):
        return
    for to, mid, rows in take["msgs"]:
        if mid:
            tg("editMessageReplyMarkup", chat_id=to, message_id=mid, reply_markup={"inline_keyboard": [friends.button(gid, take, to)] + rows})
            if to != chat:
                tell(to, f"🙋 {name} se ocupă de oferta asta." if res == "taken" else f"🔓 {name} a renunțat. Oferta e liberă.",
                     reply_parameters={"message_id": mid, "allow_sending_without_reply": True})


def friend_message(st, cfg, owner, chat, msg):
    """Mesaj de la altcineva decât proprietarul: intră doar cu un link valabil; restul lumii e ignorat."""
    text = (msg.get("text") or "").strip()
    who = msg.get("from") or {}
    if (msg.get("chat") or {}).get("type") != "private":
        return
    m = re.match(r"/start\s+inv_([\w-]+)$", text)
    if m:
        res = friends.join(st, chat, who.get("first_name") or "", m[1])
        if res == "ok":
            f = st["friends"][chat]
            tell(chat, f"👋 Bun venit, {f['name']}! De acum primești aceleași oferte ca prietenul tău, când apare una nouă.\n\n" + friends.HELP)
            set_menu(chat, FRIEND_MENU)
            tell(owner, f"✅ {f['name']} a intrat în bot. Primește ofertele de acum înainte.\nLista: /prieteni · Îl scoți cu /scoate {len(st['friends'])}")
        else:
            tell(chat, {"already": "Ești deja în bot. Scrie /ajutor.", "full": "Nu mai sunt locuri."}.get(res, "Linkul a expirat sau a fost folosit deja. Cere altul."))
        return
    if chat not in friends.all_of(st) or not text.startswith("/"):
        return
    _REPLY["thread"] = msg.get("message_thread_id")
    cmd = text.lower().split()[0].split("@")[0]
    if cmd in ("/start", "/ajutor", "/help"):
        reply = friends.HELP
    elif cmd in ("/iesi", "/stop"):
        f = friends.remove(st, chat)
        reply = "Gata, nu mai primești nimic. Ca să revii, cere alt link."
        tell(owner, f"👋 {f['name']} a ieșit din bot.")
    elif cmd in ("/pret", "/compar", "/compara"):
        if len(text.split()) > 1:
            if not friends.may_price(st, chat, today()):
                reply = f"Ai ajuns la {friends.PRICE_PER_DAY} de verificări azi. Mai poți mâine."
            else:
                tg("sendMessage", chat_id=chat, text="⏳ Verific prețurile pe OLX, durează 1–2 minute...")
                reply = handle_command(st, cfg, text)
        else:
            reply = f"Scrie și produsul, de exemplu: {cmd} iphone 13 128gb"
    else:
        reply = friends.ONLY_OWNER
    for part in pieces(reply or ""):
        tg("sendMessage", chat_id=chat, text=part)


def invite_text(st):
    user = (tg("getMe").get("result") or {}).get("username")
    if not user:
        return "Telegram nu răspunde acum. Încearcă peste câteva minute."
    code = friends.new_invite(st)
    if not code:
        return f"Ai deja {friends.MAX} prieteni, atât e limita. Scoate unul cu /scoate și numărul din /prieteni."
    return (f"🎟 Trimite linkul ăsta prietenului tău:\nhttps://t.me/{user}?start=inv_{code}\n\nEl îl deschide și apasă Start. Merge o singură dată, în următoarele {friends.INVITE_HOURS} de ore. "
            "Primul care îl deschide intră, deci trimite-l doar lui.\n\nVa primi aceleași oferte ca tine. Nu îți poate schimba setările.")


def friends_text(st):
    fs = list(friends.all_of(st).values())
    if not fs:
        return "Nu ai invitat pe nimeni. Scrie /invita ca să primești un link."
    return "👥 Prieteni în bot\n" + "\n".join(f"{i}. {f['name']} – din {time.strftime('%d.%m', time.gmtime(f['since'] + 7200))}" for i, f in enumerate(fs, 1)) + "\n\nScoți pe cineva: /scoate 1"


def friend_out(st, args):
    ids = list(friends.all_of(st))
    if not (args and args[0].isdigit() and 1 <= int(args[0]) <= len(ids)):
        return friends_text(st)
    f = friends.remove(st, ids[int(args[0]) - 1])
    return f"Gata, {f['name']} nu mai primește nimic."


OWNER_MENU = [("invita", "Invită un prieten"), ("prieteni", "Cine mai primește ofertele"), ("pret", "Cât face un produs și în câte zile pleacă"), ("compar", "Compară nou, resigilat, folosit"),
              ("top", "Cele mai bune oferte de azi"), ("alege", "Pe ce oferte să pui banii"), ("oportunitati", "Idei noi, cu dovezi"), ("bilant", "Câștigul tău real"), ("salvate", "Ofertele salvate"), ("setari", "Pragurile alertelor"), ("status", "Ultima scanare"), ("ajutor", "Toate comenzile")]
FRIEND_MENU = [("pret", "Cât se cere pe OLX pentru un produs"), ("compar", "Compară nou, resigilat, folosit"), ("ajutor", "Ce poți face"), ("iesi", "Nu mai primești nimic")]


def set_menu(chat, items):
    return bool(tg("setMyCommands", commands=[{"command": c, "description": d} for c, d in items], scope={"type": "chat", "chat_id": chat}).get("ok"))


def handle_feedback(st, cq):
    _TAKES["st"] = st
    parts = cq.get("data", "").split("|")
    if len(parts) != 3 or parts[0] not in ("fb", "fr", "fz"):
        tg("answerCallbackQuery", callback_query_id=cq["id"])
        return
    kind, code, fid = parts
    code = {"1": "g", "0": "f"}.get(code, code)          # butoanele vechi 👍/👎
    meta = st.get("fb_ctx", {}).get(fid)
    if isinstance(meta, str):
        meta = {"n": meta}
    if not meta:
        tg("answerCallbackQuery", callback_query_id=cq["id"], text="Mulțumesc!")
        return
    name = meta.get("n", "")
    if kind == "fz":                                      # rezumatul de seară: doar informație, nu schimbă praguri
        action, label = CALL_ACTIONS.get(code, CALL_ACTIONS["n"])
        if DBX:
            DBX.set_call_vote(meta.get("a"), meta.get("l"), action)
        tg("answerCallbackQuery", callback_query_id=cq["id"], text="Notat, mulțumesc!")
        rows = ((cq.get("message") or {}).get("reply_markup") or {}).get("inline_keyboard") or []
        _edit_markup(cq, [[{"text": f"{row[0]['text'].split(' ')[0]} {label} ✓", "callback_data": "noop"}]
                          if any(b.get("callback_data", "").endswith(f"|{fid}") for b in row) else row for row in rows])
        return
    if kind == "fr":
        if DBX:
            DBX.feedback(meta.get("a"), meta.get("l"), "false_reason", REASONS.get(code, code))
            if code == "fals":
                DBX.mark_seller(meta.get("sk", ""))
        tg("answerCallbackQuery", callback_query_id=cq["id"], text="Notat motivul. Mulțumesc!")
        _edit_markup(cq, [[{"text": f"👎 {REASONS.get(code, code)}", "callback_data": "noop"}]])
        return
    action = FB_ACTIONS.get(code, ("good",))[0]
    if DBX:
        DBX.feedback(meta.get("a"), meta.get("l"), action)
    msg = {"good": "Notat 👍. Caut mai multe ca asta.", "save": "⭐ Salvat. Vezi lista cu /salvate.",
           "ignore": "🙈 Ignorat."}.get(action, "Notat.")
    if action in ("good", "false"):
        fb = st.setdefault("fb", {}).setdefault(name, {"up": 0, "down": 0})
        fb["up" if action == "good" else "down"] += 1
        # după un tipar repetat (min. 3 voturi 👎 și 60%) botul propune o schimbare; pragul se schimbă doar dacă o aprobi
        if DBX and (pid := learning.from_votes(DBX, st["settings"], name, fb)):
            fb["up"], fb["down"] = 0, 0
            send_proposal(st, pid)
            msg = "Notat. Ți-am trimis o propunere de schimbare a pragului."
    if action == "false":
        tg("answerCallbackQuery", callback_query_id=cq["id"], text=(msg if msg != "Notat." else "Notat 👎. De ce? (opțional)")[:190])
        keys = list(REASONS)
        _edit_markup(cq, [[{"text": REASONS[k], "callback_data": f"fr|{k}|{fid}"} for k in keys[i:i + 2]] for i in range(0, len(keys), 2)])
        return
    if action == "save":
        wl = st.setdefault("watchlist", [])
        if not any(w.get("u") == meta.get("u") for w in wl):
            wl.append({**meta, "ts": int(time.time())})
            st["watchlist"] = wl[-50:]
    if action == "bought":
        price = meta.get("p") or 0
        pid = DBX.add_purchase(meta.get("l"), meta.get("t"), price, meta.get("r"), meta.get("pr")) if DBX else None
        t = topics.of(str(meta.get("n", "")), str(meta.get("t") or ""))
        p = resale.pace(DBX, t, rident.identify(str(meta.get("t") or "")).fingerprint) if DBX else {}
        st.setdefault("jurnal", []).append({"ce": (meta.get("t") or name)[:60], "cumparat": int(price), "t_cumparat": time.time(), "pid": pid, "estimat": meta.get("pr"), "cat": t, "url": str(meta.get("u") or ""),
                                            "sursa": site_of(str(meta.get("u") or "")) or discover.crawler.host(str(meta.get("u") or "")) or "notat de tine", "tara": "UE" if name == "Europa" or name.startswith("Licitații UE") else "RO",
                                            **({"zile_est": [round(d, 1) for d in resale.typical(t, p["x"])]} if p else {})})
        msg = f"🛒 Notat #{len(st['jurnal'])} cu {fmt(price)} lei. Dacă ai plătit altceva: /cumparat. La vânzare: /vandut {len(st['jurnal'])} PREȚ"
    tg("answerCallbackQuery", callback_query_id=cq["id"], text=msg[:190])
    _edit_markup(cq, [[{"text": FB_ACTIONS[code][1] + " ✓", "callback_data": "noop"}]])


def send_proposal(st, pid):
    """O propunere, cu butoanele ei. Fără ✅ nu se schimbă nimic."""
    r = learning.get(DBX, pid)
    send(st, f"💡 <b>Propunere #{pid}</b>\n{html_escape(r['text'])}\n<i>Se bazează pe: {html_escape(r['basis'])}. Nu schimb nimic fără acordul tău.</i>",
         {"inline_keyboard": [[{"text": "✅ Aprob", "callback_data": f"pr|1|{pid}"}, {"text": "❌ Nu", "callback_data": f"pr|0|{pid}"}]]}, html=True)


def handle_proposal(st, cq):
    _, yes, pid = cq.get("data", "").split("|")
    r = learning.decide(DBX, st["settings"], int(pid), yes == "1") if DBX and pid.isdigit() else None
    tg("answerCallbackQuery", callback_query_id=cq["id"], text=("Gata, am schimbat." if yes == "1" else "Rămâne cum era.") if r else "Era deja hotărâtă.")
    if r:
        _edit_markup(cq, [[{"text": "✅ Aprobat. Înapoi cu /decizii anuleaza " + pid if yes == "1" else "❌ Respins", "callback_data": "noop"}]])


def handle_source(st, cq):
    """Butoanele de sub o sursă propusă. „Da” o trece la crawlerul obișnuit, care o citește rar și după regulile ei."""
    _, yes, domain = cq.get("data", "").split("|")
    row = DBX.c.execute("SELECT decision FROM source_finds WHERE domain=?", (domain,)).fetchone() if DBX else None
    fresh = bool(row) and not row[0]
    if fresh:
        discover.decide(DBX, domain, yes == "1")
        if yes == "1":
            rcrawl.add_site(st.setdefault("sites", {}), domain)
    tg("answerCallbackQuery", callback_query_id=cq["id"], text=("Gata, o citesc de acum." if yes == "1" else "Bine, n-o mai propun.") if fresh else "Era deja hotărâtă.")
    if fresh:
        _edit_markup(cq, [[{"text": f"✅ Pornită. Oprire: /site {domain} off" if yes == "1" else "❌ Respinsă", "callback_data": "noop"}]])


def offer_source(st, r):
    send(st, "🧭 " + discover.line(r), {"inline_keyboard": [[{"text": "✅ Citește-l", "callback_data": f"sn|1|{r['domain']}"}, {"text": "❌ Nu", "callback_data": f"sn|0|{r['domain']}"}]]}, html=True, topic="magazine")
    DBX.c.execute("UPDATE source_finds SET told=1 WHERE domain=?", (r["domain"],))


def shop_market(name, price, cur):
    """Un produs dintr-un magazin, față de OLX: (cu cât % e sub prețul cerut, câștig net după costuri). None când nu-l recunoaștem sau nu avem cu ce compara."""
    idt = rident.identify(name)
    if cur not in ("RON", "LEI") or not idt.identifiable or not catalog.keys(idt):
        return None
    state = compare.state_of(name, "") or "folosit"
    lst = normalize({"url": "https://magazin.local/x", "title": name, "price": price, "location": "", "state": state}, "magazin")
    an = ranalyze.analyze(lst, alike(idt), cfg={"profit": {"transport": 20, "curier": 20, "lei_pe_km": 0}}, identity=idt) if lst else None
    return (an.below_pct, an.profit.profit_net) if an and an.profit and an.estimate.used >= 4 else None


def discover_step(st, n=1):
    """În timpul liber dintre scanări: un site nou verificat. Cel mult o dată la trei zile, propunerile bune pleacă în chat."""
    if not DBX:
        return 0
    if (DBX.cache_get("surse_zi", 86400) or "") != today():
        new = discover.from_list(DBX) + discover.from_titles(DBX)
        cli = tp_client() if DBX.keep_get("surse_programe", 30 * 86400) is None else None
        if cli:                                                                  # o dată pe lună: magazinele din 2Performant la care nu ești înscris
            got = cli.open_programs()
            new += discover.from_programs(DBX, got)
            DBX.keep_put("surse_programe", len(got))
        DBX.cache_put("surse_zi", today())
        log(f"Surse noi de verificat: {new}. {discover.summary(DBX)}")
    done = discover.step(DBX, n, market=shop_market)
    if DBX.cache_get("surse_propuse", 3 * 86400) is None and (best := [r for r in discover.proposals(DBX, 3) if r["score"] >= 45]) and 9 <= ro_hour() <= 21:
        send(st, f"🧭 <b>Surse noi</b>, verificate singur ({html_escape(discover.summary(DBX))}). Nu le citesc fără acordul tău. Toate: /surse_noi", html=True, topic="magazine")
        for r in best:
            offer_source(st, r)
        DBX.cache_put("surse_propuse", today())
    return len(done)


def new_sources_text(st):
    if not DBX:
        return "Baza de date nu e pornită."
    for r in discover.proposals(DBX, 5, fresh=False):
        offer_source(st, r)
    rest = DBX.c.execute("SELECT domain, country, kind FROM source_finds WHERE status=? AND decision='' ORDER BY score DESC LIMIT 8", (discover.CUSTOM,)).fetchall()
    ask = DBX.c.execute("SELECT domain FROM source_finds WHERE status=? AND decision='' ORDER BY score DESC, domain LIMIT 8", (discover.ASK,)).fetchall()
    return "\n\n".join(x for x in [f"🧭 Căutătorul de surse: {discover.summary(DBX)}.", "🔧 Se pot citi, dar cer un cititor scris special: " + ", ".join(f"{r[0]} ({r[2]}, {r[1]})" for r in rest) if rest else "",
                                   "✉️ Cer acordul lor scris: " + ", ".join(r[0] for r in ask) if ask else "", "Sus sunt cele gata de pornit: ✅ sau ❌ sub fiecare." if discover.proposals(DBX, 1, fresh=False) else ""] if x)


def proposals_text(st):
    rows = learning.pending(DBX) if DBX else []
    if not rows:
        return "💡 Nicio propunere acum. Le fac din voturile tale (👍 👎), din vânzările notate și din ofertele respinse."
    for r in rows[:5]:
        send_proposal(st, r["id"])
    return f"💡 {len(rows)} {'propunere' if len(rows) == 1 else 'propuneri'}. Apasă ✅ sau ❌ sub fiecare."


def decisions_text(st, args):
    if not DBX:
        return "Istoricul nu e disponibil acum."
    if args and args[0].lower().startswith("anul") and len(args) > 1 and args[1].isdigit():
        r = learning.undo(DBX, st["settings"], int(args[1]))
        return f"↩️ Am revenit la valoarea de dinainte: {r['text']}" if r else "Nu am găsit o decizie aprobată cu numărul ăsta."
    rows = learning.history(DBX)
    return "🧾 DECIZII\n" + "\n".join(f"#{r['id']} {learning.line(r)}" for r in rows) + "\n\nAnulezi una cu /decizii anuleaza NUMĂR" if rows else "🧾 Nicio decizie încă. Propunerile apar cu /propuneri."


def learn_step(st, cfg):
    """O dată pe zi vede dacă vânzările notate sau ofertele respinse cer o schimbare. Cel mult o propunere pe zi."""
    if not DBX or st.get("learn_day") == today() or st["settings"].get("pauza"):
        return None
    st["learn_day"] = today()
    pid = learning.from_sales(DBX, st["settings"], float((cfg.get("profit") or {}).get("reducere_preturi_cerute", 0.10))) or learning.from_rejections(DBX, st["settings"], on=bool((eff_cfg(cfg, st).get("reguli") or {}).get("roi_flexibil")))
    if pid:
        send_proposal(st, pid)
    return pid


def journal_item(st, nr):
    """Produsul cu numărul dat din jurnal; None dacă nu există."""
    items = st.get("jurnal", [])
    return items[int(nr) - 1] if str(nr).isdigit() and 1 <= int(nr) <= len(items) else None


def money(text) -> int | None:
    m = re.fullmatch(r"(\d[\d.]*)(?:lei|ron)?", str(text).strip().lower())
    return int(m[1].replace(".", "")) if m else None


def cost_cmd(st, args):
    x, sum_ = journal_item(st, args[0]) if args else None, money(args[1]) if len(args) > 1 else None
    if not x or sum_ is None:
        return "Scrie așa: /cost 1 45 drum (numărul din /profit, suma în lei și pentru ce)"
    what = " ".join(args[2:])[:40] or "cost"
    x.setdefault("costuri", []).append({"suma": sum_, "ce": what, "ts": time.time()})
    if DBX and x.get("pid"):
        DBX.add_cost(x["pid"], sum_)
    return f"🧾 {x['ce'][:40]}: {fmt(sum_)} lei pentru {what}. Costuri în total: {fmt(capital.costs(x))} lei. Intră în profitul net."


def lost_cmd(st, args):
    x = journal_item(st, args[0]) if args else None
    if not x or capital.gain(x) is not None:
        return "Scrie așa: /pierdut 1 (un produs din stoc pe care nu-l mai poți vinde)"
    x["pierdut"], x["t_vandut"] = True, time.time()
    if DBX and x.get("pid"):
        DBX.add_sale(x["pid"], 0)
    return f"📕 {x['ce'][:40]}: notat ca pierdere, {fmt(-capital.gain(x))} lei."


def stock_price(title) -> dict:
    """Cât se cere acum pe OLX pentru un produs din stoc; gol dacă nu-l putem identifica sau nu avem destule anunțuri."""
    idt = rident.identify(title)
    if not DBX or not catalog.keys(idt):
        return {}
    lst = normalize({"url": "https://www.olx.ro/stoc", "title": title, "price": 1, "location": "", "state": "folosit"}, "stoc")
    an = ranalyze.analyze(lst, alike(idt), cfg={}, max_below=1000)
    return {"cerut": an.estimate.median, "n": an.estimate.used, "rapid": resale.quick_price(an.estimate.median, an.estimate.conservative)} if an.estimate.used >= 4 else {}


def stock_text(st):
    items = [(i, x) for i, x in enumerate(st.get("jurnal", []), 1) if capital.gain(x) is None]
    if not items:
        return "📦 Nu ai nimic în stoc. Când cumperi ceva: /cumparat 2500 iPhone 15 Pro"
    lines = []
    for i, x in items:
        days, paid, now = round((time.time() - x["t_cumparat"]) / 86400), x["cumparat"] + capital.costs(x), stock_price(x["ce"])
        lines.append(f"{i}. {x['ce'][:40]} · {days} {'zi' if days == 1 else 'zile'} · te-a costat {fmt(paid)} lei")
        if now:
            left = now["rapid"] - paid
            lines.append(f"   Se cere ~{fmt(now['cerut'])} lei ({now['n']} anunțuri). La {fmt(now['rapid'])} pleacă mai repede: {'îți rămân' if left >= 0 else 'pierzi'} {fmt(abs(left))} lei." + (" ⏳ Stă de peste o lună: merită lăsat mai jos." if days > capital.SLOW else ""))
    total = sum(x["cumparat"] + capital.costs(x) for _, x in items)
    return "📦 STOC\n" + "\n".join(lines) + f"\n\nBani blocați: {fmt(total)} lei. Prețurile sunt cerute în anunțuri, nu vânzări sigure."


def capital_text(st, args):
    if args:
        v = money(args[0])
        if v is None:
            return "Scrie așa: /capital 5000 (banii cu care pornești)"
        st["settings"]["capital"] = v
    cap = st["settings"].get("capital")
    s = capital.summary(st.get("jurnal", []), cap)
    lines = ["💼 CAPITAL"]
    lines += [f"Ai pornit cu {fmt(cap)} lei. Liberi acum: {fmt(s['liber'])} lei."] if cap is not None else ["Spune-mi cu cât pornești: /capital 5000"]
    lines.append(f"📦 În stoc: {s['in_stoc']} produse, {fmt(s['investit'])} lei" + (f", din care {len(s['vechi'])} de peste 30 de zile" if s["vechi"] else ""))
    if s["roi"] is not None:
        lines += [f"✅ Vândute: {s['vandute']}" + (f" · în medie {s['zile']} zile" if s["zile"] is not None else "") + (f" · pierdute: {s['pierdute']}" if s["pierdute"] else ""),
                  f"💰 Profit brut {fmt(s['brut'])} lei · costuri {fmt(s['costuri'])} lei · net realizat {fmt(s['net'])} lei · ROI real {s['roi']}%"]
        if s["pierderi"]:
            lines.append(f"📕 Pierderi: {fmt(s['pierderi'])} lei")
        if s["estimat"] is not None:
            lines.append(f"🎯 Estimasem {fmt(s['estimat'])} lei la produsele vândute din alerte; ai realizat {fmt(s['realizat_din_estimate'])} lei.")
    flow = capital.cash_flow(st.get("jurnal", []))
    lines += ["Pe luni (ieșit / intrat):"] + [f"• {k}: {fmt(a)} / {fmt(b)} lei" for k, a, b in flow] if flow else []
    return "\n".join(lines)


def choose_cmd(st, args) -> str:
    """/alege: din ofertele de acum, pe care să pui banii. /alege 5000 1000/250/10 3000/600/60 compară ce scrii tu (cost/câștig/zile)."""
    how = "Scrie așa:\n/alege 5000 – ce să cumperi acum cu 5.000 de lei, din ofertele trimise\n/alege 5000 1000/250/10 3000/600/60 – compară două oferte: cost / câștig / zile până la vânzare"
    cash = money(args[0]) if args else (capital.summary(st.get("jurnal", []), st["settings"].get("capital"))["liber"] if st["settings"].get("capital") is not None else None)
    if not cash or cash <= 0:
        return how
    mine = []
    for i, a in enumerate(args[1:9]):
        m = re.fullmatch(r"(\d[\d.]*)/(-?\d[\d.]*)/(\d+)", a)
        if not m:
            return how
        mine.append(capital.Option(f"Oferta {chr(65 + i)}", money(m[1]), float(m[2].replace(".", "")), float(m[3])))
    opts = mine or (capital.current(DBX) if DBX else [])
    if not opts:
        return "Nu e nicio ofertă bună trimisă în ultimele două zile și încă activă. Încearcă din nou după următoarele alerte."
    held = {}
    for x in st.get("jurnal", []):
        if capital.gain(x) is None:
            k = x.get("cat") or topics.of("", x["ce"])
            held[k] = held.get(k, 0) + x["cumparat"] + capital.costs(x)
    r = capital.choose(opts, cash, held=held)
    line = lambda o: (f"{o.grade + ' · ' if o.grade else ''}{o.name[:60]}\n   pui {fmt(o.cost)} lei, câștigi ~{fmt(o.net)}; banii se întorc în ~{o.days:.0f} zile · dacă merge prost: {'−' if o.low < 0 else '+'}{fmt(abs(o.low))}"
                      + (f"\n   100 de lei aduc ~{fmt(o.rate)} lei pe lună cât stau în ea" if mine else "") + (f"\n   🟡 întâi lămurește: {o.ask}" if o.ask and not o.sure else "") + (f"\n   {o.url}" if o.url else ""))
    none = "Nicio ofertă de acum nu merită banii ăștia." if mine or any(o.sure for o in opts) else "Nicio ofertă sigură acum."
    out = [f"🧮 CU {fmt(cash)} LEI"] + (["Ia-o pe asta:" if len(r["pick"]) == 1 else "Ia-le, în ordinea asta:"] + [f"{i}. {line(o)}" for i, o in enumerate(r["pick"], 1)] if r["pick"] else [none])
    if r["pick"]:
        out.append(f"💼 Folosești {fmt(r['spent'])} lei, rămân {fmt(r['free'])} liberi. Câștig total ~{fmt(r['net'])} lei; dacă merg toate prost, {'pierzi' if r['worst'] < 0 else 'rămâi cu'} {fmt(abs(r['worst']))}.")
    if len(r["pick"]) > 1 and (a := r["pick"][0]).rate > 2 * (b := r["pick"][-1]).rate:
        out.append(f"👉 „{a.name[:30]}” folosește banii de {a.rate / b.rate:.0f} ori mai bine decât „{b.name[:30]}”. Pe a doua ia-o doar dacă nu ai altceva de cumpărat în ~{b.days:.0f} zile.")
    for t, share in r["heavy"]:
        out.append(f"⚠️ {share:.0%} din bani ar sta în {topics.TOPICS.get(t, (t,))[0]}: dacă scade piața acolo, scade tot.")
    if r["maybe"]:
        out += ["De verificat, în banii rămași. Nu le socotesc la câștig până nu le lămurești:" if r["pick"] else "De verificat. Nu pune bani în ele până nu le lămurești:"] + [f"• {line(o)}" for o in r["maybe"][:5]]
    if r["skip"]:
        out.append("Lăsate pe dinafară:\n" + "\n".join(f"• {o.name[:50]}: {why}" for o, why in r["skip"][:6]))
    return "\n\n".join(out) + "\n\nCâștigul e estimat din prețuri cerute, zilele din viteza categoriei, plus 3 pentru drum și pregătire. Hotărârea și banii sunt ai tăi."


def balance_text(st) -> str:
    """/bilant: numai bani adevărați, din ce ai notat cumpărat și vândut."""
    items = st.get("jurnal", [])
    s = capital.summary(items, st["settings"].get("capital"))
    if not items:
        return "📒 Bilanțul pornește de la prima cumpărare notată: apasă 🛒 sub o alertă sau scrie /cumparat 2500 iPhone 15 Pro"
    out = [f"📊 BILANȚ, doar bani adevărați\nVândute: {s['vandute']} · pierdute: {s['pierdute']} · în stoc: {s['in_stoc']} ({fmt(s['investit'])} lei)"
           + (f"\nProfit brut {fmt(s['brut'])} · costuri {fmt(s['costuri'])} · net {fmt(s['net'])} lei · randament {s['roi']}%" if s["roi"] is not None else "\nNimic vândut încă, deci niciun profit realizat.")]
    for key, title in (("categorie", "Pe categorii"), ("sursa", "Pe surse"), ("tara", "Pe țări")):
        rows = capital.breakdown(items, key)
        if rows and (key != "tara" or len(rows) > 1):
            out.append(f"{title}:\n" + "\n".join(f"• {n}: {k} {'vândut' if k == 1 else 'vândute'}, {'+' if net >= 0 else '−'}{fmt(abs(net))} lei ({r}%)" + (f", ~{z} zile" if z is not None else "") for n, k, net, r, z in rows[:8]))
    if a := capital.accuracy(items):
        out.append(f"🎯 Estimat față de real, pe {a['n']} {'vânzare' if a['n'] == 1 else 'vânzări'}: {fmt(a['estimat'])} → {fmt(a['realizat'])} lei" + (f"; zile {a['zile'][0]} → {a['zile'][1]}" if a["zile"] else "") + ("" if a["n"] >= 10 else "\nPrea puține ca să tragem o concluzie (minimum 10)."))
    return "\n\n".join(out)


def simulate_text(st, args):
    if not DBX:
        return "Istoricul nu e disponibil acum."
    deals = capital.from_db(DBX)
    t = capital.table(deals, [money(args[0])] if args and money(args[0]) else (1000, 5000, 10000))
    if not t["rows"]:
        return (f"🧪 Am prea puține oferte sigure ca să simulez cinstit: {t['n']}" + (f", din {t['span']} zile" if t["n"] else "") + f". Îmi trebuie cel puțin {capital.MIN_DEALS}, din minimum {capital.MIN_SPAN} zile.\n"
                "Numără doar cele din clasele A și B, judecate cu regulile de acum. Pe cele mai vechi nu le folosesc: multe aveau prețul pieței greșit.")
    lines = ["🧪 SIMULARE, nu promisiune", f"{t['n']} oferte bune trimise în {t['span']} zile. Presupun că prinzi 3 din 10 și că vinzi la prețul prudent.", ""]
    for r in t["rows"]:
        lines += [f"💵 Cu {fmt(r['capital'])} lei, în {t['days']} zile:", f"• cumperi {r['cumparate']}; după ce le vinzi pe toate, câștig net ~{fmt(r['net_total'])} lei",
                  f"• până la capătul perioadei apuci să vinzi {r['vandute']}, rămân {r['in_stoc']} în stoc ({fmt(r['blocat'])} lei blocați)", f"• rotești banii cam de {r['rot_luna']} ori pe lună", f"• dacă vinzi cu 10 / 15 / 20% mai jos: {' / '.join(fmt(x) for x in r['low'])} lei", ""]
    lines += ["Pe categorii (oferte · câștig mediu · randament · zile până la vânzare):"] + [f"• {topics.TOPICS.get(k, (k,))[0]}: {n} · {fmt(g)} lei · {r}% · ~{z}" for k, n, g, r, z in capital.by_category(deals)[:6]]
    return "\n".join(lines + ["", "Zilele până la vânzare sunt măsurate doar unde am destule verificări; în rest am pus 14."])


def profit_text(st):
    items = st.get("jurnal", [])
    if not items:
        return "📒 Jurnalul e gol. Scrie /cumparat 2500 iPhone 15 Pro când cumperi ceva."
    lines, total, stoc = [], 0, 0
    for i, x in enumerate(items, 1):
        if x.get("pierdut"):
            total += capital.gain(x)
            lines.append(f"{i}. 📕 {x['ce'][:30]}: pierdere {fmt(-capital.gain(x))} lei")
        elif x.get("vandut"):
            p = capital.gain(x)
            total += p
            zile = max(0, round((x["t_vandut"] - x["t_cumparat"]) / 86400))
            est = f" (estimat {fmt(x['estimat'])})" if x.get("estimat") else ""
            lines.append(f"{i}. ✅ {x['ce'][:30]}: {fmt(x['cumparat'])} → {fmt(x['vandut'])} lei" + (f", costuri {fmt(capital.costs(x) + (x.get('taxe') or 0))}" if capital.costs(x) or x.get("taxe") else "") + f" = {'+' if p >= 0 else ''}{fmt(p)} lei{est} în {zile} zile")
        else:
            stoc += x["cumparat"] + capital.costs(x)
            lines.append(f"{i}. 📦 {x['ce'][:30]}: cumpărat cu {fmt(x['cumparat'])} lei (în stoc)")
    return ("📒 JURNAL\n" + "\n".join(lines[-20:]) + f"\n\n💰 Profit net realizat: {fmt(total)} lei\n📦 Bani în stoc: {fmt(stoc)} lei\n\nDrum, piese, reparații: /cost 1 45 drum · /capital · /stoc · /simulare")


SETTING_KEYS = {"profit": ("praguri", "profit_net_min", 1, "Profit net minim (lei)"),
                "roi": ("praguri", "roi_min", 1, "ROI minim (%)"),
                "scor": ("praguri", "scor_min", 1, "Deal Score minim"),
                "incredere": ("praguri", "incredere_min", 0.01, "Încredere minimă (%)"),
                "transport": ("profit", "transport", 1, "Transport inclus în cost (lei)"),
                "risc": ("profit", "rezerva_risc_pct", 0.01, "Rezervă de risc (%)"),
                "ora": (None, "max_pe_ora", 1, "Alerte maxime pe oră")}


def settings_cmd(st, cfg, args):
    s = st["settings"]
    ec = eff_cfg(cfg, st)
    th = rscoring.merge(ec.get("scor"))["praguri"]
    pr = ec.get("profit", {})
    rule = (ec.get("reguli") or {}).get("roi_flexibil")
    if args and args[0].lower() == "flexibil":
        want = {"da": True, "pornit": True, "nu": False, "oprit": False}.get(args[1].lower() if len(args) > 1 else "")
        if want is None:
            return "Scrie: /setari flexibil da sau /setari flexibil nu"
        s.setdefault("reguli", {})["roi_flexibil"] = dict(learning.FLEX) if want else False
        return (f"✅ Randament flexibil pornit: primești și oferte cu randament de la {learning.FLEX['roi']}%, dacă profitul estimat e de cel puțin {learning.FLEX['profit']} lei. " if want else
                f"✅ Randament flexibil oprit: toate ofertele au din nou nevoie de randament de cel puțin {th['roi_min']:g}%. ") + "Se aplică la următoarea scanare."
    if len(args) >= 2 and args[0].lower() in SETTING_KEYS:
        grp, key, mult, label = SETTING_KEYS[args[0].lower()]
        try:
            v = float(args[1].replace(",", ".").rstrip("%")) * mult
        except ValueError:
            return "Scrie un număr, de ex: /setari roi 30"
        if grp:
            s.setdefault(grp, {})[key] = v
            if key == "scor_min":
                s["scor_versiune"] = rscoring.merge(cfg.get("scor"))["versiune"]
        else:
            s[key] = int(v)
        return f"✅ {label}: {args[1]}. Se aplică la următoarea scanare."
    cur = {"profit": th["profit_net_min"], "roi": th["roi_min"], "scor": th["scor_min"],
           "incredere": round(th["incredere_min"] * 100), "transport": pr.get("transport", 50),
           "risc": round(float(pr.get("rezerva_risc_pct", 0.05)) * 100),
           "ora": s.get("max_pe_ora", cfg.get("defaults", {}).get("max_alerte_pe_ora", 20))}
    return ("⚙️ SETĂRI ALERTE (o alertă trebuie să le treacă pe toate)\n"
            + "\n".join(f"• {SETTING_KEYS[k][3]}: {v:g}" if isinstance(v, (int, float)) else f"• {SETTING_KEYS[k][3]}: {v}"
                        for k, v in cur.items())
            + f"\n• Reducere minimă față de mediană (/prag): {s.get('deal_pct', cfg['defaults'].get('deal_pct', 25))}%"
            + ("\n• Randament flexibil: " + (f"pornit, de la {rule['roi']:g}% la un profit de cel puțin {rule['profit']:g} lei" if rule else "oprit"))
            + "\n\nSchimbi cu: /setari profit 150 · /setari roi 30 · /setari scor 75 · /setari incredere 60 · "
              "/setari transport 80 · /setari risc 5 · /setari ora 10 · /setari flexibil nu"
            + (f"\n\nℹ️ Pragul tău vechi de scor ({s['praguri']['scor_min']:g}) era pe scorul vechi, așa că nu se mai aplică. Dacă vrei altul, pune-l din nou."
               if "scor_min" in s.get("praguri", {}) and s.get("scor_versiune", 1) != rscoring.merge(cfg.get("scor"))["versiune"] else ""))


def stats_text(st):
    if not DBX:
        return "Statisticile apar după prima scanare cu noul istoric."
    x = DBX.stats(30)
    fb = x["feedback"]
    return ("📊 STATISTICI (30 de zile)\n"
            f"Anunțuri procesate: {fmt(x['listings'])} (noi: {fmt(x['listings_noi'])}) · scanări: {x['scanari']}\n"
            f"Analize: {fmt(x['analize'])} · alerte trimise: {x['alerte']}\n"
            f"ROI mediu al alertelor: {x['roi_mediu']}% · profit potențial estimat: {fmt(x['profit_potential'])} lei\n"
            f"Feedback: 👍 {fb.get('good', 0)} · 👎 {fb.get('false', 0)} · ⭐ {fb.get('save', 0)} · 🙈 {fb.get('ignore', 0)}\n"
            f"Precizie: {x['precizie'] if x['precizie'] is not None else '—'}% · fals pozitive: {x['fals_pozitive'] if x['fals_pozitive'] is not None else '—'}%\n"
            f"Cumpărate: {x['cumparate']} · vândute: {x['vandute']}\n"
            f"Profit realizat: {fmt(x['profit_realizat'])} lei (estimat pentru ele: {fmt(x['profit_estimat_vandute'])} lei)\n"
            + ("\n\nRespinse azi, după motiv:\n" + "\n".join(f"• {r}: {n}" for r, n in DBX.rejection_reasons(1)[:5])
               if DBX.rejection_reasons(1) else "")
            + "\n/dashboard – raportul complet, ca fișier")


def olx_comparables(cfg, q):
    url = build_url({"q": q}, {"zona": ""})
    if not allowed_by_robots(url):
        return [], url
    ads = get_listings(fetch(url), url, float(cfg["defaults"].get("eur_to_lei", 5.0)))
    return [{"url": a["url"], "title": a["title"], "price": a["price"], "source": "olx.ro",
             "year": a.get("year", ""), "state": a.get("state", ""), "facts": a.get("facts", "")} for a in ads
            if not is_junk(a, {}, cfg["defaults"], check_promoted=False) and a["price"] >= 10], url


def read_single_listing(url, eur):
    """Citește titlul și prețul unui anunț (JSON-LD / OpenGraph), doar dacă robots.txt permite."""
    soup = BeautifulSoup(fetch(url), "html.parser")
    title, price = "", None
    for sc in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(sc.string or "{}")
        except Exception:
            continue
        for d in (data if isinstance(data, list) else [data]):
            if isinstance(d, dict) and d.get("offers"):
                title = title or d.get("name", "")
                off = d["offers"] if isinstance(d["offers"], dict) else (d["offers"] or [{}])[0]
                try:
                    price = float(off.get("price") or off.get("lowPrice"))
                    if str(off.get("priceCurrency", "RON")).upper() == "EUR":
                        price *= eur
                except (TypeError, ValueError):
                    pass
    if not title:
        og = soup.find("meta", property="og:title")
        title = og["content"] if og and og.get("content") else (soup.title.string if soup.title else "")
    if price is None:
        m = soup.find("meta", property="product:price:amount")
        if m and m.get("content"):
            price = float(m["content"])
    return " ".join((title or "").split()), price


def import_cmd(st, cfg, args):
    """Import manual: /import LINK sau /import PREȚ titlul produsului (pentru surse fără integrare automată)."""
    if not args:
        return ("📥 IMPORT MANUAL\n/import https://www.olx.ro/d/oferta/... – analizez anunțul\n"
                "/import 2500 iPhone 14 Pro 128GB – pentru Facebook, Vinted, paleți, licitații")
    eur = float(cfg["defaults"].get("eur_to_lei", 5.0))
    url = args[0] if args[0].startswith("http") else ""
    if url:
        src = by_host(urlparse(url).netloc)
        if src and src.status not in ("ACTIVE",):
            return f"Nu citesc automat linkuri de pe {src.name} ({src.access}). Scrie: /import PREȚ titlul produsului"
        if not allowed_by_robots(url):
            return "Site-ul nu permite citirea automată. Scrie: /import PREȚ titlul produsului"
        try:
            title, price = read_single_listing(url, eur)
        except Exception as e:
            return f"Nu am putut citi anunțul ({e}). Scrie: /import PREȚ titlul produsului"
        if not title or not price:
            return "Nu am găsit titlul sau prețul în pagină. Scrie: /import PREȚ titlul produsului"
    else:
        try:
            price = float(re.sub(r"[^\d.]", "", args[0].replace(",", ".")))
        except ValueError:
            return "Scrie așa: /import 2500 iPhone 14 Pro 128GB"
        title = " ".join(args[1:])
        if len(title) < 3:
            return "Adaugă și numele produsului: /import 2500 iPhone 14 Pro 128GB"
    q = clean_query(title)
    comps, search_url = olx_comparables(cfg, q)
    lst = normalize({"url": url or search_url, "title": title, "price": price}, "import manual")
    if not lst:
        return "Date invalide."
    ec = eff_cfg(cfg, st)
    an = ranalyze.analyze(lst, comps, category="import manual", cfg=ec)
    if not an.profit:
        return (f"🔎 {title}\n💰 {fmt(price)} lei\nPrea puține anunțuri comparabile pe OLX ({an.estimate.used}) "
                f"pentru o estimare. Caută manual: {search_url}")
    if DBX:
        DBX.upsert_listing(lst)
        aid = DBX.save_analysis(lst.id, "import manual", "import manual", lst.price, an.estimate, an.profit, an.score,
                                rscoring.merge(ec.get("scor"))["versiune"])
        st["_last_import"] = {"n": "import manual", "l": lst.id, "a": aid, "t": title[:60], "p": price, "u": lst.url,
                              "r": an.estimate.conservative, "pr": an.profit.profit_net}
    rule = (ec.get("reguli") or {}).get("roi_flexibil")
    flex = bool(rule) and not an.passed and learning.flexible_roi(an, rule) and all(m.startswith(("ROI sub", "scor sub")) for m in an.score.motive_respins)
    if flex:
        ranalyze.relax(an, rule)
    verdict = "✅ Trece filtrele de alertă" if an.passed else f"✅ Trece: randament de {an.profit.roi:.0f}%, dar câștig mare în lei" if flex else "❌ Nu trece: " + ", ".join(an.score.motive_respins)
    return (ranalyze.alert_text(lst, an, search_name="import manual", marketplace="import", fmt=fmt)
            + f"\n\n{verdict}\nComparabile: {search_url}")


def scan_eu_auctions(cfg, st, now=None):
    """Licitații UE (Vavato/Troostwijk): loturi care se închid curând, cost total estimat vs. prețul de pe OLX."""
    es = reu.settings(cfg)
    now = now or time.time()
    if not es["activ"] or now - st.get("eu_last", 0) < es["interval_minute"] * 60:
        return 0
    st["eu_last"] = now
    ec = eff_cfg(cfg, st)
    eur = float(ec["defaults"].get("eur_to_lei", 5.0))
    health = Health(st)
    if not health.allowed("tbauctions", now):
        return 0
    lots, seen_ids = [], set()
    for c in es["categorii"]:
        url = reu.category_url(c["slug"])
        if not allowed_by_robots(url):
            continue
        try:
            got = reu.parse_category(reu.next_data(fetch(url)) or {})
        except Exception as e:
            log(f"[UE {c['nume']}] eroare:", why(e))
            health.failure("tbauctions", e)
            continue
        health.success("tbauctions", len(got))
        for l in got:
            if l["id"] not in seen_ids:
                seen_ids.add(l["id"])
                l["cat"] = c["nume"]
                lots.append(l)
        time.sleep(random.uniform(2.5, 4))
    alerted = st.setdefault("eu_alerted", {})
    for k in [k for k, v in alerted.items() if v.get("end", 0) < now]:
        alerted.pop(k)
    cands = [l for l in reu.ending_soon(lots, es["ore_ramase_max"], now) if l["id"] not in alerted]
    sent = checked = 0
    memo, no = {}, Counter()
    for l in cands:
        pulse(st)
        if checked >= es["max_verificari_olx"]:
            break
        q = reu.market_query(l["title"])
        if not q:
            no["fără marcă și model"] += 1
            continue   # fără marcă + model nu putem compara corect cu OLX
        if q not in memo:
            checked += 1
            try:
                memo[q] = olx_comparables(cfg, q)[0]
            except Exception:
                memo[q] = []
        comps = memo[q]
        qty = l["qty"]
        landed_eur = reu.landed_cost_eur(l["bid_eur"], es)
        lst = normalize({"url": l["url"], "title": l["title"], "price": landed_eur * eur, "location": f"{l['city']}, {l['country']}"}, "licitatii UE")
        if not lst:
            continue
        scomps = [{**x, "price": x["price"] * qty} for x in comps]   # lot cu mai multe bucăți: valoarea pe lot
        an = ranalyze.analyze(lst, scomps, liquidity="medie" if qty == 1 else "mica", category="Licitații UE", cfg=ec)
        time.sleep(random.uniform(1.5, 2.5))
        if not an.profit or not an.passed:
            no.update({m.split("(")[0].strip() for m in ((an.score.motive_respins if an.score else None) or an.blockers or [])})
            continue
        try:
            det = reu.parse_lot_delivery(reu.next_data(fetch(l["url"])) or {})
        except Exception:
            det = {"delivery": [], "pickup_only": True}
        if es["doar_livrare_ro"] and "RO" not in det["delivery"]:
            no["fără livrare în România"] += 1
            continue
        hours = max(0, round((l["end"] - now) / 3600, 1))
        maxbid = reu.max_bid_eur(an.profit.pret_maxim_recomandat / eur, es)
        pr, est = an.profit, an.estimate
        text = "\n".join([
            f"🇪🇺 LICITAȚIE UE · {an.score.clasa} · scor {an.score.total}/100",
            l["title"][:150], f"🏷 {l['cat']} · {qty} buc." if qty > 1 else f"🏷 {l['cat']}",
            f"🔨 Oferta curentă: {fmt(l['bid_eur'])} € ({l['bids']} oferte) · se închide în {hours} h – prețul final va crește",
            f"💶 Cost total estimat: {fmt(landed_eur * eur)} lei (comision {round(es['comision_cumparator_pct'] * 100)}% + TVA "
            f"{round(es['tva_pct'] * 100)}% + transport {fmt(es['transport_eur'])} € – estimări, verifică la ofertare)",
            f"🎯 Revânzare prudentă pe OLX: {fmt(est.conservative)} lei · {est.used} comparabile · încredere {round(est.confidence * 100)}%",
            f"📈 Profit net ~{fmt(pr.profit_net)} lei · ROI {pr.roi:.0f}%",
            f"✋ Ofertă maximă recomandată: {fmt(maxbid)} €",
            f"📍 {l['city']}, {l['country']} · livrare în: {', '.join(det['delivery']) or 'doar ridicare'}",
            l["url"]])
        aid = None
        if DBX:
            DBX.upsert_listing(lst)
            aid = DBX.save_analysis(lst.id, "licitatii UE", "Licitații UE", lst.price, est, pr, an.score,
                                    rscoring.merge(ec.get("scor"))["versiune"])
            DBX.mark_alerted(lst.id, lst.price, aid)
        auction_send(st, text, deal_buttons(st, {"n": "Licitații UE", "l": lst.id, "a": aid, "t": l["title"][:60], "p": round(lst.price),
                                         "u": l["url"], "r": est.conservative, "pr": pr.profit_net}))
        alerted[l["id"]] = {"end": l["end"], "bid": l["bid_eur"]}
        sent += 1
    log(f"Licitații UE: {len(lots)} loturi, {len(cands)} se închid curând, {checked} verificate pe OLX, {sent} alerte."
        + (" Respinse: " + ", ".join(f"{k} {v}" for k, v in no.most_common(6)) if no else ""))
    return sent


PICKUP_RE = re.compile(r"\b(olx |autovit|auto|masina|atv|moto|motocicleta|scuter|semineu|mobilier|canapea|pick-up|"
                       r"generator|tractor|remorca|barca|rulota|frigider|masina de spalat|dulap)", re.I)


def needs_pickup(search, name):
    if "ridicare" in search:
        return bool(search["ridicare"])
    return bool(search.get("autovit")) or bool(PICKUP_RE.search(name or ""))


def model_comparables(cfg, q, budget):
    """Anunțuri OLX pentru exact modelul identificat; cache 3 zile în baza de date (audit H1)."""
    if DBX:
        q_key = "detalii:" + q                    # cheie nouă: listele vechi nu aveau detaliile din descriere
        hit = DBX.cache_get(q_key)
        if hit is not None:
            return hit
    if budget["left"] <= 0:
        return []
    budget["left"] -= 1
    try:
        comps, _ = olx_comparables(cfg, q)
    except Exception as e:
        log("[comparabile] nu am putut citi:", why(e))
        return []
    comps = [{"url": c["url"], "title": c["title"][:120], "price": c["price"], "source": "olx.ro",
              "year": c.get("year", ""), "state": c.get("state", ""), "seen": int(time.time()), "facts": c.get("facts", "")} for c in comps][:40]
    if DBX:
        DBX.cache_put(q_key, comps)
    time.sleep(random.uniform(1.5, 2.5))
    return comps


def handle_command(st, cfg, text):
    s = st["settings"]
    parts = text.strip().split()
    cmd, args = parts[0].lower().split("@")[0], parts[1:]
    pct = s.get("deal_pct", cfg["defaults"].get("deal_pct", 25))
    zona_txt = f"{s.get('zona') or 'toată țara'}{' + ' + str(s.get('raza_km', 50)) + ' km' if s.get('zona') else ''}"

    if cmd in ("/start", "/ajutor", "/help"):
        return HELP.format(pct=pct, zona=zona_txt)
    if cmd == "/invita":
        return invite_text(st)
    if cmd == "/prieteni":
        return friends_text(st)
    if cmd == "/scoate":
        return friend_out(st, args)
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
    if cmd in ("/surse", "/sources"):
        return Health(st).report()
    if cmd in ("/surse_noi", "/sursenoi"):
        return new_sources_text(st)
    if cmd in ("/stats", "/statistici"):
        return stats_text(st)
    if cmd in ("/salvate", "/watchlist"):
        wl = st.get("watchlist", [])
        if args and args[0].lower() in ("sterge", "goleste"):
            st["watchlist"] = []
            return "🗑 Lista de salvate a fost golită."
        if not wl:
            return "⭐ Nu ai nimic salvat. Apasă ⭐ Salvez sub o alertă."
        return "⭐ SALVATE\n" + "\n".join(f"{i}. {w.get('t', '')} · {fmt(w.get('p') or 0)}{' → ' + fmt(w['now']) if w.get('now') and w['now'] != round(w.get('p') or 0) else ''} lei · profit ~{fmt(w.get('pr') or 0)} lei{' · ❌ nu mai e activ' if w.get('gone') else ''}\n   {w.get('u', '')}"
                                           for i, w in enumerate(wl[-15:], 1)) + "\n\n/salvate sterge – golește lista"
    if cmd in ("/setari", "/settings"):
        return settings_cmd(st, cfg, args)
    if cmd == "/anunt":
        return anunt_text(st, cfg, args)
    if cmd == "/import":
        return import_cmd(st, cfg, args)
    if cmd == "/pause":
        cmd = "/pauza"
    if cmd == "/resume":
        cmd = "/porneste"
    if cmd == "/pauza":
        s["pauza"] = True
        return "⏸ Alerte oprite. Scrie /porneste ca să le reiei."
    if cmd == "/porneste":
        s["pauza"] = False
        return "▶️ Alerte pornite."
    if cmd in ("/site", "/siteuri"):
        return site_cmd(st, args)
    if cmd == "/magazine":
        return magazine_cmd(st, args)
    if cmd == "/oferte":
        t = rfeeds.digest(st.get("rss", {}), only_new=False)
        if t:
            send(st, t, html=True)
            return ""
        return "Încă nu am oferte din sursele publice."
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
        pid = DBX.add_purchase(None, ce[:60], pret) if DBX else None
        st.setdefault("jurnal", []).append({"ce": ce[:60], "cumparat": pret, "t_cumparat": time.time(), "pid": pid})
        return f"📦 Notat #{len(st['jurnal'])}: {ce} cu {fmt(pret)} lei. Când îl vinzi: /vandut {len(st['jurnal'])} PREȚ"
    if cmd == "/vandut":
        try:
            nr, pret = int(args[0]), int(re.sub(r"\D", "", args[1]))
            x = st["jurnal"][nr - 1]
        except Exception:
            return "Scrie așa: /vandut 1 3100 (numărul din /profit și prețul de vânzare; dacă ai plătit livrare sau comision, adaugă suma: /vandut 1 3100 25)"
        fees = (money(args[2]) or 0) if len(args) > 2 else 0
        x["vandut"], x["t_vandut"], x["taxe"] = pret, time.time(), fees
        x.pop("pierdut", None)
        if DBX and x.get("pid"):
            DBX.add_sale(x["pid"], pret, fees=fees)
        p = capital.gain(x)
        return f"✅ {x['ce']}: profit net {'+' if p >= 0 else ''}{fmt(p)} lei" + (f" (după costuri de {fmt(capital.costs(x) + fees)} lei)" if capital.costs(x) + fees else "") + ". Vezi totul cu /profit"
    if cmd == "/cost":
        return cost_cmd(st, args)
    if cmd == "/pierdut":
        return lost_cmd(st, args)
    if cmd == "/stoc":
        return stock_text(st)
    if cmd == "/capital":
        return capital_text(st, args)
    if cmd in ("/alege", "/compara_oferte"):
        return choose_cmd(st, args)
    if cmd in ("/bilant", "/bilanț"):
        return balance_text(st)
    if cmd in ("/simulare", "/simuleaza"):
        return simulate_text(st, args)
    if cmd == "/aduc":
        return bring_cmd(st, cfg, args)
    if cmd in ("/laborator", "/lab"):
        return lab.text(DBX, fmt) if DBX else "Baza de date nu e pornită."
    if cmd == "/trimit":
        return send_cmd(st, args)
    if cmd == "/evolutie":
        return reports.evolution(DBX, rident.identify(" ".join(args)), fmt) if DBX and args else "Scrie așa: /evolutie iphone 13 128gb"
    if cmd == "/subevaluate":
        return reports.under(DBX, fmt) if DBX else "Apar după prima scanare."
    if cmd == "/oportunitati":
        return "💡 OPORTUNITĂȚI\n\n" + opportunity.text(opportunity.report(DBX, limit=7, auctions=auction_ideas(st)), fmt) if DBX else "Apar după prima scanare."
    if cmd == "/propuneri":
        return proposals_text(st)
    if cmd == "/decizii":
        return decisions_text(st, args)
    if cmd == "/profit":
        return profit_text(st)
    if cmd == "/top":
        return top_text(st, cfg) or "Încă nu am oferte azi. Revin."
    if cmd == "/status":
        return st.get("last_status", "Încă nu am rulat.")
    if cmd in ("/compar", "/compara"):
        return compar_text(cfg, " ".join(args))
    if cmd == "/pret":
        return pret_text(st, cfg, " ".join(args))
    if cmd == "/palet":
        return palet_text(st, cfg, text)
    return "Nu cunosc comanda. Scrie /ajutor."


def process_updates(st, cfg):
    try:
        return _process_updates(st, cfg)
    finally:
        _REPLY["thread"] = None


def _process_updates(st, cfg):
    if not TOKEN:
        return
    r = tg("getUpdates", offset=st.get("tg_offset", 0), timeout=0, allowed_updates=["message", "my_chat_member", "callback_query"])
    owner = os.environ.get("TELEGRAM_CHAT_ID") or st.get("owner")
    if owner and st.get("menu") != len(OWNER_MENU) and set_menu(owner, OWNER_MENU):
        st["menu"] = len(OWNER_MENU)
    for u in r.get("result", []):
        st["tg_offset"] = u["update_id"] + 1
        cq = u.get("callback_query")
        if cq:
            who = str((cq.get("from") or {}).get("id"))
            if cq.get("data", "").startswith("tk|"):
                if who == str(owner) or who in friends.all_of(st):
                    handle_take(st, cq, who, (friends.all_of(st).get(who) or {}).get("name") or (cq.get("from") or {}).get("first_name") or "Prietenul tău")
                continue
            if owner and str(owner) in (who, str(((cq.get("message") or {}).get("chat") or {}).get("id"))):
                {"pr": handle_proposal, "sn": handle_source}.get(cq.get("data", "")[:2], handle_feedback)(st, cq)
            continue
        mcm = u.get("my_chat_member") or {}
        ch = mcm.get("chat") or {}
        if ch.get("type") == "channel":
            if not owner or str((mcm.get("from") or {}).get("id")) != str(owner):
                continue                     # oricine poate adăuga botul în canalul lui; doar proprietarul îl schimbă pe al nostru
            status = (mcm.get("new_chat_member") or {}).get("status")
            if status == "administrator":
                st["channel"] = {"id": ch.get("id"), "username": ch.get("username"), "title": ch.get("title")}
                link = f"t.me/{ch['username']}" if ch.get("username") else "(canal privat)"
                if owner:
                    tg("sendMessage", chat_id=owner, text=f"📢 Sunt admin în canalul „{ch.get('title')}” – {link}.\n"
                       "Voi posta acolo doar oferte din surse care permit publicarea (feed-urile de afiliat), nu anunțuri copiate de pe OLX/Autovit.")
            elif status in ("left", "kicked") and (st.get("channel") or {}).get("id") == ch.get("id"):
                st.pop("channel", None)
            continue
        msg = u.get("message") or {}
        chat = str((msg.get("chat") or {}).get("id") or "")
        if not chat:
            continue
        if not owner:
            if _LOADED["listings"]:                         # există memorie, dar fără proprietar: nu îl alegem pe primul care scrie
                log("Memoria nu are proprietar. Pune TELEGRAM_CHAT_ID în GitHub Secrets.")
                continue
            owner = st["owner"] = chat
            log("Proprietar Telegram setat.")
        if chat != str(owner):
            friend_message(st, cfg, owner, chat, msg)      # prieten invitat; pe oricine altcineva îl ignorăm
            continue
        _REPLY["thread"] = msg.get("message_thread_id")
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
            if text.lower().startswith(("/palet", "/pret", "/compar")) and len(text.split()) > 1:
                tg("sendMessage", chat_id=owner, text="⏳ Verific prețurile pe OLX, durează 1–2 minute...")
            if text.lower().split()[0].split("@")[0] in ("/dashboard", "/raport"):
                if not DBX:
                    tg("sendMessage", chat_id=owner, text="Dashboard-ul apare după prima scanare.")
                    continue
                html_doc = rdash.render(DBX, st.get("source_health", {}), st=st, cfg=eff_cfg(cfg, st))
                send_document(owner, f"radar-dashboard-{time.strftime('%Y%m%d-%H%M')}.html", html_doc.encode("utf-8"),
                              "📊 Dashboard Radar Deals. Deschide fișierul în browser.")
                continue
            if text.lower().startswith(("/import", "/anunt")) and len(text.split()) > 1:
                tg("sendMessage", chat_id=owner, text="⏳ Analizez și caut comparabile pe OLX...")
            st.pop("_last_import", None)
            reply = handle_command(st, cfg, text)
            imp = st.pop("_last_import", None)
            parts = pieces(reply or "")                          # unele comenzi își trimit singure mesajul
            for i, part in enumerate(parts, 1):
                tg("sendMessage", chat_id=owner, text=part, **({"reply_markup": deal_buttons(st, imp)} if imp and i == len(parts) else {}))
    if st.get("channel") and not st.get("welcome_posted"):
        if post_channel(st, WELCOME, kind="welcome"):
            st["welcome_posted"] = True
            if owner:
                tg("sendMessage", chat_id=owner, text="📢 Am publicat mesajul de bun venit în canal. De acum postez acolo licitațiile din insolvență (max. 5 pe zi), iar după aprobarea la magazine și ofertele cu linkul tău de afiliat.")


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
        lines.append(f"{i}. {x['title'][:60]}\n   {fmt(x['price'])} lei · -{x['below']}% · profit net ~{fmt(x['profit'])} lei"
                     + (f" · ROI {x['roi']}% · scor {x['score']}" if 'roi' in x else "") + f" {x['dem']}"
                     + (f" · {x['loc']}" if x.get("loc") else "") + f"\n   {x['url']}")
    return "🏆 TOP 10 oferte de azi\n(ordonate după Deal Score)\n\n" + "\n".join(lines)


def ro_hour():
    from zoneinfo import ZoneInfo
    from datetime import datetime
    return datetime.now(ZoneInfo("Europe/Bucharest")).hour


def awake_hours(since, now=None) -> float:
    """Câte ore din interval cad ziua, între 8 și 23, ora României."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    a, b = (datetime.fromtimestamp(t, ZoneInfo("Europe/Bucharest")) for t in (since, now or time.time()))
    out, day = 0.0, a.replace(hour=0, minute=0, second=0, microsecond=0)
    while day <= b:
        out += max(0.0, (min(b, day.replace(hour=23)) - max(a, day.replace(hour=8))).total_seconds() / 3600)
        day += timedelta(days=1)
    return out


def near_text(hours):
    near = DBX.near_misses(hours=hours, n=3)
    if not near:
        return ""
    return "\n\nAproape de prag (nu le-am trimis ca alerte):\n" + "\n".join(
        f"• {(x['title'] or '')[:60]} – {fmt(x['price'])} lei, profit estimat ~{fmt(x['profit_net'])} lei ({', '.join(x['why'])})\n  {x['url']}" for x in near)


def activity_text(hours):
    a = DBX.activity(hours)
    return f"Ultimele {hours} ore: {a['scanari']} scanări, {fmt(a['noi'])} anunțuri noi, {a['alerte']} alerte."


def send_evening(st):
    best = DBX.best_alerts(hours=24, n=3)
    rows, lines = [], []
    for i, x in enumerate(best, 1):
        fid = _remember(st, {"n": x["search"], "l": x["listing_id"], "a": x["id"], "t": x["title"], "p": x["price"], "u": x["url"]})
        state = {1: " · încă activ", 0: " · nu mai e activ"}.get(x["active_check"], "")
        lines.append(f"{i}. {'🟢 ' + x['grade'] + ' · ' if x['grade'] in ('A', 'B') else '' if x['passed'] and not x['grade'] else '🟡 '}{(x['title'] or '')[:70]}\n   {fmt(x['price'])} lei · profit net estimat ~{fmt(x['profit_net'])} lei"
                     f"{state}\n   {x['url']}")
        rows.append([{"text": f"{i}. {CALL_ACTIONS[k][1]}", "callback_data": f"fz|{k}|{fid}"} for k in ("c", "n")])
    tail = "".join(f"\nDupă {h} h (ultimele 7 zile): {v['gone']} din {v['gone'] + v['active']} anunțuri nu mai erau active."
                   for h, v in sorted(DBX.check_summary(days=7).items()) if v["gone"] + v["active"])
    head = "🌙 Cele mai bune de azi. Ai fi sunat?\n\n" + "\n".join(lines) if best else "🌙 Azi nicio ofertă nu a trecut filtrele."
    send(st, head + "\n\n" + activity_text(24) + ("" if len(best) >= 3 else near_text(24))
         + (("\n" + tail + " E doar un indiciu, nu o dovadă de vânzare.") if tail else ""), {"inline_keyboard": rows} if rows else None)
    for line in rquality.encrypted_report(DBX, hours=24):
        log(line)


def maybe_send_digest(st, cfg):
    """Două mesaje la oră fixă, mereu: dimineața (după 8) ce s-a găsit peste noapte, seara (după 20) cele mai bune 3 cu vot."""
    h = ro_hour()
    if not DBX or st["settings"].get("pauza"):
        return
    if 8 <= h < 12 and st.get("morning_day") != today():
        st["morning_day"] = today()
        send(st, "☀️ Bună dimineața. " + activity_text(12) + near_text(12))
    if h >= 20 and st.get("evening_day") != today():
        st["evening_day"] = today()
        send_evening(st)
    day = datetime.date.fromisoformat(today())
    if day.weekday() == 6 and h >= 18 and st.get("week") != today():
        st["week"] = today()
        send(st, reports.weekly(DBX, st, fmt, auctions=auction_ideas(st)))
    if day.day == 1 and h >= 9 and st.get("luna") != today()[:7]:
        st["luna"] = today()[:7]
        send(st, reports.monthly(DBX, st, fmt, (day - datetime.timedelta(days=1)).isoformat()[:7]))


def auction_ideas(st, days=7) -> list:
    """Licitațiile trimise în ultima săptămână care porneau mult sub piață, pentru raportul de oportunități."""
    rows = sorted((x for x in st.get("lic_log", []) if x[0] > time.time() - days * 86400), key=lambda x: x[3] / x[4])
    return [opportunity.item("licitații", x[2], f"pornește de la {fmt(x[3])} lei, pe OLX/Autovit se cere ~{fmt(x[4])} lei ({x[1]})", capital=x[3], profit=None, risk="prețul poate crește la licitare; bunul se ia fără garanție", effort="mare", advice="mergi la vizionare și pune-ți o limită înainte", score=(x[4] - x[3]) / 1000) for x in rows[:3]]


def note_auctions(st, rows, source):
    """Ține minte licitațiile cu piață cunoscută. rows: [(titlu, cost, mediană, link)]."""
    st["lic_log"] = (st.get("lic_log") or [])[-60:] + [[int(time.time()), source, t, round(c), round(m), u] for t, c, m, u in rows]


def saved_step(st, n=4, every=12 * 3600):
    """Produsele salvate cu ⭐: îți scrie când unul se ieftinește și ține minte care nu mai sunt active."""
    todo = sorted((w for w in st.get("watchlist", []) if not w.get("gone") and site_of(w.get("u", "")) in ("olx.ro", "autovit.ro") and time.time() - w.get("chk", 0) > every), key=lambda w: w.get("chk", 0))[:n]
    for i, w in enumerate(todo):
        if i:
            time.sleep(random.uniform(1.5, 2.5))
        w["chk"] = int(time.time())
        if not allowed_by_robots(w["u"]):
            continue
        try:
            r = requests.get(w["u"], headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30)
        except requests.RequestException:
            continue
        if r.status_code in (404, 410) or (r.status_code == 200 and not AD_LINK[site_of(w["u"])].search(r.url)):
            w["gone"] = True
            continue
        d = (carcheck.parse_autovit if site_of(w["u"]) == "autovit.ro" else adcheck.parse_detail)(r.text) if r.status_code == 200 else {}
        price = d.get("price") and (d["price"] * DBX_EUR["v"] if d["cur"] == "EUR" else d["price"])
        old = w.get("now") or w.get("p") or 0
        if desc := rident.norm_text(d.get("desc") or ""):                 # ținem doar o amprentă și avertismentele, nu textul
            mark, (why, warn) = zlib.crc32(desc.encode()), adcheck.judge(d["desc"], w.get("t", ""), price or 0)
            says = ([why] if why else []) + warn
            if w.get("h") not in (None, mark):
                new = [x for x in says if x not in (w.get("says") or [])]
                send(st, f"✏️ Vânzătorul a schimbat descrierea la un produs salvat\n{w.get('t', '')}" + (f"\n⚠️ Nou în text: {'; '.join(new)}" if new else "\nNu am găsit niciun avertisment nou, dar recitește-o înainte să suni.") + f"\n{w['u']}")
            w["h"], w["says"] = mark, says[:6]
        if price and old and price <= old - max(30, 0.03 * old):
            send(st, f"📉 Un produs salvat s-a ieftinit\n{w.get('t', '')}\n{fmt(old)} → {fmt(price)} lei" + (f"\n🎯 Revânzare prudentă: {fmt(w['r'])} lei" if w.get("r") else "") + f"\n{w['u']}")
        if price:
            w["now"] = round(price)
    return len(todo)


def stock_risks(st, drop=0.10) -> int:
    """O dată pe zi: un produs cumpărat care nu mai acoperă banii la o vânzare rapidă, sau stă de prea mult timp. Câte un mesaj de fiecare fel, nu în fiecare zi."""
    n = 0
    for i, x in enumerate(st.get("jurnal", []), 1):
        if capital.gain(x) is not None or not (now := stock_price(x["ce"])):
            continue
        days, paid, told = (time.time() - x["t_cumparat"]) / 86400, x["cumparat"] + capital.costs(x), x.setdefault("spus", [])
        x.setdefault("piata", now["cerut"])
        fell = 1 - now["cerut"] / x["piata"] if x["piata"] else 0
        for key, hit, text in (("scade", fell >= drop, f"prețul cerut pe piață a scăzut cu {fell:.0%} de când l-ai cumpărat ({fmt(x['piata'])} → {fmt(now['cerut'])} lei)"),
                               ("vechi", days > capital.SLOW, f"stă de {days:.0f} zile. Cu 5% sub prețul obișnuit, anunțurile pleacă de ~2,6 ori mai repede decât cu 5% peste: {fmt(0.95 * now['cerut'])} lei")):
            if hit and key not in told:
                told.append(key)
                send(st, f"⚠️ Risc în stoc: {x['ce'][:60]}\n{text}\nTe-a costat {fmt(paid)} lei; repede l-ai da cu ~{fmt(now['rapid'])}. La vânzare: /vandut {i} PREȚ")
                n += 1
    return n


def price_fell(url, price) -> bool:
    """Un preț mai mic, văzut la o recitire: intră în istoric, iar anunțul se judecă din nou. O scădere nu urcă anunțul în listă, deci altfel nu s-ar vedea."""
    if not DBX or not price:
        return False
    hit = sum(DBX.c.execute(f"UPDATE {t} SET price=? WHERE url=? AND price*0.98>=?", (round(price), url, price)).rowcount for t in ("cars", "motos"))
    x = DBX.c.execute("SELECT id, title, last_price, location, condition, facts, search FROM listings WHERE url=? ORDER BY last_seen DESC LIMIT 1", (url,)).fetchone()
    if x and price <= 0.98 * x["last_price"] and (lst := normalize({"url": url, "title": x["title"], "price": round(price), "location": x["location"], "state": x["condition"], "facts": x["facts"]}, x["search"])):
        DBX.upsert_listing(lst)
        DBX.c.execute("DELETE FROM looks WHERE id=?", (x["id"],))
        hit += 1
    return hit > 0


def page_price(url, html):
    """Prețul în lei de pe pagina unui anunț OLX sau Autovit; None când nu se citește."""
    d = (carcheck.parse_autovit if site_of(url) == "autovit.ro" else adcheck.parse_detail)(html) or {}
    return d.get("price") and (d["price"] * DBX_EUR["v"] if d.get("cur") == "EUR" else d["price"])


def listing_state(url):
    """1 = activ, 0 = scos, None = nu știm. „Scos” doar pe dovadă clară (404/410 sau redirecționare de la anunț)."""
    if not allowed_by_robots(url):
        return None
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30)
    except requests.RequestException:
        return None
    site = site_of(url)
    if r.status_code in (404, 410) or r.status_code == 200 and site and not AD_LINK[site].search(r.url):
        DBX and DBX.vanished(url)
        return 0
    if r.status_code != 200:
        return None
    # OLX pune oferta în JSON-LD; Autovit ține anunțul în __NEXT_DATA__. Până la 3.0, orice mașină activă de pe Autovit ieșea „nu știm”
    if not (re.search(r'"@type"\s*:\s*"(?:Offer|AggregateOffer)"', r.text) or site == "autovit.ro" and carcheck.parse_autovit(r.text)):
        return None
    if site:
        safe("Preț recitit", lambda: price_fell(url, page_price(url, r.text)))
    return 1


def tell_cheaper(st, lid, least=0.05) -> bool:
    """O ofertă trimisă deja, încă activă, la care vânzătorul a mai lăsat din preț. O dată pe scădere; nu și la cele marcate ca false, ignorate, cumpărate sau salvate (acelea au mesajul lor)."""
    x = DBX.c.execute("SELECT title, url, search, last_price, alerted_price FROM listings WHERE id=?", (lid,)).fetchone()
    if not x or not x["alerted_price"] or x["last_price"] > (1 - least) * x["alerted_price"] or any(w.get("u") == x["url"] for w in st.get("watchlist", [])):
        return False
    if DBX.c.execute("SELECT 1 FROM deal_feedback WHERE listing_id=? AND action IN ('false', 'ignore', 'bought')", (lid,)).fetchone():
        return False
    was, now = x["alerted_price"], x["last_price"]
    a = DBX.c.execute("SELECT conservative FROM deal_analyses WHERE listing_id=? AND alerted=1 ORDER BY id DESC LIMIT 1", (lid,)).fetchone()
    DBX.c.execute("UPDATE listings SET alerted_price=? WHERE id=?", (now, lid))
    send(st, f"📉 O ofertă trimisă s-a ieftinit\n{x['title']}\n{fmt(was)} → {fmt(now)} lei (−{1 - now / was:.0%})" + (f"\n🎯 Revânzare prudentă, la data alertei: {fmt(a['conservative'])} lei" if a and a["conservative"] else "") + f"\n{x['url']}", topic=topics.of(x["search"] or "", x["title"]))
    return True


def check_alerted(st, limit=6):
    """La 24 h și 72 h după alertă notăm dacă anunțul mai e activ. Puține cereri pe scanare, cu pauză între ele."""
    if not DBX:
        return 0
    todo = DBX.due_checks(limit=limit)
    for i, x in enumerate(todo):
        if i:
            time.sleep(random.uniform(1.5, 2.5))
        state = listing_state(x["url"])
        DBX.save_check(x["listing_id"], x["hours"], state)
        if state:
            safe("Ofertă ieftinită", tell_cheaper, st, x["listing_id"])
    if todo:
        log(f"Verificate după alertă: {len(todo)} anunțuri.")
    return len(todo)


def product_step(st, n=12):
    """O dată pe zi trece prețul fiecărui produs în catalog. La fiecare scanare verifică vreo 12 anunțuri obișnuite, ca să aflăm cât de repede se vând."""
    if not DBX:
        return None
    if (DBX.cache_get("catalog_zi", 3 * 86400) or "") != today():
        t0 = time.time()
        if old := catalog.backfill(DBX):                                  # o singură dată: prețul pe zile dinainte de catalog
            log(f"Istoricul de preț refăcut din anunțurile păstrate: {old} rânduri ({time.time() - t0:.0f} s).")
        k = catalog.update(DBX)
        DBX.cache_put("catalog_zi", today())
        safe("Diferențe pe zone", opportunity.regions, DBX, None, 0)     # o dată pe zi, ca /oportunitati și tabloul să răspundă imediat
        safe("Reparații rentabile", opportunity.repairs, DBX, None, 0)
        safe("Viteza categoriilor", resale.learn, DBX)
        safe("Laborator", lab.step, DBX)
        safe("Risc în stoc", stock_risks, st)
        log(f"Catalog: {k} produse cu preț notat azi ({time.time() - t0:.0f} s).")
    done = gone = 0
    for i, x in enumerate(survey.pick(DBX, n) + (safe("Viteza vehiculelor", survey.pick_vehicles, DBX) or [])):
        if i:
            time.sleep(random.uniform(1, 2))
        state = listing_state(x["url"])
        if state is None:
            continue
        survey.record(DBX, x, not state)
        done, gone = done + 1, gone + (not state)
    log(f"Viteza de vânzare: {done} anunțuri verificate, {gone} dispărute.")
    return done


# ---------------- logica de deal ----------------
FAKE = re.compile(r"\b(?:nu (?:sunt|e|este|is|îs) (?:un )?original|neorigin|tip original|calitate aaa|1:1\b|clona\b|clonă\b)")


FILLER = re.compile(r"([1-8])\1{2,}|1234\d*")            # 1111 lei, 1234 lei: vânzătorul nu a scris prețul adevărat


def is_junk(ad, search, defaults, check_promoted=True):
    t = ad["title"].lower()
    if FILLER.fullmatch(str(round(ad["price"]))) or FAKE.search(t) or ad.get("bad"):       # „bad” = descrierea spune defect, piese, blocat sau copie
        return True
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


def same_age(ad, comps, strict=False, back=1):
    """Scoate comparabilele de alt an (BMW 2003 nu se compară cu BMW 2015). Anul vine din anunț sau din titlu.
    strict (mașini): comparabilele fără an cunoscut nu intră deloc."""
    def yr(x):
        y = str(x.get("year") or "")
        if not re.fullmatch(r"(19[89]|20[0-3])\d", y):
            m = re.search(r"\b(19[89]\d|20[0-3]\d)\b(?!\s*(?:km|lei|ron|euro|mah|w)\b)", x.get("title", ""), re.I)
            y = m.group(1) if m else ""
        return int(y) if y else None
    me = yr(ad)
    if me is None:
        return [] if strict else comps
    return [c for c in comps if (-1 <= me - yr(c) <= back if yr(c) else not strict)]


def _num(x):
    d = re.sub(r"\D", "", str(x or ""))
    return int(d) if d else None


VEH_KEYS = ("url", "title", "price", "year", "km", "fuel", "hp", "cc", "gear", "body", "sport", "sport_desc", "var", "awd", "rhd")


def vehicle_pool(name, ads, now=None):
    """Mașinile văzute în ultimele 45 de zile pentru același model, de pe OLX și Autovit la un loc (max. 500)."""
    now = int(now or time.time())
    model = re.sub(r"^(OLX|Autovit) ", "", name)
    pool = {}
    for key in ("veh:Autovit " + model, "veh2:" + model):      # vechea listă OLX nu avea puterea și putea avea anul drept preț
        for x in (DBX.cache_get(key, 45 * 86400, now) or []) if DBX else []:
            if now - x.get("ts", 0) <= 45 * 86400:
                pool[x["url"]] = x if "awd" in x else vehicle.enrich(x)      # listele vechi nu aveau versiunea
    for a in ads:
        pool[a["url"]] = {**{k: a.get(k) for k in VEH_KEYS}, "ts": now}
    out = sorted(pool.values(), key=lambda x: -x["ts"])[:500]
    if DBX:
        DBX.cache_put("veh2:" + model, out, now)
    return out


AUTOVIT_FUEL = {"lpg": "petrol-lpg"}


def car_market(cfg, name, ad, budget):
    """Caută pe Autovit exact mașina asta (model, an sau cu unul mai veche, combustibil, putere ±12%). Rezultatul rămâne 3 zile."""
    model = re.sub(r"^(OLX|Autovit) ", "", name)
    slug_ = next((x["autovit"].split("?")[0] for x in cfg.get("autopilot", []) if x.get("autovit") and x.get("name") == "Autovit " + model), None)
    if not slug_ or not vehicle.complete(ad):
        return []
    y, hp = _num(ad["year"]), _num(ad["hp"])
    key = f"vehq:{slug_}:{y}:{ad['fuel']}:{round(hp / 5) * 5}"
    if (hit := DBX.cache_get(key) if DBX else None) is not None:
        return hit
    if budget["left"] <= 0:
        return []
    f = lambda k, v: f"&search%5Bfilter_{k}%5D={v}"
    url = (f"https://www.autovit.ro/autoturisme/{slug_}/de-la-{y - 1}?" + (f("float_year%3Ato", y).lstrip("&")) + f("enum_fuel_type", AUTOVIT_FUEL.get(ad["fuel"], ad["fuel"]))
           + f("float_engine_power%3Afrom", int(hp * 0.88)) + f("float_engine_power%3Ato", round(hp * 1.12)))
    if not allowed_by_robots(url):
        return []
    budget["left"] -= 1
    try:
        ads = [{k: a.get(k) for k in VEH_KEYS} for a in get_listings(fetch(url), url, float(cfg["defaults"].get("eur_to_lei", 5.0))) if not is_junk(a, {}, cfg["defaults"], False)]
    except Exception as e:
        log(f"[mașini {model}] nu am putut citi piața:", type(e).__name__)
        return []
    if DBX:
        DBX.cache_put(key, ads)
    time.sleep(random.uniform(1.5, 2.5))
    return ads


def normalize_source(url):
    return (urlparse(url).netloc or "").lower().removeprefix("www.")


def vehicle_comps(ad, pool, wider=False):
    """Mașini comparabile: același model, versiune, motor, putere și cutie (radar/vehicle.py), din același an sau cu un an mai veche,
    cu cel puțin 80% din kilometrii ei. Una mai nouă (poate altă generație) sau mult mai puțin rulată ar umfla prețul.
    wider: și mașini cu până la 3 ani mai vechi sau mai rulate. Ele costă mai puțin, deci comparația rămâne prudentă
    (28.12.2026, 1.088 de mașini: mediana lor e la 93% din cea strictă)."""
    km, year = _num(ad.get("km")), _num(ad.get("year"))
    if not vehicle.complete(ad):
        return []
    out, twins = [], set()
    top = max(2 * km, km + 40000) if wider else max(1.4 * km, km + 15000)
    for c in same_age(ad, pool, strict=True, back=3 if wider else 1):
        ck = _num(c.get("km"))
        if (key := (_num(c.get("year")), ck, round(c["price"], -2))) in twins:
            continue                                       # aceeași mașină pe OLX și pe Autovit e o singură dovadă
        if ck == km and ck % 1000 and year == _num(c.get("year")):
            continue                                       # aceiași kilometri la unitate: aceeași mașină, pusă și pe celălalt site
        if c["url"] == ad["url"] or not ck or not min(0.8 * km, km - 10000) <= ck <= top or (_num(c.get("year")) or 0) > year or not vehicle.comparable(ad, c):
            continue
        twins.add(key)
        out.append({"url": c["url"], "title": c["title"], "price": c["price"], "source": normalize_source(c["url"]), "match": 0.85,
                    "year": str(c.get("year") or ""), "car": vehicle.label(c)})
    same = [c for c in out if c["year"] == str(ad.get("year"))]
    return same if len(same) >= 6 else out


def alike(idt, exclude_id="", days=45) -> list:
    """Anunțurile văzute de noi care pot fi același produs. Fără cod sau variantă, căutăm după cuvintele din titlu, ca înainte."""
    return DBX.similar(idt, exclude_id, days) if catalog.keys(idt) else DBX.history_comps((idt.query or "").split(), exclude_id, days)


def with_history(lst, idt, comps, ad, cfg, min_used=8, own="", **kw):
    """Analiza obișnuită; dacă are sub 8 comparabile, o reface adăugând istoricul propriu de anunțuri OLX."""
    offers = shopdb.find(DBX, idt, exclude=own) if DBX and idt.query and idt.identifiable else []
    kw = {"identity": idt, "gone": survey.gone_prices(DBX, idt.fingerprint) if DBX else (), **kw}
    an = ranalyze.analyze(lst, comps, cfg=cfg, offers=offers, **kw)
    an.rows = list(comps) + offers
    if not DBX or not idt.query or (an.estimate.used >= min_used and an.estimate.basis != "mixt"):
        return an
    have = {c["url"] for c in comps}
    extra = [c for c in alike(idt, lst.id) if c["url"] not in have
             and not is_junk({**c, "promoted": False}, {}, cfg.get("defaults", {}), False)]
    extra = same_age(ad, extra, strict=False)
    if not extra:
        return an
    an2 = ranalyze.analyze(lst, comps + extra, cfg=cfg, offers=offers, **kw)
    an2.rows = an.rows = an.rows + extra
    better = an2.estimate.used > an.estimate.used or (an.estimate.basis == "mixt" and an2.estimate.basis not in ("", "mixt"))
    return an2 if better else an


def compare_block(lst, an):
    """Același produs pe stări și locul ofertei între ele; "" la mașini sau când nu avem cu ce compara."""
    if not getattr(an, "rows", None):
        return ""
    mk = compare.market(an.identity, an.rows)
    return compare.block(compare.state_of(lst.title, (lst.extra or {}).get("state", "")) or "folosit", lst.price, mk, fmt, lst.url)


def cheaper(ad) -> bool:
    """Un anunț văzut deja, reapărut în listă cu un preț mai mic: vânzătorul îl „reactualizează” odată cu scăderea. Îl săream, fiindcă linkul era cunoscut."""
    for table, col in (("cars", "price"), ("motos", "price"), ("listings", "last_price")) if DBX else ():
        if (r := DBX.c.execute(f"SELECT {col} FROM {table} WHERE url=?", (ad["url"],)).fetchone()) and r[0]:
            return ad["price"] <= 0.97 * r[0]
    return False


def new_pages(st, name, urls_of, cfg, max_pages, stop=0.25):
    """Citește de la cele mai noi anunțuri în jos, până dă de unele deja văzute. Întoarce anunțurile noi și pe cele ieftinite între timp."""
    seen = st.setdefault("wide_seen", {}).setdefault(name, [])
    known, out, got = set(seen), [], set()
    for p in range(1, max_pages + 1):
        url = urls_of(p)
        if not allowed_by_robots(url):
            break
        try:
            ads = get_listings(fetch(url), url, float(cfg["defaults"].get("eur_to_lei", 5.0)))
        except Exception as e:
            log(f"[{name}] nu am putut citi pagina {p}:", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))
            break
        fresh = [a for a in ads if not a.get("promoted") and a["url"] not in got and (a["url"] not in known or cheaper(a))]
        got |= {a["url"] for a in fresh}
        known |= {a["url"] for a in ads}
        out += fresh
        time.sleep(random.uniform(1.5, 2.5))
        pulse(st)
        if len(fresh) < stop * max(1, len(ads)):
            break
    st["wide_seen"][name] = list(dict.fromkeys(seen + [a["url"] for a in out]))[-1500:]
    return out


def olx_category(path, min_price):
    return lambda p: f"https://www.olx.ro/{path}/?search%5Border%5D=created_at:desc&search%5Bfilter_float_price:from%5D={min_price}" + (f"&page={p}" if p > 1 else "")


CAR_JUNK = {"exclude": ["piese", "dezmembrez", "dezmembrari", "motor complet", "cutie viteze", "jante", "anvelope"], "min_price": 6000, "max_km": 300000}


def segment(cfg, mk, year, fuel_, hp, budget):
    """Aceeași mașină pe Autovit: marcă, model, an sau cu unul mai veche, combustibil, putere ±12%. O dată la 3 zile."""
    key = f"seg:{mk}:{year}:{fuel_}:{round(hp / 5) * 5}"
    if not DBX or DBX.cache_get(key) is not None or budget["left"] <= 0:
        return False
    f = lambda k, v: f"&search%5Bfilter_{k}%5D={v}"
    url = (wide.autovit_url(mk, year - 1) + f("float_year%3Ato", year).lstrip("&") + f("enum_fuel_type", AUTOVIT_FUEL.get(fuel_, fuel_))
           + f("float_engine_power%3Afrom", int(hp * 0.88)) + f("float_engine_power%3Ato", round(hp * 1.12)))
    if not allowed_by_robots(url):
        return False
    budget["left"] -= 1
    try:
        ads = get_listings(fetch(url), url, float(cfg["defaults"].get("eur_to_lei", 5.0)))
    except requests.HTTPError as e:                       # model scris altfel pe Autovit: nu mai întrebăm 3 zile
        if e.response is not None and e.response.status_code == 404:
            DBX.cache_put(key, 0)
        return False
    except Exception:
        return False
    DBX.cache_put(key, 1)
    wide.save(DBX, [a for a in ads if not is_junk(a, CAR_JUNK, cfg["defaults"], False)])
    time.sleep(random.uniform(1.5, 2.5))
    return True


def turn(st, key, parts=0) -> int:
    """A câta felie din memorie vine la rând: la 24 de felii, fiecare vehicul se judecă din nou cam o dată la opt ore."""
    box = st.setdefault("felii", {})
    box[key] = (box.get(key, -1) + 1) % (parts or wide.PARTS)
    return box[key]


def wide_cars(cfg, st):
    """Mașinile noi de orice marcă, de pe OLX și Autovit, fiecare judecată față de aceeași mașină. Întoarce alerte pentru coadă."""
    if not DBX or not cfg["defaults"].get("cautare_larga"):
        return []
    n = int(cfg["defaults"].get("pagini_masini", 5))
    ads = new_pages(st, "Mașini OLX", olx_category(wide.CARS_OLX, 6000), cfg, n)
    ads += new_pages(st, "Mașini Autovit", lambda p: "https://www.autovit.ro/autoturisme?search%5Border%5D=created_at_first%3Adesc" + (f"&page={p}" if p > 1 else ""), cfg, n)
    ads = [a for a in ads if not is_junk(a, CAR_JUNK, cfg["defaults"], False)]
    for site in ("olx.ro", "autovit.ro"):
        mine = [a for a in ads if site in a["url"]]
        if len(mine) >= 20 and not any(a.get("mk") for a in mine) and st.get("no_model_day") != today():      # pagina se citește, dar marca și modelul nu: fără asta nicio mașină nu se judecă
            st["no_model_day"] = today()
            send(st, f"⚠️ Mașinile de pe {site} vin fără marcă și model, deci nu le pot compara. Probabil s-a schimbat pagina; până la reparare nu primești mașini de acolo.")
    new = wide.save(DBX, ads)
    budget = {"left": int(cfg["defaults"].get("piata_masini_pe_scanare", 30))}
    todo, names = wide.cheap_first(DBX, wide.waiting(DBX)), wide.models(DBX)
    out, near, judged_, asked, more, pools = [], [], [], 0, 0, {}

    def around(ad):
        k = (ad["mk"], ad["year"])
        if k not in pools:
            pools[k] = wide.pool(DBX, *k, back=2)
        return pools[k]
    for i, ad in enumerate(todo):
        if i % 50 == 0:
            pulse(st)
        if wide.misfiled(names, ad["mk"], ad["title"]):
            judged_.append(ad["url"])                       # trecută de vânzător la altă mașină: nu avem cu ce o compara
            continue
        comps = vehicle.market(ad, around(ad))
        if len(comps) < 6 and segment(cfg, ad["mk"], ad["year"], ad["fuel"], ad["hp"], budget):
            asked += 1
            for k in [k for k in pools if k[0] == ad["mk"]]:
                del pools[k]
            comps = vehicle.market(ad, around(ad))
        if len(comps) < 4:
            continue                                        # rămâne în așteptare: poate apar destule mașini la fel
        more += sum(c["year"] == str(ad["year"]) for c in comps) < 4
        judged_.append(ad["url"])
        q = judge_car(cfg, ad, comps, near=cfg["defaults"].get("masini_sub_piata"))
        if q:
            (near if q[3]["v"] == "aproape" else out).append(q)
    wide.done(DBX, judged_)
    near_add(st, near)
    late = late_vehicles(cfg, [a for a in wide.second(DBX, "cars", turn(st, "cars")) if not wide.misfiled(names, a["mk"], a["title"])], lambda a: vehicle.market(a, around(a)), judge_car, "Mașină văzută")
    out += late
    log(f"Mașini, toate mărcile: {len(ads)} anunțuri noi ({new} cu date complete), {len(todo)} de judecat, {len(judged_)} judecate ({more} cu prețuri aduse și de la alți ani), {asked} căutări de piață, {len(out)} candidate ({len(late)} la a doua privire), {len(near)} sub piață cu marjă mică.")
    return out


def late_vehicles(cfg, rows, market, judge, what) -> list:
    """A doua privire la vehicule. Fiecare se judeca o singură dată, la prima vedere, când în memorie erau poate patru la fel; acum sunt zece.
    Măsurat pe 1 ianuarie 2027: 51 treceau pragurile fără să fi fost vreodată candidate, iar 27 au rămas bune și după citirea anunțului."""
    out = []
    for ad in rows:
        comps = market(ad)
        if len(comps) < 6 or ad["price"] > 0.81 * robust_median([c["price"] for c in comps]):
            continue
        if (q := judge(cfg, ad, comps)) and q[3]["v"] != "aproape":
            days = max(1, round((time.time() - ad["first"]) / 86400))
            q[3]["note"] = f"🔁 {what} prima dată acum {days} zile, când aveam prea puține la fel ca să compar. E încă la vânzare: întreabă de ce."
            q[3]["late"] = 1
            out.append((q[0] - LATE, *q[1:]))
    return sorted(out, key=lambda q: -q[0])[:8]                # cele mai bune; restul se întorc la rând peste opt ore


def near_left(cfg, st, bike) -> int:
    """Câte alerte „sub piață” mai încap până la ora asta. Limita pe zi crește treptat de la 8 la 22, iar noaptea nu pleacă niciuna: altfel se termina până la 3 dimineața.
    Moto și ATV au limita lor, altfel mașinile ar ocupa tot."""
    c, box, h = cfg["defaults"].get("masini_sub_piata") or {}, st.setdefault("near", {}), ro_hour()
    if box.get("day") != today() or not box.get("paced"):
        box.update(day=today(), n=0, moto=0, paced=1)
    if not c or not 8 <= h <= 22:
        return 0
    return max(0, math.ceil(int(c.get("moto_pe_zi", 8) if bike else c.get("pe_zi", 15)) * (h - 7) / 15) - box.get("moto" if bike else "n", 0))


def near_queue(cfg, st):
    """Mașini mult sub piață, dar cu marjă mică de revânzare: puține pe scanare și pe zi, după alertele obișnuite."""
    c, box, take = cfg["defaults"].get("masini_sub_piata") or {}, st.setdefault("near", {}), []
    for bike in (False, True):                              # luăm câteva în plus: unele cad la citirea descrierii; limita pe scanare se aplică la trimitere
        if near_left(cfg, st, bike):
            take += [x for x in box.get("wait", []) if str(x[1]).startswith("Moto ") == bike][:4 * int(c.get("pe_scanare", 2))]
    box["wait"] = [x for x in box.get("wait", []) if x not in take]
    return [(*x[:3], {**x[3], "at": x[4]}) for x in take if time.time() - x[4] < 48 * 3600]


def backlog(st) -> list:
    """Ofertele care nu au încăput în limita pe oră. Cele sigure așteaptă cel mult 6 ore. Cele „de verificat” și „de reparat” cel mult 12 ore de zi: noaptea stau pe loc,
    iar timpul lor nu curge. Altfel, una găsită la 20:00 expira dimineața la 8, exact când putea pleca. Singurele care pleacă noaptea sunt cele care așteaptă de sub 2 ore:
    una de la 22:31 iese la 23:05, când s-a eliberat un loc; altfel locul îl lua una mai slabă, dar mai nouă.
    Cu fiecare oră trec mai în spate: una nouă are șanse mai mari să fie încă acolo."""
    out, hold, now, day = [], [], time.time(), 8 <= ro_hour() <= 22
    for score, nm, text, meta, at in st.get("backlog", []):
        sure, real = meta.get("g") in ("A", "B") and not meta.get("v"), (now - at) / 3600
        h = real if sure else awake_hours(at, now)
        if h < (6 if sure else 12):
            first = meta.setdefault("sc", score)
            if sure or day or real < 2:
                out.append((first - 100 * h, nm, text, {**meta, "at": at}))
            else:
                hold.append([first, nm, text, {**meta, "at": at}, at])
    st["backlog"] = hold
    return out


def judge_car(cfg, ad, comps, deal_pct=20, max_below=50, name="", what="", limits=None, sure=True, near=None, aid=None, more=None, doubt=""):
    """aid: analiza făcută la prima vedere, pe care verificarea de dinainte de trimitere o înlocuiește. more: ce s-a aflat între timp (vezi vehicle_grade)."""
    is_car = not name
    name = name or "Mașini " + wide.label(ad["mk"])
    if is_car and not doubt and vehicle.cabin(ad["mk"], ad["title"], ad.get("says") or "") == "":
        sure, doubt = False, "la modelul ăsta se vând și dube, și microbuze, la prețuri foarte diferite: întreabă câte locuri are"
    med = robust_median([c["price"] for c in comps])
    if adcheck.PLUS_TVA.search(ad["title"]):
        ad = {**ad, "price": round(ad["price"] * 1.21)}         # „23.099 € + TVA”: tu plătești și TVA-ul
    below = (med - ad["price"]) / med * 100
    if not deal_pct <= below < max_below:
        return None
    ad = {**ad, "promoted": False, "year": str(ad["year"])}
    lst = normalize(ad, name)
    idt = rident.identify(ad["title"])
    if not lst or idt.broken or DBX.already_alerted(lst.id, lst.price):
        return None
    sc = dict(cfg.get("scor") or {})
    sc["categorii"] = {**(sc.get("categorii") or {}), name: {"scor_min": VEHICLE_SCORE, **(limits or wide.limits(ad["price"]))}}
    acfg = {**cfg, "scor": sc, "profit": {**(cfg.get("profit") or {}), "curier": 0}}
    an = ranalyze.analyze(lst, comps, cfg=acfg, vehicle=True, liquidity="medie", category=name, query=name)
    if not an.profit:
        return None
    small = False
    if not an.passed and not second_tier_ok(an, cfg):
        p = sorted(c["price"] for c in comps)
        small = bool(near) and len(p) >= 5 and below >= float(near.get("minim_pct", 20)) and ad["price"] <= 0.95 * p[len(p) // 4] and not idt.high_risk and an.profit.profit_net > 0
        if not small:
            return None
    DBX.upsert_listing(lst)
    again, aid = aid, aid or DBX.save_analysis(lst.id, name, name, lst.price, an.estimate, an.profit, an.score, rscoring.merge(cfg.get("scor"))["versiune"])
    tier = "aproape" if small else "" if an.passed and sure else "verificat"
    if not small:
        d = vehicle_grade(an, lst, ad, cfg, tier, {**(more or {}), "doubt": doubt})
        tier = "" if d.grade in ("A", "B") else "verificat"
    if again:
        DBX.regrade(again, lst.price, an, None if small else d)
    text = ranalyze.alert_text(lst, an, search_name=name, marketplace=(by_host(lst.source).name if by_host(lst.source) else lst.source), fmt=fmt,
                               car=what or vehicle.label(ad), cars={c["url"]: c["car"] + (f" · cerut {fmt(c['asked'])} lei, adus la anul și kilometrii acesteia" if c.get("asked") and round(c["asked"]) != c["price"] else "") for c in comps})
    if not is_car:
        text = text.replace("🚗 Mașina:", "🏍 Vehicul:").replace("🔗 Mașini la fel (versiune, motor, putere, cutie)", "🔗 La fel (model, motor, an apropiat)")
        text += "" if sure else "\nℹ️ Anunțul nu spune kilometrii sau orele: întreabă."
    if small:
        text = f"🟠 SUB PIAȚĂ CU {round(below)}% – față de {len(comps)} {'mașini' if is_car else 'anunțuri'} comparabile, dar marja de revânzare e mică sau nesigură. Bună pentru tine ori dacă mai scazi prețul.\n\n" + text
    elif tier and not more:
        text = f"🟡 DE VERIFICAT – estimare nesigură ({an.estimate.n} {'mașini' if is_car else 'vehicule'} comparabile, încredere {an.estimate.confidence:.2f}). Verifică prețurile înainte să suni.\n\n" + text
    meta = {"n": name, "l": lst.id, "a": aid, "t": lst.title[:60], "p": lst.price, "u": lst.url, "r": an.estimate.conservative, "pr": an.profit.profit_net, "v": tier}
    if small:
        return round(below, 1), name, text, {**meta, "b": round(below, 1)}
    meta.update(g=an.deal.grade, s=an.deal.score)
    return RANK.get(an.deal.grade, 0) + an.deal.score * 100 + an.profit.profit_net / 100, name, text, meta


def generations() -> dict:
    """Generațiile tuturor modelelor, din filtrele Autovit; se recitesc o dată la 20 de zile."""
    if (hit := DBX.keep_get("generatii", 20 * 86400)) is not None:
        return hit
    url, table = wide.autovit_url("dacia/logan", 2015), {}
    if allowed_by_robots(url):
        try:
            table = generation.parse(fetch(url))
        except Exception as e:
            log("Generațiile mașinilor: nu am putut citi lista,", type(e).__name__)
    if len(table) < 50:                                        # pagina s-a schimbat sau nu răspunde: rămâne lista veche, iar peste o zi mai încercăm
        table = DBX.keep_get("generatii", 400 * 86400) or {}
        DBX.keep_put("generatii", table, time.time() - 19 * 86400)
        return table
    DBX.keep_put("generatii", table)
    return table


def exact_cars(cfg, ad, body="", gen=""):
    """Mașini ca ea de pe Autovit, cu aceeași cutie și, dacă le știm, aceeași caroserie și generație: din anul ei și până la doi ani mai vechi, cu kilometri apropiați.
    Rezultatul rămâne o zi; None dacă nu am putut întreba."""
    gear = {"automata": "automatic", "manuala": "manual"}.get(ad["gear"])
    if not gear:
        return None
    low, high = max(0, round(min(0.6 * ad["km"], ad["km"] - 30000), -4)), round(max(1.4 * ad["km"], ad["km"] + 50000), -4)
    key = f"exact:{ad['mk']}:{ad['year']}:{ad['fuel']}:{round(ad['hp'] / 5) * 5}:{gear}:{body}:{low}-{high}" + (f":{gen}" if gen else "")
    if (hit := DBX.cache_get(key, 86400)) is not None:
        return hit
    f = lambda k, v: f"&search%5Bfilter_{k}%5D={v}"
    url = (wide.autovit_url(ad["mk"], ad["year"] - 2) + f("float_year%3Ato", ad["year"]).lstrip("&") + f("enum_fuel_type", AUTOVIT_FUEL.get(ad["fuel"], ad["fuel"]))
           + f("float_engine_power%3Afrom", int(ad["hp"] * 0.88)) + f("float_engine_power%3Ato", round(ad["hp"] * 1.12)) + f("float_mileage%3Afrom", int(low)) + f("float_mileage%3Ato", int(high)) + f("enum_gearbox", gear)
           + (f("enum_body_type", body) if body else "") + (f("enum_generation", gen) if gen else ""))
    if not allowed_by_robots(url):
        return None
    time.sleep(random.uniform(1.0, 2.0))
    try:
        ads = get_listings(fetch(url), url, DBX_EUR["v"])
    except Exception as e:
        log("Mașini cu aceeași cutie: nu am putut întreba,", type(e).__name__, getattr(getattr(e, "response", None), "status_code", ""))
        return None
    # când nu găsește destule, Autovit arată și mașini „asemănătoare”, în afara filtrelor: atunci credem doar cutia scrisă în titlu
    right = [a for a in ads if ad["year"] - 2 <= (_num(a.get("year")) or 0) <= ad["year"] and low <= (_num(a.get("km")) or 0) <= high and a.get("gear") in ("", None, ad["gear"])]
    asked = len(right) == len(ads)
    ads = [{**{k: a.get(k) for k in VEH_KEYS}, "gear": ad["gear"], "ind": a.get("ind", "")} for a in right if (asked or a.get("gear")) and not is_junk(a, CAR_JUNK, cfg["defaults"], False)]
    DBX.cache_put(key, ads)
    return ads


AUTOVIT_SAYS = {"BELOW": "sub medie", "IN": "în medie", "ABOVE": "peste medie"}


def car_second_look(cfg, meta, text, extra, page):
    """A doua verificare a unei mașini, chiar înainte de trimitere. Lista Autovit nu spune cutia și caroseria, iar la aceeași putere o automată costă mai mult
    și o break veche nu se compară cu sedanul din generația nouă: după ce fișa a fost citită, o comparăm doar cu mașini cu aceeași cutie și caroserie."""
    r = DBX.c.execute("SELECT * FROM cars WHERE url=?", (meta["u"],)).fetchone()
    if not r:
        return True, extra, text, meta
    ad, i, rate = wide.ready(r), page.get("info") or {}, DBX_EUR["v"]
    ad["gear"], ad["awd"], ad["price"] = i.get("gear") or ad["gear"], int(bool(ad["awd"] or i.get("awd"))), page.get("car") or ad["price"]
    ad.update(km_to=whereabouts(page).get("km_to"), acc_days=meta.get("acc"), sk=meta.get("sk"), born=meta.get("born"), says=page["desc"][:1500])
    if vat := carcheck.without_vat(page["desc"], ad["price"] / rate):
        ad["price"] = round(ad["price"] * 1.21)
    if carcheck.other_engine(page["desc"], ad["cc"]):
        return False, "alt motor în descriere", text, meta
    warn = [w for w in carcheck.serious(carcheck.judge(page["desc"], ad["title"], ad["price"], "", ad["km"] or 0, rate)[1]) if not (vat and "TVA" in w)]
    warn += (seen := ai.notes(DBX, meta["l"], vehicle.label(ad), ad["title"], page["desc"], cfg, sure=meta.get("g") in ("A", "B")))      # doar coboară; oprit dacă nu e pusă cheia
    who, why_not = f"\n🧾 Vinde un {i['seller']}." if i.get("seller") else "", "la aceeași cutie nu e sub piață"
    for comps, same, body, good, cap in car_views(cfg, ad, i, page["desc"]):
        says = AUTOVIT_SAYS.get(next((x["ind"] for x in same if x["url"] == meta["u"]), ""), "")
        few = "" if len(comps) >= 5 else f"{'doar ' + str(len(comps)) if comps else 'nicio'} mașin{'ă' if len(comps) < 2 else 'i'} cu aceeași cutie și rulaj apropiat, deci prețul nu e verificat a doua oară"
        more = {"page": True, "warn": warn, "cap": few or cap or (f"Autovit îi trece prețul „{says}”" if says in ("în medie", "peste medie") else ""),
                "why": ([f"verificată cu {len(comps)} mașini cu aceeași cutie{' și caroserie' if body else ''}"] if not few else []) + ([good] if good else []) + (["și Autovit o trece „sub medie”"] if says == "sub medie" else []),
                "risks": seen + (["nebifat în fișă: " + ", ".join(i["no"])] if i.get("no") else []) + (["prețul e fără TVA; aici l-am socotit cu TVA"] if vat else [])}
        if few:                                               # rămâne comparația de la prima vedere, dar cu ce am aflat din fișă
            comps = vehicle.market(ad, wide.pool(DBX, ad["mk"], ad["year"], back=2)) if vehicle.complete(ad) else []
            if len(comps) < 4:
                why_not = "prea puține mașini la fel"
                continue
        if q := judge_car(cfg, ad, comps, near=cfg["defaults"].get("masini_sub_piata"), aid=meta.get("a"), more=more):
            return True, extra, q[2] + who, {**meta, "g": None, "s": None, **q[3]}
    return False, "după verificare: " + why_not, text, meta


def judge_moto(cfg, ad, comps, small=True, **kw):
    """Sigură doar dacă știm kilometrii și avem destule de aceeași vârstă sau mai vechi; cu mai noi doar, poate s-a schimbat modelul între timp."""
    known = bool(ad.get("km")) and sum(int(c["year"]) <= vehicle.num(ad["year"]) for c in comps) >= 3
    kw["doubt"] = "" if known else "cele comparate sunt aproape toate mai noi" if ad.get("km") else "nu scrie kilometrii sau orele"
    return judge_car(cfg, ad, comps, name="Moto " + moto.name(ad["mk"]), what=moto.label(ad), limits=moto.limits(ad["price"]), sure=known, near=cfg["defaults"].get("masini_sub_piata") if small else None, **kw)


def moto_second_look(cfg, meta, text, extra, page):
    """Motocicleta sau ATV-ul, după ce anunțul a fost citit: prețul de acum și ce recunoaște vânzătorul („curge o furcă”) intră în clasă, nu doar în avertisment."""
    r = DBX.c.execute("SELECT * FROM motos WHERE url=?", (meta["u"],)).fetchone()
    if not r:
        return True, extra, text, meta
    ad = {**dict(r), "price": page.get("lei") or r["price"], "km_to": whereabouts(page).get("km_to"), "acc_days": meta.get("acc"), "sk": meta.get("sk"), "born": meta.get("born")}
    comps = moto.market(ad, [x for x in moto.pool_make(DBX, ad) if moto.family(x["mk"], x["title"]) == moto.family(ad["mk"], ad["title"])])
    if len(comps) < 5:
        return True, extra, text, meta
    warn = carcheck.serious(carcheck.judge(page["desc"], ad["title"], ad["price"], "", ad["km"] or 0, DBX_EUR["v"])[1])
    seen = ai.notes(DBX, meta["l"], moto.label(ad), ad["title"], page["desc"], cfg, sure=meta.get("g") in ("A", "B"))
    if q := judge_moto(cfg, ad, comps, aid=meta.get("a"), more={"page": True, "warn": warn + seen, "risks": seen}):
        return True, extra, q[2], {**meta, "g": None, "s": None, **q[3]}
    return False, "după citire: nu mai e sub piață", text, meta


def car_views(cfg, ad, i, desc):
    """Cu ce comparăm mașina la a doua verificare, de la cea mai bună comparație la cea mai largă: (mașinile, tot ce a întors Autovit, caroseria, ce știm în plus, de ce nu poate fi sigură)."""
    if not vehicle.complete(ad) or not ad["gear"]:
        yield [], [], "", "", ""
        return
    body, cap = i.get("body", ""), ""
    gens = generation.at(generations(), ad["mk"], ad["year"])
    if len(gens) > 1:                                          # an în care s-au vândut două generații
        said = i.get("gen") or generation.said(ad["mk"], gens, f"{ad['title']} {desc}")
        known = next((g for g in gens if g[0] == said), None)
        gen, b = known or gens[0], body
        same = exact_cars(cfg, ad, b, gen[0]) or []
        comps = vehicle.market(ad, same)
        if len(comps) < 5 and b:
            same, b = same + (exact_cars(cfg, ad, "", gen[0]) or []), ""
            comps = vehicle.market(ad, same)
        if len(comps) >= 5:
            yield comps, same, b, f"aceeași generație ({generation.name(gen)})" if known else f"sub piață chiar dacă e din generația veche ({generation.name(gen)})", ""
            if known:
                return
        if not known:
            cap = f"în {ad['year']} s-au vândut două generații ({' și '.join(generation.name(g) for g in gens)}), iar anunțul nu spune care e: cea veche e mai ieftină"
        elif known is gens[0]:
            cap = f"prea puține mașini din generația ei ({generation.name(known)}); celelalte sunt mai noi și mai scumpe"
    same = exact_cars(cfg, ad, body) or []
    comps = vehicle.market(ad, same)
    if len(comps) < 5:                                         # caroserie rară: măcar aceeași cutie, din ce am adunat noi și de pe Autovit
        mine = [c for c in wide.pool(DBX, ad["mk"], ad["year"], back=2) if c["gear"] == ad["gear"]]
        comps = vehicle.market(ad, same + mine)
        if len(comps) < 5 and body:
            same = same + (exact_cars(cfg, ad) or [])
            comps = vehicle.market(ad, same + mine)
        body = ""
    yield comps, same, body, "", cap


def vehicle_grade(an, lst, ad, cfg, tier, more=None):
    """La vehicule rămân pragurile lor; clasa nu poate fi mai bună decât „de verificat” când estimarea e nesigură și nici nu le oprește singură.
    more: {page, warn, cap (de ce nu poate fi sigură), why, risks}, aflate la citirea fișei, și doubt (ce lipsește din anunț la una care altfel trece tot)."""
    more = more or {}
    d = grade_deal(an, lst, ad, cfg, vehicle=True, page=more.get("page"), warn=more.get("warn"))
    if tier and d.grade in ("A", "B"):                         # ce lipsea pentru clasa A nu e motivul: scorul de vehicul sau încrederea au rămas sub prag
        low = an.score and "încredere scăzută" in an.score.motive_respins
        d.grade, d.need = "C", [more["doubt"] if an.passed and more.get("doubt") else "prețul de piață e nesigur" if low else
                                f"are {an.score.total} de puncte din {VEHICLE_SCORE} cerute la cele sigure: întreabă de istoric și du-te cu un mecanic" if an.score else "estimarea de preț e nesigură"]
    elif d.grade in ("D", "REJECT"):
        d.grade, d.need = "C", d.need or ["estimarea de preț e nesigură"]
    if more.get("cap"):
        d.need = [more["cap"]] + ([x for x in d.need if not x.startswith(("doar ", "prețul de piață"))] if d.grade == "C" else [])
        d.grade = "C"
    if d.grade == "C" and more.get("doubt") and more["doubt"] not in d.need:      # „întreabă câte locuri are” rămâne scris și când mai e ceva de lămurit
        d.need.insert(1 if more.get("cap") else 0, more["doubt"])
    d.why, d.risks = d.why + more.get("why", []), [x for x in d.risks if x != "schimb"]      # „accept variante” nu e un risc la o mașină
    rdeals.note(d, more.get("risks", []))
    return d


def repair_item(cfg, ad, working, median, n, room, comps, what=""):
    """Alertă „🔧 De reparat”; None dacă nu merită sau a mai fost trimisă la prețul ăsta."""
    r = cfg["defaults"].get("de_reparat") or {}
    if not repair.worth(ad["price"], working, room, float(r.get("loc_min", 250)), float(r.get("pret_max_din_functional", 0.5))):
        return None
    lst = normalize({**ad, "promoted": False, "state": "defect"}, "De reparat")
    if not lst or DBX.already_alerted(lst.id, lst.price):
        return None
    DBX.upsert_listing(lst)
    txt = repair.text(ad["title"], ad["price"], ad["defect"], working, median, n, room, fmt, ad["url"], ad.get("location", ""), what, comps)
    return 5000 + room / 100, "De reparat", txt, {"n": "De reparat", "l": lst.id, "a": None, "t": lst.title[:60], "p": lst.price, "u": lst.url, "r": working, "pr": room, "v": "reparat"}


def repair_product(cfg, ad, dedicated):
    """Compară un produs defect cu același produs funcțional."""
    title = repair.clean_title(ad["title"])
    idt = rident.identify(title)
    if idt.broken or idt.accessory or idt.high_risk or not idt.identifiable or not idt.query or not idt.codes:
        return None
    ok = {**ad, "title": title, "state": "Utilizat"}
    lst = normalize({**ok, "promoted": False}, "De reparat")
    if not lst:
        return None
    an = with_history(lst, idt, [], ok, cfg, liquidity="medie", category="De reparat")
    if an.estimate.used < 5 and dedicated["left"] > 0:
        an = with_history(lst, idt, same_age(ok, model_comparables(cfg, idt.query, dedicated)), ok, cfg, liquidity="medie", category="De reparat")
    if not an.profit or an.estimate.used < 5:
        return None
    ev = sorted((e for e in an.estimate.evidence if e.get("url")), key=lambda e: abs(e["price"] - an.estimate.median))
    return repair_item(cfg, ad, an.estimate.conservative, an.estimate.median, an.estimate.used, an.profit.profit_net, ev)


def repair_searches(cfg, st, dedicated):
    """Câteva căutări „… defect” pe scanare, pe rând, plus defectele găsite în categorii."""
    r = cfg["defaults"].get("de_reparat") or {}
    ads = st.pop("_defecte", [])
    if not DBX or not r.get("activ"):
        return []
    qs, k = r.get("cautari") or [], int(r.get("cautari_pe_scanare", 4))
    c = st.get("repair_cursor", 0) % max(1, len(qs))
    st["repair_cursor"] = c + k
    for q in (qs[c:] + qs[:c])[:k]:
        ads += [a for a in new_pages(st, "Defect " + q, lambda p, q=q: build_url({"q": q, "min_price": 30}, {}) + (f"&page={p}" if p > 1 else ""), cfg, 1) if a.get("defect") and not a.get("moto")]
    out, seen = [], set()
    for ad in ads:
        if ad["url"] in seen:
            continue
        seen.add(ad["url"])
        q = repair_product(cfg, ad, dedicated)
        if q:
            out.append(q)
    log(f"De reparat: {len(seen)} produse defecte noi, {len(out)} candidate.")
    return out


def moto_segment(cfg, ad, budget):
    """Același model căutat o dată la 3 zile în categoria lui de pe OLX."""
    q = moto.query(ad)
    key = f"motoq:{ad['kind']}:{q}"
    if DBX.cache_get(key) is not None or budget["left"] <= 0:
        return False
    url = f"https://www.olx.ro/{moto.CATS['Scutere și ATV' if ad['kind'] else 'Motociclete']}/q-{slug(q)}/"
    if not allowed_by_robots(url):
        return False
    budget["left"] -= 1
    try:
        ads = get_listings(fetch(url), url, float(cfg["defaults"].get("eur_to_lei", 5.0)))
    except Exception as e:
        log("[moto] nu am putut citi piața:", type(e).__name__)
        return False
    DBX.cache_put(key, 1)
    moto.save(DBX, [a for a in ads if a.get("moto") and not moto_junk(a, cfg)])
    time.sleep(random.uniform(1.5, 2.5))
    return True


def moto_junk(ad, cfg):
    """„Vând sau schimb” e tot o vânzare; restul regulilor sunt cele obișnuite."""
    t = re.sub(r"(?i)\b(?:sau|/)?\s*schimb\w*(?:\s+cu\b.*)?", " ", ad["title"]) if re.search(r"(?i)v[aâ]nd|v[aâ]nz|/|\bsau\b", ad["title"]) else ad["title"]
    return is_junk({**ad, "title": t}, {"min_price": 2000}, cfg["defaults"], False)


def wide_motos(cfg, st):
    """Toate motocicletele, scuterele și ATV-urile noi de pe OLX, fiecare față de același model."""
    if not DBX or not cfg["defaults"].get("cautare_larga"):
        return []
    n = int(cfg["defaults"].get("pagini_moto", 4))
    first = DBX.c.execute("SELECT COUNT(*) FROM motos").fetchone()[0] < 300      # la început citim mai adânc, ca să avem cu ce compara
    ads = []
    for cat, path in moto.CATS.items():
        ads += [a for a in new_pages(st, "Moto " + cat, olx_category(path, 2000), cfg, 12 if first else n, stop=0 if first else 0.25) if a.get("moto")]
    good = [a for a in ads if not a.get("defect") and not moto_junk(a, cfg)]
    new = moto.save(DBX, good)
    budget = {"left": int(cfg["defaults"].get("piata_moto_pe_scanare", 15))}
    out, near, judged_, makes, more = [], [], [], {}, 0

    def around(ad):
        k = ad["mk"].partition("/")[0]
        if k not in makes:
            makes[k] = {}
            for r in moto.pool_make(DBX, ad):
                makes[k].setdefault(moto.family(r["mk"], r["title"]), []).append(r)
        return makes[k].get(moto.family(ad["mk"], ad["title"]), [])

    def market(ad):
        cs = moto.comps(ad, moto.pool(DBX, ad))
        if len(cs) < 6 and moto_segment(cfg, ad, budget):
            cs = moto.comps(ad, moto.pool(DBX, ad))
        return cs
    broken = [a for a in ads if a.get("defect") and a.get("mk") and vehicle.num(a.get("year")) and vehicle.num(a.get("cc")) and not a.get("new") and not moto.NOT_IT.search(rident.norm_text(repair.clean_title(a["title"])))]
    for ad in broken:
        cs = market(ad)
        if len(cs) >= 4:
            med = robust_median([c["price"] for c in cs])
            q = repair_item(cfg, ad, med * 0.9, med, len(cs), med * 0.85 - ad["price"] - 300, sorted(cs, key=lambda c: abs(c["price"] - med)), moto.label(ad))
            if q:
                out.append(q)
    todo = moto.cheap_first(DBX, moto.waiting(DBX))
    for i, ad in enumerate(todo):
        if i % 25 == 0:
            pulse(st)
        cs = moto.market(ad, around(ad))
        if len(cs) < 6 and moto_segment(cfg, ad, budget):
            makes.pop(ad["mk"].partition("/")[0], None)
            cs = moto.market(ad, around(ad))
        if len(cs) < 5:
            continue
        more += sum(c["year"] == str(ad["year"]) for c in cs) < 4
        judged_.append(ad["url"])
        if q := judge_moto(cfg, ad, cs):
            (near if q[3]["v"] == "aproape" else out).append(q)
    near_add(st, near)
    moto.done(DBX, judged_)
    late = late_vehicles(cfg, wide.second(DBX, "motos", turn(st, "motos")), lambda a: moto.market(a, around(a)), lambda c, a, cs: judge_moto(c, a, cs, small=False), "Vehicul văzut")
    out += late
    log(f"Moto și ATV: {len(ads)} anunțuri noi ({new} cu date complete, {len(broken)} defecte), {len(todo)} de judecat, {len(judged_)} judecate ({more} cu prețuri aduse și de la alți ani), {len(out)} candidate ({len(late)} la a doua privire), {len(near)} sub piață cu marjă mică.")
    return out


def near_add(st, near):
    """Cele mai ieftine față de piață așteaptă la rând cel mult 48 h."""
    if near:
        box = st.setdefault("near", {})
        fresh = {q[3]["l"] for q in near}
        old = [x for x in box.get("wait", []) if time.time() - x[4] < 48 * 3600 and x[3].get("l") not in fresh]
        box["wait"] = sorted(old + [[*q, int(time.time())] for q in near], key=lambda x: -x[0])[:60]


def rough_ratio(ad, idt):
    """Prețul anunțului față de tot ce are aceeași marcă și același cod, indiferent de variantă; None dacă nu avem cu ce compara."""
    v = ranalyze.pricing.remove_outliers([r["price"] for r in DBX.similar(idt, "", 45)])
    return ad["price"] / statistics.median(v) if len(v) >= 4 else None


def wide_products(cfg, st, dedicated, flush=None):
    """Anunțurile noi din categoriile OLX, orice marcă și model. Păstrăm doar produsele pe care le putem identifica precis."""
    if not DBX or not cfg["defaults"].get("cautare_larga"):
        return []
    out, later, n = [], [], Counter()

    def judge(ad, idt, lst, name, comps, old=None):
        """Analiza unui anunț; adevărat dacă am avut destule dovezi ca să-l judecăm. old: prețul dinainte, la unul ieftinit."""
        pulse(st)
        an = with_history(lst, idt, comps, ad, cfg, liquidity="medie", category=name)
        if not an.profit or an.estimate.used < 5:
            return False
        n["judecate"] += 1
        DBX.looked([lst.id])
        d = grade_deal(an, lst, ad, cfg)
        tier = tier_of(an, cfg)
        aid = DBX.save_analysis(lst.id, name, name, lst.price, an.estimate, an.profit, an.score, rscoring.merge(cfg.get("scor"))["versiune"], reasons=None if tier is not None else (d.need or an.score.motive_respins or ["scor mic"]), deal=d, fp=idt.fingerprint)
        if tier is not None:
            out.append(alert_item(lst, an, name, aid, cfg, tier=tier, old=old))
            n["candidate"] += 1
        return True

    for cat, path in wide.CATS.items():
        name = "Categorie " + cat
        for ad in new_pages(st, name, olx_category(path, 150), cfg, int(cfg["defaults"].get("pagini_categorie", 3))):
            n["noi"] += 1
            if ad.get("defect"):
                st.setdefault("_defecte", []).append(ad)
                continue
            if is_junk(ad, {"min_price": 150}, cfg["defaults"], False):
                continue
            lst = normalize(ad, name)
            idt = rident.identify(lst.full) if lst else None
            if not lst or idt.broken or idt.accessory or not idt.identifiable or not catalog.keys(idt) or ad["price"] > 2500 and rident.vehicle(ad["title"]):
                continue
            r = DBX.upsert_listing(lst)
            n["identificate"] += 1
            old = r["old_price"] if r["price_change"] <= -3 else None                  # reapărut cu un preț mai mic: se judecă pe loc, nu peste două zile
            n["ieftinite"] += bool(old)
            if (r["new"] and not r["dup_of"] or old) and not DBX.already_alerted(lst.id, lst.price) and not judge(ad, idt, lst, name, [], old) and idt.query:
                later.append((rough_ratio(ad, idt) or 0.8, ad, idt, lst, name, old))
        if flush:
            out = flush(out)                                 # ofertele bune pleacă imediat, nu la finalul scanării
    # fără destule anunțuri la fel în bază: o căutare pe modelul exact, întâi pentru cele care par ieftine
    for ratio, ad, idt, lst, name, old in sorted(later, key=lambda x: x[0]):
        if ratio > 0.95:
            break
        if dedicated["left"] <= 0 and DBX.cache_get("detalii:" + idt.query) is None:
            continue
        n["căutate"] += 1
        judge(ad, idt, lst, name, same_age(ad, model_comparables(cfg, idt.query, dedicated)), old)
    log(f"Categorii OLX: {n['noi']} anunțuri noi, {n['identificate']} identificate precis, {n['ieftinite']} ieftinite, {n['judecate']} judecate ({n['căutate']} după o căutare pe model), {n['candidate']} candidate.")
    return out


def quick_pass(cfg, st) -> int:
    """Între două scanări: prima pagină de anunțuri noi din fiecare categorie. Ofertele A și B pleacă acum; restul așteaptă scanarea întreagă."""
    if not DBX or st["settings"].get("pauza") or not cfg["defaults"].get("trecere_rapida", True):
        return 0
    t0, ctx = time.time(), {"per": {}, "sent": 0, "near": {}, "dropped": Counter(), "keys": set()}
    quick = {**cfg, "defaults": {**cfg["defaults"], "pagini_categorie": 1}}
    left = wide_products(quick, st, {"left": 3}, lambda q: dispatch(st, quick, q, ctx))
    left = dispatch(st, quick, left, ctx)
    st["unsent"] = (st.get("unsent") or []) + [[*x[:4], time.time()] for x in left]      # C și ce nu a încăput: pleacă la sfârșitul scanării următoare
    log(f"Trecere rapidă: {ctx['sent']} alerte în {time.time() - t0:.0f} s.")
    return ctx["sent"]


def dedupe_queue(queue):
    """Același anunț găsit de mai multe căutări, sau repostat cu același titlu și preț, pleacă o singură dată."""
    out, seen = [], set()
    for item in sorted(queue, key=lambda x: -x[0]):
        m = item[3]
        keys = {("id", m["l"]), ("text", re.sub(r"\W+", " ", m["t"].lower()).strip(), round(m["p"]))}
        if keys & seen:
            continue
        seen |= keys
        out.append(item)
    return out


def grade_deal(an, lst, ad, cfg, *, vehicle=False, page=None, warn=None, demand="medie", desc=""):
    """Clasa A/B/C/D/REJECT, cu tot ce știm acum: dovezi, viteză de vânzare, evoluția prețului, contul vânzătorului, descrierea."""
    idt, fp = an.identity, "" if vehicle else an.identity.fingerprint
    topic, x, pcfg = topics.of(lst.search or "", lst.title), lst.extra or {}, cfg.get("profit") or {}
    sp = survey.speed(DBX, fp, idt.brand, topic) if DBX and not vehicle else {}
    tr = catalog.trend(DBX, fp, an.estimate.basis if an.estimate.basis in compare.STATES else "folosit") if DBX and fp else None
    state = compare.state_of(lst.title, (lst.extra or {}).get("state", "")) or "folosit"
    top = max(an.original or 0, an.estimate.upper or 0)
    fake = (0, "") if vehicle else fakes.check(idt, lst.price, state, top, fakes.hints(lst.title, desc) if desc else ad.get("copy") or 0)
    rule = None if vehicle else (cfg.get("reguli") or {}).get("roi_flexibil")
    flex = bool(rule and an.profit and learning.flexible_roi(an, rule))
    if flex:
        ranalyze.relax(an, rule)
    warn = [w for w in ((ad.get("warn") or []) if warn is None else warn) if not w.startswith(adcheck.BATTERY_NOTE + " ")]
    an.deal = rdeals.grade(an, page=(True if ad.get("read") else None) if page is None else page, warn=warn, clash=ad.get("clash") or [], demand=demand,
                           speed=sp or None, seller=details.seller_risk(ad.get("acc_days"), an.below_pct, DBX.seller_bad(ad.get("sk")) if DBX else 0), trend=tr,
                           road=(x.get("km_to") if x.get("km_to") is not None else geo.distance_km(lst.location), x.get("ships")), cfg=cfg.get("defaults", {}).get("clase"), vehicle=vehicle,
                           score_min=0 if vehicle else rscoring.merge(cfg.get("scor"))["praguri"]["scor_min"], fake=fake, flex=flex, **price_age(lst, ad))
    an.forecast = resale.forecast(an, DBX, topic, tr, pcfg.get("canal", "olx"), pcfg.get("canale"))
    an.deal.outlook = resale.pack(an.forecast, x.get("km_to") if x.get("km_to") is not None else geo.distance_km(lst.location), x.get("ships"))
    if an.forecast and an.forecast.rivals == "mare":
        rdeals.note(an.deal, [f"{an.forecast.cheaper} anunțuri la fel, mai ieftine decât ai vinde tu"], "piață")
    return an.deal


def price_age(lst, ad) -> dict:
    """{age: de câte zile e pus anunțul sau, dacă l-am văzut ieftinindu-se, de la ultima ieftinire; held: știm că prețul a stat pe loc în tot timpul ăsta}.
    Un anunț pus acum 246 de zile, văzut de noi prima dată azi, putea costa altceva până ieri: nu spunem că stă de 246 de zile la prețul ăsta.
    O ieftinire înseamnă cel puțin 2%: la prețurile în euro, cursul mișcă leii în fiecare zi, iar anunțul vechi părea mereu proaspăt. O scumpire nu îl face proaspăt: nu s-a vândut nici mai ieftin."""
    day = lambda ts: (time.time() - ts) / 86400 if ts else None
    born = minutes_since(ad.get("born"))
    born = born / 1440 if born is not None else None
    first = DBX and DBX.c.execute("SELECT first_seen FROM listings WHERE id=?", (lst.id,)).fetchone()
    snaps = DBX.c.execute("SELECT price, ts FROM listing_snapshots WHERE listing_id=? ORDER BY ts", (lst.id,)).fetchall() if DBX else []
    moves = [(b[1], b[0] / a[0] - 1) for a, b in zip(snaps, snaps[1:]) if a[0]]
    cut = max((ts for ts, d in moves if d <= -0.02), default=0)
    still = not any(d >= 0.02 and ts > cut for ts, d in moves)
    seen = day(first[0]) if first else None
    if cut:
        return {"age": day(cut) if born is None else min(day(cut), born), "held": still}
    if born is None:                                             # reluat din memorie: nu mai are data publicării
        return {"age": seen, "held": still}
    return {"age": born, "held": still and seen is not None and born - seen < 1.5}


def tier_of(an, cfg):
    """"" = pleacă ca ofertă bună (A, B); „verificat” = clasa C; None = nu se trimite. Clasa C cere și ea un minim de dovezi."""
    d, t = an.deal, (cfg.get("defaults", {}) or {}).get("de_verificat") or {}
    low = float(((cfg.get("defaults", {}) or {}).get("clase") or {}).get("scor_min", 50))
    if not d or not d.sendable or d.score < low:
        return None
    if d.grade in ("A", "B"):
        return ""
    if not t.get("activ", True) or an.estimate.confidence < float(t.get("incredere_min", 0.3)) or an.estimate.n < int(t.get("comparabile_min", 3)):
        return None
    if an.estimate.median and an.profit.pret_cumparare < float(t.get("pret_min_din_piata", 0.25)) * an.estimate.median:
        return None
    return "verificat"


RANK = {"A": 30000, "B": 10000}
LATE = 1500                              # ofertele din a doua privire stau la rând după cele proaspete din aceeași clasă: au rezistat deja zile, cele noi dispar în ore
VEHICLE_SCORE = 70                       # pragul vechi de scor rămâne la vehicule: acolo precizia măsurată era deja de 92%


def second_tier_ok(an, cfg):
    """Nivelul „🟡 de verificat”: profitul și ROI-ul trec pragurile, dar estimarea e nesigură
    (încredere scăzută și/sau scor sub prag din cauza ei). Niciodată cu blocaje, risc mare sau prea puține dovezi."""
    t = (cfg.get("defaults", {}) or {}).get("de_verificat") or {}
    if not t.get("activ", True) or not an.profit or not an.score or an.blockers or an.identity.high_risk:
        return False
    # sub un sfert din prețul pieței, cu estimare nesigură: aproape mereu copie, piesă sau alt produs
    if getattr(an.estimate, "median", None) and an.profit.pret_cumparare < float(t.get("pret_min_din_piata", 0.25)) * an.estimate.median:
        return False
    soft = [m for m in an.score.motive_respins if m == "încredere scăzută" or m.startswith("scor sub")]
    if len(soft) != len(an.score.motive_respins) or not soft:
        return False
    return (an.estimate.confidence >= float(t.get("incredere_min", 0.3))
            and an.estimate.n >= int(t.get("comparabile_min", 3))
            and an.score.total >= int(t.get("scor_min", 50)))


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


_PULSE = {"cfg": None, "last": 0.0, "busy": False}


def pulse(st, every=8):
    """Citește mesajele Telegram și în mijlocul unei scanări. Activ doar în modul daemon; o eroare aici nu oprește scanarea."""
    guard.beat()                   # o scanare lungă, dar care înaintează, nu e blocaj
    if not _PULSE["cfg"] or _PULSE["busy"] or time.time() - _PULSE["last"] < every:
        return
    _PULSE["busy"] = True          # o comandă care citește pagini nu trebuie să pornească altă citire de mesaje
    try:
        process_updates(st, _PULSE["cfg"])
    except Exception as e:
        log("Mesaje în timpul scanării: eroare", type(e).__name__)
    finally:
        _PULSE.update(busy=False, last=time.time())


def alert_item(lst, an, name, aid, cfg, *, tier="", note="", shop="", old=None):
    """Mesaj + metadate pentru coada de alerte."""
    d = an.deal
    meta = {"n": name, "l": lst.id, "a": aid, "t": lst.title[:60], "p": lst.price, "u": lst.url, "r": an.estimate.conservative,
            "pr": an.profit.profit_net, "v": tier, **({"old": old} if old else {}), **({"g": d.grade, "s": d.score, "b": round(an.below_pct), "roi": round(an.profit.roi), "loc": lst.location} if d else {}), **{k: v for k, v in (lst.extra or {}).items() if k in ("born", "acc", "sk")}}
    rank = (RANK.get(d.grade, 0) + d.score * 100 if d else (0 if tier else 10000) + an.score.total * 100) + an.profit.profit_net / 100
    return rank, name, item_text(lst, an, name, tier=tier, note=note, shop=shop, price_drop=old), meta


def item_text(lst, an, name, *, tier="", note="", shop="", price_drop=None) -> str:
    text = ranalyze.alert_text(lst, an, search_name=name, marketplace=shop or (by_host(lst.source).name if by_host(lst.source) else lst.source), fmt=fmt, price_drop=price_drop)
    text += ("\n\n" + cb) if (cb := compare_block(lst, an)) else ""
    head = (f"🟡 DE VERIFICAT – estimare nesigură ({an.estimate.n} produse identice, încredere {an.estimate.confidence:.2f}).\n\n" if tier else "")
    return head + (note + "\n\n" if note else "") + text


def again(st, hours=48) -> int:
    """Când se schimbă regulile, anunțurile din ultimele două zile care nu au fost trimise se judecă din nou, din memorie, iar primele pagini de mașini și motociclete se recitesc.
    Altfel o ofertă pe care regulile vechi nu o vedeau ar fi rămas pierdută. Întoarce câte se reiau."""
    if not DBX or DBX.keep_get("reguli", 10 ** 9) == RULES:
        return 0
    cut = int(time.time()) - hours * 3600
    n = sum(DBX.c.execute(f"UPDATE {t} SET ev=0 WHERE ev=1 AND first>=?", (cut,)).rowcount for t in ("cars", "motos")) + DBX.c.execute("DELETE FROM looks").rowcount
    for k in [k for k in st.get("wide_seen") or {} if k.startswith(("Mașini", "Moto "))]:
        del st["wide_seen"][k]
    DBX.keep_put("reguli", RULES)
    if n:
        log(f"Reguli noi: {n} anunțuri din ultimele {hours} de ore se judecă din nou.")
    return n


def vehicle_searches(cfg) -> tuple:
    """Căutările cu vehicule: se judecă doar în wide_cars și wide_motos."""
    return tuple(x.get("name") or x.get("q") for x in cfg.get("autopilot", []) if x.get("group_by_year")) + ("motocicleta", "atv", "segway atv", "ATV CFMoto", "ATV Can-Am", "ATV Polaris", "Scutere", "yamaha mt", "yamaha r6", "honda cbr", "ktm exc")


def follow_step(cfg, st, n=5) -> int:
    """Anunțurile la care lipsește puțin ca să fie bune: o dată pe zi recitim pagina. Dacă prețul a scăzut, anunțul se judecă din nou la scanarea următoare."""
    if not DBX or st["settings"].get("pauza"):
        return 0
    fell, rows = 0, DBX.almost(n, skip=vehicle_searches(cfg))
    for i, x in enumerate(rows):
        if i:
            time.sleep(random.uniform(1, 2))
        if not allowed_by_robots(x["url"]):
            continue
        try:
            r = requests.get(x["url"], headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30)
        except requests.RequestException:
            continue
        gone = r.status_code in (404, 410) or r.status_code == 200 and not AD_LINK["olx.ro"].search(r.url)
        price = page_price(x["url"], r.text) if r.status_code == 200 and not gone else None
        if gone or price:
            DBX.c.execute("INSERT OR REPLACE INTO follow VALUES(?,?,?)", (x["id"], int(time.time()), int(gone)))
        if gone:
            DBX.vanished(x["url"])
        fell += price_fell(x["url"], price)
    if rows:
        log(f"Aproape de prag: {len(rows)} anunțuri recitite, {fell} cu preț scăzut.")
    return fell


OLD_PARTS = 72                               # anunțurile mai vechi de o zi: cam o trecere pe zi prin toate


def second_look(cfg, st, limit=2000):
    """Anunțuri deja văzute, pe care nu le puteam evalua la prima vedere: le reluăm cu istoricul de acum, fără cereri în plus către OLX.
    Întâi cele văzute în ultimele 30 de ore, apoi o felie din cele mai vechi. Măsurat pe 1 ianuarie 2027: din 261 de anunțuri vechi care treceau pragurile abia acum,
    trei sferturi dispăruseră, dar 12 din primele 140 erau încă active și bune."""
    if not DBX or st["settings"].get("pauza"):
        return []
    auto = {(x.get("name") or x.get("q")): x for x in cfg.get("autopilot", [])}
    out, skip = [], vehicle_searches(cfg)
    rows = DBX.to_look_again(skip, limit=limit) + DBX.to_look_again(skip, fresh_h=14 * 24, every_h=20, older=30, part=(turn(st, "produse", OLD_PARTS), OLD_PARTS), limit=limit)
    for x in rows:
        pulse(st)
        s = auto.get(x["search"], {})
        ad = {"title": x["title"], "price": x["price"], "promoted": False, "url": x["url"]}
        if is_junk(ad, {"exclude": s.get("exclude", [])}, cfg["defaults"], False):
            continue
        idt = rident.identify(details.full(x["title"], x.get("facts")))
        if idt.broken or idt.accessory or not idt.identifiable or not idt.query or DBX.already_alerted(x["id"], x["price"]):
            continue
        lst = normalize({"url": x["url"], "title": x["title"], "price": x["price"], "location": x["location"], "state": x["state"], "facts": x.get("facts")}, x["search"])
        if not lst:
            continue
        an = with_history(lst, idt, [], ad, cfg, liquidity=s.get("cerere", "medie"), category=x["search"])
        if not an.profit or an.estimate.used < 5:
            continue
        d = grade_deal(an, lst, ad, cfg, demand=s.get("cerere", "medie"))
        tier = tier_of(an, cfg)
        if tier is None:
            continue
        aid = DBX.save_analysis(lst.id, x["search"], x["search"], lst.price, an.estimate, an.profit, an.score, rscoring.merge(cfg.get("scor"))["versiune"], deal=d, fp=idt.fingerprint)
        old = DBX.c.execute("SELECT MAX(s.price) FROM listing_snapshots s JOIN follow f ON f.id=s.listing_id WHERE s.listing_id=?", (x["id"],)).fetchone()[0] or 0
        note = f"📉 Îl urmăream: vânzătorul a lăsat prețul de la {fmt(old)} la {fmt(x['price'])} lei." if old > 1.01 * x["price"] else f"🔁 Anunț mai vechi (văzut prima dată {ago(max(60, round((time.time() - x['first_seen']) / 60)))}), evaluat acum cu mai multe date."
        item = alert_item(lst, an, x["search"], aid, cfg, tier=tier, note=note)
        out.append(item if x["first_seen"] > time.time() - 30 * 3600 else (item[0] - LATE, *item[1:3], {**item[3], "late": 1}))
    DBX.looked([x["id"] for x in rows])
    return sorted(out, key=lambda q: -q[0])[:60]                # câte pleacă hotărăște limita pe oră; restul așteaptă la rând


REPAIR = re.compile(r"defect|spart|crapat|fisur|\bars|\bdung|trebuie|necesita|de schimbat|lipse|are ceva|umflat|avariat|lovit")


def car_km(url, table="cars") -> float:
    r = DBX.c.execute(f"SELECT km, year FROM {table} WHERE url=?", (url,)).fetchone() if DBX else None
    return float((r and (vehicle.real_km(r[0], r[1]) if table == "cars" else r[0])) or 0)


_COMMON = {"ts": 0.0, "words": set()}


def common_words() -> set:
    """Cuvintele folosite la multe mărci, recalculate de câteva ori pe zi din titlurile adunate."""
    if time.time() - _COMMON["ts"] > 6 * 3600:
        rows = ((next((w for w in rident.norm_text(r[0] or "").split() if w in rident.BRANDS), ""), r[0]) for r in DBX.c.execute("SELECT title FROM listings"))
        _COMMON.update(ts=time.time(), words=variant.common_words(x for x in rows if x[0]))
    return _COMMON["words"]


def title_changed(old, new) -> bool:
    """Vânzătorul a schimbat titlul după ce l-am citit: „iPhone 18” a devenit „iPhone 16”, sau a adăugat „pentru piese”."""
    a, b = rident.identify(old), rident.identify(new)
    return bool(b.broken and not a.broken or b.accessory and not a.accessory or a.identifiable and b.identifiable and rident.match(a, b)[0] == "different")


_PAGE = {}                                   # descrierea și prețul anunțului deschis chiar înainte de trimitere; nu se salvează


def check_before_send(meta):
    """Deschide anunțul chiar înainte de alertă. Întoarce (trimitem?, avertisment). Dacă pagina nu răspunde, trimitem cu mențiune."""
    url = meta.get("u", "")
    if DBX and str(meta.get("n", "")).startswith("Mașini") and DBX.car_twin(url):
        return False, "trimisă deja de pe celălalt site"
    if site_of(url) not in ("olx.ro", "autovit.ro") or not allowed_by_robots(url):
        return True, ""
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=30)
    except requests.RequestException:
        return True, "ℹ️ Nu am putut deschide anunțul ca să-i citesc descrierea."
    if r.status_code in (404, 410) or (r.status_code == 200 and not AD_LINK[site_of(url)].search(r.url)):
        DBX and DBX.vanished(url)
        return False, "scos"
    if r.status_code != 200:
        return True, "ℹ️ Nu am putut deschide anunțul ca să-i citesc descrierea."
    is_car = str(meta.get("n", "")).startswith("Mașini")
    d = adcheck.parse_detail(r.text) or carcheck.parse_autovit(r.text)
    if not d:
        log("Descriere necitită:", site_of(url))         # dacă un site își schimbă pagina, se vede în jurnal, nu trece în tăcere
        return True, "ℹ️ Nu am putut citi descrierea anunțului: citește-o tu înainte să suni."
    if d["cur"] == "EUR" and d["price"]:
        d = {**d, "price": round(d["price"] * DBX_EUR["v"]), "cur": "RON"}
    _PAGE[url] = {"desc": d["desc"], "name": d.get("name") or "", "lei": d["price"] if d["cur"] == "RON" and not is_car else None, "car": d["price"] if d["cur"] == "RON" and is_car else None, "info": carcheck.info(r.text) if is_car else {}, "pos": d.get("pos"), "who": details.on_page(r.text) if site_of(url) == "olx.ro" else {}}
    if d["price"] and d["cur"] == "RON" and d["price"] > meta["p"] * 1.15:
        return False, "preț crescut"
    if not is_car and d.get("name") and meta.get("v") != "reparat" and title_changed(meta.get("t", ""), d["name"]):
        return False, "titlu schimbat"
    if meta.get("v") == "reparat":
        return (True, "") if repair.check(meta.get("t", ""), d["desc"]) else (False, "nu mai e de reparat")
    name = d.get("name") or meta.get("t", "")                   # titlul întreg de pe pagină; cel din memorie e tăiat la 60 de semne
    hard, warn = carcheck.judge(d["desc"], name, meta.get("p") or 0, d.get("flag", ""), car_km(url, "cars" if is_car else "motos"), DBX_EUR["v"]) if is_car or str(meta.get("n", "")).startswith("Moto ") else adcheck.judge(d["desc"], name, meta.get("p") or 0)
    if not hard and DBX and meta.get("a"):
        hard = laptop.problem(meta.get("t", ""), d["desc"], meta["p"], DBX.evidence_titles(meta["a"]))
    if not hard and not is_car and str(meta.get("n", "")).startswith("Categorie") and (meta.get("p") or 0) > 2500 and rident.vehicle(meta.get("t", "")):
        hard = "vehicul fără an"
    if not hard and not is_car and DBX and meta.get("a") and (w := variant.missing(meta.get("t", ""), d["desc"], [t for t, _ in DBX.evidence_titles(meta["a"])], common_words())):
        hard = "comparat cu altă variantă"
        log("Altă variantă:", w)
    if hard:
        return False, hard
    if DBX and not is_car:                        # același anunț pus din nou, cu alt link
        sent = [x for x in DBX.cache_get("descrieri", 7 * 86400) or [] if x[0] > time.time() - 7 * 86400]
        if any(x[1] != url and abs(x[2] - meta["p"]) <= 0.05 * x[2] and (adcheck.same_text(x[3], d["desc"][:600]) or len(x) > 4 and (x[2] == meta["p"] or len(meta.get("t") or "") >= 18) and x[4] == meta.get("t") and x[0] > time.time() - 86400 and min(len(x[3].split()), len(d["desc"].split())) < 15) for x in sent):
            return False, "repostat"                # aceeași descriere, sau același titlu și preț în aceeași zi, cu un text prea scurt ca să-l comparăm
        DBX.cache_put("descrieri", [x for x in sent if x[1] != url][-250:] + [[int(time.time()), url, meta["p"], d["desc"][:600], meta.get("t")]])
    return True, ("⚠️ Din descriere: „" + "”, „".join(warn) + "”") if warn else ""


def quotas(st, cfg) -> dict:
    """Ce s-a trimis în ultima oră și cât mai e voie: total, „de verificat”, „de reparat”."""
    d, now, out = cfg.get("defaults", {}), time.time(), {}
    for k, key in (("all", "alert_times"), ("tier2", "tier2_times"), ("fix", "fix_times")):
        out[k] = st.setdefault(key, [])
        out[k][:] = [t for t in out[k] if t > now - 3600]
    out["max"] = {"all": int(st["settings"].get("max_pe_ora", d.get("max_alerte_pe_ora", 20))), "tier2": int((d.get("de_verificat") or {}).get("max_pe_ora", 4)), "fix": int((d.get("de_reparat") or {}).get("max_pe_ora", 3))}
    return out


def dispatch(st, cfg, queue, ctx, final=False) -> list:
    """Trimite din coadă, cele mai bune întâi, cel mult 2 pe categorie și în limita pe oră. În timpul scanării pleacă doar clasele A și B;
    la final pleacă și restul. Nimic nu se pierde pentru că limita e atinsă: ce nu a încăput rămâne la rând (vezi `backlog`)."""
    d, q, left, late = cfg.get("defaults", {}), quotas(st, cfg), [], []
    back = late if final else left
    limit, max_near = int(d.get("max_alerte_pe_scanare", 15)), int((d.get("masini_sub_piata") or {}).get("pe_scanare", 2))
    for item in dedupe_queue(queue):
        score, nm, text, meta = item
        rep, low, good = meta.get("v") == "reparat", meta.get("v") == "aproape", meta.get("g") in ("A", "B")
        if not final and not good:
            left.append(item)
            continue
        keys = {("id", meta["l"]), ("text", re.sub(r"\W+", " ", meta["t"].lower()).strip(), round(meta["p"]))}
        if keys & ctx["keys"] or DBX and DBX.already_alerted(meta["l"], meta["p"]):
            continue                                         # trimis deja, poate chiar cât a stat la rând
        # în timpul scanării păstrăm un sfert din limită pentru ofertele A găsite mai târziu
        room = q["max"]["all"] if final or meta.get("g") == "A" else 0.75 * q["max"]["all"]
        full = ctx["sent"] >= limit or ctx["per"].get(nm, 0) >= 2 or len(q["all"]) >= room or not good and ctx.get("read", 0) >= MAX_READ
        two, box = nm.startswith("Moto "), "fix" if rep else "tier2"
        many = ctx["near"].get(two, 0) >= (1 if two else max_near)
        if low and (full or many):
            near_back(st, item)
            continue
        if not low and (full or meta.get("v") and len(q[box]) >= q["max"][box]):
            back.append(item)
            continue
        ctx["keys"] |= keys
        ctx["read"] = ctx.get("read", 0) + 1
        ok, extra = check_before_send(meta)
        if ok:
            ok, extra, text, meta = final_deal(st, cfg, meta, text, extra)
        if not ok:
            ctx["dropped"][extra] += 1
            if DBX and extra != "scos" and not meta.get("v") == "reparat":
                DBX.set_aside(meta["l"])
            continue
        if meta.get("note") and meta["note"] not in text:       # calculul s-a refăcut după citire; de unde vine oferta rămâne scris
            text = meta["note"] + "\n\n" + text
        if extra:
            text = text + "\n" + extra if extra.startswith("ℹ️") else extra + "\n\n" + text
            if not rep and REPAIR.search(extra) and not extra.startswith("ℹ️"):
                text = "🔧 Profitul de mai jos NU scade reparația sau piesa lipsă din descriere.\n" + text
        was, low = low, meta.get("v") == "aproape"            # după citirea fișei poate coborî la „sub piață” sau urca la „de verificat”; fiecare are limita ei
        if low and not was:
            score = meta.get("b") or 20
            if many or not near_left(cfg, st, two):
                near_back(st, (score, nm, text, meta))
                ctx["keys"] -= keys
                continue
        if meta.get("v") and not low:
            if good or was:
                score = (meta.get("s") or 0) * 100 + (meta.get("pr") or 0) / 100 - LATE * bool(meta.get("late"))
            if len(q[box]) >= q["max"][box]:
                back.append((score, nm, text, {**meta, "sc": score}))
                ctx["keys"] -= keys
                continue
            q[box].append(time.time())
        if send_deal(st, text, meta) is False:
            log("Alertă netrimisă (Telegram nu răspunde); rămâne pentru scanarea următoare.")
            st.setdefault("unsent", []).append([score, nm, text, meta, time.time()])
            continue
        ctx["per"][nm] = ctx["per"].get(nm, 0) + 1
        ctx["sent"] += 1
        if low:
            ctx["near"][two] = ctx["near"].get(two, 0) + 1
            key = "moto" if two else "n"
            st["near"][key] = st["near"].get(key, 0) + 1
        q["all"].append(time.time())
        if (late_by := minutes_since(meta.get("born"))) is not None and late_by < 7 * 1440 and "🔁 " not in text:      # cele reluate din memorie ar strica măsurătoarea
            st["lat"] = (st.get("lat") or [])[-299:] + [[int(time.time()), late_by]]      # cât a trecut de la publicare până la alertă
        if DBX:
            DBX.mark_alerted(meta["l"], meta["p"], meta["a"])
        if meta.get("g") in ("A", "B"):
            add_candidate(st, {"title": meta["t"], "price": meta["p"], "below": meta.get("b", 0), "profit": round(meta.get("pr") or 0), "roi": meta.get("roi", 0), "dem": meta.get("dem") or "🟡", "loc": meta.get("loc", ""), "url": meta["u"], "score": meta.get("s", 0)})
    if final:
        st["backlog"] = (st.get("backlog") or []) + [[*x[:4], x[3].get("at") or time.time()] for x in sorted(late, key=lambda x: -x[0])][:60]
    return left


def near_back(st, item):
    """Nu a mai încăput la „sub piață”: se întoarce la rând, cu vechimea ei."""
    box = st.setdefault("near", {})
    box["wait"] = [[*item[:4], item[3].get("at") or int(time.time())]] + box.get("wait", [])


def whereabouts(page) -> dict:
    """Unde e vânzătorul și dacă trimite, după ce anunțul a fost deschis: {km_to, ships}."""
    page = page or {}
    km = geo.road_km(*page["pos"]) if page.get("pos") else None
    return ({"km_to": km} if km is not None else {}) | ({"ships": False} if adcheck.handover(page.get("desc")) == "personal" else {})


def final_deal(st, cfg, meta, text, extra):
    """Anunțul tocmai a fost citit: refacem calculul cu prețul, configurația și descrierea de acum. Întoarce (trimitem?, motiv sau avertisment, text, meta)."""
    page, name = _PAGE.pop(meta["u"], None), str(meta.get("n", ""))
    meta = {**meta, **{k: v for k, v in ((page or {}).get("who") or {}).items() if meta.get(k) is None}}      # contul și data publicării: la ofertele reluate din memorie se văd abia aici
    if DBX and page and name.startswith("Mașini "):
        return car_second_look(cfg, meta, text, extra, page)
    if DBX and page and name.startswith("Moto "):
        return moto_second_look(cfg, meta, text, extra, page)
    if not DBX or not meta.get("g") or name.startswith(("Mașini", "Moto ", "OLX ", "Autovit ")):
        if meta.get("g") in ("A", "B") and page is None and site_of(meta["u"]):      # fără descriere citită nu e o ofertă sigură
            meta = {**meta, "g": "C", "v": "verificat"}
            text = re.sub(r"🟢 [^·\n]+ · clasa [AB]", "🟡 De verificat · clasa C", text, count=1)
        return True, extra, text, meta
    r = DBX.c.execute("SELECT url, title, location, condition, facts FROM listings WHERE id=?", (meta["l"],)).fetchone()
    if not r:
        return True, extra, text, meta
    title = (page or {}).get("name") or r["title"]
    price = (page or {}).get("lei") or meta["p"]
    found, clash = details.facts(title, page["desc"], {}) if page else (r["facts"] or "", [])
    ad = {"title": title, "price": price, "url": meta["u"], "promoted": False, "location": r["location"], "state": r["condition"] or "", "facts": " ".join(dict.fromkeys(f"{r['facts'] or ''} {found}".split())), "clash": clash, "acc_days": meta.get("acc"), "sk": meta.get("sk"), "born": meta.get("born"), "bat": adcheck.battery(page["desc"]) if page else 0, **whereabouts(page)}
    if not (lst := normalize(ad, name)):
        return True, extra, text, meta
    idt = rident.identify(lst.full)
    auto = next((x for x in cfg.get("autopilot", []) if (x.get("name") or x.get("q")) == name), {})
    warn = adcheck.judge(page["desc"], title, price)[1] if page else []
    comps = same_age(ad, model_comparables(cfg, idt.query, {"left": 0})) if idt.query else []

    def weigh(ad):
        lst = normalize(ad, name)
        an = with_history(lst, idt, comps, ad, cfg, liquidity=auto.get("cerere", "medie"), category=name)
        return lst, an, grade_deal(an, lst, ad, cfg, page=bool(page), warn=warn, demand=auto.get("cerere", "medie"), desc=page["desc"] if page else "") if an.profit else None

    lst, an, d = weigh(ad)
    if not an.profit:
        return False, "după citire: " + (an.blockers or ["fără preț de piață"])[0].split("(")[0].strip(), text, meta
    if ad.get("ships") is False and tier_of(an, cfg) is None:      # cu drumul tău nu mai rămâne câștig; cu un curier, poate: se întreabă vânzătorul
        mine = an.profit
        other = weigh({**ad, "ships": None})
        if other[2] and tier_of(other[1], cfg) is not None and mine.profit_net >= 0:      # dacă drumul mănâncă tot, nu mai e o ofertă
            lst, an, d = other
            lst.extra["ships"] = False
            ask = f"predă doar personal{f', la ~{ad['km_to']} km' if ad.get('km_to') else ''}: cu drumul tău (~{fmt(mine.ipoteze['transport'])} lei) rămân ~{fmt(mine.profit_net)} lei. Întreabă dacă trimite prin curier"
            d.grade, d.need = "C", [ask] + (d.need if d.grade == "C" else [])
            rdeals.note(d, ["predă doar personal" + (f", la ~{ad['km_to']} km" if ad.get("km_to") else "")], "drum", 2 if (ad.get("km_to") or 0) >= 150 else 1)
    if page:
        ai.review(DBX, meta["l"], d, idt.label(), title, page["desc"], cfg)       # oprit implicit; poate doar să coboare oferta
    tier = tier_of(an, cfg)
    DBX.regrade(meta.get("a"), price, an, d, idt.fingerprint)
    if tier is None:
        return False, "după citire: " + (d.need or ["scor mic"])[0].split("(")[0].strip(), text, meta
    new = {**meta, **alert_item(lst, an, name, meta.get("a"), cfg, tier=tier)[3]}
    note = m[0] if (m := re.search(r"🔁 Anunț mai vechi[^\n]*|📉 Îl urmăream[^\n]*", text)) else ""
    return True, extra, item_text(lst, an, name, tier=tier, note=note, price_drop=meta.get("old")), new


def search_market(st, search, name, key, ads, seen, hist, defaults):
    """Prețul pieței pentru o căutare: mediana ei sau, la mașini și telefoane cu variante, câte una pe grup. {median, grouped, group_of, ymed, vpool}"""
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

    vpool = (vehicle_pool(name, [a for a in ads if not is_junk(a, search, defaults, False)])
             if search.get("autovit") or search.get("group_by_year") else None)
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
    if search.get("ref"):
        # căutare-țintă cu preț plafonat (E2): pagina are doar prețuri mici, deci referința e mediana pieței
        # măsurată separat, iar comparabilele vin doar din căutarea dedicată modelului (necapată)
        median, grouped, ymed = float(search["ref"]), False, {}
    return {"median": median, "grouped": grouped, "group_of": group_of, "ymed": ymed, "vpool": vpool, "by_year": by_year}


def judge_ad(cfg, search, name, ad, ads, mk, pct, defaults, dedicated, drops, run):
    """Un anunț dintr-o căutare: produs → anunțuri identice → preț → profit → clasă. Întoarce (rang, căutare, text, meta) sau None când nu e o ofertă."""
    median, grouped, group_of, ymed, vpool, by_year = (mk[k] for k in ("median", "grouped", "group_of", "ymed", "vpool", "by_year"))
    dem_icon = DEMAND.get(search.get("cerere", "medie"), DEMAND["medie"])[0]
    grp = group_of(ad) if grouped else ""
    ref = ymed.get(grp) if grouped else median
    if not ref:
        return None
    below = (ref - ad["price"]) / ref * 100
    if below < min(pct, 50) or below >= float(search.get("max_below", 85)):
        return None  # peste 85% sub piață e de obicei eroare de preț, piese sau țeapă
    lst = normalize(ad, name)
    if not lst or (DBX and DBX.already_alerted(lst.id, lst.price)):
        return None
    if ad.get("dup_of") and DBX and DBX.already_alerted(ad["dup_of"], lst.price):
        return None   # același produs repostat cu alt link
    comps = [] if search.get("ref") else [
        {"url": x["url"], "title": x["title"], "price": x["price"], "source": lst.source,
         "year": x.get("year", ""), "state": x.get("state", ""), "facts": x.get("facts", "")}
        for x in ads if not is_junk(x, search, defaults, False) and (not grouped or group_of(x) == grp)]
    idt = rident.identify(lst.full)
    if idt.broken or (vpool is None and not idt.identifiable):
        if DBX:   # respins înainte de preț, cu motiv vizibil în /dashboard (audit M3)
            DBX.save_analysis(lst.id, name, name, lst.price, ranalyze.pricing.MarketEstimate(), None, None,
                              rscoring.merge(cfg.get("scor"))["versiune"],
                              reasons=["produs stricat sau pentru piese" if idt.broken else "produs neidentificabil (fără marcă și model)"])
        return None
    # comparabile dintr-o căutare dedicată modelului (audit H1), cache 3 zile
    if vpool is not None:                 # mașini Autovit: după an, km, combustibil, putere, nu după titlu
        have = {x["url"] for x in vpool}
        comps = vehicle_comps(ad, vpool + [x for x in car_market(cfg, name, ad, dedicated) if x["url"] not in have])
    else:
        if idt.query and dedicated["left"] > 0:
            comps += model_comparables(cfg, idt.query, dedicated)
        comps = same_age(ad, comps, strict=bool(by_year))
    acfg = cfg
    if search.get("min_profit") or search.get("min_roi"):   # praguri proprii căutării (ex. mașini)
        sc_c = dict(cfg.get("scor") or {})
        own = {k: float(search[f]) for f, k in (("min_profit", "profit_net_min"), ("min_roi", "roi_min")) if search.get(f)} | ({"scor_min": VEHICLE_SCORE} if vpool is not None else {})
        sc_c["categorii"] = {**(sc_c.get("categorii") or {}), name: own}
        acfg = {**acfg, "scor": sc_c}
    if needs_pickup(search, name):   # obiecte mari: se merge cu mașina, fără curier
        acfg = {**acfg, "profit": {**(acfg.get("profit") or {}), "curier": 0}}
    kw = dict(liquidity=search.get("cerere", "medie"), category=name, query=search.get("q") or name)
    an = (ranalyze.analyze(lst, comps, cfg=acfg, vehicle=True, **kw) if vpool is not None else
          with_history(lst, idt, comps, ad, acfg, **kw))
    run["analyses"] += 1
    if not an.profit:
        if DBX:
            DBX.save_analysis(lst.id, name, name, lst.price, an.estimate, None, None,
                              rscoring.merge(cfg.get("scor"))["versiune"], reasons=an.blockers or [])
        return None
    tier = None
    if vpool is None:
        grade_deal(an, lst, ad, acfg, demand=search.get("cerere", "medie"))
        tier = tier_of(an, cfg)
    elif an.passed or second_tier_ok(an, cfg) and an.estimate.used >= 4:          # trei mașini nu fac o piață
        d = vehicle_grade(an, lst, ad, cfg, "" if an.passed else "verificat")
        tier = "" if d.grade in ("A", "B") else "verificat"
    aid = DBX.save_analysis(lst.id, name, name, lst.price, an.estimate, an.profit, an.score, rscoring.merge(cfg.get("scor"))["versiune"],
                            reasons=None if tier is not None or not an.deal else (an.deal.need or an.score.motive_respins or ["scor mic"]), deal=an.deal, fp=idt.fingerprint if vpool is None else "") if DBX else None
    if tier is None:
        return None
    text = ranalyze.alert_text(lst, an, search_name=name + (f" · {grp}" if grp else ""),
                               marketplace=(by_host(lst.source).name if by_host(lst.source) else lst.source),
                               price_drop=drops.get(ad["url"]), fmt=fmt,
                               car=vehicle.label(ad) if vpool is not None else "", cars={x["url"]: x["car"] for x in comps if x.get("car")})
    cb = compare_block(lst, an)
    text += ("\n\n" + cb) if cb else ""
    if tier:
        text = (f"🟡 DE VERIFICAT – estimare nesigură ({an.estimate.n} {'mașini comparabile' if vpool is not None else 'produse identice'}, încredere "
                f"{an.estimate.confidence:.2f}). Verifică prețurile înainte să suni.\n\n" + text)
    meta = {**alert_item(lst, an, name, aid, cfg, tier=tier)[3], "old": drops.get(ad["url"]), "dem": dem_icon}
    return RANK.get(an.deal.grade, 0) + an.deal.score * 100 + an.profit.profit_net / 100, name, text, meta


def scan_once(cfg, st):
    cfg = eff_cfg(cfg, st)
    defaults = cfg.get("defaults", {})
    s = st["settings"]
    eur = float(defaults.get("eur_to_lei", 5.0))
    pct_global = float(s.get("deal_pct", defaults.get("deal_pct", 25)))
    alerts, checked = 0, 0
    channel_pool = []
    deal_queue = []
    health = Health(st)
    dedicated = {"left": int(defaults.get("cautari_dedicate_pe_scanare", 30))}
    run = {"listings": 0, "new_listings": 0, "price_drops": 0, "analyses": 0, "errors": 0}
    rid = DBX.run_start() if DBX else None
    again(st)
    ctx = {"per": {}, "sent": 0, "near": {}, "dropped": Counter(), "keys": set()}
    for search in plan_searches(cfg, st):
        pulse(st)
        name = search["name"]
        url = build_url(search, s)
        key = name + "|" + (s.get("zona") or "ro")
        src = by_host(urlparse(url).netloc)
        sid = src.id if src else (site_of(url) or "necunoscut")
        if not site_of(url) or not allowed_by_robots(url):
            log(f"[{pub(name)}] sar peste (site nesuportat sau interzis de robots.txt)")
            continue
        if not health.allowed(sid):
            continue   # circuit breaker: sursa are erori repetate, celelalte continuă
        try:
            ads = get_listings(fetch(url), url, eur)
        except Exception as e:
            log(f"[{pub(name)}] nu am putut citi pagina:", why(e))
            health.failure(sid, why(e))
            run["errors"] += 1
            continue
        health.success(sid, len(ads))
        if health.blind(sid) and st.get("blind_day") != today():
            st["blind_day"] = today()
            send(st, f"⚠️ {sid} răspunde, dar nu mai găsesc niciun anunț în pagină. Probabil și-a schimbat structura; până la reparare nu primești alerte de acolo.")
        checked += 1
        if search.get("must"):      # titlul trebuie să fie chiar modelul căutat (OLX adaugă și anunțuri vecine)
            ads = [a for a in ads if re.search(search["must"], a["title"], re.I)]
        run["listings"] += len(ads)
        # normalizare + istoric: anunțuri noi, duplicate, scăderi de preț
        drops = {}
        if DBX:
            for a in ads:
                lst = normalize(a, name)
                if not lst:
                    continue
                r = DBX.upsert_listing(lst)
                run["new_listings"] += r["new"]
                if r["dup_of"]:
                    a["dup_of"] = r["dup_of"]
                if r["price_change"] <= -5 and a["url"] in set(st["seen"].get(key, [])):
                    drops[a["url"]] = r["old_price"]
                    run["price_drops"] += 1
        first_time = key not in st["seen"]
        seen = set(st["seen"].setdefault(key, []))
        hist = st["prices"].setdefault(key, [])
        fresh = [a for a in ads if a["url"] not in seen]
        if search["kind"] == "deal":
            fresh += [a for a in ads if a["url"] in drops]   # reevaluăm anunțurile cu preț scăzut
        mk = search_market(st, search, name, key, ads, seen, hist, defaults)
        median = mk["median"]
        pct = float(search.get("deal_pct", pct_global)) + float(s.get("pct_adj", {}).get(name, 0))
        log(f"[{pub(name)}] {len(ads)} anunțuri, {len(fresh)} noi, mediană {median and round(median)}")
        new_alerts = 0
        if search["kind"] == "new":
            posted = set(st.get("ch_posted", []))
            for a in ads:
                if a["url"] not in posted and not is_junk(a, search, defaults, False):
                    channel_pool.append(a)
        for ad in fresh:
            pulse(st)
            if ad["url"] not in seen:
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
                auction_send(st, f"🏛 {name} – anunț nou\n{ad['title']}\n💰 preț de pornire {fmt(ad['price'])} lei\n"
                         "Lipește-l în Radar Revânzare ca să vezi cât valorează.\n" + ad["url"])

                continue
            if search["kind"] == "signal":
                alerts += 1
                send(st, f"⚡ Vânzare urgentă\n{ad['title']}\n💰 {fmt(ad['price'])} lei\n{loc}{ad['url']}", topic=topics.of("", ad["title"]))
                continue
            if item := judge_ad(cfg, search, name, ad, ads, mk, pct, defaults, dedicated, drops, run):
                deal_queue.append(item)
                if item[3].get("g") == "A":
                    deal_queue = dispatch(st, cfg, deal_queue, ctx)
        time.sleep(random.uniform(1.5, 2.5))
    for part, fn in (("Mașini", wide_cars), ("Moto", wide_motos), ("Categorii", lambda c, s_: wide_products(c, s_, dedicated, lambda q: dispatch(s_, c, q, ctx))), ("De reparat", lambda c, s_: repair_searches(c, s_, dedicated))):
        deal_queue = dispatch(st, cfg, deal_queue + (safe(part, fn, cfg, st) or []), ctx)
    deal_queue += second_look(cfg, st)
    deal_queue += safe("Europa", europe_queue, cfg, st) or []           # o eroare aici nu trebuie să țină pe loc ofertele de pe OLX
    deal_queue += near_queue(cfg, st)
    deal_queue += [tuple(x[:4]) for x in st.get("unsent", []) if time.time() - x[4] < 3 * 3600]
    st["unsent"] = []
    deal_queue += backlog(st)
    dispatch(st, cfg, deal_queue, ctx, final=True)
    alerts += ctx["sent"]
    dropped = ctx["dropped"]
    if dropped:
        log("Alerte oprite după citirea anunțului:", dict(dropped))
    if any(n_wait := (len(st.get("backlog") or []), len((st.get("near") or {}).get("wait") or []))):
        log(f"La rând pentru scanările următoare: {n_wait[0]} oferte, {n_wait[1]} „sub piață”.")
    if DBX and rid:
        DBX.run_end(rid, searches=checked, alerts=alerts, **run)
    publish_auctions(st, cfg, channel_pool)
    st["last_status"] = (f"🕐 Ultima scanare: {time.strftime('%d.%m %H:%M')} UTC\n{checked} căutări verificate, {alerts} alerte trimise."
                         + ("\n⏸ Alertele sunt pe pauză." if s.get("pauza") else ""))
    return alerts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loop", type=int)
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--daemon", type=int, help="rulează continuu N minute (GitHub Actions), cu scanare la fiecare 20 min")
    ap.add_argument("--restore", help="pune o copie de siguranță în locul memoriei (ex. backup-zi-1)")
    args = ap.parse_args()
    if args.restore:
        return restore(args.restore)
    cfg = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))
    cfg.setdefault("defaults", {})
    if args.daemon:
        return daemon(cfg, args.daemon)
    data_pull()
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


ENC_FILES = {"state.json.enc": STATE_FILE, "feeds_state.json.enc": FEEDS_FILE, "radar.db.enc": None}


def _git(*args, check=False, inp=None):
    import subprocess
    r = subprocess.run(["git", "-c", "user.name=radar-bot", "-c", "user.email=radar-bot@users.noreply.github.com", *args],
                       cwd=ROOT, capture_output=True, input=inp)
    if check and r.returncode:
        raise RuntimeError(r.stderr.decode(errors="ignore")[:300])
    return r


_LOADED = {"listings": 0}


def on_git() -> bool:
    """Memoria stă pe ramura „data”: mereu pe GitHub Actions; pe un server al tău, cu RADAR_GIT=1 (deploy/README.md)."""
    return bool(TOKEN and (os.environ.get("GITHUB_ACTIONS") or os.environ.get("RADAR_GIT") == "1"))


def remote_head() -> str:
    """Commitul aflat acum pe ramura memoriei; gol dacă nu există sau nu răspunde."""
    r = _git("ls-remote", "origin", f"refs/heads/{DATA_BRANCH}")
    return r.stdout.decode().split("\t")[0].strip() if r.returncode == 0 else ""


def _stop(msg):
    """Mai bine fără scanare decât cu memoria ștearsă: ieșim cu eroare, iar workflow-ul reîncearcă."""
    log(msg)
    time.sleep(120)
    raise SystemExit(1)


def safe(name, fn, *args):
    """O sursă stricată nu are voie să oprească restul botului."""
    try:
        return fn(*args)
    except Exception as e:
        log(f"{name}: eroare", why(e))
        return None


def exec_note(i):
    """Pentru un teren intravilan cu suprafață cunoscută: cât se cere pe OLX în aceeași localitate."""
    if i["cat"] != "LND" or i["land"] != "URBAN" or not re.fullmatch(r"\d+", i["m"]) or not int(i["m"]):
        return ""
    rows = [r[0] for r in DBX.c.execute("SELECT ppm, city FROM imob WHERE kind='teren' AND ts>?", (int(time.time()) - 45 * 86400,)) if rident.norm_text(r[1]) == rident.norm_text(i["city"])]
    if len(rows) < 5:
        return ""
    mine = i["price"] / float(DBX_EUR["v"]) / int(i["m"])
    return f"📊 {mine:.0f} €/m² · pe OLX, în localitate, se cere ~{statistics.median(rows):.0f} €/m² ({len(rows)} anunțuri)"


DBX_EUR = {"v": 5.1}


MUST = {"olx": 3, "insolventa": 12, "tbauctions": 24, "2performant": 24, "profitshare": 24, "executari": 12, "unpir": 24, "anabi": 48}


def silent_sources(st, now=None) -> list:
    """Ce a tăcut fără să dea eroare: surse necitite de prea multe ore, curs vechi, memorie nesalvată."""
    now, h = now or time.time(), st.get("source_health", {})
    out = [f"{k}: necitit de {round((now - h[k]['last_ok']) / 3600)} ore" for k, hours in MUST.items() if h.get(k, {}).get("last_ok") and now - h[k]["last_ok"] > hours * 3600]
    if DBX and (r := DBX.c.execute("SELECT max(ts) FROM cars WHERE url LIKE '%autovit.ro%'").fetchone()[0]) and now - r > 12 * 3600:
        out.append(f"Autovit: nicio mașină citită de {round((now - r) / 3600)} ore")
    day = st.get("eur_rate", {}).get("day")
    if not day or (datetime.date.fromtimestamp(now) - datetime.date.fromisoformat(day)).days > 3:
        out.append(f"cursul euro: ultimul citit {day or 'niciodată'}")
    if _LOADED.get("fail", 0) >= 3:
        out.append(f"memoria nu s-a salvat de {_LOADED['fail']} ori la rând")
    copie = json.loads(r[0]) if DBX and (r := DBX.c.execute("SELECT v FROM meta WHERE k='copie'").fetchone()) else {}
    if copie and (not copie["ok"] or now - copie["ts"] > 50 * 3600):
        out.append(f"copia de siguranță: {copie['err'] or 'cea mai nouă are peste două zile'}")
    return out


def watch_sources(st):
    """O dată pe zi, ziua: îți scrie ce nu mai merge. Tace când totul e bine."""
    if not 9 <= ro_hour() <= 21 or st.get("watch_day") == today():
        return
    bad = silent_sources(st)
    log(f"Paznic: {'; '.join(bad) or 'toate sursele merg'}")
    if bad and send(st, "🛠 Ceva nu mai merge la bot:\n" + "\n".join("• " + b for b in bad) + "\n\nTrimite-i lui Claude acest mesaj.") is False:
        return
    if bad:
        st["watch_day"] = today()


def scan_unpir(cfg, st, every=2 * 3600, show=6):
    """Licitațiile online UNPIR: fiecare o singură dată, din nou doar dacă repornește cu cel puțin 5% mai jos."""
    m, health, now = st.setdefault("unpir", {}), Health(st), time.time()
    if not DBX or not cfg["defaults"].get("unpir") or now - m.get("ts", 0) < every or not health.allowed("unpir"):
        return 0
    m["ts"], got, bad = int(now), [], 0
    for cat, _, _ in unpir.CATS:
        u = unpir.url(cat)
        if not allowed_by_robots(u):
            continue
        pulse(st)
        try:
            got += unpir.items(fetch(u), cat)
        except requests.RequestException as e:
            bad += 1
            log(f"UNPIR {cat}: nu am putut citi", type(e).__name__)
            if bad >= 2:
                break
        time.sleep(random.uniform(2, 3.5))
    if not got:
        health.failure("unpir", "nicio licitație citită")       # și când pagina își schimbă forma, nu doar la erori
        log("UNPIR: nicio licitație citită")
        return 0
    health.success("unpir", len(got))
    seen = m["seen"] = {k: v for k, v in m.get("seen", {}).items() if now - v[1] < 120 * 86400}
    good = [x for x in {x["id"]: x for x in got}.values() if unpir.wanted(x, now)]
    new = [x for x in good if x["id"] not in seen or x["price"] <= 0.95 * seen[x["id"]][0]]
    rows = [r for x in new if unpir.worth(*(r := (x, unpir.market(DBX, x))))]
    # întâi mașinile mult sub cât se cere pe OLX, apoi restul vehiculelor, apoi ce începe mai repede
    rows.sort(key=lambda r: (r[0]["price"] / r[1][0] if r[1] and not unpir.BROKEN.search(rident.norm_text(r[0]["title"])) else 2, not r[0]["cat"].startswith("auto/"), r[0]["when"]))
    sent = 0
    if rows and 8 <= ro_hour() <= 21 and not st["settings"].get("pauza"):
        t = "🏛 <b>Licitații online din insolvență</b> (UNPIR)\n\n" + "\n\n".join(unpir.line(x, fmt, k) for x, k in rows[:show]) + (
            "\n\n<blockquote expandable>Înainte să licitezi\nPrețul e doar cel de pornire și poate crește. Bunul se ia „văzut-plăcut”, fără garanție. Întreabă practicianul de TVA, acte, chei și termenul de plată. "
            "Dacă renunți după ce câștigi, pierzi garanția.</blockquote>")
        if auction_send(st, t, html=True) is not False:
            sent = len(rows[:show])
            note_auctions(st, [(x["title"], x["price"], k[0], x["url"]) for x, k in rows[:show] if k], "UNPIR")
            for x, _ in rows[:show]:
                seen[x["id"]] = [x["price"], int(now)]
    done = set(st.get("ch_posted", []))
    publish_auctions(st, cfg, [{"url": x["url"], "title": x["title"], "price": x["price"]} for x in good if x["url"] not in done and x["cat"].startswith("auto/") and unpir.worth(x, unpir.market(DBX, x))])
    log(f"UNPIR: {len(got)} licitații deschise, {len(good)} potrivite, {len(new)} noi, {sent} trimise.")
    return sent


def scan_anabi(cfg, st, every=6 * 3600, show=5, details=10):
    """Licitațiile online ale ANABI: fiecare o singură dată, din nou doar dacă repornește cu cel puțin 5% mai jos. Doar în privat."""
    m, health, now = st.setdefault("anabi", {}), Health(st), time.time()
    if not DBX or not cfg["defaults"].get("anabi") or now - m.get("ts", 0) < every or not health.allowed("anabi"):
        return 0
    m["ts"], got, cards = int(now), {}, 0
    for path, cat in anabi.PAGES:
        u = anabi.url(path)
        if not allowed_by_robots(u):
            continue
        pulse(st)
        try:
            html = fetch(u)
        except requests.RequestException as e:
            log(f"ANABI {cat or 'prima pagină'}: nu am putut citi", type(e).__name__)
            continue
        cards += html.count("licitatie-box-title")
        for x in anabi.items(html, cat, now):
            got.setdefault(x["id"], x)
        time.sleep(random.uniform(2, 3.5))
    if not cards:
        health.failure("anabi", "nicio licitație citită")       # și când pagina își schimbă forma, nu doar la erori
        log("ANABI: nicio licitație citită")
        return 0
    health.success("anabi", cards)
    seen = m["seen"] = {k: v for k, v in m.get("seen", {}).items() if now - v[1] < 120 * 86400}
    new = [x for x in got.values() if 300 <= x["price"] <= 150000 and x["when"] > now + 86400 and (x["id"] not in seen or x["price"] <= 0.95 * seen[x["id"]][0])]
    rows = []
    for x in new[:details]:
        try:
            x.update(anabi.detail(fetch(x["url"])))
        except requests.RequestException:
            continue                                         # fără detalii nu știm anul, TVA-ul și starea: rămâne pentru data viitoare
        k = anabi.market(DBX, x)
        if anabi.worth(x, k):
            rows.append((x, k))
        else:
            seen[x["id"]] = [x["price"], int(now)]           # peste prețul pieței; revine doar dacă scade
        time.sleep(random.uniform(2, 3.5))
    rows.sort(key=lambda r: (anabi.cost(r[0]) / r[1][0] if r[1] and not r[0].get("broken") else 2, r[0]["when"]))
    sent = 0
    if rows and 8 <= ro_hour() <= 21 and not st["settings"].get("pauza"):
        t = "🏛 <b>Licitațiile statului</b> (ANABI, bunuri confiscate)\n\n" + "\n\n".join(anabi.line(x, fmt, k) for x, k in rows[:show]) + (
            "\n\n<blockquote expandable>Înainte să licitezi\nÎți faci cont la ANABI și plătești garanția înainte. Prețul de pornire poate crește. Bunul se ia așa cum e, fără garanție: cere o vizionare, întreabă de chei, acte, TVA și termenul de ridicare. "
            "Dacă nu plătești după ce câștigi, pierzi garanția.</blockquote>")
        if auction_send(st, t, html=True) is not False:
            sent = len(rows[:show])
            note_auctions(st, [(x["title"], anabi.cost(x), k[0], x["url"]) for x, k in rows[:show] if k and not x.get("broken")], "ANABI")
            for x, _ in rows[:show]:
                seen[x["id"]] = [x["price"], int(now)]
    if rows and not sent and ro_hour() < 8:                  # găsite noaptea: le trimitem după ora 8, nu peste 6 ore
        m["ts"] = int(now) - every + (8 - ro_hour()) * 3600
    log(f"ANABI: {len(got)} licitații deschise, {len(new)} noi, {len(rows)} sub piață sau fără comparație, {sent} trimise.")
    return sent


EU_RATES = ("EUR", "PLN", "GBP", "USD")


def currency_rates(st) -> dict:
    """Câți lei face o unitate din fiecare monedă: euro din cursul zilei, restul din același fișier BNR, o dată pe zi."""
    r = st.setdefault("rates", {})
    if r.get("day") != today():
        try:
            xml = requests.get("https://curs.bnr.ro/nbrfxrates.xml", headers={"User-Agent": UA}, timeout=20).text
            got = {c: float(m[1]) for c in EU_RATES if (m := re.search(rf'currency="{c}"[^>]*>([\d.]+)<', xml))}
            if got.get("EUR"):
                r.update(day=today(), **got)
        except (requests.RequestException, ValueError) as e:
            log("Cursuri BNR: indisponibile", type(e).__name__)
    return {"RON": 1.0, "EUR": DBX_EUR["v"], **{c: r[c] for c in EU_RATES if r.get(c)}}


def europe_queue(cfg, st, limit=150) -> list:
    """Ofertele noi din fluxurile publice din UE, evaluate cu prețul ajuns aici. Întoarce elemente pentru coada de alerte."""
    if not DBX or not cfg["defaults"].get("europa") or st["settings"].get("pauza"):
        return []
    lands, out, n = {f["id"]: f["land"] for f in rfeeds.FEEDS if f.get("land")}, [], Counter()
    eu = st.get("rss", {}).get("eu", [])
    todo, st.setdefault("rss", {})["eu"] = [i for i in eu if i["src"] in lands and time.time() - i["ts"] < 86400][:limit], eu[limit:]
    rates = currency_rates(st) if todo else {}
    for it in todo:
        r = arbitrage.evaluate(it, lands[it["src"]], DBX.similar, cfg, rates)
        if not r:
            n["fără produs clar"] += 1
            continue
        lst, an, cost = r
        if not an.profit:
            n["fără piață aici"] += 1
            continue
        d = an.deal = arbitrage.judge(it, an, cost, cfg)
        n[d.grade] += 1
        tier = tier_of(an, cfg)
        if tier is None or DBX.already_alerted(lst.id, lst.price):
            continue
        DBX.upsert_listing(lst, an.identity)
        aid = DBX.save_analysis(lst.id, "Europa", "Europa", lst.price, an.estimate, an.profit, an.score, rscoring.merge(cfg.get("scor"))["versiune"], deal=d, fp=an.identity.fingerprint)
        rank, name, _, meta = alert_item(lst, an, "Europa", aid, cfg, tier=tier)
        out.append((rank, name, arbitrage.text(it, an, d, cost, fmt), meta))
    if todo:
        log(f"Europa: {len(todo)} oferte noi comparate: {dict(n)}")
    return out


def bring_cmd(st, cfg, args) -> str:
    """/aduc 300 eur germania iphone 14 128gb: cât te costă până la tine și la cât s-ar vinde aici."""
    how = ("Scrie așa:\n/aduc 300 eur germania iphone 14 128gb\n/aduc 8000 eur germania masina\n/aduc 100 eur olanda licitatie 18 generator honda\n(18 = comisionul casei de licitații, în procente)\n"
           "Adaugă „particular” după țară dacă vinde un om, nu un magazin.")
    price, _ = arbitrage.money(args[0]) if args else (None, "")
    cur = (args[1].upper().replace("LEI", "RON").replace("€", "EUR") if len(args) > 1 else "")
    land = landed.country(args[2]) if len(args) > 2 else ""
    rates = currency_rates(st)
    if not price or cur not in rates or not land:
        return how
    rest, kind, fee = list(args[3:]), "magazin", 0.0
    if rest and rident.norm_text(rest[0]) in ("particular", "licitatie", "masina", "auto"):
        kind = {"auto": "masina"}.get(rident.norm_text(rest[0]), rident.norm_text(rest[0]))
        rest = rest[1:]
        if kind == "licitatie" and rest and re.fullmatch(r"\d{1,2}%?", rest[0]):
            fee, rest = float(rest[0].rstrip("%")), rest[1:]
    title = " ".join(rest)
    idt = rident.identify(title)
    fam = "telefon" if idt.brand in rident.PHONES else ""
    x = landed.compute(price, cur, land, rates, kind=kind, fee_pct=fee, family=fam)
    if p := resale.pace(DBX, topics.of("", title), idt.fingerprint) if kind != "masina" else None:
        landed.hold(x, 7 + resale.days_until(0.5, resale.ASKED, p["x"], True))       # o săptămână pe drum, apoi cât stă la vânzare
    text = landed.explain(x, fmt)
    if kind != "masina" and idt.identifiable and DBX:
        lst = normalize({"url": "https://aduc.local/x", "title": title, "price": x.total, "location": "", "state": compare.state_of(title, "") or "nou"}, "Europa")
        home = {**cfg, "profit": {**(cfg.get("profit") or {}), "transport": 0, "curier": 0, "lei_pe_km": 0}}
        an = ranalyze.analyze(lst, DBX.similar(idt) + same_age({"title": title}, model_comparables(cfg, idt.query, {"left": 1})), cfg=home, identity=idt) if lst else None
        if an and an.profit:
            text += (f"\n\n📊 Aici: mediană {fmt(an.estimate.median)} lei din {an.estimate.used} anunțuri identice, revânzare prudentă {fmt(an.estimate.conservative)} lei"
                     f"\n📈 Profit net {'+' if an.profit.profit_net >= 0 else ''}{fmt(an.profit.profit_net)} lei · ROI {an.profit.roi:.0f}%"
                     + ("" if an.profit.profit_net > 0 else "\n⛔ Nu merită: ajunge la tine mai scump decât se vinde."))
        else:
            text += "\n\nNu am destule anunțuri identice pe OLX ca să spun la cât se vinde aici."
    return text + f"\n\nReguli de TVA și vamă verificate la {landed.CHECKED}. Dacă vinzi des ca să câștigi, ai nevoie de PFA sau firmă: întreabă un contabil."


def send_cmd(st, args) -> str:
    """/trimit 1200 300 eur germania iphone 14 128gb: cumperi aici cu 1.200 de lei, vinzi acolo cu 300 €."""
    how = ("Scrie așa:\n/trimit 1200 300 eur germania iphone 14 128gb\n(1200 = cu cât cumperi aici, în lei; 300 eur = cu cât vinzi acolo)\n"
           "Comisionul platformei îl socotesc 12%. Dacă știi altul, pune-l după țară: /trimit 1200 300 eur germania 5% iphone 14 128gb")
    buy, _ = arbitrage.money(args[0]) if args else (None, "")
    sell, _ = arbitrage.money(args[1]) if len(args) > 1 else (None, "")
    cur, land, rates = args[2].upper().replace("€", "EUR") if len(args) > 2 else "", landed.country(args[3]) if len(args) > 3 else "", currency_rates(st)
    if not buy or not sell or cur not in rates or not land or land == "RO":
        return how
    rest, fee = list(args[4:]), landed.EXPORT_FEE
    if rest and re.fullmatch(r"\d{1,2}(?:[.,]\d)?%", rest[0]):
        fee, rest = float(rest[0].rstrip("%").replace(",", ".")), rest[1:]
    title = " ".join(rest)
    x, net = landed.export(buy, sell, cur, land, rates, fee_pct=fee)
    out = [f"📤 Cumperi aici, vinzi în {land}" + (f": {title}" if title else ""), f"Încasezi {fmt(sell * rates[cur])} lei ({sell:g} {cur})", "", landed.explain(x, fmt, first="🛒 Cumperi de aici cu", last="te costă cu totul"), "",
           f"📈 {'Îți rămân' if net >= 0 else 'Pierzi'} ~{fmt(abs(net))} lei ({abs(net) / x.total:.0%} din banii puși)" + ("" if net >= 0.15 * x.total else "\n⛔ Nu merită: prea puțin pentru drum, retururi și bătaie de cap." if net > 0 else "\n⛔ Nu merită la prețurile astea.")]
    idt = rident.identify(title)
    if DBX and idt.identifiable and (here := stock_price(title)):
        out.append(f"🏠 Aici se cere ~{fmt(here['cerut'])} lei pe el ({here['n']} anunțuri): dacă îl vinzi în țară, scapi de transport și de retururi din afară.")
    return "\n".join(out) + "\n\nTransportul, comisionul și rezerva sunt estimări. Prețul de acolo îl dai tu: nu am o sursă legală cu prețuri second-hand din alte țări."


def scan_executari(cfg, st, pages=8, show=5):
    """Registrul public al executorilor: câteva pagini pe scanare, pe rând, și căutarea „Arges” o dată pe oră."""
    if not DBX or not cfg["defaults"].get("executari") or not allowed_by_robots(executari.API):
        return 0
    DBX_EUR["v"] = float(cfg["defaults"].get("eur_to_lei", 5.1))
    m, health, now = st.setdefault("exec", {}), Health(st), time.time()
    if not health.allowed("executari"):
        return 0
    seen, wait, got = m.setdefault("seen", {}), m.setdefault("wait", {}), 0
    jobs = [{"page": (m.get("page", 0) + k) % 90} for k in range(pages)]
    if now - m.get("ag", 0) > 3600:
        m["ag"] = now
        jobs += [{"searchText": "Arges", "page": k} for k in range(4)]
    for q in jobs:
        try:
            r = requests.get(executari.API, params={"pageSize": executari.SIZE, **q}, headers={"User-Agent": UA, "Accept": "application/json"}, timeout=20)
            r.raise_for_status()
            r.encoding = "utf-8"
            d = r.json()
        except (requests.RequestException, ValueError) as e:
            health.failure("executari", type(e).__name__)
            log("Executări: nu am putut citi", type(e).__name__)
            break
        rows = d.get("entries") or []
        got += len(rows)
        for i in filter(None, map(executari.item, rows)):
            if executari.public(i) and i["key"] not in m.setdefault("posted", {}):
                m.setdefault("pub", {})[i["key"]] = i
            old = seen.get(i["key"])
            if not executari.wanted(i) or old and i["price"] > 0.95 * old[0]:
                continue
            wait[i["key"]] = {**i, **({"was": old[0]} if old else {})}
        if "searchText" not in q:
            m["page"] = 0 if not rows or (q["page"] + 1) * executari.SIZE >= int(d.get("totalCount") or 0) else q["page"] + 1
            if not m["page"]:
                break
        pulse(st)
        time.sleep(random.uniform(1.5, 2.5))
    else:
        health.success("executari", got)
    for k in [k for k, i in wait.items() if not executari.wanted(i)]:
        del wait[k]
    for k in [k for k, v in seen.items() if now - v[1] > 120 * 86400]:
        del seen[k]
    # canalul: câte una, alternând vehicule și imobile; păstrăm în așteptare cele mai apropiate 60
    pub = sorted((i for i in m.get("pub", {}).values() if executari.public(i)), key=lambda i: i["when"])
    pub = [i for i in pub if i["type"] != "IMO"][:25] + [i for i in pub if i["type"] == "IMO"][:35]
    m["pub"] = {i["key"]: i for i in pub}
    if pub:
        i = min(pub, key=lambda i: (("v" if i["type"] != "IMO" else "i") == m.get("last_pub"), i["when"]))
        t, tags = executari.post(i, fmt)
        if post_channel(st, t, daily_limit=int(cfg["defaults"].get("canal_executari_pe_zi", 8)), kind="executari", ref=i["id"], html=True, tags=tags):
            m["last_pub"] = "v" if i["type"] != "IMO" else "i"
            m["posted"][i["key"]] = now
            m["pub"].pop(i["key"], None)
    m["posted"] = {k: t for k, t in m.get("posted", {}).items() if now - t < 60 * 86400}
    out = []
    if 8 <= ro_hour() <= 21 and now - m.get("sent", 0) > 3500 and not st["settings"].get("pauza"):
        # Argeșul întâi, apoi licitațiile cele mai apropiate
        out = sorted(wait.values(), key=lambda i: (rident.norm_text(i["county"]) != "arges", i["when"]))[:show]
    if out:
        t = "⚖️ <b>Executări silite</b>\n\n" + "\n\n".join(executari.line(i, fmt, exec_note(i)) for i in out) + (
            "\n\n<blockquote expandable>Înainte să participi\nPrețul e doar cel de pornire. Citește publicația: data și ora exactă, sarcini, cine locuiește acolo, termenul și contul pentru garanție. Plătește garanția numai în contul din publicația oficială. "
            "La imobile, cere extras de carte funciară și întreabă un notar sau un avocat.</blockquote>")
        if auction_send(st, t, html=True) is not False:
            m["sent"] = now
            for i in out:
                seen[i["key"]] = [i["price"], now]
                wait.pop(i["key"], None)
    log(f"Executări: {got} citite, {len(wait)} în așteptare, {len(out)} trimise.")
    return len(out)


def scan_imob(cfg, st, per_scan=3):
    """Apartamente și terenuri din Argeș: cele noi, plus câteva pagini mai vechi pe rând, ca să prindem scăderile de preț. Doar în botul privat."""
    if not DBX or not cfg["defaults"].get("imobiliare") or st["settings"].get("pauza"):
        return 0
    m = st.setdefault("imob", {})
    new = seen = 0
    for kind, path in imob.PATHS.items():
        last = int(m.get(kind + "_n", 25))
        deep = m.get(kind, 2)
        pages = range(1, 26) if not m.get(kind + "_ok") else dict.fromkeys([1, 2, deep, deep + 1])
        for p in pages:
            url = f"https://www.olx.ro/{path}/?search%5Border%5D=created_at:desc" + (f"&page={p}" if p > 1 else "")
            if p > last or not allowed_by_robots(url):
                break
            try:
                ads = imob.ads(fetch(url))
            except requests.RequestException as e:
                log(f"Imobiliare {kind}: nu am putut citi pagina {p}", type(e).__name__)
                break
            if not ads:
                m[kind + "_n"] = max(2, p - 1)
                break
            seen += len(ads)
            new += imob.save(DBX, [x for x in (imob.parse(a, kind) for a in ads) if x])
            pulse(st)
            time.sleep(random.uniform(1.5, 2.5))
        m[kind + "_ok"] = True
        m[kind] = deep + 2 if deep + 2 <= int(m.get(kind + "_n", 25)) else 3
    todo, done, best = [dict(r) for r in DBX.c.execute("SELECT * FROM imob WHERE ev=0 AND ts>?", (int(time.time()) - 3 * 86400,))], [], []
    for a in todo:
        j = imob.judge(DBX, a)
        if not j:
            continue                                      # rămâne în așteptare: poate apar destule la fel
        why = imob.good(a, j)
        if why and not (a["sent"] and a["eur"] > 0.95 * a["sent"]):
            best.append((j["below"], a, j, why))
        else:
            done.append(a["url"])
    sent = 0
    # întâi apartamentele: acolo comparația e cea mai sigură; același anunț pus de două ori pleacă o singură dată
    already = {(r[0], round(r[1]), round(r[2], -2)) for r in DBX.c.execute("SELECT kind, m, sent FROM imob WHERE sent IS NOT NULL")}
    for _, a, j, why in sorted(best, key=lambda x: (x[1]["kind"] != "ap", -x[0])):
        k = (a["kind"], round(a["m"]), round(a["eur"], -2))
        if k in already:
            done.append(a["url"])
            continue
        if sent >= per_scan:
            break
        already.add(k)
        if send(st, imob.card(a, j, why, fmt), html=True, topic="imob", preview=a["url"]) is False:
            break
        DBX.c.execute("UPDATE imob SET ev=1, sent=? WHERE url=?", (a["eur"], a["url"]))
        sent += 1
    DBX.c.executemany("UPDATE imob SET ev=1 WHERE url=?", [(u,) for u in done])
    log(f"Imobiliare: {seen} anunțuri citite, {new} noi, {len(todo)} de judecat, {len(best)} sub prețul zonei, {sent} trimise.")
    return sent


def scan_profitshare(cfg, st):
    """Magazinele din Profitshare, câteva pagini pe scanare. Prețurile intră la comparație; ofertele merg doar în botul privat."""
    user, key = os.environ.get("PROFITSHARE_USER", "").strip(), os.environ.get("PROFITSHARE_KEY", "").strip()
    c = cfg["defaults"].get("profitshare") or {}
    shops, health = c.get("magazine") or {}, Health(st)
    if not user or not key or not DBX or not shops or not health.allowed("profitshare"):
        return 0
    try:
        got, bad = profitshare.step(user, key, st.setdefault("ps", {}), shops, int(c.get("pagini_pe_scanare", 40)), tick=lambda: pulse(st), no_vat=c.get("fara_tva") or ())
    except requests.RequestException as e:
        health.failure("profitshare", type(e).__name__)
        log("Profitshare: eroare", type(e).__name__)
        return 0
    if got:
        health.success("profitshare", len(got))
    elif bad:
        health.failure("profitshare", "refuzat")
    newest = {}
    for n, p in got:                                      # același produs apare și cu rândul vechi, și cu cel nou: rămâne ultimul
        k = (n, urlparse(p["link"]).path)
        if k not in newest or p["upd"] > newest[k]["upd"]:
            newest[k] = p
    got = [(n, p) for (n, _), p in newest.items()]
    progs, rows, kept = {f"ps{i}": {"name": n.lower(), "cur": "RON", "public": False, "cat": "", "unique": ""} for n, i in shops.items()}, [], 0
    for n, p in got:
        x = {"_prog": f"ps{shops[n]}", "prid": hashlib.md5(urlparse(p["link"]).path.encode()).hexdigest()[:16], "title": p["title"] + (" resigilat" if p["state"] == "resigilat" else ""), "url": p["link"], "price": p["price"]}
        if p["price"] < 80 or mprice.SKIP.search(t := rident.norm_text(p["title"])) or OFFICE.search(t) or not mprice.checkable(p["title"]):
            continue                                      # fără model clar nu se poate compara cu nimic
        kept += 1
        rows.append(x)
        d = shopdb.record(DBX, shop_key(x) + ("" if p["state"] == "nou" else ":r"), n.lower(), p["title"], p["link"], p["price"], min_drop=int(cfg["defaults"].get("feed_scadere_min", 20)), state=p["state"])
        if d:
            queue_drop(st, d, False)
        elif o := declared_offer(x, progs[x["_prog"]], p["price"], p["old"], p["state"], p["link"]):
            st.setdefault("decl_pool", []).append(o)
    good = shop_resale(cfg, st, rows, {"programs": progs}) or 0
    log(f"Profitshare: {len(got)} produse citite, {kept} cu model clar, {good} bune de revândut" + (f"; refuzate: {', '.join(bad)}" if bad else ""))
    return kept


def post_dealster(cfg, st):
    """O ofertă aleasă de comunitatea Dealster, cu trimitere la pagina lor. Fără prețuri de pe OLX."""
    m = st.setdefault("dealster", {})
    m["pub"] = [x for x in m.get("pub", []) if time.time() - x["ts"] < 2 * 86400]
    for x in sorted(m["pub"], key=lambda x: (not x["ok"], -x["ts"]))[:1]:
        t = (f"🛒 <b>{html_escape(x['t'])}</b>\n\n💰 <b>{fmt(x['p'])} lei</b> la {html_escape(x['s'] or 'magazin')}" + ("\n✅ Sub prețul găsit în alte magazine" if x["ok"] else "")
             + "\nℹ️ Preț semnalat de comunitate; se poate schimba, verifică-l în magazin"
             + f"\n\n👉 <a href=\"{html_escape(x['u'])}\">Vezi oferta</a> (găsită de comunitatea dealster.ro)")
        if post_channel(st, t, daily_limit=int(cfg["defaults"].get("canal_dealster_pe_zi", 5)), kind="dealster", ref=x["u"], html=True, image=x["u"]):
            m["pub"].remove(x)


def scan_dealster(cfg, st, every=3600, per_run=10):
    """Ofertele noi de pe dealster.ro, comparate cu OLX și cu magazinele noastre. Doar în botul privat."""
    m = st.setdefault("dealster", {})
    if not cfg["defaults"].get("dealster") or not 8 <= ro_hour() <= 21 or time.time() - m.get("ts", 0) < every or not allowed_by_robots(dealster.RSS):
        return 0
    m["ts"], now = time.time(), time.time()
    seen = m["seen"] = {k: t for k, t in m.get("seen", {}).items() if now - t < 14 * 86400}
    todo = [x for x in dealster.items(fetch(dealster.RSS)) if x["id"] not in seen and dealster.wanted(x)]
    good, rest, budget, weak = [], [], {"left": 6}, 0
    for x in todo[:per_run]:
        pulse(st)
        if not allowed_by_robots(x["url"]):
            continue
        time.sleep(random.uniform(2, 3))
        try:
            p = dealster.page(fetch(x["url"]))
        except requests.RequestException:
            continue                                      # rămâne nevăzută, o reluăm data viitoare
        seen[x["id"]] = now
        if not p:
            continue
        idt = rident.identify(x["title"])
        rows = []
        if DBX and idt.identifiable and idt.query and not idt.accessory:
            rows = alike(idt) + model_comparables(cfg, idt.query, budget)
        o = dealster.olx_view(x["title"], rows)
        v, mk = dealster.verdict(p["price"], o), market_check(st, x["title"], p["price"], p["shop"] or "dealster")
        if v == "slab" or mk["v"] == "slab":
            weak += 1
            continue
        line = f"<b>{fmt(p['price'])} lei</b> · {html_escape(p['shop'])}\n<a href=\"{html_escape(x['url'])}\">{html_escape(x['title'])}</a>"
        olx = [f"{k} ~{fmt(o[k])} lei ({n} anunțuri)" for k, n in zip(("nou", "folosit"), o["n"]) if o[k]]
        line += ("\n📊 Pe OLX se cere: " + ", ".join(olx) if olx else "") + ("\n" + market_line(mk) if mk["v"] == "bun" else "")
        (good if v == "revanzare" else rest).append(line)
        m.setdefault("pub", []).append({"t": x["title"], "u": x["url"], "p": p["price"], "s": p["shop"], "ok": mk["v"] == "bun", "ts": now})
    log(f"Dealster: {len(todo)} oferte noi, {len(good)} bune de revândut, {len(rest)} altele, {weak} mai ieftine în altă parte.")
    parts = (["💸 <b>Bune de revândut</b>\nCostă mai puțin decât se cere pe OLX. Verifică prețul în magazin înainte.\n\n" + "\n\n".join(good)] if good else []) + (
        ["🛒 <b>Alese de comunitatea Dealster</b>\nPrețul e cel semnalat pe dealster.ro, nu l-am putut verifica în magazin.\n\n" + "\n\n".join(sorted(rest, key=lambda s: "✅" not in s))] if rest else [])
    if parts and not st["settings"].get("pauza"):
        shop_send(st, "\n\n".join(parts), html=True)
    return len(good) + len(rest)


def scan_scade(cfg, st, every=900, cats=2):
    """Resigilate cu garanție (scade.ro) care costă mai puțin decât se cere pe OLX pentru același produs. Doar în botul privat."""
    m = st.setdefault("scade", {})
    if not cfg["defaults"].get("scade") or not DBX or not 8 <= ro_hour() <= 21 or time.time() - m.get("ts", 0) < every:
        return 0
    m["ts"], now, c = time.time(), time.time(), m.get("cur", 0)
    m["cur"] = (c + cats) % len(scade.CATS)
    seen = m["seen"] = {k: v for k, v in m.get("seen", {}).items() if now - v[0] < 14 * 86400}
    got, new, known, good, budget = 0, 0, 0, [], {"left": 6}
    for cat, order in (scade.CATS * 2)[c:c + cats]:
        u = scade.url(cat, order)
        if not allowed_by_robots(u):
            continue
        pulse(st)
        try:
            ads = scade.items(fetch(u))
        except requests.RequestException as e:
            log(f"Resigilate {cat}: nu am putut citi", type(e).__name__)
            continue
        got += len(ads)
        time.sleep(random.uniform(3, 5))
        for x in ads:
            if x["id"] in seen and x["price"] > 0.95 * seen[x["id"]][1]:
                continue
            name = scade.short(x["title"])
            idt = rident.identify(name)
            if x["price"] < 150 or not name or rident.identify(x["title"].split(",")[0]).accessory or not idt.identifiable or not idt.query or idt.accessory or idt.broken:
                continue
            new += 1
            o = dealster.olx_view(name, [{**r, "title": scade.no_ram(r["title"])} for r in alike(idt) + model_comparables(cfg, idt.query, budget)])
            if not (o["nou"] or o["folosit"]):
                continue                                  # fără termen de comparație; poate data viitoare
            known += 1
            seen[x["id"]] = [now, x["price"]]
            if not (v := scade.verdict(x["price"], o)):
                continue
            olx = ", ".join(f"{k} ~{fmt(o[k])} lei ({n} anunțuri)" for k, n in zip(("nou", "folosit"), o["n"]) if o[k])
            ref = o["folosit"] or o["nou"]
            good.append((ref - x["price"], f"<b>{fmt(x['price'])} lei</b> · resigilat {html_escape(x['shop'])}{' · 💸 merită revândut' if v == 'revanzare' else ' · 🛒 bun pentru tine'}\n<a href=\"{html_escape(x['url'])}\">{html_escape(x['title'][:120])}</a>\n📊 Pe OLX se cere: {olx}"))
    log(f"Resigilate: {got} citite, {new} noi cu model clar, {known} comparate cu OLX, {len(good)} sub prețul de pe OLX.")
    if good and not st["settings"].get("pauza"):
        good.sort(key=lambda g: -g[0])
        shop_send(st, "📦 <b>Resigilate sub prețul de pe OLX</b>\nDe obicei e o singură bucată: verifică repede stocul, starea și garanția.\n\n" + "\n\n".join(g[1] for g in good[:8]), html=True)
    return len(good)


def scan_newsletters(cfg, st, every=3600):
    """Ofertele din newslettere (căsuță dedicată: secretele MAIL_USER și MAIL_PASS). Merg doar în botul privat."""
    user, pw = os.environ.get("MAIL_USER", "").strip(), os.environ.get("MAIL_PASS", "").replace(" ", "")
    m = st.setdefault("mail", {})
    if not user or not pw or time.time() - m.get("ts", 0) < every:
        return 0
    m["ts"] = time.time()
    try:
        news, m["uid"] = newsletter.fetch(user, pw, int(m.get("uid", 0)))
    except Exception as e:                                # fără detalii în jurnalul public: ar putea conține adresa
        m["err"] = m.get("err", 0) + 1
        log("Newslettere: nu am putut citi căsuța:", type(e).__name__)
        if m["err"] == 3:
            send(st, "⚠️ Nu pot citi căsuța de newslettere. Verifică secretele MAIL_USER și MAIL_PASS din GitHub (parola trebuie să fie „parola pentru aplicații”).")
        return 0
    m["err"] = 0
    if not m.get("ok"):
        m["ok"] = True
        send(st, f"📬 Căsuța de newslettere e conectată. Am citit {len(news)} newslettere de acum.")
    log(f"Newslettere: {len(news)} noi, {sum(len(n['products']) for n in news)} reduceri, {sum(bool(n['codes']) for n in news)} cu cod.")
    sent = m.setdefault("sent", {})
    now, day = time.time(), 86400
    for k in [k for k, t in sent.items() if now - t > 14 * day]:
        del sent[k]
    lines = []
    for n in news:
        rows = []
        for p in sorted(n["products"], key=lambda p: -p["pct"])[:12]:
            key = f"{n['domain']}|{p['name'].lower()[:60]}|{round(p['new'])}"
            if key in sent:
                continue
            idt = rident.identify(p["name"])
            other = shopdb.find(DBX, idt)[:1] if DBX and idt.identifiable and not idt.accessory else []
            if other and other[0]["price"] <= p["new"]:
                continue                                  # „reducerea” e mai scumpă decât în alt magazin
            sent[key] = now
            rows.append(f"• {p['name'][:90]}: {fmt(p['new'])} lei (era {fmt(p['old'])}, −{p['pct']}%)" + (f" · ✅ {other[0]['shop']}: {fmt(other[0]['price'])} lei" if other else ""))
        if rows or n["codes"]:
            lines.append(f"🏬 {n['shop']}" + (f" · cod: {', '.join(n['codes'])}" if n["codes"] else "") + ("\n" + "\n".join(rows[:5]) if rows else f"\n{n['subject']}"))
    if lines and not st["settings"].get("pauza"):
        shop_send(st, ("📬 DIN NEWSLETTERE\nPrețul vechi e cel scris de magazin. ✅ = verificat cu alt magazin.\n\n" + "\n\n".join(lines[:8]))[:4000])
    return len(lines)


def _open_memory(ref):
    """Aduce fișierele criptate dintr-un commit în data/ și deschide baza. Orice fișier care nu se poate citi e o eroare."""
    global DBX
    for name, dest in ENC_FILES.items():
        r = _git("show", f"{ref}:{name}")
        if r.returncode or not r.stdout:
            continue
        if dest is None:
            (DATA_DIR / name).write_bytes(r.stdout)
        else:
            dest.write_bytes(decrypt(r.stdout, TOKEN))
    DBX = DB.load_encrypted(DATA_DIR / "radar.db.enc", DB_FILE, TOKEN, strict=True)


def data_pull():
    """La pornire: aduce memoria criptată de pe ramura „data” și o decriptează în data/. Dacă e stricată, ia cea mai nouă copie bună."""
    global DBX
    DBX = None
    _LOADED.pop("head", None)
    if on_git():
        for i in range(4):
            got = _git("fetch", "-q", "--depth", "1", "origin", DATA_BRANCH).returncode == 0
            if got:
                break
            time.sleep(10 * (i + 1))
        if not got:
            ls = _git("ls-remote", "--heads", "origin", DATA_BRANCH)
            if ls.returncode or ls.stdout.strip():
                _stop("Nu pot aduce memoria de pe GitHub; opresc, ca să nu o suprascriu cu una goală.")
        if got:
            _LOADED["head"] = _git("rev-parse", "FETCH_HEAD").stdout.decode().strip()
            try:
                _open_memory("FETCH_HEAD")
                log("Memoria criptată a fost adusă de pe ramura data.")
            except Exception as e:
                log(f"Memoria nu se poate deschide ({type(e).__name__}); caut o copie de siguranță bună.")
                if not (used := recover()):
                    _stop("Nicio copie nu se poate deschide (token schimbat?); opresc, fără să suprascriu nimic.")
                _LOADED["recuperat"] = used
        else:
            log("Ramura data nu există încă: pornesc din state.json (migrare).")
    if not DBX:
        DBX = DB.load_encrypted(DATA_DIR / "radar.db.enc", DB_FILE, TOKEN)
    _LOADED["listings"] = _count()
    _LOADED["facts"] = rbackup.state_facts(load_state())


BACKUPS = [f"backup-zi-{i}" for i in range(rbackup.DAILY)] + [f"backup-sapt-{i}" for i in range(rbackup.WEEKLY)] + [f"{DATA_BRANCH}-backup"]


def recover():
    """Cea mai nouă copie de siguranță care chiar se deschide; întoarce numele ramurii sau None."""
    found = []
    for b in BACKUPS:
        if _git("fetch", "-q", "--depth", "1", "origin", b).returncode == 0:
            sha = _git("rev-parse", "FETCH_HEAD").stdout.decode().strip()
            when = _git("show", "-s", "--format=%ct", sha).stdout.decode().strip()
            found.append((int(when) if when.isdigit() else 0, b, sha))
    for ts, b, sha in sorted(found, reverse=True):
        try:
            _open_memory(sha)
            log(f"Am pornit din copia {b}.")
            return b
        except Exception as e:
            log(f"{b}: {type(e).__name__}")
    return None


def restore(branch):
    """Pune o copie de siguranță în locul memoriei. Memoria de acum rămâne pe ramura „data-inainte-de-restaurare”."""
    if branch not in BACKUPS + ["data-pre-2.0", "data-inainte-de-restaurare"]:
        raise SystemExit("Copie necunoscută: " + branch)
    # fără --depth: ramurile au un singur commit, iar un commit adus „superficial” nu mai poate fi trimis înapoi
    get = lambda b: _git("rev-parse", "FETCH_HEAD").stdout.decode().strip() if _git("fetch", "-q", "origin", b).returncode == 0 else ""
    new, cur = get(branch), get(DATA_BRANCH)
    if not new:
        raise SystemExit("Nu pot aduce copia de pe GitHub.")
    r = rbackup.check(_git("show", f"{new}:radar.db.enc").stdout, _git("show", f"{new}:state.json.enc").stdout, TOKEN)
    log(f"Copia {branch}: {'bună' if r['ok'] else 'NU se poate folosi (' + r['err'] + ')'} · {r['counts'].get('listings', 0)} anunțuri")
    if not r["ok"]:
        raise SystemExit(1)
    if cur and _git("push", "-q", "-f", "origin", f"{cur}:refs/heads/data-inainte-de-restaurare").returncode:
        raise SystemExit("Nu am putut păstra memoria de acum; nu schimb nimic.")
    if (r := _git("push", "-q", "-f", "origin", f"{new}:refs/heads/{DATA_BRANCH}")).returncode:
        raise SystemExit("Nu am putut pune copia în loc: " + r.stderr.decode()[-300:])
    log("Gata. La următoarea pornire botul folosește copia.")


def _count():
    return DBX.c.execute("SELECT count(*) FROM listings").fetchone()[0] if DBX else 0


def git_save(msg="memorie radar (criptată)"):
    """Salvează memoria CRIPTATĂ pe ramura „data”, ca un singur commit suprascris (istoricul nu crește).
    Repo-ul e public, deci nimic din anunțurile colectate nu apare în clar."""
    if not on_git():
        if DBX:
            DBX.c.commit()
        return
    if DBX and _count() < 0.5 * _LOADED["listings"]:
        log(f"Nu salvez: memoria a scăzut de la {_LOADED['listings']} la {_count()} anunțuri.")
        return
    if gone := rbackup.lost(_LOADED.get("facts") or {}, rbackup.state_facts(load_state())):
        log(f"Nu salvez: din starea botului a dispărut {gone}.")
        return
    if _LOADED.get("head") and (now := remote_head()) and now != _LOADED["head"]:
        _stop("Altă copie a botului (sau o restaurare) a scris în memorie; mă opresc, ca să nu îi șterg datele.")
    try:
        if DBX:
            DBX.prune()
            safe("Arhivă", push_archive)
        entries, blobs = [], {}
        for name, src in ENC_FILES.items():
            if src is None:
                if not DBX:
                    continue
                DBX.save_encrypted(DATA_DIR / name, TOKEN)
                blob = (DATA_DIR / name).read_bytes()
            elif src.exists():
                blob = encrypt(src.read_bytes(), TOKEN)
            else:
                continue
            blobs[name] = blob
            sha = _git("hash-object", "-w", "--stdin", check=True, inp=blob).stdout.decode().strip()
            entries.append(f"100644 blob {sha}\t{name}")
        readme = "Memoria botului, criptată (Fernet). Nu conține date în clar.\n".encode()
        sha = _git("hash-object", "-w", "--stdin", check=True, inp=readme).stdout.decode().strip()
        entries.append(f"100644 blob {sha}\tREADME.md")
        tree = _git("mktree", check=True, inp=("\n".join(entries) + "\n").encode()).stdout.decode().strip()
        commit = _git("commit-tree", tree, "-m", msg, check=True).stdout.decode().strip()
        for _ in range(3):
            if _git("push", "-q", "-f", "origin", f"{commit}:refs/heads/{DATA_BRANCH}").returncode == 0:
                break
            time.sleep(5)
        else:
            log("Nu am putut salva memoria (reîncerc la următoarea scanare).")
            _LOADED["fail"] = _LOADED.get("fail", 0) + 1
            return
        _LOADED["fail"], _LOADED["head"] = 0, commit
        if _LOADED.get("backup") != today():
            safe("Copie de siguranță", daily_backup, commit, blobs)
        migrate_plain_state()
    except Exception as e:
        log("Salvarea memoriei a eșuat:", why(e))


def daily_backup(commit, blobs, now=None):
    """O dată pe zi: verifică efectiv memoria tocmai salvată (o restaurează separat) și abia apoi o pune peste copia de acum 3 zile."""
    if not DBX or "radar.db.enc" not in blobs or "state.json.enc" not in blobs:
        return None
    meta = lambda k: (r := DBX.c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()) and r[0]
    t0 = time.time()
    r = rbackup.check(blobs["radar.db.enc"], blobs["state.json.enc"], TOKEN)
    bad, done = rbackup.compare(r, rbackup.counts(DBX.c)), []
    if not bad:
        wk = meta("copie_sapt")
        for b in rbackup.slots(now, int(wk) if wk else None) + [f"{DATA_BRANCH}-backup"]:
            if _git("push", "-q", "-f", "origin", f"{commit}:refs/heads/{b}").returncode == 0 and _git("ls-remote", "origin", f"refs/heads/{b}").stdout.decode().startswith(commit):
                done.append(b)
        bad = "" if done else "GitHub nu a primit copia"
    if any(b.startswith("backup-sapt") for b in done):
        DBX.c.execute("INSERT OR REPLACE INTO meta VALUES('copie_sapt', ?)", (str(rbackup.week(now)),))
    DBX.c.execute("INSERT OR REPLACE INTO meta VALUES('copie', ?)", (json.dumps({"ts": int(now or time.time()), "ok": not bad, "err": bad, "ramuri": done, "anunturi": r["counts"].get("listings", 0)}),))
    DBX.c.commit()
    if not bad:
        _LOADED["backup"] = today()
    log(f"Copie de siguranță: {'verificată și pusă pe ' + ', '.join(done) if not bad else 'NEREUȘITĂ: ' + bad} ({time.time() - t0:.0f} s)")
    return not bad


def push_archive(now=None):
    """O dată pe zi, ce a ieșit din baza de lucru pleacă criptat pe ramura „arhiva-<an>-<lună>”. Coada se golește doar după confirmare."""
    if _LOADED.get("arhiva") == today() or not rarchive.pending(DBX):
        return None
    raw, n, last = rarchive.pack(DBX)
    blob = encrypt(zlib.compress(raw, 9), TOKEN)
    if sum(len(v) for v in rarchive.unpack(zlib.decompress(decrypt(blob, TOKEN))).values()) != n:
        raise ValueError("fișierul de arhivă nu se citește la loc")
    t = time.gmtime((now or time.time()) + 7200)
    if not rarchive.push(_git, time.strftime("arhiva-%Y-%m", t), time.strftime("%Y-%m-%d-%H%M.enc", t), blob, "arhivă radar (criptată)"):
        log("Arhiva nu a plecat; rândurile rămân în bază până la următoarea încercare.")
        return False
    rarchive.clear(DBX, last)
    _LOADED["arhiva"] = today()
    log(f"Arhivă: {n} rânduri, {len(blob) // 1024} KB.")
    return True


def migrate_plain_state():
    """După prima salvare criptată reușită, scoate state.json (în clar) din ramura principală."""
    if not LEGACY_STATE.exists():
        return
    if _git("ls-files", "--error-unmatch", "state.json").returncode:
        return
    _git("rm", "-q", "--cached", "state.json")
    _git("commit", "-qm", "Memoria se păstrează criptat pe ramura data; scot state.json în clar")
    for _ in range(3):
        if _git("push", "-q").returncode == 0:
            log("state.json (în clar) a fost scos din repo.")
            return
        _git("pull", "-q", "--rebase", "-X", "ours")


def ledger_step(st, every=240):
    """Registrul comun cu platforma web: ce s-a notat aici pleacă odată cu memoria, ce s-a notat pe web intră în jurnal. Fără platformă, nu schimbă nimic."""
    if not DBX or time.time() - _LOADED.get("registru", 0) < every:
        return None
    _LOADED["registru"] = time.time()
    events = None
    if on_git():
        _LOADED["app"], events, _ = appsync.pull(_git, TOKEN, _LOADED.get("app", ""))
    r = ledger.bot_sync(st, DBX, events or ())
    if r["primite"]:
        log(f"Platforma web: {r['primite']} schimbări noi în registru.")
    return r


def daemon(cfg, minutes):
    """Rulează continuu: scanare la fiecare 20 de minute, iar între scanări răspunde la comenzi în ~20 de secunde."""
    end = time.time() + minutes * 60
    data_pull()
    interval = int(cfg.get("defaults", {}).get("interval_minute", 20)) * 60
    next_scan = quick = looked = 0
    _PULSE["cfg"] = cfg
    guard.start()
    while time.time() < end:
        guard.beat()
        st = load_state()
        st["settings"].setdefault("zona", cfg.get("zona", "pitesti"))
        st["settings"].setdefault("raza_km", cfg.get("raza_km", 50))
        safe("Comenzi", process_updates, st, eff_cfg(cfg, st))
        safe("Categorii Telegram", welcome_topics, st)
        safe("Canal: prezentare", channel_intro, st)
        safe("Registru", ledger_step, st)
        if time.time() >= next_scan:
            next_scan = time.time() + interval
            update_eur_rate(st)
            ecfg, st["pg_n"] = eff_cfg(cfg, st), {}                  # toate sursele folosesc cursul zilei
            n = safe("Scanare", scan_once, ecfg, st)
            pulse(st)
            safe("Magazine", scan_shops, ecfg, st)
            safe("Feed-uri", scan_feeds, ecfg, st)
            safe("Newslettere", scan_newsletters, ecfg, st)
            safe("Imobiliare", scan_imob, ecfg, st)
            safe("Executări", scan_executari, ecfg, st)
            safe("UNPIR", scan_unpir, ecfg, st)
            safe("ANABI", scan_anabi, ecfg, st)
            safe("Profitshare", scan_profitshare, ecfg, st)
            safe("Dealster", scan_dealster, ecfg, st)
            safe("Canal: Dealster", post_dealster, ecfg, st)
            safe("Resigilate", scan_scade, ecfg, st)
            pulse(st)
            safe("Surse auto", scan_auto_sources, ecfg, st)
            safe("Paznic", watch_sources, st)
            try:
                scan_eu_auctions(ecfg, st)
            except Exception as e:
                log("Licitații UE: eroare", why(e))
            log(f"Preț pe pagina magazinului: {st['pg_n'] or 'nimic de verificat'}")
            safe("Aproape de prag", follow_step, ecfg, st)
            safe("Catalog", product_step, st)
            safe("Învățare", learn_step, st, ecfg)
            try:
                check_alerted(st)
                saved_step(st)
                maybe_send_digest(st, cfg)
            except Exception as e:
                log("Verificare/rezumat: eroare", why(e))
            safe("Registru", ledger_step, st, 0)
            save_state(st)
            git_save()
            if d := reports.delay(st.get("lat"), days=1):
                log(f"De la publicare la alertă, în ultimele 24 h: {d[0]} minute la jumătate dintre ele ({d[1]} alerte).")
            log(f"Gata: {n} alerte. Următoarea scanare în {interval // 60} minute. Memorie {guard.usage()[0]} MB, disc liber {guard.usage()[1]} GB.")
        else:
            t0 = time.time()
            if 60 <= next_scan - t0 <= 150 and quick < next_scan:            # cam la 10 minute după ce scanarea a citit categoriile
                quick = next_scan
                if safe("Trecere rapidă", quick_pass, eff_cfg(cfg, st), st):
                    save_state(st)
                    git_save()                                              # altfel, la o repornire, aceleași alerte ar pleca din nou
            try:
                crawl_step(eff_cfg(cfg, st), st)
            except Exception as e:
                log("Crawler: eroare", why(e))
            if looked < next_scan and next_scan - time.time() > 90:          # un singur site nou între două scanări
                looked = next_scan
                safe("Surse noi", discover_step, st)
            save_state(st)
            time.sleep(max(2, 20 - (time.time() - t0)))
    save_state(st)
    git_save()


if __name__ == "__main__":
    sys.exit(main())
