"""Istoric persistent în SQLite, criptat la salvare (repo-ul e public).

Cheia derivă din TELEGRAM_TOKEN (singurul secret disponibil în GitHub Actions). Dacă tokenul se schimbă,
istoricul vechi nu mai poate fi citit și se pornește unul nou (nu se pierde nimic critic).
"""
from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
import time
from pathlib import Path

# căutările cu produse; vehiculele și cele „de reparat” se judecă în altă parte
PRODUCTS = "AND " + " AND ".join(f"l.search NOT LIKE '{x} %'" for x in ("Mașini", "OLX", "Autovit", "Moto")) + " AND l.search NOT LIKE 'De reparat%'"
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS listings(
  id TEXT PRIMARY KEY, source TEXT, url TEXT, title TEXT, search TEXT, location TEXT,
  first_price REAL, last_price REAL, min_price REAL, currency TEXT DEFAULT 'RON',
  fingerprint TEXT, first_seen INTEGER, last_seen INTEGER, active INTEGER DEFAULT 1,
  brand TEXT, model TEXT, condition TEXT, alerted_price REAL);
CREATE INDEX IF NOT EXISTS ix_listings_fp ON listings(fingerprint);
CREATE INDEX IF NOT EXISTS ix_listings_url ON listings(url);
CREATE INDEX IF NOT EXISTS ix_listings_search ON listings(search, last_seen);
CREATE INDEX IF NOT EXISTS ix_listings_product ON listings(brand, model);
CREATE TABLE IF NOT EXISTS listing_snapshots(listing_id TEXT, price REAL, ts INTEGER);
CREATE INDEX IF NOT EXISTS ix_snap ON listing_snapshots(listing_id, ts);
CREATE TABLE IF NOT EXISTS deal_analyses(
  id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id TEXT, ts INTEGER, search TEXT, category TEXT,
  price REAL, median REAL, conservative REAL, upper REAL, n_comparables INTEGER, confidence REAL,
  evidence_type TEXT, profit_net REAL, roi REAL, score INTEGER, scoring_version INTEGER,
  passed INTEGER, reasons TEXT, evidence TEXT, assumptions TEXT, alerted INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_da_score ON deal_analyses(score, ts);
CREATE INDEX IF NOT EXISTS ix_da_listing ON deal_analyses(listing_id);
CREATE TABLE IF NOT EXISTS deal_feedback(analysis_id INTEGER, listing_id TEXT, action TEXT, reason TEXT, ts INTEGER);
CREATE INDEX IF NOT EXISTS ix_fb ON deal_feedback(action, ts);
CREATE TABLE IF NOT EXISTS scan_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, started INTEGER, finished INTEGER,
  searches INTEGER, listings INTEGER, new_listings INTEGER, price_drops INTEGER, analyses INTEGER, alerts INTEGER, errors INTEGER);
CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id TEXT, title TEXT, price REAL,
  est_resale REAL, est_profit REAL, ts INTEGER);
