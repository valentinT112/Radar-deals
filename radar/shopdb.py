"""Memoria de prețuri a magazinelor (2Performant + crawler). Păstrează doar schimbările de preț, ca baza criptată să rămână mică.

„Reducere reală” = prețul de azi e sub minimul ultimelor 30 de zile, văzut de noi, nu prețul vechi declarat de magazin."""
from __future__ import annotations

import json
import statistics
import time

WINDOW, MIN_DAYS, MAX_PRODUCTS = 30, 7, 65000
SCHEMA = """
CREATE TABLE IF NOT EXISTS shop_products(pid TEXT PRIMARY KEY, shop TEXT, title TEXT, link TEXT, ean TEXT, price REAL,
  first_day INTEGER, last_day INTEGER, hist TEXT);
CREATE INDEX IF NOT EXISTS ix_shop ON shop_products(shop, last_day);
CREATE TABLE IF NOT EXISTS crawl_pages(url TEXT PRIMARY KEY, site TEXT, lastmod TEXT, kind TEXT, next_day INTEGER);
CREATE INDEX IF NOT EXISTS ix_crawl ON crawl_pages(site, next_day);
"""


def day(now=None):
    return int((now or time.time()) // 86400)


def stats(first_day, hist, today):
    """(zile observate, minim, mediană) pe ultimele 30 de zile dinaintea celei de azi."""
    start = max(first_day, today - WINDOW)
    daily, i, cur = [], 0, None
    for d in range(start, today):
        while i < len(hist) and hist[i][0] <= d:
            cur = hist[i][1]
            i += 1
        if cur is not None:
            daily.append(cur)
    return (len(daily), min(daily), statistics.median(daily)) if daily else (0, None, None)


def record(db, pid, shop, title, link, price, ean="", now=None, min_drop=20):
    """Salvează prețul de azi. Întoarce o scădere confirmată de istoric sau None. Aceeași scădere se raportează o dată."""
    t = day(now)
    r = db.c.execute("SELECT * FROM shop_products WHERE pid=?", (pid,)).fetchone()
    if r is None:
        db.c.execute("INSERT INTO shop_products VALUES(?,?,?,?,?,?,?,?,?)",
                     (pid, shop, title[:160], link, ean or "", price, t, t, json.dumps([[t, price]])))
        return None
    if t - r["last_day"] > 5:      # nu l-am mai văzut de mult: istoricul nu mai dovedește nimic, îl reluăm
        db.c.execute("UPDATE shop_products SET price=?, first_day=?, last_day=?, hist=? WHERE pid=?", (price, t, t, json.dumps([[t, price]]), pid))
        return None
    hist = json.loads(r["hist"])
    changed = abs(price - r["price"]) >= 0.01
    out = None
    if changed:
        n, low, med = stats(r["first_day"], hist, t)
        if n >= MIN_DAYS and price < low and price <= med * (1 - min_drop / 100):
            out = {"pid": pid, "shop": shop, "title": title[:160], "link": link, "price": price, "min30": low, "med30": med,
                   "days": n, "drop": round((1 - price / med) * 100)}
        if hist and hist[-1][0] == t:
            hist[-1][1] = price
        else:
            hist.append([t, price])
        keep = [h for h in hist if h[0] >= t - WINDOW - 1]
        older = [h for h in hist if h[0] < t - WINDOW - 1]
        hist = older[-1:] + keep
    db.c.execute("UPDATE shop_products SET title=?, link=?, ean=CASE WHEN ?<>'' THEN ? ELSE ean END, price=?, last_day=?, hist=? WHERE pid=?",
                 (title[:160], link, ean or "", ean or "", price, t, json.dumps(hist), pid))
    return out


def prune(db, now=None):
    t = day(now)
    db.c.execute("DELETE FROM shop_products WHERE last_day < ?", (t - 45,))
    n = db.c.execute("SELECT COUNT(*) FROM shop_products").fetchone()[0]
    if n > MAX_PRODUCTS:   # peste limită ies cele nevăzute de mult, apoi cele ieftine
        db.c.execute("DELETE FROM shop_products WHERE pid IN (SELECT pid FROM shop_products ORDER BY last_day, price LIMIT ?)", (n - MAX_PRODUCTS,))


def counts(db):
    return {r[0]: r[1] for r in db.c.execute("SELECT shop, COUNT(*) FROM shop_products GROUP BY shop ORDER BY 2 DESC")}
