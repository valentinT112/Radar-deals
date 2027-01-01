"""Catalogul produselor (Radar 2.0): indexul rapid al anunțurilor identice și istoricul de preț pe produs.

- Indexul stă în memorie: marcă + cod → anunțuri. Înlocuiește căutarea cuvânt cu cuvânt prin toate titlurile.
- `products` și `product_prices` păstrează, pe zile, prețul fiecărui produs (amprentă = marcă, model, variantă, memorie),
  și după ce anunțurile lui au ieșit din baza de lucru."""
from __future__ import annotations

import re
import statistics
import time

from . import compare, identify as ident
from .details import full

SCHEMA = """
CREATE TABLE IF NOT EXISTS products(fp TEXT PRIMARY KEY, brand TEXT, base TEXT, name TEXT, first_day INTEGER, last_day INTEGER, seen INTEGER);
CREATE INDEX IF NOT EXISTS ix_products_base ON products(base);
CREATE TABLE IF NOT EXISTS product_prices(fp TEXT, day INTEGER, state TEXT, n INTEGER, p25 REAL, med REAL, p75 REAL, PRIMARY KEY(fp, day, state));
"""
MIN_ADS = 3                                     # sub atâtea anunțuri nu notăm un preț de piață


def keys(idt) -> list:
    """Cheile după care se regăsește un produs: marcă + fiecare cod; fără cod, marcă + variante."""
    if not idt.brand or idt.accessory:
        return []
    if any(idt.mac):
        return [f"{idt.brand}|macbook"]
    return [f"{idt.brand}|{c}" for c in idt.codes] or ([f"{idt.brand}|{' '.join(sorted(idt.variants))}"] if idt.variants else [])


class Index:
    """Anunțurile OLX din bază, pe chei de produs. Se construiește o dată la pornire și se ține la zi la fiecare anunț citit."""

    def __init__(self, db):
        self.db, self.by_key, self.rows = db, {}, {}
        for r in db.c.execute("SELECT id, url, title, last_price, last_seen, condition, facts FROM listings WHERE source='olx.ro'"):
            self._put(r["id"], r["url"], r["title"], r["last_price"], r["last_seen"], r["condition"], r["facts"])

    def _put(self, lid, url, title, price, seen, state, facts):
        old = self.rows.get(lid)
        facts = facts or (old[5] if old else "") or ""
        if old is None or old[1] != title or old[5] != facts:
            for k in keys(ident.identify(full(title or "", facts))):
                self.by_key.setdefault(k, set()).add(lid)
        self.rows[lid] = (url, title, price, seen, state or (old[4] if old else "") or "", facts)

    def add(self, l, now=None):
        if l.source == "olx.ro":
            self._put(l.id, l.url, l.title, l.price, int(now or time.time()), (l.extra or {}).get("state"), l.facts)

    def similar(self, idt, exclude_id="", days=45, limit=400, now=None) -> list:
        """Anunțurile care pot fi același produs (potrivirea fină o face `identify.match`). Fără repostări, cele mai noi întâi."""
        cut, ids = int(now or time.time()) - days * 86400, set()
        for k in keys(idt):
            ids |= self.by_key.get(k, set())
        out, seen = [], set()
        for lid in sorted(ids, key=lambda i: -(self.rows[i][3] or 0)):
            url, title, price, at, state, facts = self.rows[lid]
            k = (" ".join((title or "").lower().split()), round(price or 0))
            if lid == exclude_id or not price or (at or 0) < cut or k in seen:
                continue
            seen.add(k)
            out.append({"url": url, "title": title, "price": price, "source": "olx.ro", "year": "", "state": state, "seen": at, "facts": facts})
            if len(out) >= limit:
                break
        return out


EAN = re.compile(r"(?<!\d)(\d{13}|\d{12}|\d{8})(?!\d)")


def valid_ean(code: str) -> bool:
    """Cifra de control a codului de bare (EAN-8, UPC-12, EAN-13): un număr de telefon nu trece."""
    d = [int(c) for c in reversed(code)]
    return len(code) in (8, 12, 13) and (sum(d[1::2]) * 3 + sum(d[2::2]) + d[0]) % 10 == 0


