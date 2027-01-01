"""5 surse publice gratuite, fără cont și fără cheie: fluxuri RSS citite ca într-un cititor RSS. Doar în botul privat, cu link la sursă.

Verificate la 23.12.2026: fluxul răspunde, iar robots.txt nu interzice adresa (gadget.ro: robots.txt nu a putut fi citit, îl verifică botul)."""
from __future__ import annotations

import re
import time
from html import escape, unescape

RO = r"rom[aâ]nia|bucharest|bucure[sș]ti|cluj|timi[sș]oara|ia[sș]i|sibiu|craiova|bac[aă]u|suceava|budapest|sofia|belgrade|chisinau"
AMAZON = re.compile(r"^amazon", re.I)
FEEDS = [
    {"id": "gadget", "name": "Gadget.ro – oferte eMAG", "url": "https://gadget.ro/feed/", "icon": "🇷🇴",
     "need": r"\b(oferte?|reducer\w*|promo\w*|cupoane?|voucher\w*|gratuit)\b"},
    {"id": "fly4free", "name": "Fly4free – zboruri și vacanțe", "url": "https://www.fly4free.com/feed/", "icon": "✈️",
     "need": rf"\b({RO})\b|error fare|many european cities|from europe"},
    {"id": "gamerpower", "name": "GamerPower – jocuri gratuite", "url": "https://www.gamerpower.com/rss/giveaways", "icon": "🎮",
     "need": r"\((steam|epic games|gog|ubisoft|xbox|ps4|ps5)[^)]*\)", "skip": r"playtest|beta|dlc|\bpack\b|\bkey giveaway"},
    {"id": "mydealz", "name": "mydealz – Germania (doar Amazon)", "url": "https://www.mydealz.de/rss/hot", "icon": "🇩🇪", "merchant": AMAZON, "land": "DE"},
    {"id": "dealabs", "name": "Dealabs – Franța (doar Amazon)", "url": "https://www.dealabs.com/rss/hot", "icon": "🇫🇷", "merchant": AMAZON, "land": "FR"},
    # „quiet”: nu apar în rezumatul zilnic; sunt doar comparate cu piața din România (radar/arbitrage.py)
    {"id": "preisjaeger", "name": "Preisjäger – Austria", "url": "https://www.preisjaeger.at/rss/hot", "icon": "🇦🇹", "merchant": AMAZON, "land": "AT", "quiet": True},
    {"id": "pepper_pl", "name": "Pepper – Polonia", "url": "https://www.pepper.pl/rss/hot", "icon": "🇵🇱", "merchant": AMAZON, "land": "PL", "quiet": True},
    {"id": "chollometro", "name": "Chollometro – Spania", "url": "https://www.chollometro.com/rss/hot", "icon": "🇪🇸", "merchant": AMAZON, "land": "ES", "quiet": True},
    {"id": "pepper_nl", "name": "Pepper – Olanda", "url": "https://nl.pepper.com/rss/hot", "icon": "🇳🇱", "merchant": AMAZON, "land": "NL", "quiet": True},
]


def _txt(block, tag):
    m = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", block, re.S | re.I)
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1)) if m else ""
    return " ".join(unescape(unescape(re.sub(r"<[^>]+>", " ", s))).split())


def parse(xml):
    """Tolerant: unele fluxuri nu sunt XML valid (gadget.ro)."""
    out = []
    for b in re.findall(r"<item\b[^>]*>(.*?)</item>", xml, re.S | re.I):
        mer = re.search(r"<pepper:merchant\b([^>]*)>", b)
        attr = dict(re.findall(r'(\w+)="([^"]*)"', mer.group(1))) if mer else {}
        link = _txt(b, "link")
        if link.startswith(("https://", "http://")):
            out.append({"title": _txt(b, "title")[:180], "link": link, "merchant": unescape(attr.get("name", "")), "price": unescape(attr.get("price", ""))})
    return out


def keep(feed, it):
    t = it["title"]
    if feed.get("merchant"):
        return bool(it["price"]) and bool(feed["merchant"].search(it["merchant"]))
    return bool(re.search(feed["need"], t, re.I)) and not (feed.get("skip") and re.search(feed["skip"], t, re.I))


def collect(state, fetch, allowed, health, log=print, every_s=3600, now=None):
    """Citește fluxurile cel mult o dată pe oră și adună ofertele nevăzute încă."""
    now = now or time.time()
    if now - state.get("at", 0) < every_s:
        return 0
    state["at"], n = int(now), 0
    seen, items = set(state.get("seen", [])), state.setdefault("items", [])
    order = state.setdefault("seen", [])
    for f in FEEDS:
        sid = "rss:" + f["id"]
        if not health.allowed(sid, now):
            continue
        try:
            if not allowed(f["url"]):
                health.failure(sid, "robots.txt interzice", now)
                continue
            got = parse(fetch(f["url"]))
        except Exception as e:
            health.failure(sid, e, now)
            log(f"[RSS {f['id']}] eroare: {type(e).__name__}")
            continue
        health.success(sid, len(got), now)
        for it in got:
            if it["link"] in seen:
                continue
            seen.add(it["link"])
            order.append(it["link"])
            if not f.get("quiet") and keep(f, it):
                items.append({**it, "src": f["id"], "ts": int(now)})
                n += 1
            if f.get("land") and it["price"]:                # toate magazinele, pentru comparația cu piața de aici
                state["eu"] = [*state.get("eu", []), {**it, "src": f["id"], "ts": int(now)}][-400:]
    state["seen"] = order[-2000:]
    state["items"] = [i for i in items if now - i["ts"] < 2 * 86400][-200:]
    return n


def digest(state, per_source=3, only_new=True):
    """Mesaj HTML pentru Telegram: titlul e linkul, ca mesajul să rămână scurt."""
    parts = []
    for f in (x for x in FEEDS if not x.get("quiet")):
        its = [i for i in reversed(state.get("items", [])) if i["src"] == f["id"] and not (only_new and i.get("sent"))][:per_source]
        if its:
            parts.append(f"{f['icon']} <b>{escape(f['name'])}</b>\n" + "\n".join(
                f"• <a href=\"{escape(i['link'])}\">{escape(i['title'])}</a>" + (f" – {escape(i['price'])}" if i["price"] and i["price"] not in i["title"] else "") for i in its))
            for i in its:
                i["sent"] = True
    return "🌍 Oferte din surse publice\n\n" + "\n\n".join(parts) if parts else ""
