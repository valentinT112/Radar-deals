"""Contractul surselor: fiecare cititor întoarce aceeași formă curată, iar pe o pagină goală, ruptă sau schimbată întoarce nimic, nu prostii.

Paginile sunt inventate, pe structura celor reale. Când o sursă își schimbă pagina, botul vede „zero anunțuri” (`Health.blind`) și anunță."""
import json
import re

import pytest

import scanner
from radar import adcheck, anabi, carcheck, crawler, dealster, eu_auctions, executari, newsletter, public_feeds, scade, unpir
from radar.sources import Health
from tests import test_anabi, test_auto_sources, test_dealster, test_eu_auctions, test_executari, test_newsletter, test_scade, test_unpir

OLX = "".join(f'<div data-cy="l-card"><a href="/d/oferta/telefon-{i}-ID{i}abc.html"><h4>iPhone 13 128GB nr {i}</h4></a><p>1 {i}50 lei</p><p>Pitesti - Azi la 10:0{i}</p></div>' for i in range(3))
AUTOVIT = '<script id="__NEXT_DATA__">' + json.dumps({"props": {"pageProps": {"urqlState": {"1": {"data": json.dumps({"advertSearch": {"edges": [
    {"node": {"url": f"https://www.autovit.ro/autoturisme/anunt/dacia-duster-ID{i}.html", "title": "Dacia Duster", "price": {"amount": {"units": 9000 + i, "currencyCode": "EUR"}}, "location": {"city": {"name": "Pitești"}},
              "parameters": [{"key": "make", "value": "dacia"}, {"key": "model", "value": "duster"}, {"key": "year", "value": "2018"}, {"key": "mileage", "value": "120000"}]}} for i in range(2)]}})}}}}}) + "</script>"
GOOD = {   # sursă: (cititor, pagină bună, câte anunțuri, câmpul titlului, câmpul adresei, câmpul prețului)
    "olx": (lambda h: scanner.get_listings(h, "https://www.olx.ro/oferte/q-iphone-13/", 5.1), OLX, 3, "title", "url", "price"),
    "autovit": (lambda h: scanner.get_listings(h, "https://www.autovit.ro/autoturisme/dacia", 5.1), AUTOVIT, 2, "title", "url", "price"),
    "unpir": (lambda h: unpir.items(h, "auto/autoturisme"), test_unpir.card(1, "Autoturism Dacia Duster, an 2011", "14,890.00"), 1, "title", "url", "price"),
    "anabi": (anabi.items, test_anabi.card(1, "AUDI A6", "6,213.00"), 1, "title", "url", "price"),
    "licitații UE": (lambda h: eu_auctions.parse_category(eu_auctions.next_data(h) or {}), test_eu_auctions.page([test_eu_auctions.lot(1, "Bosch GSR 18V", 100, 5)]), 1, "title", "url", "bid_eur"),
    "dealster": (dealster.items, test_dealster.rss((1, "Drujba Stihl MS 261", "Scule", 0)), 1, "title", "url", None),
    "scade": (scade.items, test_scade.art(5, "2.150"), 1, "title", "url", "price"),
    "feed UE": (public_feeds.parse, test_auto_sources.item("Căști Sony", "https://m/1", '<pepper:merchant name="Amazon" price="49,99€"/>'), 1, "title", "link", "price"),
    "newsletter": (newsletter.products, test_newsletter.HTML, None, "name", None, "new"),
}
CHANGED = ["", "<html></html>", "<html><body><div class='alt-aspect'><p>Pagină nouă</p></div></body></html>", "<html><title>Just a moment...</title></html>", '<script id="__NEXT_DATA__">{"props":', "\x00\xff" * 50]
PRIVATE = re.compile(r"\b07\d{8}\b|\+40\d{9}|@[a-z]+\.(ro|com)")


@pytest.mark.parametrize("name", GOOD)
def test_every_source_gives_the_same_clean_shape(name):
    read, html, n, title, url, price = GOOD[name]
    rows = read(html)
    assert rows and (n is None or len(rows) == n)
    assert len({r[url or title] for r in rows}) == len(rows)                 # niciun dublu
    for r in rows:
        assert isinstance(r[title], str) and len(r[title]) >= 3 and "<" not in r[title]
        assert not url or r[url].startswith("https://") and " " not in r[url]
        if price:
            assert r[price] and (isinstance(r[price], str) or 0 < r[price] < 10_000_000)
        assert not PRIVATE.search(json.dumps(r, ensure_ascii=False, default=str))


@pytest.mark.parametrize("name", GOOD)
@pytest.mark.parametrize("html", CHANGED)
def test_a_changed_page_gives_nothing_and_does_not_crash(name, html):
    assert not GOOD[name][0](html)


@pytest.mark.parametrize("html", CHANGED)
def test_detail_pages_survive_changes(html):
    assert not adcheck.parse_detail(html).get("price") and not (carcheck.parse_autovit(html) or {}).get("price")
    assert anabi.detail(html)["year"] is None and crawler.product(html) is None and dealster.page(html) is None


def test_bailiff_register_item_keeps_no_names():
    i = executari.item(test_executari.raw("a", desc="Casa de locuit P+1, proprietatea lui Popescu Ion, CNP 1, tel 0722000000"))
    assert not PRIVATE.search(executari.line(i, str)) and "Popescu" not in executari.line(i, str)


def test_a_source_that_answers_but_shows_nothing_is_noticed():
    st = {}
    h = Health(st)
    for _ in range(7):
        h.success("olx", 0)
    assert not h.blind("olx")
    h.success("olx", 0)
    assert h.blind("olx")
    h.success("olx", 12)
    assert not h.blind("olx")
