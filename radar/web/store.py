"""Datele proprii ale platformei web: parola, sesiunile, cheile extensiei, evenimentele scrise aici, importurile, rapoartele, abonările la notificări."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time

from .. import ledger

DAY = 86400
SCHEMA = """CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS sessions(h TEXT PRIMARY KEY, created REAL, seen REAL, device TEXT);
CREATE TABLE IF NOT EXISTS tokens(id TEXT PRIMARY KEY, h TEXT UNIQUE, name TEXT, created REAL, used REAL);
CREATE TABLE IF NOT EXISTS tries(ts REAL, who TEXT);
CREATE TABLE IF NOT EXISTS imports(id TEXT PRIMARY KEY, ts REAL, origin TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, period TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS push(endpoint TEXT PRIMARY KEY, data TEXT, created REAL, fails INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS inspections(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, photos INTEGER, usd REAL, error TEXT);""" + ledger.SCHEMA
SESSION_DAYS, IDLE_DAYS = 90, 30
MIN_PASSWORD = 10


def sha(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


def scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, maxmem=80_000_000)


class Store:
    def __init__(self, path):
        self.path, self.lock = str(path), threading.RLock()
        self.c = sqlite3.connect(self.path, check_same_thread=False)
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA journal_mode=WAL")
        self.c.executescript(SCHEMA)
        if self.path != ":memory:":
            os.chmod(self.path, 0o600)

    def get(self, k, default=None):
        with self.lock:
            r = self.c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default

    def set(self, k, v):
        with self.lock, self.c:
            self.c.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))

    # ---------- parola și sesiunile ----------
    def has_password(self) -> bool:
        return bool(self.get("parola"))

    def setup_code(self) -> str:
        """Codul de unică folosință pentru prima parolă; îl vede doar cine are acces la server."""
        if not (code := self.get("cod")):
            self.set("cod", code := secrets.token_hex(5))
        return code

    def set_password(self, password: str):
        if len(password or "") < MIN_PASSWORD or len(password) > 200:
            raise ledger.Bad(f"Parola trebuie să aibă cel puțin {MIN_PASSWORD} caractere")
        salt = secrets.token_bytes(16)
        self.set("parola", {"s": salt.hex(), "h": scrypt(password, salt).hex()})
        with self.lock, self.c:
            self.c.execute("DELETE FROM kv WHERE k='cod'")
            self.c.execute("DELETE FROM sessions")                    # o parolă nouă scoate toate dispozitivele

    def check_password(self, password: str) -> bool:
        p = self.get("parola")
        return bool(p) and len(password or "") <= 200 and hmac.compare_digest(scrypt(password or "", bytes.fromhex(p["s"])), bytes.fromhex(p["h"]))

    def blocked(self, who: str, now=None) -> bool:
        """Cel mult 5 parole greșite în 15 minute de la aceeași adresă și 30 în total."""
        cut = (now or time.time()) - 900
        with self.lock, self.c:
            self.c.execute("DELETE FROM tries WHERE ts<?", (cut,))
            mine, both = self.c.execute("SELECT COALESCE(SUM(who=?),0), COUNT(*) FROM tries", (who,)).fetchone()
        return mine >= 5 or both >= 30

    def failed(self, who: str, now=None):
        with self.lock, self.c:
            self.c.execute("INSERT INTO tries VALUES(?,?)", (now or time.time(), who))

    def login(self, device="") -> str:
        key, now = secrets.token_urlsafe(32), time.time()
        with self.lock, self.c:
            self.c.execute("INSERT INTO sessions VALUES(?,?,?,?)", (sha(key), now, now, device[:80]))
        return key

    def session(self, key: str, now=None) -> bool:
        if not key:
            return False
        now = now or time.time()
        with self.lock, self.c:
            r = self.c.execute("SELECT created, seen FROM sessions WHERE h=?", (sha(key),)).fetchone()
            if not r:
                return False
            if now - r["created"] > SESSION_DAYS * DAY or now - r["seen"] > IDLE_DAYS * DAY:
                self.c.execute("DELETE FROM sessions WHERE h=?", (sha(key),))
                return False
            if now - r["seen"] > 3600:
                self.c.execute("UPDATE sessions SET seen=? WHERE h=?", (now, sha(key)))
        return True

    def logout(self, key: str, everywhere=False):
        with self.lock, self.c:
            self.c.execute("DELETE FROM sessions" + ("" if everywhere else " WHERE h=?"), () if everywhere else (sha(key or ""),))

    # ---------- cheile extensiei ----------
    def new_token(self, name: str) -> dict:
        key, i = "rd_" + secrets.token_urlsafe(32), secrets.token_hex(4)
        with self.lock, self.c:
            if self.c.execute("SELECT COUNT(*) FROM tokens").fetchone()[0] >= 10:
                raise ledger.Bad("Ai deja 10 chei. Șterge una veche.")
            self.c.execute("INSERT INTO tokens VALUES(?,?,?,?,NULL)", (i, sha(key), " ".join(name.split())[:40] or "extensie", time.time()))
        return {"id": i, "key": key}

    def token(self, key: str) -> bool:
        with self.lock, self.c:
            return self.c.execute("UPDATE tokens SET used=? WHERE h=?", (time.time(), sha(key or ""))).rowcount == 1

    def rows(self, sql, *a) -> list:
        with self.lock:
            return [dict(r) for r in self.c.execute(sql, a)]

    def run(self, sql, *a) -> int:
        with self.lock, self.c:
            return self.c.execute(sql, a).rowcount

    # ---------- registrul ----------
    def deals(self) -> dict:
        with self.lock:
            return ledger.fold(ledger.get(self.c))

    def write(self, uid: str, data: dict) -> dict:
        with self.lock, self.c:
            if data:
                ledger.put(self.c, [ledger.event(uid, data, "web")])
            return ledger.fold(ledger.get(self.c)).get(uid)

    def merge(self, events) -> int:
        with self.lock, self.c:
            return ledger.put(self.c, events)

    def mine(self) -> list:
        with self.lock:
            return ledger.get(self.c, "web")

    def remember(self, origin: str, data: dict) -> str:
        i = ledger.new_id()
        with self.lock, self.c:
            self.c.execute("INSERT INTO imports VALUES(?,?,?,?)", (i, time.time(), origin, json.dumps(data, ensure_ascii=False)))
            self.c.execute("DELETE FROM imports WHERE id NOT IN (SELECT id FROM imports ORDER BY ts DESC LIMIT 200)")
        return i

    def extra(self) -> dict:
        """Ce intră în copia de siguranță, pe lângă evenimente. Parola, sesiunile și cheile nu pleacă niciodată de pe server."""
        return {"imports": self.rows("SELECT * FROM imports ORDER BY ts DESC LIMIT 200"), "reports": self.rows("SELECT ts, period, data FROM reports ORDER BY ts DESC LIMIT 30")}

    def restore(self, events: list, extra: dict) -> int:
        n = self.merge([e for e in events if isinstance(e, dict)])
        with self.lock, self.c:
            for r in extra.get("imports") or []:
                self.c.execute("INSERT OR IGNORE INTO imports VALUES(?,?,?,?)", (r["id"], r["ts"], r["origin"], r["data"]))
            for r in extra.get("reports") or []:
                if not self.c.execute("SELECT 1 FROM reports WHERE ts=? AND period=?", (r["ts"], r["period"])).fetchone():
                    self.c.execute("INSERT INTO reports(ts, period, data) VALUES(?,?,?)", (r["ts"], r["period"], r["data"]))
        return n
