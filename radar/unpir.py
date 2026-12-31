"""Licitații online din insolvență (licitatii-unpir.ro, platforma UNPIR): preț de pornire, garanție, dată, județ.

Verificat la 31.12.2026: robots.txt permite listele, paginile se văd fără cont, termenii nu interzic citirea sau refolosirea."""
from __future__ import annotations

import re
import statistics
import time
from datetime import datetime
from html import escape
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from .models import norm_text

BASE = "https://www.licitatii-unpir.ro/"
CATS = [("auto/autoturisme", "🚗", 1000), ("auto/vehicule-utilitare", "🚚", 1000), ("auto/camioane", "🚛", 1000), ("auto/transport-persoane", "🚌", 1000),
        ("industrial/masini-si-utilaje", "🛠", 300), ("office/it", "💻", 200), ("industrial/stocuri", "📦", 500)]
BROKEN = re.compile(r"\b(nefunctional\w*|defect\w*|avariat\w*|dezmembr\w*|fier vechi|lipsa (?:motor|chei|acte)|incomplet\w*)\b")
OPEN = {"scheduled", "active", "running", "started", "live"}


def url(cat: str) -> str:
    return f"{BASE}{cat}/?items_per_page=48"


def money(text) -> float | None:
    """„8,506.30” pe site înseamnă opt mii cinci sute șase lei."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(text or ""))
    return float(m[0].replace(",", "")) if m else None


def items(html: str, cat: str = "") -> list:
    out = []
    for c in BeautifulSoup(html or "", "html.parser").select("div.ua-card"):
        a, amount, clock = c.select_one("a.ua-card__title"), c.select_one(".ua-amount"), c.select_one("[data-auction-target]")
        if not a or not amount or not clock or str(clock.get("data-auction-state")) not in OPEN or not str(clock["data-auction-target"]).isdigit():
            continue                                          # adjudecate, închise sau fără dată
        meta = [s.get_text(" ", strip=True) for s in c.select(".ua-card__meta span")]
        year = next((int(m[1]) for s in meta + [a.get_text(" ", strip=True)] if (m := re.search(r"\b(?:an(?:ul)?\s+)((?:19|20)\d\d)\b", s, re.I))), None)
        code, g = c.select_one(".ua-card__code"), c.select_one(".ua-card__aside")
        out.append({"id": (code.get_text(strip=True).split(":")[-1].strip() if code else "") or a["href"], "url": urljoin(BASE, a["href"]), "title": " ".join(a.get_text(" ", strip=True).split())[:140], "cat": cat,
                    "price": money(amount.get_text()), "guar": money(g.get_text()) if g else None, "when": int(clock["data-auction-target"]), "live": clock["data-auction-state"] != "scheduled",
                    "county": meta[0] if meta and not re.match(r"An \d|Se poate|Motorina|Benzina", meta[0]) else "", "year": year, "see": "Se poate viziona" in meta})
    return [x for x in out if x["price"]]


def wanted(x: dict, now=None) -> bool:
    """Cel puțin o zi până la licitație, ca să apuci să plătești garanția; fără loturi „la kilogram”."""
    low = next((m for c, _, m in CATS if c == x["cat"]), 300)
    return low <= x["price"] <= 150000 and not x["live"] and x["when"] >= (now or time.time()) + 86400 and "fier vechi" not in norm_text(x["title"])


def market(db, x: dict) -> tuple[float, int] | None:
    """(mediana cerută pe OLX/Autovit, câte) pentru același model, an ±1; doar mașini întregi, cu anul scris."""
    if not x["cat"].startswith("auto/") or not x["year"]:
        return None
    t = " " + re.sub(r"\bwolks?wagen\b|\bvolkswag\w+\b|\bvw\b", "volkswagen", norm_text(x["title"])) + " "
    names = [r[0] for r in db.c.execute("SELECT DISTINCT mk FROM cars") if r[0] and f" {norm_text(r[0].replace('/', ' ').replace('-', ' '))} " in t]
    if not names:
        return None
    p = [r[0] for r in db.c.execute("SELECT price FROM cars WHERE mk=? AND year BETWEEN ? AND ? AND ts>?", (max(names, key=len), x["year"] - 1, x["year"] + 1, int(time.time()) - 45 * 86400))]
    return (statistics.median(p), len(p)) if len(p) >= 5 else None


def worth(x: dict, m) -> bool:
    """Dacă știm piața, pornirea trebuie să fie clar sub ea: prețul crește la licitare și se adaugă drumuri și acte."""
    return not m or x["price"] <= 0.8 * m[0]


def line(x: dict, fmt, m=None) -> str:
    d = datetime.fromtimestamp(x["when"], ZoneInfo("Europe/Bucharest"))
    icon = next((i for c, i, _ in CATS if c == x["cat"]), "📦")
    out = [f"{icon} <b>{escape(x['title'])}</b>" + (f" · {escape(x['county'])}" if x["county"] else ""),
           f"💰 pornește de la <b>{fmt(x['price'])} lei</b>" + (f" · garanție {fmt(x['guar'])} lei" if x["guar"] else "")]
    if BROKEN.search(norm_text(x["title"])):
        out.append("⚠️ Anunțată cu probleme: compară cu prețul uneia defecte")
    elif m:
        out.append(f"📊 pe OLX/Autovit se cere ~{fmt(m[0])} lei ({m[1]} mașini, an ±1; alți km și altă dotare)")
    out.append(f"📅 începe {d:%d.%m.%Y, ora %H:%M}" + (" · se poate viziona" if x["see"] else "") + f" · <a href=\"{escape(x['url'])}\"><b>Vezi licitația</b></a>")
    return "\n".join(out)
