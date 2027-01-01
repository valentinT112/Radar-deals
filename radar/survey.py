"""Cât de repede se vând lucrurile: la fiecare scanare verificăm câteva anunțuri obișnuite și notăm dacă mai sunt active.

Un anunț dispărut înseamnă „vândut sau retras”. Nu e o tranzacție confirmată, dar arată cererea și cât durează vânzarea."""
from __future__ import annotations

import random
import time

SCHEMA = """CREATE TABLE IF NOT EXISTS survey(listing_id TEXT PRIMARY KEY, fp TEXT, brand TEXT, topic TEXT, price REAL, med REAL, first_seen INTEGER, checked INTEGER, gone INTEGER);
CREATE INDEX IF NOT EXISTS ix_survey ON survey(fp);"""
DAY = 86400


def pick(db, n=12, now=None, rng=random) -> list:
    """Anunțuri de 1–21 de zile ale produselor pe care le întâlnim des: trei sferturi la preț obișnuit (70–110%), un sfert mai scumpe (până la dublu).
    Cele scumpe arată cât de des se retrage un anunț fără să se vândă."""
    from . import catalog, details, identify as ident, topics
    now = int(now or time.time())
    med = {r["fp"]: r["med"] for r in db.c.execute("SELECT fp, med FROM product_prices WHERE state='folosit' AND n>=5 AND day>=?", (catalog.day(now) - 2,))}
    if not med:
        return []
    rows = db.c.execute("""SELECT l.id, l.url, l.title, l.last_price, l.first_seen, l.facts FROM listings l LEFT JOIN survey s ON s.listing_id=l.id
        WHERE l.source='olx.ro' AND l.first_seen BETWEEN ? AND ? AND l.alerted_price IS NULL AND l.last_price>=200 AND (s.listing_id IS NULL OR s.gone=0 AND s.checked<?)
        ORDER BY RANDOM() LIMIT ?""", (now - 21 * DAY, now - DAY, now - 4 * DAY, n * 25)).fetchall()
    out, dear = [], 0
    for r in rows:
        idt = ident.identify(details.full(r["title"] or "", r["facts"]))
        m = med.get(idt.fingerprint)
        if m and not ident.vehicle(r["title"] or "", idt) and 0.7 * m <= r["last_price"] <= (2 if dear < n // 4 else 1.1) * m:
            dear += r["last_price"] > 1.1 * m
            out.append({"id": r["id"], "url": r["url"], "fp": idt.fingerprint, "brand": idt.brand, "topic": topics.of("", r["title"]), "price": r["last_price"], "med": m, "first": r["first_seen"]})
            if len(out) >= n:
                break
    return out


def record(db, x: dict, gone: bool, now=None):
    db.c.execute("INSERT OR REPLACE INTO survey VALUES(?,?,?,?,?,?,?,?,?)", (x["id"], x["fp"], x["brand"], x["topic"], x["price"], x["med"], x["first"], int(now or time.time()), int(gone)))


def speed(db, fp: str, brand="", topic="", now=None) -> dict:
    """{days, n, level}: în câte zile dispar jumătate din anunțurile puse la preț normal, pe produs sau pe categorie (modelul e în radar/resale.py)."""
    from . import resale
    p = resale.pace(db, topic, fp, now)
    return {"days": round(resale.days_until(0.5, resale.ASKED, p["x"]), 1), "n": p["n"], "level": p["level"]} if p else {}


def gone_prices(db, fp: str, days=30, now=None) -> list:
    """Ultimul preț cerut la anunțurile identice dispărute: cel mai apropiat lucru de un preț de vânzare pe care îl avem. Cele mult peste piață nu intră: de obicei s-au retras."""
    if not fp:
        return []
    return [r[0] for r in db.c.execute("SELECT price FROM survey WHERE fp=? AND gone=1 AND checked>=? AND price<=1.1*med", (fp, int(now or time.time()) - days * DAY))]


def summary(db, now=None) -> list:
    """Pe categorii: (categorie, verificate, dispărute, zile până dispare jumătate)."""
    out = [(r[0], r[1], r[2], speed(db, "", "", r[0], now).get("days")) for r in db.c.execute("SELECT topic, COUNT(*), SUM(gone) FROM survey GROUP BY topic").fetchall()]
    return sorted(out, key=lambda x: x[3] or 999)
