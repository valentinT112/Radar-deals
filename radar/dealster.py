"""Oferte alese de oameni pe dealster.ro (Altex, Flanco, Amazon…): lista vine din RSS-ul lor public, prețul din datele paginii.

robots.txt permite paginile ofertelor; `/api` (redirecționarea spre magazin) nu, așa că trimitem linkul paginii lor."""
from __future__ import annotations

import html as h
import re
import statistics
import time
from email.utils import parsedate_to_datetime

from . import adcheck, compare, identify as ident

RSS = "https://dealster.ro/rss.xml"
SKIP = re.compile(r"copii|jucarii|supermarket|aliment|bebe|frumusete|cosmetic|jocuri|gratuit|calatorii|moda|carti", re.I)


def items(xml: str) -> list:
    out = []
    for x in re.findall(r"<item>(.*?)</item>", xml or "", re.S):
        f = lambda k: h.unescape((re.search(rf"<{k}[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{k}>", x, re.S) or [0, ""])[1]).strip()
        try:
            ts = parsedate_to_datetime(f("pubDate")).timestamp()
        except (TypeError, ValueError):
            continue
        if f("link").startswith("https://dealster.ro/deal/"):
            out.append({"id": f("guid") or f("link"), "title": " ".join(f("title").split())[:160], "url": f("link"), "cat": f("category"), "ts": ts})
    return out


def wanted(x: dict, now=None, days=3) -> bool:
    from .models import norm_text
    return (now or time.time()) - x["ts"] < days * 86400 and not SKIP.search(norm_text(x["cat"])) and "gratuit" not in norm_text(x["title"])


def page(html: str) -> dict | None:
    """{price, shop, old}; None dacă oferta nu mai e valabilă sau nu are preț în lei."""
    d = adcheck.parse_detail(html)
    if not d.get("price") or d.get("cur") != "RON" or "schema.org/OutOfStock" in html:
        return None
    shop = re.search(r'"seller"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"', html)
    return {"price": d["price"], "shop": shop[1] if shop else ""}


def olx_view(title: str, rows: list) -> dict:
    """Cât se cere pe OLX pentru același produs, nou și folosit (mediane; None când sunt prea puține)."""
    me = ident.identify(title)
    p, seen = {"nou": [], "folosit": []}, set()
    if me.identifiable and not me.accessory:
        for r in rows:
            k = (r["title"].lower(), round(r["price"]))
            if r["url"] in seen or k in seen or ident.match(me, ident.identify(r["title"]))[0] != "exact":
                continue
            seen |= {r["url"], k}
            s = compare.state_of(r["title"], r.get("state") or "") or "folosit"
            if s != "defect":
                p["nou" if s in ("nou", "resigilat") else "folosit"].append(r["price"])
    return {"nou": statistics.median(p["nou"]) if len(p["nou"]) >= 3 else None, "folosit": statistics.median(p["folosit"]) if len(p["folosit"]) >= 4 else None,
            "n": (len(p["nou"]), len(p["folosit"]))}


def verdict(price: float, o: dict) -> str:
    """„revanzare”: sub 80% din cât se cere pe unul nou sau sub cel folosit; „slab”: pe OLX se găsește nou mai ieftin."""
    if o["nou"] and price <= 0.80 * o["nou"] and o["nou"] - price >= 150 or o["folosit"] and price <= 0.95 * o["folosit"]:
        return "revanzare"
    return "slab" if o["nou"] and o["nou"] <= 0.97 * price else ""
