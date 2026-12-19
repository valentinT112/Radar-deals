"""Licitații europene TBAuctions (Vavato / Troostwijk / Surplex), prin paginile publice de categorii.

Acces verificat 19.12.2026: robots.txt permite /en/c/* și /en/l/* (interzice doar /search și unele filtre),
termenii nu interzic accesul automat, fără Cloudflare. Ritm lent; alerte doar private (nu în canalul public).
Comisionul cumpărătorului și TVA-ul nu apar în date (se văd doar la plată), deci sunt estimări configurabile.
"""
from __future__ import annotations

import json
import re
import time

BASE = "https://www.vavato.com"
NEXT_RE = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
QTY_RE = re.compile(r"\((\d{1,4})\s*x\)|\b(\d{1,4})\s*(?:x|pcs|pieces|stuks|stuk)\b", re.I)

DEFAULT = {
    "activ": True,
    "interval_minute": 120,
    "ore_ramase_max": 30,          # doar loturile care se închid curând (oferta e aproape de prețul final)
    "max_verificari_olx": 15,      # câte loturi verificăm pe OLX într-o rulare
    "comision_cumparator_pct": 0.18,   # ESTIMARE – variază pe licitație, vezi la plasarea ofertei
    "tva_pct": 0.21,                   # ESTIMARE – TVA din țara licitației, se aplică pe ofertă + comision
    "transport_eur": 80,               # ESTIMARE – livrare/curier până în România
    "doar_livrare_ro": True,           # ignoră loturile fără livrare în România (ridicarea din BE/NL nu e realistă)
    "categorii": [
        {"nume": "Scule electrice", "slug": "tools/power-tools/60c25db3-6215-453d-b177-62285943a548"},
        {"nume": "Scule cu acumulator", "slug": "tools/battery-tools/27575278-b297-4903-bb2f-b7ce27376f69"},
        {"nume": "Inventar garaj/atelier", "slug": "garage-inventory/garage-workshop-inventory-tools/44717cf5-e078-4e4c-9c86-bddb15110f33"},
        {"nume": "Telefoane și navigație", "slug": "electronics/telco-navigation/253e1785-5bbf-4c0a-b1c3-d60b76100a5b"},
        {"nume": "Laptopuri și tablete", "slug": "electronics/computer-tablets/537a1666-bb71-4692-9a91-f122dd98ab11"},
        {"nume": "Moto și ATV", "slug": "transport/motorcycles-and-quads/cd2f5c6f-9891-4f91-b02d-e6fd54c06efd"},
    ],
}


def settings(cfg: dict | None) -> dict:
    out = dict(DEFAULT)
    out.update((cfg or {}).get("licitatii_ue") or {})
    return out


def next_data(html: str) -> dict | None:
    m = NEXT_RE.search(html or "")
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except ValueError:
        return None


def category_url(slug: str) -> str:
    return f"{BASE}/en/c/{slug}"


def lot_url(url_slug: str) -> str:
    return f"{BASE}/en/l/{url_slug}"


def quantity(title: str) -> int:
    m = QTY_RE.search(title or "")
    if not m:
        return 1
    q = int(m.group(1) or m.group(2))
    return q if 1 <= q <= 1000 else 1


def parse_category(nd: dict) -> list[dict]:
    """Loturile dintr-o pagină de categorie, normalizate."""
    try:
        results = nd["props"]["pageProps"]["lotsData"]["results"]
    except (KeyError, TypeError):
        return []
    lots = []
    for r in results:
        bid = (r.get("currentBidAmount") or {})
        if r.get("biddingStatus") not in (None, "BIDDING_OPEN") or not r.get("urlSlug"):
            continue
        cents = bid.get("cents")
        if cents is None or (bid.get("currency") or "EUR") != "EUR":
            continue
        lots.append({
            "id": r.get("id") or r.get("displayId"), "display_id": r.get("displayId"), "title": " ".join((r.get("title") or "").split()),
            "bid_eur": cents / 100, "bids": int(r.get("bidsCount") or 0), "end": int(r.get("endDate") or 0),
            "country": ((r.get("location") or {}).get("countryCode") or "").upper(),
            "city": (r.get("location") or {}).get("city") or "", "url": lot_url(r["urlSlug"]),
            "auction_id": r.get("auctionId"), "qty": quantity(r.get("title") or ""),
        })
    return lots


def parse_lot_delivery(nd: dict) -> dict:
    """Din pagina lotului: țările cu livrare la domiciliu și dacă lotul e cu ridicare personală."""
    pp = (nd or {}).get("props", {}).get("pageProps", {})
    auc = pp.get("auction") or {}
    lot = pp.get("lot") or {}
    countries = auc.get("deliveryCountries") or lot.get("deliveryCountries") or []
    codes = sorted({(c if isinstance(c, str) else (c.get("countryCode") or c.get("code") or "")).upper() for c in countries} - {""})
    return {"delivery": codes, "pickup_only": not codes}


UNIT_TOKEN = re.compile(r"^\d+(?:\.\d+)?(?:mm|cm|m|w|kw|v|ah|mah|kg|g|l|pcs|piece|x|nm|rpm|bar|hp|cc|inch|gb|tb)?$")


def market_query(title: str) -> str | None:
    """Interogare scurtă pentru OLX: marcă + cod de model (sau linie de produs + număr).
    None dacă produsul nu e identificabil: un titlu lung în engleză întoarce pe OLX sugestii fără legătură."""
    from .identify import identify, BRANDS
    from .models import norm_text
    idt = identify(title)
    if not idt.brand:
        return None
    words = norm_text(title).split()
    bi = next((i for i, w in enumerate(words) if w in BRANDS), None)
    if bi is None:
        return None
    bword = words[bi]
    codes = [t for t in words if re.search(r"\d", t) and re.search(r"[a-z]", t) and not UNIT_TOKEN.match(t) and t != bword]
    if codes:
        return " ".join([bword] + codes[:2])
    nums = [t for t in words if t.isdigit() and len(t) <= 4]
    if not nums:
        return None
    nxt = [t for t in words[bi + 1:bi + 5] if not UNIT_TOKEN.match(t) or t.isdigit()]
    nxt = nxt[:nxt.index(nums[0]) + 1] if nums[0] in nxt else nxt[:1] + nums[:1]
    return " ".join([bword] + nxt[:3])


def landed_cost_eur(bid_eur: float, s: dict) -> float:
    """Cost total estimat: (ofertă + comision) × (1 + TVA) + transport."""
    return round(bid_eur * (1 + s["comision_cumparator_pct"]) * (1 + s["tva_pct"]) + s["transport_eur"], 2)


def max_bid_eur(max_landed_eur: float, s: dict) -> float:
    """Inversul lui landed_cost: oferta maximă pentru un cost total dat."""
    return max(0.0, round((max_landed_eur - s["transport_eur"]) / ((1 + s["comision_cumparator_pct"]) * (1 + s["tva_pct"])), 0))


def ending_soon(lots: list[dict], hours: float, now: float | None = None) -> list[dict]:
    now = now or time.time()
    return sorted([l for l in lots if now < l["end"] <= now + hours * 3600], key=lambda l: l["end"])
