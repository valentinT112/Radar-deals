"""Căutătorul de surse (Radar 3.0, faza 5): găsește, verifică accesul, propune. Site-urile sunt inventate; nu e un test pe internet."""
import json
import time

import pytest

import scanner
from radar import crawler, discover as D
from radar.db import DB
from radar.models import normalize
from tests.test_bot_pipeline import bot  # noqa: F401

HOME = """<html><head><title>Magazin</title><link type="application/rss+xml" href="/feed"></head><body>Telefoane second hand și resigilate
<a href="/termeni-si-conditii">Termeni și condiții</a><a href="/contact">Contact</a></body></html>"""
OK_TERMS = "<html><body>" + "Comenzile se livrează prin curier în două zile lucrătoare. " * 60 + "Textele sunt protejate de drepturi de autor și nu pot fi copiate fără acordul nostru.</body></html>"
MAP = "<urlset>" + "".join(f"<url><loc>https://MAG/p/telefon-{i}</loc></url>" for i in range(30)) + "</urlset>"
PROD = '<html><script type="application/ld+json">' + json.dumps({"@type": "Product", "name": "Telefon X 128GB", "gtin13": "5901234123457", "offers": {"price": "999", "priceCurrency": "RON", "availability": "InStock"}}) + "</script></html>"


class Web:
    """Un internet de jucărie: {adresă: (cod, text)}. Ține minte ce s-a cerut."""
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def get(self, url, **kw):
        self.asked.append(url)
        code, text = self.pages.get(url, (404, "nu există"))

        class R:
            status_code, headers = code, {}
            iter_content = staticmethod(lambda n: [text.encode()])
        return R()


def site(d, terms=OK_TERMS, robots="User-agent: *\nDisallow: /cos\nSitemap: https://MAG/sitemap.xml", **more):
    p = {"/robots.txt": (200, robots), "/": (200, HOME), "/termeni-si-conditii": (200, terms), "/sitemap.xml": (200, MAP), **{f"/p/telefon-{i}": (200, PROD) for i in range(30)}, **more}
    return {f"https://{d}{k}": (c, t.replace("MAG", d)) for k, (c, t) in p.items()}


def look(pages, d="magazin.ro"):
    w = Web(pages)
    return D.examine(d, w, lambda s: None), w


@pytest.fixture
def db():
    return DB(":memory:")


def test_a_readable_shop_is_recognised_with_few_requests():
    x, w = look(site("magazin.ro"))
    assert x["status"] == D.READY and x["ean"] and x["currency"] == "RON" and x["rss"] and x["terms"].endswith("/termeni-si-conditii")
    assert x["hints"][:2] == ["second-hand", "resigilate"] and len(w.asked) <= 10 and w.asked[0].endswith("/robots.txt")


@pytest.mark.parametrize("says, want", [
    ("Este strict interzisă folosirea de roboți sau alte mijloace automate pentru extragerea datelor.", D.BAN),
    ("Nu este permisă colectarea automată a conținutului fără acordul scris al societății.", D.ASK),
    ("You may not use any robot, spider or other automated means to access the Site without prior written consent.", D.ASK),
    ("Der Einsatz von Robots oder automatisierten Verfahren zum Auslesen der Seite ist untersagt.", D.BAN),
    ("L'extraction automatisée des données du site est interdite sans autorisation écrite.", D.ASK),
    ("Facturile se emit prin sisteme automate imediat după confirmarea plății, conform legii.", "")])
def test_terms_are_read_in_the_language_of_the_site(says, want):
    assert D.judge_terms("Livrarea durează două zile. " + says + " Returul se face în 14 zile.")[0] == want


def test_forbidden_sites_are_never_read_further():
    x, w = look(site("magazin.ro", terms=OK_TERMS.replace("Comenzile", "Este interzisă folosirea de roboți pentru citirea site-ului. Comenzile", 1)))
    assert x["status"] == D.BAN and "roboți" in x["why"] and not any("sitemap" in u or "/p/" in u for u in w.asked)      # nu mai cerem nicio pagină după interdicție
    x, w = look(site("magazin.ro", robots="User-agent: *\nDisallow: /"))
    assert x["status"] == D.SHUT and len(w.asked) == 1
    x, w = look({**site("magazin.ro"), "https://magazin.ro/": (403, "nu")})
    assert x["status"] == D.SHUT and len(w.asked) == 2


def test_prices_decide_if_a_shop_is_worth_it():
    web, asked = Web(site("magazin.ro")), []
    def market(name, price, cur):
        asked.append((name, price, cur))
        return (20.0, 150.0) if len(asked) % 3 == 0 else (5.0, -40.0) if len(asked) % 3 == 1 else None
    x = D.examine("magazin.ro", web, lambda s: None, market)
    assert len(asked) == 12 and asked[0] == ("Telefon X 128GB", 999.0, "RON") and x["cmp"] == [8, 8, 4]
    row = {"kind": "second-hand", "country": "RO"}
    cheap, dear = D.rate(row, x), D.rate(row, {**x, "cmp": [10, 1, 0]})
    assert cheap == 100 and dear < 45                                         # mai scump decât OLX: nu se propune, oricât de frumos ar fi
    assert D.rate(row, {**x, "cmp": [2, 0, 0]}) >= 45                         # sub patru produse comparate nu dovedesc nimic


