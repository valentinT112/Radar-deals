"""Cât de repede se vând lucrurile: la fiecare scanare verificăm câteva anunțuri obișnuite și notăm dacă mai sunt active.

Un anunț dispărut înseamnă „vândut sau retras”. Nu e o tranzacție confirmată, dar arată cererea și cât durează vânzarea."""
from __future__ import annotations

import math
import random
import time

SCHEMA = """CREATE TABLE IF NOT EXISTS survey(listing_id TEXT PRIMARY KEY, fp TEXT, brand TEXT, topic TEXT, price REAL, med REAL, first_seen INTEGER, checked INTEGER, gone INTEGER);
CREATE INDEX IF NOT EXISTS ix_survey ON survey(fp);"""
DAY = 86400
MIN_PRODUCT, MIN_GROUP = 8, 25                  # câte verificări ne trebuie ca să spunem ceva despre un produs, respectiv o categorie


def pick(db, n=12, now=None, rng=random) -> list:
    """Anunțuri de 1–21 de zile, la preț obișnuit (70–110% din preț), ale produselor pe care le întâlnim des."""
    from . import catalog, details, identify as ident, topics
    now = int(now or time.time())
    med = {r["fp"]: r["med"] for r in db.c.execute("SELECT fp, med FROM product_prices WHERE state='folosit' AND n>=5 AND day>=?", (catalog.day(now) - 2,))}
    if not med:
        return []
    rows = db.c.execute("""SELECT l.id, l.url, l.title, l.last_price, l.first_seen, l.facts FROM listings l LEFT JOIN survey s ON s.listing_id=l.id
        WHERE l.source='olx.ro' AND l.first_seen BETWEEN ? AND ? AND l.alerted_price IS NULL AND l.last_price>=200 AND (s.listing_id IS NULL OR s.gone=0 AND s.checked<?)
        ORDER BY RANDOM() LIMIT ?""", (now - 21 * DAY, now - DAY, now - 4 * DAY, n * 25)).fetchall()
    out = []
    for r in rows:
        idt = ident.identify(details.full(r["title"] or "", r["facts"]))
        m = med.get(idt.fingerprint)
        if m and not ident.vehicle(r["title"] or "", idt) and 0.7 * m <= r["last_price"] <= 1.1 * m:
            out.append({"id": r["id"], "url": r["url"], "fp": idt.fingerprint, "brand": idt.brand, "topic": topics.of("", r["title"]), "price": r["last_price"], "med": m, "first": r["first_seen"]})
            if len(out) >= n:
                break
    return out


def record(db, x: dict, gone: bool, now=None):
    db.c.execute("INSERT OR REPLACE INTO survey VALUES(?,?,?,?,?,?,?,?,?)", (x["id"], x["fp"], x["brand"], x["topic"], x["price"], x["med"], x["first"], int(now or time.time()), int(gone)))


def _half(rows):
    """Câte zile trec până dispare jumătate din anunțuri (viteză constantă); dispariția a avut loc undeva între prima vedere și verificare."""
    gone = sum(r["gone"] for r in rows)
    days = sum((r["checked"] - r["first_seen"]) / DAY * (0.5 if r["gone"] else 1) for r in rows)
    return round(math.log(2) * days / gone, 1) if gone and days > 0 else None


def speed(db, fp: str, brand="", topic="", now=None) -> dict:
    """{days, n, level}: din verificările pe același produs; dacă sunt puține, pe marcă în aceeași categorie, apoi pe categorie."""
    cut = int(now or time.time()) - 90 * DAY
    for level, where, args, need in (("produs", "fp=?", (fp,), MIN_PRODUCT), ("marcă", "brand=? AND topic=?", (brand, topic), MIN_GROUP), ("categorie", "topic=?", (topic,), MIN_GROUP)):
        if not args[0]:
            continue
        rows = db.c.execute(f"SELECT first_seen, checked, gone FROM survey WHERE {where} AND checked>=?", (*args, cut)).fetchall()
        if len(rows) >= need and (d := _half(rows)):
            return {"days": d, "n": len(rows), "level": level}
    return {}


def gone_prices(db, fp: str, days=30, now=None) -> list:
    """Ultimul preț cerut la anunțurile identice dispărute: cel mai apropiat lucru de un preț de vânzare pe care îl avem."""
    if not fp:
        return []
    return [r[0] for r in db.c.execute("SELECT price FROM survey WHERE fp=? AND gone=1 AND checked>=?", (fp, int(now or time.time()) - days * DAY))]


def summary(db, now=None) -> list:
    """Pe categorii: (categorie, verificate, dispărute, zile până dispare jumătate)."""
    out = []
    for (t,) in db.c.execute("SELECT DISTINCT topic FROM survey").fetchall():
        rows = db.c.execute("SELECT first_seen, checked, gone FROM survey WHERE topic=?", (t,)).fetchall()
        out.append((t, len(rows), sum(r["gone"] for r in rows), _half(rows)))
    return sorted(out, key=lambda x: x[3] or 999)
