"""Teste locale pentru PoC (rulează cu: python -m pytest poc/marketplace_discovery). Nu fac cereri în rețea."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapters import page_type, price_from_text  # noqa: E402
from arbitrage import evaluate  # noqa: E402
from cache import Cache  # noqa: E402
from matching import INSUFFICIENT, MATCH, NO_MATCH, PROBABLE, classify  # noqa: E402
from queries import generate  # noqa: E402

S25 = {"id": "s25u", "title": "Samsung Galaxy S25 Ultra 256GB", "mpn": "SM-S938B", "synonyms": ["s25 ultra 256"]}
FX = {"RON": 1.0, "EUR": 5.0, "USD": 4.3}


def test_queries_distinct_per_marketplace():
    olx = generate(S25, "olx.ro", "native")
    lbc = generate(S25, "leboncoin.fr", "index_only")
    ebay = generate(S25, "ebay", "official_api")
    assert [q["kind"] for q in olx] == ["model", "sinonim"]
    assert lbc[0]["q"].startswith("site:leboncoin.fr") and "256 Go" in lbc[0]["q"] and "-coque" in lbc[0]["q"]
    assert {"q": "SM-S938B", "kind": "mpn"} in ebay
    assert len({q["q"] for q in olx}) == len(olx)


def test_four_levels():
    assert classify(S25, {"title": "Samsung Galaxy S25 Ultra 256GB Titanium Black"})[0] == MATCH
    assert classify(S25, {"title": "Samsung Galaxy S25 Ultra impecabil"})[0] == PROBABLE      # fără capacitate
    assert classify(S25, {"title": "Samsung Galaxy S25 Ultra 512GB"})[0] == NO_MATCH
    assert classify(S25, {"title": "Samsung Galaxy S25 Plus 256GB"})[0] == NO_MATCH
    assert classify(S25, {"title": "Husa Samsung S25 Ultra"})[0] == NO_MATCH
    assert classify(S25, {"title": "Samsung S25 Ultra 256GB display spart"})[0] == NO_MATCH
    assert classify(S25, {"title": "Telefon in stare buna"})[0] == INSUFFICIENT


def test_snippet_prices():
    assert price_from_text("Samsung S25 Ultra 3 500 RON Telefon validat") == (3500.0, "RON")
    assert price_from_text("de segunda mano por 795 EUR en Granada") == (795.0, "EUR")
    assert price_from_text("Item price US $648.95") == (648.95, "USD")
    assert price_from_text("4.299,99 Lei") == (4299.99, "RON")


def test_page_type():
    assert page_type("kleinanzeigen.de", "https://www.kleinanzeigen.de/s-anzeige/x/3370189405-173-1758") == "anunt"
    assert page_type("kleinanzeigen.de", "https://www.kleinanzeigen.de/s-s25-ultra/k0") == "lista"
    assert page_type("vinted.ro", "https://www.vinted.ro/catalog/3661-telephones") == "lista"


def test_cache_dedup(tmp_path):
    c = Cache(str(tmp_path / "c.db"))
    assert c.get_search("olx.ro", "S25  Ultra", 24) is None
    c.put_search("olx.ro", "s25 ultra", [{"x": 1}])
    assert c.get_search("olx.ro", "S25 ULTRA", 24) == [{"x": 1}]        # aceeași căutare, altă scriere
    it = {"source": "olx.ro", "listing_id": "A1", "url": "u", "title": "S25 Ultra", "price": 3000}
    assert c.upsert_listing(dict(it)) is True
    assert c.upsert_listing(dict(it)) is False


def test_arbitrage_uses_other_markets_and_costs():
    mk = lambda s, p, cur="RON": {"source": s, "url": f"{s}{p}", "price": p, "currency": cur,  # noqa: E731
                                  "condition_group": "folosit", "verified": True,
                                  "country": "RO" if s == "olx.ro" else "DE"}
    items = [mk("kleinanzeigen.de", 500, "EUR")] + [mk("olx.ro", p) for p in (3400, 3500, 3600, 3500)]
    best = evaluate(items, FX)[0]
    assert best["source"] == "kleinanzeigen.de" and best["comparables_from"] == "alte marketplace-uri"
    assert best["buy_ron"] == 2500 and best["median_ron"] == 3500
    # 3500*0.9 - 2500 - transport UE 125 - recondiționare 75 = 450
    assert best["net_profit_ron"] == 450 and best["confidence"] <= 0.85