CREATE TABLE IF NOT EXISTS sales(purchase_id INTEGER, price REAL, ts INTEGER);
CREATE TABLE IF NOT EXISTS comp_cache(q TEXT PRIMARY KEY, ts INTEGER, data TEXT);
CREATE TABLE IF NOT EXISTS alert_checks(listing_id TEXT, hours INTEGER, active INTEGER, ts INTEGER, PRIMARY KEY(listing_id, hours));
CREATE TABLE IF NOT EXISTS looks(id TEXT PRIMARY KEY, ts INTEGER);
CREATE TABLE IF NOT EXISTS follow(id TEXT PRIMARY KEY, ts INTEGER, gone INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS channel_posts(ts INTEGER, kind TEXT, ok INTEGER, ref TEXT, error TEXT);
"""


def key_from_token(token: str) -> bytes:
    return base64.urlsafe_b64encode(hashlib.sha256(("radar-deals-data-v1:" + token).encode()).digest())


def encrypt(data: bytes, token: str) -> bytes:
    from cryptography.fernet import Fernet
    return Fernet(key_from_token(token)).encrypt(data)


def decrypt(blob: bytes, token: str) -> bytes:
    from cryptography.fernet import Fernet
    return Fernet(key_from_token(token)).decrypt(blob)


MAX_LISTINGS = 70000
SOFT_LIMIT = 70_000_000


class DB:
    def __init__(self, path: str | Path = ":memory:", shared=False):
        self.path = str(path)
        self.c = sqlite3.connect(self.path, check_same_thread=not shared)      # shared: platforma web, care păzește singură accesul
        self.c.row_factory = sqlite3.Row
        self.c.executescript(SCHEMA)
        from . import shopdb
        self.c.executescript(shopdb.SCHEMA)
        shopdb.migrate(self.c)
        from . import ai, archive, catalog, discover, imob, lab, learning, moto, survey, wide
        self.index = None                                     # construit la prima căutare de produse identice
        self.c.executescript(archive.SCHEMA)
        self.c.executescript(catalog.SCHEMA)
        self.c.executescript(survey.SCHEMA)
        self.c.executescript(learning.SCHEMA)
        self.c.executescript(ai.SCHEMA)
        self.c.executescript(discover.SCHEMA)
        self.c.executescript(lab.SCHEMA)
        self.c.execute("CREATE TABLE IF NOT EXISTS sellers(k TEXT PRIMARY KEY, bad INTEGER DEFAULT 0, last INTEGER)")
        if "facts" not in {r[1] for r in self.c.execute("PRAGMA table_info(listings)")}:
            self.c.execute("ALTER TABLE listings ADD COLUMN facts TEXT")
        have = {r[1] for r in self.c.execute("PRAGMA table_info(deal_analyses)")}
        for col, kind in (("grade", "TEXT"), ("score2", "INTEGER"), ("fp", "TEXT"), ("extra", "TEXT")):
            if col not in have:
                self.c.execute(f"ALTER TABLE deal_analyses ADD COLUMN {col} {kind}")
        if "costs" not in {r[1] for r in self.c.execute("PRAGMA table_info(purchases)")}:
            self.c.execute("ALTER TABLE purchases ADD COLUMN costs REAL DEFAULT 0")          # drum, piese, reparații notate cu /cost
            self.c.execute("ALTER TABLE purchases ADD COLUMN fees REAL DEFAULT 0")           # comisionul la vânzare; stă aici ca versiunea dinainte să poată scrie în `sales`
        self.c.executescript(wide.SCHEMA)
        self.c.executescript(imob.SCHEMA)
        self.c.executescript(moto.SCHEMA)
        self._drop_year_prices()
        self._real_euro()

    def _real_euro(self):
        """O singură dată (31.12.2026): prețurile mașinilor și motocicletelor fuseseră făcute lei cu 5,00, nu cu cursul real de 5,35."""
        if self.c.execute("SELECT 1 FROM meta WHERE k='curs_real'").fetchone():
            return
        up = lambda p: round(p * 1.07) if p else p
        for t in ("cars", "motos"):
            self.c.execute(f"UPDATE {t} SET price=ROUND(price*1.07)")
        for r in self.c.execute("SELECT q, data FROM comp_cache WHERE q LIKE 'veh%'").fetchall():
            d = json.loads(r["data"])
            if isinstance(d, list):
                self.c.execute("UPDATE comp_cache SET data=? WHERE q=?", (json.dumps([{**x, "price": up(x.get("price"))} if isinstance(x, dict) else x for x in d], ensure_ascii=False), r["q"]))
        self.c.execute("INSERT INTO meta(k, v) VALUES('curs_real', '5.35')")
        self.c.commit()

    def _drop_year_prices(self):
        """O singură dată: șterge anunțurile al căror preț fusese citit din titlu („2017 euro 6” → 2.017 €)."""
        if self.c.execute("SELECT 1 FROM meta WHERE k='an_pret'").fetchone():
            return
        import re
        bad = []
        for r in self.c.execute("SELECT id, title, last_price FROM listings WHERE source='olx.ro' AND last_price BETWEEN 9000 AND 11000").fetchall():
            m = re.search(r"\b((?:19|20)\d\d)\s*,?\s*euro", r["title"] or "", re.I)
            if m and 4.8 < r["last_price"] / int(m[1]) < 5.4:
                bad.append((r["id"],))
        self.c.executemany("DELETE FROM listing_snapshots WHERE listing_id=?", bad)
        self.c.executemany("DELETE FROM listings WHERE id=?", bad)
        self.c.execute("INSERT INTO meta(k, v) VALUES('an_pret', ?)", (str(len(bad)),))
        self.c.commit()

    # ---------- persistență criptată ----------
    @classmethod
    def load_encrypted(cls, enc_path: Path, work_path: Path, token: str | None, strict=False) -> "DB":
        """strict: o memorie care există, dar nu se poate deschide, oprește pornirea (altfel am suprascrie-o cu una goală)."""
        work_path = Path(work_path)
        if token and Path(enc_path).exists():
            try:
                work_path.write_bytes(_unzip(decrypt(Path(enc_path).read_bytes(), token)))
                if strict and (bad := sqlite3.connect(str(work_path)).execute("PRAGMA quick_check").fetchone()[0]) != "ok":
                    raise ValueError(f"bază stricată: {bad[:60]}")
            except Exception:
                work_path.unlink(missing_ok=True)   # cheie schimbată sau fișier stricat: pornim curat
                if strict:
                    raise
        return cls(work_path)

    def to_bytes(self) -> bytes:
        import os
        import tempfile
        self.c.commit()
        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            bk = sqlite3.connect(tmp)
            self.c.backup(bk)
            bk.close()
            return Path(tmp).read_bytes()
        finally:
            os.unlink(tmp)

    def save_encrypted(self, enc_path: Path, token: str):
        self.prune()
        from . import archive
        blob = encrypt(_zip(self.to_bytes()), token)
        if len(blob) > SOFT_LIMIT:                          # GitHub refuză fișierele de peste 100 MB: tăiem din timp ce se poate reface
            self.c.execute("DELETE FROM comp_cache WHERE ts < ?", (int(time.time() - 2 * 86400),))
            archive.move(self, "analiza", "ts < ? AND alerted = 0", (int(time.time() - 5 * 86400),))
            self.c.commit()
            blob = encrypt(_zip(self.to_bytes()), token)
        Path(enc_path).write_bytes(blob)

    def prune(self, keep_days=120):
        """Ține baza de lucru mică. Datele istorice nu se șterg: trec în coada arhivei (radar/archive.py)."""
        from . import archive, catalog, imob, moto, shopdb, wide
        cut = int(time.time() - keep_days * 86400)
        self.c.execute("DELETE FROM looks WHERE ts < ?", (int(time.time() - 7 * 86400),))          # doar o listă de „am mai văzut”
        archive.move(self, "analiza", "ts < ? AND alerted = 0", (int(time.time() - min(keep_days, 21) * 86400),))      # 15 MB în 12 zile
        for m in (shopdb, wide, moto, imob, catalog):
            m.prune(self)
        archive.move(self, "anunt", "last_seen < ? AND alerted_price IS NULL", (cut,))
        # baza criptată se salvează la fiecare scanare: păstrăm cel mult 70.000 de anunțuri, cele mai recente
        n = self.c.execute("SELECT COUNT(*) FROM listings WHERE alerted_price IS NULL").fetchone()[0]
        if n > MAX_LISTINGS:
            archive.move(self, "anunt", "id IN (SELECT id FROM listings WHERE alerted_price IS NULL ORDER BY last_seen LIMIT ?)", (n - MAX_LISTINGS,))
        # un singur preț văzut e deja în rândul anunțului; în arhivă trec doar schimbările de preț
        gone = "listing_id NOT IN (SELECT id FROM listings)"
        archive.move(self, "pret", f"{gone} AND listing_id IN (SELECT listing_id FROM listing_snapshots GROUP BY listing_id HAVING COUNT(*) > 1)")
        self.c.execute(f"DELETE FROM listing_snapshots WHERE {gone}")
        archive.move(self, "pret", "ts < ?", (cut,))
        self.c.commit()

    # ---------- anunțuri ----------
    def upsert_listing(self, l, idt=None, now=None) -> dict:
        """Întoarce {'new', 'dup_of', 'price_change', 'old_price'}. Duplicat = altă intrare cu aceeași amprentă."""
        now = int(now or time.time())
        row = self.c.execute("SELECT * FROM listings WHERE id=?", (l.id,)).fetchone()
        res = {"new": row is None, "dup_of": None, "price_change": 0.0, "old_price": None}
        if row is None:
            dup = self.c.execute("SELECT id FROM listings WHERE fingerprint=? AND id<>? LIMIT 1",
                                 (l.fingerprint, l.id)).fetchone()
            res["dup_of"] = dup["id"] if dup else None
            self.c.execute("""INSERT INTO listings(id, source, url, title, search, location, first_price, last_price, min_price,
                              currency, fingerprint, first_seen, last_seen, brand, model, condition, facts)
                              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                           (l.id, l.source, l.url, l.title, l.search, l.location, l.price, l.price, l.price, l.currency,
                            l.fingerprint, now, now, idt and idt.brand, idt and idt.model, (l.extra or {}).get("state") or None, l.facts or None))
            self.c.execute("INSERT INTO listing_snapshots VALUES(?,?,?)", (l.id, l.price, now))
        else:
            old = row["last_price"]
            if old and abs(l.price - old) >= 1:
                res["price_change"] = round((l.price - old) / old * 100, 1)
                res["old_price"] = old
                self.c.execute("INSERT INTO listing_snapshots VALUES(?,?,?)", (l.id, l.price, now))
            self.c.execute("UPDATE listings SET last_price=?, min_price=MIN(min_price, ?), last_seen=?, active=1, title=?, condition=COALESCE(?, condition), facts=COALESCE(?, facts) WHERE id=?",
                           (l.price, l.price, now, l.title, (l.extra or {}).get("state") or None, l.facts or None, l.id))
        if self.index:
            self.index.add(l, now)
        return res

    def similar(self, idt, exclude_id="", days=45, now=None) -> list:
        """Anunțuri OLX care pot fi același produs, din indexul în memorie."""
        from . import catalog
        if self.index is None:
            self.index = catalog.Index(self)
        return self.index.similar(idt, exclude_id, days, now=now)

    def already_alerted(self, listing_id, price) -> bool:
        r = self.c.execute("SELECT alerted_price FROM listings WHERE id=?", (listing_id,)).fetchone()
        return bool(r and r["alerted_price"] is not None and price >= r["alerted_price"] * 0.97)

    def car_twin(self, url, days=14, now=None) -> bool:
        """Aceeași mașină, trimisă deja de pe celălalt site: același model, an, kilometraj și preț."""
        return bool(self.c.execute("""SELECT 1 FROM cars a JOIN cars b ON b.mk=a.mk AND b.year=a.year AND b.km=a.km AND b.url<>a.url AND ABS(b.price-a.price)<=a.price*0.03
            JOIN listings l ON l.url=b.url JOIN deal_analyses d ON d.listing_id=l.id AND d.alerted=1 AND d.ts>? WHERE a.url=? AND a.km>1000 LIMIT 1""", (int(now or time.time()) - days * 86400, url)).fetchone())

    def evidence_titles(self, analysis_id) -> list:
        """[(titlu, preț)] pentru anunțurile cu care s-a făcut comparația."""
        r = self.c.execute("SELECT evidence FROM deal_analyses WHERE id=?", (analysis_id,)).fetchone()
        out = []
        for e in json.loads((r and r[0]) or "[]"):
            t = self.c.execute("SELECT title FROM listings WHERE url=?", (e.get("url"),)).fetchone()
            out.append(((t and t[0]) or str(e.get("url", "")).rsplit("/", 1)[-1].rsplit("-ID", 1)[0], e.get("price") or 0))
        return out

    def mark_alerted(self, listing_id, price, analysis_id=None):
        self.c.execute("UPDATE listings SET alerted_price=? WHERE id=?", (price, listing_id))
        if analysis_id:
            self.c.execute("UPDATE deal_analyses SET alerted=1 WHERE id=?", (analysis_id,))

    # ---------- istoricul propriu ca sursă de comparație ----------
    def history_comps(self, words, exclude_id="", days=45, limit=300, now=None):
        """Anunțuri OLX văzute deja, ale căror titluri conțin toate cuvintele modelului. Ultimul preț cerut, fără repostări."""
        words = [w for w in words if len(w) >= 2][:6]
        if not words:
            return []
        cut = int(now or time.time()) - days * 86400
        sql = "SELECT id, url, title, last_price, last_seen, condition, facts FROM listings WHERE source='olx.ro' AND last_seen>=? AND id<>?"
        rows = self.c.execute(sql + " AND title LIKE ?" * len(words) + " ORDER BY last_seen DESC LIMIT ?",
                              (cut, exclude_id, *[f"%{w}%" for w in words], limit))
        out, seen = [], set()
        for r in rows:
            k = (" ".join((r["title"] or "").lower().split()), round(r["last_price"] or 0))
            if k in seen or not r["last_price"]:
                continue
            seen.add(k)
            out.append({"url": r["url"], "title": r["title"], "price": r["last_price"], "source": "olx.ro", "year": "",
                        "state": r["condition"] or "", "seen": r["last_seen"], "facts": r["facts"] or ""})
        return out

    def to_look_again(self, skip_searches=(), fresh_h=30, every_h=48, min_price=150, limit=400, now=None, older=0, part=(0, 1)):
        """Anunțuri OLX văzute în ultimele `fresh_h` ore, nealertate, neevaluate în ultimele `every_h` ore; întâi cele niciodată reevaluate.
        older: doar cele nevăzute de atâtea ore (poate mai sunt active, nu știm); part: (a câta felie, din câte)."""
        now = int(now or time.time())
        marks = ",".join("?" * len(skip_searches))
        return [dict(r) for r in self.c.execute(
            f"""SELECT l.id, l.url, l.title, l.search, l.location, l.last_price price, l.first_seen, l.condition state, l.facts FROM listings l LEFT JOIN looks k ON k.id=l.id
                WHERE l.source='olx.ro' AND l.last_seen>=? AND l.last_seen<=? AND COALESCE(l.active, 1)=1 AND l.rowid % ? = ? AND l.alerted_price IS NULL AND l.last_price>=? AND (k.ts IS NULL OR k.ts<?)
                {f'AND l.search NOT IN ({marks})' if skip_searches else ''} {PRODUCTS} AND COALESCE(l.condition,'')<>'defect' ORDER BY k.ts IS NOT NULL, k.ts, l.last_seen DESC LIMIT ?""",
            (now - fresh_h * 3600, now - older * 3600 if older else now + 3600, part[1], part[0], min_price, now - every_h * 3600, *skip_searches, limit))]

    def vanished(self, url):
        """Anunțul nu mai există: nu-l mai judecăm și nu-i mai deschidem pagina."""
        self.c.execute("UPDATE listings SET active=0 WHERE url=?", (url,))

    def set_aside(self, listing_id, days=21, now=None):
        """Oprit după citirea anunțului (ecran ars, blocat, altă variantă): nu-l recitim la fiecare două zile. Un preț mai mic sau o schimbare de reguli îl aduc înapoi."""
        self.looked([listing_id], int(now or time.time()) + days * 86400)

    def almost(self, n=5, days=7, every_h=20, most=0.15, now=None, skip=()) -> list:
        """Anunțuri bune, dar cu puțin prea scumpe: dacă vânzătorul mai lasă cel mult `most` din preț, trec pragurile. Cele mai apropiate de prag întâi.
        Un preț scăzut nu urcă anunțul în listă, deci fără asta scăderea nu s-ar vedea. [{id, url, title, search, price, location, state, facts, need}]"""
        now, out, money = int(now or time.time()), [], ("profit net sub", "ROI sub")
        for r in self.c.execute(f"""SELECT a.price, a.conservative, a.profit_net, a.reasons, MAX(a.id), l.id, l.url, l.title, l.search, l.location, l.condition state, l.facts, l.last_price FROM deal_analyses a JOIN listings l ON l.id=a.listing_id
                LEFT JOIN follow f ON f.id=l.id WHERE a.ts>? AND a.grade='REJECT' AND l.source='olx.ro' AND l.alerted_price IS NULL AND a.price>=300 AND a.n_comparables>=8 AND a.confidence>=0.55 AND a.profit_net IS NOT NULL
                AND (f.id IS NULL OR f.gone=0 AND f.ts<?) {PRODUCTS} AND l.search NOT IN ({','.join('?' * len(skip))}) GROUP BY a.listing_id""", (now - days * 86400, now - every_h * 3600, *skip)).fetchall():
            why = json.loads(r["reasons"] or "[]")
            if not why or not all(w.startswith(money) for w in why) or r["last_price"] != r["price"]:
                continue
            back = 0.95 * r["conservative"]                                    # ce rămâne din revânzare după rezerva de risc
            other = back - r["profit_net"] - r["price"]                         # drum, curățat
            need = 1 - (min(back / 1.25, back - 100) - other) / r["price"]      # cât ar trebui să lase din preț
            if 0 < need <= most:
                out.append({**dict(r), "need": round(need, 3)})
        return sorted(out, key=lambda x: x["need"])[:n]

    def looked(self, ids, now=None):
        now = int(now or time.time())
        self.c.executemany("INSERT OR REPLACE INTO looks VALUES(?,?)", [(i, now) for i in ids])

    def looked_recently(self, i, every_h=72, now=None):
        r = self.c.execute("SELECT ts FROM looks WHERE id=?", (i,)).fetchone()
        return bool(r and r["ts"] >= int(now or time.time()) - every_h * 3600)

    def near_misses(self, hours=12, n=3, now=None):
        """Cele mai apropiate de prag: au preț de piață, n-au blocaje, dar n-au trecut. Câte una pe anunț."""
        cut, out, seen = int(now or time.time()) - hours * 3600, [], set()
        soft = ("scor sub", "ROI sub", "profit net sub", "încredere scăzută")
        for r in self.c.execute("""SELECT a.listing_id, a.price, a.profit_net, a.roi, a.score, a.reasons, l.title, l.url
               FROM deal_analyses a JOIN listings l ON l.id=a.listing_id
               WHERE a.ts>=? AND a.passed=0 AND a.alerted=0 AND a.profit_net>0 AND l.alerted_price IS NULL
               ORDER BY a.score DESC, a.profit_net DESC""", (cut,)):
            why = json.loads(r["reasons"] or "[]")
            if r["listing_id"] in seen or not why or not all(w.startswith(soft) for w in why):
                continue
            seen.add(r["listing_id"])
            out.append({**dict(r), "why": why})
        return out[:n]

    def activity(self, hours=12, now=None):
        r = self.c.execute("SELECT COUNT(*) s, SUM(new_listings) noi, SUM(alerts) al FROM scan_runs WHERE started>=? AND finished IS NOT NULL",
                           (int(now or time.time()) - hours * 3600,)).fetchone()
        return {"scanari": r["s"] or 0, "noi": r["noi"] or 0, "alerte": r["al"] or 0}

    # ---------- ce s-a întâmplat după alertă ----------
    def due_checks(self, limit=6, now=None):
        """Anunțuri alertate acum 24–48 h sau 72–120 h, încă neverificate în acea fereastră."""
        now = int(now or time.time())
        out = []
        for h, end in ((24, 48), (72, 120)):
            out += [dict(r) for r in self.c.execute(
                """SELECT a.listing_id, l.url, ? hours, MIN(a.ts) t FROM deal_analyses a JOIN listings l ON l.id=a.listing_id
                   WHERE a.alerted=1 AND l.source IN ('olx.ro','autovit.ro')
                     AND NOT EXISTS(SELECT 1 FROM alert_checks c WHERE c.listing_id=a.listing_id AND c.hours=?)
                   GROUP BY a.listing_id HAVING t<=? AND t>? ORDER BY t LIMIT ?""",
                (h, h, now - h * 3600, now - end * 3600, limit))]
        return sorted(out, key=lambda x: x["t"])[:limit]

    def save_check(self, listing_id, hours, active, now=None):
        self.c.execute("INSERT OR REPLACE INTO alert_checks VALUES(?,?,?,?)", (listing_id, hours, active, int(now or time.time())))

    def check_summary(self, days=7):
        cut = int(time.time() - days * 86400)
        return {r["hours"]: {"gone": r["gone"] or 0, "active": r["act"] or 0, "unknown": r["unk"] or 0} for r in self.c.execute(
            """SELECT hours, SUM(active=0) gone, SUM(active=1) act, SUM(active IS NULL) unk FROM alert_checks WHERE ts>=? GROUP BY hours""", (cut,))}

    def best_alerts(self, hours=24, n=3, now=None):
        """Cele mai bune alerte, câte una pe anunț; cele sigure înaintea celor „de verificat”."""
        cut, out, seen = int(now or time.time()) - hours * 3600, [], set()
        for r in self.c.execute("""SELECT a.id, a.listing_id, a.search, a.price, a.profit_net, a.score, a.passed, a.grade, l.title, l.url,
               (SELECT active FROM alert_checks c WHERE c.listing_id=a.listing_id ORDER BY ts DESC LIMIT 1) active_check
               FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.alerted=1 AND a.ts>=?
               ORDER BY CASE a.grade WHEN 'A' THEN 0 WHEN 'B' THEN 1 WHEN 'C' THEN 3 ELSE 2 - a.passed + 1 END, COALESCE(a.score2, a.score) DESC, a.profit_net DESC""", (cut,)):
            if r["listing_id"] not in seen:
                seen.add(r["listing_id"])
                out.append(dict(r))
        return out[:n]

    def set_call_vote(self, analysis_id, listing_id, action):
        self.c.execute("DELETE FROM deal_feedback WHERE listing_id=? AND action IN ('would_call','would_not')", (listing_id,))
        self.feedback(analysis_id, listing_id, action)

    def cache_get(self, q, max_age_s=3 * 86400, now=None):
        r = self.c.execute("SELECT ts, data FROM comp_cache WHERE q=?", (q,)).fetchone()
        if r and (now or time.time()) - r["ts"] <= max_age_s:
            return json.loads(r["data"])
        return None

    def cache_put(self, q, data, now=None):
        self.c.execute("INSERT OR REPLACE INTO comp_cache VALUES(?,?,?)", (q, int(now or time.time()), json.dumps(data, ensure_ascii=False)))
        self.c.execute("DELETE FROM comp_cache WHERE ts < ?", (int((now or time.time()) - 7 * 86400),))

    def keep_get(self, k, max_age_s, now=None):
        """Ce ținem mult timp (cache-ul obișnuit se șterge după 7 zile)."""
        r = self.c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        d = json.loads(r["v"]) if r else None
        return d["v"] if d and (now or time.time()) - d["ts"] <= max_age_s else None

    def keep_put(self, k, v, now=None):
        self.c.execute("INSERT OR REPLACE INTO meta(k, v) VALUES(?,?)", (k, json.dumps({"ts": int(now or time.time()), "v": v}, ensure_ascii=False)))

    def log_channel(self, kind, ok, ref="", error="", now=None):
        self.c.execute("INSERT INTO channel_posts VALUES(?,?,?,?,?)", (int(now or time.time()), kind, int(bool(ok)), ref[:300], error[:200]))

    def rejection_reasons(self, days=1, n=10):
        cut = int(time.time() - days * 86400)
        cnt = {}
        for r in self.c.execute("SELECT reasons FROM deal_analyses WHERE ts>=? AND passed=0", (cut,)):
            for m in json.loads(r["reasons"] or "[]"):
                k = m.split("(")[0].strip()
                cnt[k] = cnt.get(k, 0) + 1
        return sorted(cnt.items(), key=lambda x: -x[1])[:n]

    def recent_rejections(self, n=25):
        return [dict(r) for r in self.c.execute(
            """SELECT a.ts, a.search, a.price, a.median, a.n_comparables, a.reasons, l.title, l.url
               FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id
               WHERE a.passed=0 AND a.reasons<>'[]' ORDER BY a.ts DESC LIMIT ?""", (n,))]

    def source_performance(self, days=30):
        cut = int(time.time() - days * 86400)
        return [dict(r) for r in self.c.execute(
            """SELECT l.source source, COUNT(*) analize, SUM(a.alerted) alerte,
                      SUM(CASE WHEN f.action='good' THEN 1 ELSE 0 END) bune,
                      SUM(CASE WHEN f.action='false' THEN 1 ELSE 0 END) false_,
                      ROUND(SUM(CASE WHEN a.alerted=1 THEN a.profit_net ELSE 0 END)) profit
               FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id
               LEFT JOIN deal_feedback f ON f.analysis_id=a.id AND f.action IN ('good','false')
               WHERE a.ts>=? GROUP BY l.source ORDER BY alerte DESC""", (cut,))]

    def channel_stats(self, days=1):
        cut = int(time.time() - days * 86400)
        return [dict(r) for r in self.c.execute(
            "SELECT kind, SUM(ok) ok, SUM(1-ok) erori FROM channel_posts WHERE ts>=? GROUP BY kind", (cut,))]

    def save_analysis(self, listing_id, search, category, price, est, pr, sc, scoring_version, now=None, reasons=None, deal=None, fp="") -> int:
        cur = self.c.execute(
            """INSERT INTO deal_analyses(listing_id, ts, search, category, price, median, conservative, upper, n_comparables,
               confidence, evidence_type, profit_net, roi, score, scoring_version, passed, reasons, evidence, assumptions, grade, score2, fp, extra)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (listing_id, int(now or time.time()), search, category, price, est.median, est.conservative, est.upper, est.used,
             est.confidence, est.evidence_type, pr.profit_net if pr else None, pr.roi if pr else None,
             sc.total if sc else None, scoring_version, int(bool(sc and sc.trece)),
             json.dumps(reasons if reasons is not None else (sc.motive_respins if sc else []), ensure_ascii=False), json.dumps(est.evidence, ensure_ascii=False),
             json.dumps(pr.ipoteze if pr else {}, ensure_ascii=False), deal.grade if deal else None, deal.score if deal else None, fp or None, json.dumps(deal.extra, ensure_ascii=False) if deal and deal.extra else None))
        return cur.lastrowid

    def regrade(self, analysis_id, price, an, deal, fp=""):
        """Calculul final, făcut după ce anunțul a fost citit, înlocuiește estimarea de la prima vedere. deal: None la „sub piață”, care nu are clasă."""
        if analysis_id:
            self.c.execute("""UPDATE deal_analyses SET price=?, median=?, conservative=?, upper=?, n_comparables=?, confidence=?, profit_net=?, roi=?, grade=?, score2=?, fp=?, reasons=?, evidence=?, extra=? WHERE id=?""",
                           (price, an.estimate.median, an.estimate.conservative, an.estimate.upper, an.estimate.used, an.estimate.confidence, an.profit.profit_net, an.profit.roi, deal and deal.grade, deal and deal.score, fp or None,
                            json.dumps(deal.need if deal and deal.grade not in ("A", "B") else [], ensure_ascii=False), json.dumps(an.estimate.evidence, ensure_ascii=False), json.dumps(deal.extra, ensure_ascii=False) if deal and deal.extra else None, analysis_id))

    def feedback(self, analysis_id, listing_id, action, reason="", now=None):
        self.c.execute("INSERT INTO deal_feedback VALUES(?,?,?,?,?)",
                       (analysis_id, listing_id, action, reason, int(now or time.time())))

    def seller_bad(self, k: str) -> int:
        """De câte ori ai marcat un anunț al acestui vânzător ca fals. `k` e un semn fără nume (details.seller_key)."""
        r = self.c.execute("SELECT bad FROM sellers WHERE k=?", (k,)).fetchone() if k else None
        return r["bad"] if r else 0

    def mark_seller(self, k: str, now=None):
        if k:
            self.c.execute("INSERT INTO sellers VALUES(?,1,?) ON CONFLICT(k) DO UPDATE SET bad=bad+1, last=excluded.last", (k, int(now or time.time())))

    def add_purchase(self, listing_id, title, price, est_resale=None, est_profit=None, now=None) -> int:
        return self.c.execute("INSERT INTO purchases(listing_id, title, price, est_resale, est_profit, ts) VALUES(?,?,?,?,?,?)",
                              (listing_id, title, price, est_resale, est_profit, int(now or time.time()))).lastrowid

    def add_sale(self, purchase_id, price, now=None, fees=0):
        self.c.execute("INSERT INTO sales(purchase_id, price, ts) VALUES(?,?,?)", (purchase_id, price, int(now or time.time())))
        if fees:
            self.c.execute("UPDATE purchases SET fees=? WHERE id=?", (fees, purchase_id))

    def add_cost(self, purchase_id, amount):
        self.c.execute("UPDATE purchases SET costs=COALESCE(costs,0)+? WHERE id=?", (amount, purchase_id))

    def run_start(self, now=None) -> int:
        return self.c.execute("INSERT INTO scan_runs(started) VALUES(?)", (int(now or time.time()),)).lastrowid

    def run_end(self, rid, **kw):
        cols = ", ".join(f"{k}=?" for k in kw)
        self.c.execute(f"UPDATE scan_runs SET finished=?, {cols} WHERE id=?", (int(time.time()), *kw.values(), rid))
        self.c.commit()

    # ---------- statistici ----------
    def stats(self, days=30) -> dict:
        cut = int(time.time() - days * 86400)
        q = lambda sql, *a: self.c.execute(sql, a).fetchone()[0] or 0
        fb = {r["action"]: r["n"] for r in self.c.execute(
            "SELECT action, COUNT(*) n FROM deal_feedback WHERE ts>=? GROUP BY action", (cut,))}
        good, false = fb.get("good", 0), fb.get("false", 0)
        realized = self.c.execute("""SELECT COUNT(*) n, SUM(s.price - COALESCE(p.fees,0) - p.price - COALESCE(p.costs,0)) profit, SUM(p.est_profit) est,
                                     AVG((s.ts - p.ts)/86400.0) days FROM sales s JOIN purchases p ON p.id = s.purchase_id""").fetchone()
        return {
            "zile": days,
            "listings": q("SELECT COUNT(*) FROM listings WHERE last_seen>=?", cut),
            "listings_noi": q("SELECT COUNT(*) FROM listings WHERE first_seen>=?", cut),
            "analize": q("SELECT COUNT(*) FROM deal_analyses WHERE ts>=?", cut),
            "alerte": q("SELECT COUNT(*) FROM deal_analyses WHERE ts>=? AND alerted=1", cut),
            "roi_mediu": round(q("SELECT AVG(roi) FROM deal_analyses WHERE ts>=? AND alerted=1", cut), 1),
            "profit_potential": round(q("SELECT SUM(profit_net) FROM deal_analyses WHERE ts>=? AND alerted=1", cut)),
            "feedback": fb,
            "precizie": round(good / (good + false) * 100) if good + false else None,
            "fals_pozitive": round(false / (good + false) * 100) if good + false else None,
            "salvate": fb.get("save", 0), "cumparate": q("SELECT COUNT(*) FROM purchases"),
            "vandute": realized["n"] or 0, "profit_realizat": round(realized["profit"] or 0),
            "profit_estimat_vandute": round(realized["est"] or 0), "zile_vanzare": round(realized["days"] or 0, 1),
            "scanari": q("SELECT COUNT(*) FROM scan_runs WHERE started>=?", cut),
        }

    def top_categories(self, days=30, n=8):
        cut = int(time.time() - days * 86400)
        return [dict(r) for r in self.c.execute(
            """SELECT category, COUNT(*) alerte, ROUND(AVG(roi),1) roi, ROUND(SUM(profit_net)) profit
               FROM deal_analyses WHERE ts>=? AND alerted=1 GROUP BY category ORDER BY profit DESC LIMIT ?""", (cut, n))]

    def recent_alerts(self, n=30):
        return [dict(r) for r in self.c.execute(
            """SELECT a.id, a.ts, a.search, a.price, a.conservative, a.profit_net, a.roi, a.score, a.confidence,
                      a.n_comparables, l.title, l.url, l.location,
                      (SELECT action FROM deal_feedback f WHERE f.analysis_id=a.id ORDER BY ts DESC LIMIT 1) fb
               FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id
               WHERE a.alerted=1 ORDER BY a.ts DESC LIMIT ?""", (n,))]

    def daily(self, days=30):
        cut = int(time.time() - days * 86400)
        return [dict(r) for r in self.c.execute(
            """SELECT date(ts, 'unixepoch') d, COUNT(*) analize, SUM(alerted) alerte FROM deal_analyses
               WHERE ts>=? GROUP BY d ORDER BY d""", (cut,))]


def _zip(b: bytes) -> bytes:
    import zlib
    return zlib.compress(b, 6)


def _unzip(b: bytes) -> bytes:
    import zlib
    return zlib.decompress(b)