def by_ean(db, text: str) -> str:
    """Numele produsului cu codul de bare din text, din magazinele citite; gol dacă nu e niciun cod sau nu îl știm. Listele de lot au adesea doar coduri."""
    for m in EAN.finditer(text or ""):
        if valid_ean(m[1]) and (r := db.c.execute("SELECT title FROM shop_products WHERE ean IN (?, ?) ORDER BY last_day DESC LIMIT 1", (m[1], m[1].lstrip("0"))).fetchone()):
            return r[0]
    return ""


def day(now=None) -> int:
    return int((now or time.time()) // 86400)


def update(db, now=None, fresh_days=3) -> int:
    """O dată pe zi: prețul fiecărui produs identificat complet, pe stări, din anunțurile văzute în ultimele zile."""
    now, t, groups, names = now or time.time(), day(now), {}, {}
    for r in db.c.execute("SELECT title, last_price, condition, facts FROM listings WHERE source='olx.ro' AND last_seen>=? AND last_price>=100", (int(now) - fresh_days * 86400,)):
        idt = ident.identify(full(r["title"] or "", r["facts"]))
        fp = "" if idt.broken or idt.high_risk else idt.fingerprint
        if not fp or ident.vehicle(r["title"] or "", idt):              # o mașină fără an și km nu e „același produs”
            continue
        state = compare.state_of(r["title"], r["condition"] or "") or "folosit"
        if state == "defect":
            continue
        groups.setdefault((fp, state), []).append(r["last_price"])
        names.setdefault(fp, (idt.brand, " ".join([idt.brand, *sorted(idt.codes), *sorted(idt.variants)]), r["title"][:80]))
    n = 0
    for (fp, state), prices in groups.items():
        v = clean(prices)
        if len(v) < MIN_ADS:
            continue
        q = statistics.quantiles(v, n=4, method="inclusive")
        db.c.execute("INSERT OR REPLACE INTO product_prices VALUES(?,?,?,?,?,?,?)", (fp, t, state, len(v), round(q[0]), round(statistics.median(v)), round(q[2])))
        brand, base, name = names[fp]
        db.c.execute("""INSERT INTO products VALUES(?,?,?,?,?,?,?) ON CONFLICT(fp) DO UPDATE SET last_day=excluded.last_day, seen=MAX(seen, excluded.seen)""", (fp, brand, base, name, t, t, len(v)))
        n += 1
    return n


def clean(prices) -> list:
    """Fără prețuri absurde: sub 40% sau peste 250% din mediană sunt aproape mereu alt produs sau o greșeală."""
    v = sorted(p for p in prices if p and p > 0)
    med = statistics.median(v) if v else 0
    return [p for p in v if 0.4 * med <= p <= 2.5 * med]


def trend(db, fp: str, state="folosit", days=21, now=None):
    """Cu cât s-a mișcat prețul produsului (%), dacă avem cel puțin 4 zile notate; altfel None."""
    if not fp:
        return None
    rows = db.c.execute("SELECT day, med FROM product_prices WHERE fp=? AND state=? AND day>=? ORDER BY day", (fp, state, day(now) - days)).fetchall()
    if len(rows) < 4 or rows[-1]["day"] - rows[0]["day"] < 7:
        return None
    k = max(1, len(rows) // 3)
    a, b = statistics.median(r["med"] for r in rows[:k]), statistics.median(r["med"] for r in rows[-k:])
    return round((b / a - 1) * 100, 1)


def history(db, fp: str, state="folosit", days=60, now=None) -> list:
    return [(r["day"], r["n"], r["med"]) for r in db.c.execute("SELECT day, n, med FROM product_prices WHERE fp=? AND state=? AND day>=? ORDER BY day", (fp, state, day(now) - days))]


def prune(db, now=None):
    """Prețurile zilnice mai vechi de 90 de zile rămân o dată pe săptămână; restul trec în arhivă."""
    from . import archive
    archive.move(db, "pret_produs", "day < ? AND day % 7 <> 0", (day(now) - 90,))
