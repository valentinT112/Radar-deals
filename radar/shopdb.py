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


def migrate(c):
    if "state" not in {r[1] for r in c.execute("PRAGMA table_info(shop_products)")}:
        c.execute("ALTER TABLE shop_products ADD COLUMN state TEXT DEFAULT 'nou'")
    # cheile vechi (unique_code) numărau același produs o dată pentru fiecare listă; istoricul lor avea o singură zi
    if c.execute("PRAGMA user_version").fetchone()[0] < 1:
        c.execute("DELETE FROM shop_products WHERE pid LIKE 'tp:%' AND pid NOT LIKE 'tp:%:p%'")
        c.execute("PRAGMA user_version = 1")
    if c.execute("PRAGMA user_version").fetchone()[0] < 2:
        c.execute("DELETE FROM shop_products WHERE pid LIKE 'tp:ps%'")       # Profitshare: prețuri fără TVA și chei care se suprapuneau
        c.execute("PRAGMA user_version = 2")


def find(db, me, ean="", exclude="", days=3, now=None, limit=200):
    """Același produs în magazine (EAN identic sau potrivire exactă pe marcă și model), văzut în ultimele zile."""
    from . import identify as ident
    words = [w for w in (me.query or "").split() if len(w) >= 2][:6]
    rows = []
    if ean:
        rows += db.c.execute("SELECT * FROM shop_products WHERE ean=? AND last_day>=?", (ean, day(now) - days)).fetchall()
    if len(words) >= 2:
        rows += db.c.execute("SELECT * FROM shop_products WHERE last_day>=?" + " AND title LIKE ?" * len(words) + " LIMIT ?",
                             (day(now) - days, *[f"%{w}%" for w in words], limit)).fetchall()
    out, seen = [], set()
    for r in rows:
        if r["pid"] == exclude or r["pid"] in seen:
            continue
        if not (ean and r["ean"] == ean):
            o = ident.identify(r["title"])
            if o.accessory or o.broken or ident.match(me, o)[0] != "exact":
                continue
        seen.add(r["pid"])
        out.append({"url": r["link"], "title": r["title"], "price": r["price"], "shop": r["shop"], "state": r["state"] or "nou", "pid": r["pid"]})
    return sorted(out, key=lambda x: x["price"])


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


def record(db, pid, shop, title, link, price, ean="", now=None, min_drop=20, state="nou"):
    """Salvează prețul de azi. Întoarce o scădere confirmată de istoric sau None. Aceeași scădere se raportează o dată."""
    t = day(now)
    r = db.c.execute("SELECT * FROM shop_products WHERE pid=?", (pid,)).fetchone()
    if r is None:
        db.c.execute("INSERT INTO shop_products(pid,shop,title,link,ean,price,first_day,last_day,hist,state) VALUES(?,?,?,?,?,?,?,?,?,?)",
                     (pid, shop, title[:160], link, ean or "", price, t, t, json.dumps([[t, price]]), state))
        return None
    if t - r["last_day"] > 5:      # nu l-am mai văzut de mult: istoricul nu mai dovedește nimic, îl reluăm
        _keep(db, pid, json.loads(r["hist"]))
        db.c.execute("UPDATE shop_products SET price=?, first_day=?, last_day=?, hist=? WHERE pid=?", (price, t, t, json.dumps([[t, price]]), pid))
        return None
    hist = json.loads(r["hist"])
    changed = abs(price - r["price"]) >= 0.01
    out = None
    if changed:
        n, low, med = stats(r["first_day"], hist, t)
        # în aceeași zi l-am văzut și la alt preț: două liste se contrazic, deci scăderea nu e dovedită
        clash = len(hist) > 1 and hist[-1][0] == t and abs(hist[-1][1] - hist[-2][1]) >= 0.01
        if not clash and n >= MIN_DAYS and price < low and price <= med * (1 - min_drop / 100):
            out = {"pid": pid, "shop": shop, "title": title[:160], "link": link, "price": price, "min30": low, "med30": med,
                   "days": n, "drop": round((1 - price / med) * 100), "ean": ean or r["ean"] or "", "state": state}
        if hist and hist[-1][0] == t:
            hist[-1][1] = price
        else:
            hist.append([t, price])
        keep = [h for h in hist if h[0] >= t - WINDOW - 1]
        older = [h for h in hist if h[0] < t - WINDOW - 1]
        _keep(db, pid, older[:-1])
        hist = older[-1:] + keep
    db.c.execute("UPDATE shop_products SET title=?, link=?, ean=CASE WHEN ?<>'' THEN ? ELSE ean END, price=?, last_day=?, hist=? WHERE pid=?",
                 (title[:160], link, ean or "", ean or "", price, t, json.dumps(hist), pid))
    return out


def _keep(db, pid, old):
    """Prețurile mai vechi de o lună ies din baza de lucru, dar rămân în arhivă."""
    if old:
        db.c.execute("INSERT INTO arhiva(kind, data) VALUES('magazin_pret', ?)", (json.dumps([pid, old]),))


def prune(db, now=None):
    t = day(now)
    from . import archive
    archive.move(db, "magazin", "last_day < ?", (t - 45,))
    n = db.c.execute("SELECT COUNT(*) FROM shop_products").fetchone()[0]
    if n > MAX_PRODUCTS:   # peste limită ies cele nevăzute de mult, apoi cele ieftine
        archive.move(db, "magazin", "pid IN (SELECT pid FROM shop_products ORDER BY last_day, price LIMIT ?)", (n - MAX_PRODUCTS,))


def counts(db):
    return {r[0]: r[1] for r in db.c.execute("SELECT shop, COUNT(*) FROM shop_products GROUP BY shop ORDER BY 2 DESC")}
