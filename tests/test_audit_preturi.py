"""Auditul din 31.12.2026: „Am intrat pe link-uri și prețurile erau la fel de mari”."""
import json

import pytest
import requests

import scanner
from radar import crawler, pagecheck as pc, shopdb
from radar.db import DB


class R:
    def __init__(self, t, code=200, url=""): self.text, self.status_code, self.headers, self.url = t, code, {}, url
    def iter_content(self, n): yield self.text.encode()


class S:
    """robots.txt permisiv și o singură pagină de produs."""
    def __init__(self, page, code=200, robots="User-agent: *\nDisallow: /cos"): self.p, self.c, self.r, self.n = page, code, robots, 0
    def get(self, url, **k):
        self.n += 1
        return R(self.r) if url.endswith("robots.txt") else R(self.p, self.c)


META = '<html><meta property="product:price:amount" content="479.9949"><meta property="product:availability" content="instock"></html>'
LD = '<html><script type="application/ld+json">{"@type":"Product","name":"X","offers":{"price":"%s","priceCurrency":"RON","availability":"https://schema.org/%s"}}</script></html>'


def test_pretul_de_pe_pagina():
    u = "https://www.mag.ro/p.html"
    assert pc.check({}, u, 480, S(META)) == "ok" and pc.check({}, u, 278, S(META)) == "alt preț" and pc.check({}, u, 397, S(META)) == "alt preț"
    assert pc.check({}, u, 100, S(LD % ("100.00", "InStock"))) == "ok" and pc.check({}, u, 100, S(LD % ("100.00", "OutOfStock"))) == "epuizat"
    assert pc.check({}, u, 100, S("<html>fără preț</html>")) == "necitibil" and pc.check({}, u, 100, S("", 404)) == "epuizat"
    assert pc.check({}, "https://event.2performant.com/events/click?unique=a&redirect_to=https%3A%2F%2Fwww.mag.ro%2Fp.html", 480, S(META)) == "ok"


def test_nu_insista_unde_e_refuzat():
    st, s = {}, S("", 403)
    assert pc.check(st, "https://mag.ro/p", 10, s) == "necitibil" and pc.closed(st, "https://mag.ro/alt")
    n = s.n
    assert pc.check(st, "https://mag.ro/alt", 10, s) == "necitibil" and s.n == n          # a doua oară nu mai cere nimic
    s = S(META)
    assert pc.check({}, "https://www.evomag.ro/x", 480, s) == "necitibil" and s.n == 0
    st = {}
    assert pc.check(st, "https://mag.ro/p", 480, S(META, robots="User-agent: *\nDisallow: /")) == "necitibil" and st


def test_nicio_scadere_nu_pleaca_neverificata(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    sent, canal = [], []
    monkeypatch.setattr(scanner, "shop_send", lambda st, t, *a, **k: sent.append(t)), monkeypatch.setattr(scanner, "post_channel", lambda st, t, **k: canal.append(t) or True)
    monkeypatch.setattr(scanner, "pulse", lambda st: None)
    d = lambda i, p, dom="mag.ro": {"pid": i, "title": f"Produs {i}", "price": p, "shop": dom, "drop": 30, "med30": 700, "min30": 700, "days": 7, "link": f"https://{dom}/{i}", "public": True, "ts": 9e9}
    monkeypatch.setattr(pc, "check", lambda pg, u, p, **k: "ok" if u.endswith("/a") else "alt preț")
    st = {"settings": {}, "shop_drops": [d("a", 480), d("b", 278), d("c", 100, "evomag.ro")]}
    scanner.publish_drops({}, st)
    assert "Produs a" in sent[0] and "Produs b" not in sent[0] and "Produs c" not in sent[0] and len(canal) == 1 and [x["pid"] for x in st["shop_drops"]] == ["a"]
    st = {"settings": {}, "pg_n": {"citite": scanner.PAGE_CHECKS}, "shop_drops": [d("a", 480)]}
    scanner.publish_drops({}, st)
    assert len(sent) == 1 and st["shop_drops"]                                            # peste limită așteaptă, nu pleacă și nu se pierde


def test_doua_liste_care_se_contrazic(tmp_path):
    db, D = DB(tmp_path / "r.db"), 86400
    for k in range(8):
        shopdb.record(db, "x", "s", "T", "l", 100, now=(1000 + k) * D)
    assert shopdb.record(db, "x", "s", "T", "l", 60, now=1008 * D)["drop"] == 40          # o scădere simplă rămâne
    for k in range(8):
        shopdb.record(db, "y", "s", "T", "l", 100, now=(1000 + k) * D)
    shopdb.record(db, "y", "s", "T", "l", 101, now=1008 * D)
    assert shopdb.record(db, "y", "s", "T", "l", 60, now=1008 * D + 60) is None            # azi l-am văzut și la 101


def test_cursul_vine_de_la_adresa_noua(monkeypatch):
    seen = []

    def get(u, **k):
        seen.append(u)
        return R('<html>BNR</html>' if "bnr" in u else "<Cube currency='RON' rate='5.3490'/>")
    monkeypatch.setattr(requests, "get", get)
    st = {}
    scanner.update_eur_rate(st)
    assert st["eur_rate"]["value"] == 5.349 and seen[0].startswith("https://curs.bnr.ro/")   # BNR schimbat: trece la BCE
    assert scanner.eff_cfg({"defaults": {"eur_to_lei": 5}}, st)["defaults"]["eur_to_lei"] == 5.349


def test_preturile_vechi_trec_la_cursul_real_o_singura_data(tmp_path):
    db = DB(tmp_path / "r.db")
    db.c.execute("DELETE FROM meta WHERE k='curs_real'")
    db.c.execute("INSERT INTO cars(url, mk, title, price) VALUES('u','m','t',35000)")
    db.cache_put("veh2:X", [{"url": "u", "price": 35000}])
    db.c.commit()
    db._real_euro(), db._real_euro()
    assert db.c.execute("SELECT price FROM cars").fetchone()[0] == 37450 and db.cache_get("veh2:X")[0]["price"] == 37450


def test_site_urile_din_config_se_adauga_singure(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    monkeypatch.setattr(scanner.rcrawl, "tick", lambda *a, **k: 0)
    st, cfg = {"settings": {}, "sites": {"b.ro": {"status": "activ", "off": True}}}, {"defaults": {"site_uri": ["a.ro", "b.ro"]}}
    scanner.crawl_step(cfg, st)
    assert set(st["sites"]) == {"a.ro", "b.ro"} and st["sites"]["b.ro"]["off"]            # ce ai oprit din /site rămâne oprit