def test_known_bans_and_bad_names_are_not_candidates(db):
    for d in ("facebook.com", "www.vinted.ro", "m.olx.ro", "autovit.ro", "shop.emag.ro", "127.0.0.1", "localhost", "x"):
        assert not D.add(db, d), d
    assert D.add(db, "www.Magazin-Bun.ro") and not D.add(db, "magazin-bun.ro")
    assert [r[0] for r in db.c.execute("SELECT domain FROM source_finds")] == ["magazin-bun.ro"]


def test_shops_are_found_in_olx_titles(db):
    now = int(time.time())
    for k, t in enumerate(("iPhone 13 128GB - telefoanesh.ro", "iPhone 14 garanție telefoanesh.ro", "iPhone 12 scris o dată.ro", "Laptop Dell @contulmeu.ro", "Husa iPhone olx.ro", "Ceas unic-vandut.ro")):
        db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/a-IDa{k}.html", "title": t, "price": 900, "location": "", "state": "folosit"}, "t"), now=now)
    assert D.from_titles(db, now=now) == 1                                     # cel puțin două anunțuri; conturile și OLX nu sunt magazine
    r = db.c.execute("SELECT * FROM source_finds").fetchone()
    assert (r["domain"], r["kind"], r["topics"], r["origin"]) == ("telefoanesh.ro", "second-hand", "telefoane", "site scris în 2 anunțuri OLX")


def test_list_is_valid_and_has_no_closed_source(db):
    lines = [x.split("|") for x in D.LIST.read_text(encoding="utf-8").splitlines() if x and x[0] != "#"]
    assert len(lines) >= 60 and all(len(x) == 4 and x[1].isupper() and len(x[1]) == 2 and crawler.clean_domain(x[0]) == x[0] for x in lines)
    assert not [x[0] for x in lines if D.closed(x[0])] and len({x[0] for x in lines}) == len(lines)
    assert D.from_list(db) == len(lines) and D.from_list(db) == 0


def test_new_sites_first_then_the_old_ones_when_their_time_comes(db):
    now = int(time.time())
    D.add(db, "unu.ro", kind="second-hand", now=now)
    D.add(db, "doi.ro", now=now)
    web = Web({**site("unu.ro"), **site("doi.ro", **{"/": (200, HOME.replace("second hand și resigilate", "noi"))})})
    go = lambda t: D.step(db, 1, web, lambda s: None, t)
    assert go(now) == [("unu.ro", D.READY)] and go(now) == [("doi.ro", D.READY)] and go(now) == [] and go(now + 89 * D.DAY) == []
    assert go(now + 91 * D.DAY) == [("unu.ro", D.READY)]
    a, b = D.proposals(db)
    assert a["domain"] == "unu.ro" and a["score"] > b["score"]                 # second-hand înaintea unui magazin obișnuit
    D.decide(db, "unu.ro", False)
    assert [r["domain"] for r in D.proposals(db)] == ["doi.ro"] and go(now + 200 * D.DAY) == [("doi.ro", D.READY)]


def test_nothing_starts_without_a_yes(bot, monkeypatch):  # noqa: F811
    st, ads, sent = bot
    db = scanner.DBX
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    monkeypatch.setattr(scanner, "tp_client", lambda: None)
    monkeypatch.setattr(D, "from_list", lambda db: 0)
    D.add(db, "unu.ro", kind="second-hand", origin="site scris în 5 anunțuri OLX")
    web = Web(site("unu.ro"))
    real = D.step
    monkeypatch.setattr(D, "step", lambda db, n, market: real(db, n, web, lambda s: None, market=market))
    assert scanner.discover_step(st) == 1 and not st.get("sites")
    offer = [d for m, d in sent if m == "sendMessage" and "unu.ro" in str(d.get("text"))][-1]
    assert "fără interdicție" in offer["text"] and [b["callback_data"] for b in offer["reply_markup"]["inline_keyboard"][-1]] == ["sn|1|unu.ro", "sn|0|unu.ro"]
    n = len(sent)
    assert scanner.discover_step(st) == 0 and len(sent) == n                   # nu o propune de două ori
    scanner.handle_source(st, {"id": "1", "data": "sn|1|unu.ro", "message": {"message_id": 5, "chat": {"id": 1}}})
    assert "unu.ro" in st["sites"] and db.c.execute("SELECT decision FROM source_finds").fetchone()[0] == "da"
    scanner.handle_source(st, {"id": "2", "data": "sn|0|unu.ro", "message": {"message_id": 5, "chat": {"id": 1}}})
    assert db.c.execute("SELECT decision FROM source_finds").fetchone()[0] == "da"      # a doua apăsare nu mai schimbă nimic
    assert "se poate citi: 1" in scanner.new_sources_text(st)
