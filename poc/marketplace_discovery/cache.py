"""Cache SQLite: aceeași căutare nu se repetă în TTL, iar același anunț e păstrat o singură dată
(cheie: sursă + id anunț; dublurile între surse se recunosc după amprentă titlu+preț)."""
import hashlib
import json
import sqlite3
import time
from pathlib import Path

from queries import norm


class Cache:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS searches(key TEXT PRIMARY KEY, source TEXT, query TEXT, ts REAL, results TEXT);
        CREATE TABLE IF NOT EXISTS listings(source TEXT, listing_id TEXT, url TEXT, fingerprint TEXT,
            first_seen REAL, last_seen REAL, data TEXT, PRIMARY KEY(source, listing_id));
        CREATE INDEX IF NOT EXISTS ix_fp ON listings(fingerprint);""")
        self.hits = self.misses = 0

    @staticmethod
    def key(source: str, q: str) -> str:
        return hashlib.sha1(f"{source}|{norm(q)}".encode()).hexdigest()

    def get_search(self, source, q, ttl_h):
        r = self.db.execute("SELECT ts, results FROM searches WHERE key=?", (self.key(source, q),)).fetchone()
        if r and time.time() - r[0] < ttl_h * 3600:
            self.hits += 1
            return json.loads(r[1])
        self.misses += 1
        return None

    def put_search(self, source, q, results):
        self.db.execute("INSERT OR REPLACE INTO searches VALUES (?,?,?,?,?)",
                        (self.key(source, q), source, q, time.time(), json.dumps(results, ensure_ascii=False)))
        self.db.commit()

    @staticmethod
    def fingerprint(item: dict) -> str:
        return hashlib.sha1(f"{norm(item.get('title', ''))}|{round(item.get('price') or 0)}".encode()).hexdigest()[:16]

    def upsert_listing(self, item: dict) -> bool:
        """True dacă anunțul e nou (după sursă+id). Momentul primei descoperiri se păstrează."""
        now = time.time()
        fp = self.fingerprint(item)
        cur = self.db.execute("SELECT first_seen FROM listings WHERE source=? AND listing_id=?",
                              (item["source"], item["listing_id"])).fetchone()
        first = cur[0] if cur else now
        item["discovered_at"] = first
        self.db.execute("INSERT OR REPLACE INTO listings VALUES (?,?,?,?,?,?,?)",
                        (item["source"], item["listing_id"], item["url"], fp, first, now,
                         json.dumps(item, ensure_ascii=False)))
        self.db.commit()
        return cur is None

    def cross_source_duplicates(self) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM (SELECT fingerprint FROM listings GROUP BY fingerprint HAVING COUNT(DISTINCT source)>1)"
        ).fetchone()[0]
