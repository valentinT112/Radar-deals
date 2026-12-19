import json

import scanner
from radar import eu_auctions as reu
from radar.db import DB

NOW = 1_800_000_000


def page(lots):
    nd = {"props": {"pageProps": {"lotsData": {"results": lots, "totalSize": len(lots)}}}}
    return f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(nd)}</script>'


def lot(i, title, eur, hours, status="BIDDING_OPEN"):
    return {"id": f"L{i}", "displayId": f"A1-{i}", "title": title, "currentBidAmount": {"cents": int(eur * 100), "currency": "EUR"},
            "bidsCount": 3, "endDate": NOW + int(hours * 3600), "biddingStatus": status, "urlSlug": f"lot-{i}",
            "location": {"city": "Gent", "countryCode": "be"}, "auctionId": "a1"}


def lot_page(countries):
    return f'<script id="__NEXT_DATA__">{json.dumps({"props": {"pageProps": {"auction": {"deliveryCountries": countries}}}})}</script>'


def test_parse_category_and_filters():
    lots = reu.parse_category(reu.next_data(page([lot(1, "Bosch GSR 18V (5x)", 100, 5), lot(2, "x", 10, 5, "BIDDING_CLOSED")])))
    assert len(lots) == 1 and lots[0]["bid_eur"] == 100 and lots[0]["qty"] == 5 and lots[0]["country"] == "BE"
    assert lots[0]["url"] == "https://www.vavato.com/en/l/lot-1"
    assert reu.parse_category({}) == [] and reu.next_data("fără date") is None


def test_quantity_parsing():
    assert reu.quantity("Smart Robot cleaner (100x)") == 100
    assert reu.quantity("Makita drill 3 pcs") == 3
    assert reu.quantity("Makita DHP 18V") == 1


def test_landed_cost_and_inverse():
    s = reu.settings({})
    c = reu.landed_cost_eur(100, s)
    assert c == round(100 * 1.18 * 1.21 + 80, 2)
    assert abs(reu.max_bid_eur(c, s) - 100) <= 1


def test_ending_soon_window():
    ls = reu.parse_category(reu.next_data(page([lot(1, "a", 1, 2), lot(2, "b", 1, 50), lot(3, "c", 1, -1)])))
    assert [l["id"] for l in reu.ending_soon(ls, 30, NOW)] == ["L1"]


def test_lot_delivery():
    assert reu.parse_lot_delivery(reu.next_data(lot_page(["ro", "be"])))["delivery"] == ["BE", "RO"]
    assert reu.parse_lot_delivery(reu.next_data(lot_page([])))["pickup_only"]


def _run(monkeypatch, tmp_path, countries):
    sent = []
    market = [{"url": f"https://www.olx.ro/d/oferta/m-ID{i}.html", "title": "Bormasina Bosch GSR 18V-55", "price": p,
               "location": "X", "promoted": False, "year": "", "km": ""} for i, p in enumerate(range(1400, 1700, 20))]
    monkeypatch.setattr(scanner, "TOKEN", "t")
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "e.db"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "tg", lambda m, **d: sent.append((m, d)) or {"ok": True})

    def fetch(u):
        if "/en/c/" in u:
            return page([lot(1, "Bosch GSR 18V-55 bormasina", 60, 5)])
        if "/en/l/" in u:
            return lot_page(countries)
        return ""
    monkeypatch.setattr(scanner, "fetch", fetch)
    monkeypatch.setattr(scanner, "get_listings", lambda h, u, e: [dict(a) for a in market])
    cfg = {"defaults": {"eur_to_lei": 5, "exclude": []}, "scor": {"praguri": {"scor_min": 40, "incredere_min": 0.4}},
           "licitatii_ue": {"categorii": [{"nume": "Scule", "slug": "tools/x"}]}}
    st = {"settings": {}, "owner": "1"}
    n = scanner.scan_eu_auctions(cfg, st, now=NOW)
    return n, sent, st, cfg


def test_scan_eu_alerts_only_with_ro_delivery(monkeypatch, tmp_path):
    n, sent, st, cfg = _run(monkeypatch, tmp_path, ["RO"])
    msgs = [d for m, d in sent if m == "sendMessage"]
    assert n == 1 and "LICITAȚIE UE" in msgs[0]["text"] and "Ofertă maximă recomandată" in msgs[0]["text"]
    assert scanner.scan_eu_auctions(cfg, st, now=NOW + 60) == 0          # intervalul nu a trecut
    assert scanner.scan_eu_auctions(cfg, st, now=NOW + 3 * 3600) == 0    # același lot nu se trimite de două ori


def test_scan_eu_skips_pickup_only(monkeypatch, tmp_path):
    n, sent, _, _ = _run(monkeypatch, tmp_path, [])
    assert n == 0 and not [d for m, d in sent if m == "sendMessage"]


def test_market_query_uses_brand_and_model():
    assert reu.market_query("Milwaukee M18 FSAG125X 125mm Angle grinder") == "milwaukee m18 fsag125x"
    assert reu.market_query("Makita 18V 5Ah bl1850b Battery RC") == "makita bl1850b"
    assert reu.market_query("3-piece pulley puller") is None          # fără marcă
    assert reu.market_query("Hyundai 1500W 185mm Circular Saw") is None  # fără cod de model
