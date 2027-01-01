"""Cumperi în altă țară, vinzi aici: fluxuri, costuri, clase și comanda /aduc. Titluri și prețuri inventate."""
import time

import pytest

import scanner
from radar import arbitrage as A, landed, public_feeds
from tests.test_bot_pipeline import bot  # noqa: F401

R = {"RON": 1.0, "EUR": 5.0, "GBP": 6.0, "PLN": 1.2, "USD": 4.5}
CFG = {"scor": {"versiune": 2, "praguri": {"scor_min": 55, "incredere_min": 0.5, "roi_min": 25, "profit_net_min": 100}}, "profit": {"rezerva_risc_pct": 0.05, "reducere_preturi_cerute": 0.10}, "defaults": {"europa": True}}


def ads(title, prices, state="nou"):
    return [{"url": f"https://olx.ro/{i}", "title": title, "price": p, "source": "olx.ro", "state": state} for i, p in enumerate(prices)]


def deal(title="Sony WH-1000XM6 Kopfhörer", price="200€", merchant="Amazon", market=range(1900, 2020, 10), land="DE"):
    it = {"title": title, "link": "https://www.mydealz.de/deals/x-1", "merchant": merchant, "price": price}
    return it, A.evaluate(it, land, lambda idt: ads("Sony WH-1000XM6", market), CFG, R)


@pytest.mark.parametrize("text,want", [("1.299,90€", (1299.9, "EUR")), ("£249.99", (249.99, "GBP")), ("3 499 zł", (3499.0, "PLN")), ("1.299 €", (1299.0, "EUR")), ("€1.699", (1699.0, "EUR")), ("1,299.00 £", (1299.0, "GBP")), ("12,5 €", (12.5, "EUR")), ("gratis", (None, "EUR")), ("", (None, "EUR"))])
def test_prices_in_every_format(text, want):
    assert A.money(text) == want


def test_vote_temperature_is_not_part_of_the_name():
    assert A.clean("594° - Smartphone Samsung Galaxy S26 Ultra") == "Smartphone Samsung Galaxy S26 Ultra" and A.clean("-12° - [Amazon] (Prime) Bosch GSR 18V-55") == "Bosch GSR 18V-55"


def test_full_cost_is_used_and_a_good_deal_passes():
    it, (lst, an, cost) = deal()
    # 200 € = 1000 lei; 1,5% schimb = 15; TVA 19→21 = 16,81; fără transport (Amazon peste 49 €); 3% retur = 30
    assert cost.total == pytest.approx(1061.81, abs=0.02) and lst.price == cost.total
    d = A.judge(it, an, cost, CFG)
    t = A.text(it, an, d, cost, lambda n: f"{n:.0f}")
    assert d.grade == "B" and an.profit.profit_net > 400
    for part in ("Cumperi de la Amazon", "ajunge la tine cu 1062 lei", "Revânzare prudentă", "Profit net", "ROI", "scor", "Încredere", "De ce:", "Riscuri:", "https://www.mydealz.de", "Preț acolo: 1000 lei"):
        assert part in t


def test_shop_that_may_not_deliver_here_is_only_to_check():
    it, (_, an, cost) = deal(merchant="MediaMarkt")
    d = A.judge(it, an, cost, CFG)
    assert d.grade == "C" and "livrează în România" in d.need[0] and any(w.startswith("transport") for w, *_ in cost.lines)


def test_not_profitable_here_is_rejected():
    it, (_, an, cost) = deal(price="389€")
    assert A.judge(it, an, cost, CFG).grade == "REJECT"


@pytest.mark.parametrize("title,price", [("Apple iPhone 17 Pro 256GB mit Vertrag 29,99€ mtl.", "29,99€"), ("iPhone 17 Hülle", "25€"), ("Sony WH-1000XM6", "9€"), ("Nutella 1kg", "24€")])
def test_contracts_accessories_and_small_things_are_skipped(title, price):
    assert deal(title, price)[1] is None


def test_second_hand_offers_abroad_are_not_compared_as_new():
    _, (lst, an, _) = deal("Sony WH-1000XM6 refurbished")
    assert (lst.extra or {}).get("state") == "resigilat" and an.estimate.used == 0        # aici sunt doar anunțuri „nou”


def test_quiet_feeds_are_compared_but_not_listed():
    st = {"items": [{"title": "X", "link": "https://a", "price": "1€", "src": "pepper_pl", "ts": 1}]}
    assert public_feeds.digest(st) == "" and {f["land"] for f in public_feeds.FEEDS if f.get("land")} == {"DE", "FR", "AT", "PL", "ES", "NL"}


def test_queue_evaluates_each_offer_once(bot, monkeypatch):
    st, page, sent = bot
    monkeypatch.setattr(scanner, "currency_rates", lambda st: R)
    monkeypatch.setattr(scanner.DBX, "similar", lambda idt, *a, **k: ads("Sony WH-1000XM6", range(1900, 2020, 10)))
    st["rss"] = {"eu": [{"title": "300° - Sony WH-1000XM6", "link": "https://www.mydealz.de/deals/sony-1", "price": "200€", "merchant": "Amazon", "src": "mydealz", "ts": int(time.time())},
                           {"title": "Sony WH-1000XM6", "link": "https://www.fly4free.com/x", "price": "", "merchant": "", "src": "fly4free", "ts": int(time.time())}]}
    q = scanner.europe_queue(CFG, st)
    assert len(q) == 1 and q[0][1] == "Europa" and q[0][3]["g"] == "B" and "🇩🇪" in q[0][2]
    assert scanner.europe_queue(CFG, st) == []
    assert scanner.DBX.c.execute("SELECT search, grade FROM deal_analyses").fetchone()[:] == ("Europa", "B")


def test_bring_command(bot, monkeypatch):
    st, page, sent = bot
    monkeypatch.setattr(scanner, "currency_rates", lambda st: R)
    monkeypatch.setattr(scanner, "model_comparables", lambda *a: [])
    monkeypatch.setattr(scanner.DBX, "similar", lambda idt, *a, **k: ads("iPhone 14 128GB", range(1700, 1820, 10), "folosit"))
    t = scanner.bring_cmd(st, CFG, "200 eur germania particular iphone 14 128gb folosit".split())
    assert "ajunge la tine cu" in t and "Profit net" in t and "protejează" in t and "contabil" in t
    assert "RAR" in scanner.bring_cmd(st, CFG, "8000 eur germania masina".split())
    assert "comisionul casei (18%)" in scanner.bring_cmd(st, CFG, "100 eur olanda licitatie 18 generator honda".split())
    for bad in ([], ["abc"], ["300"], ["300", "eur"], ["300", "xyz", "germania"], ["300", "eur", "narnia"]):
        assert "Scrie așa" in scanner.bring_cmd(st, CFG, bad)
    monkeypatch.setattr(scanner.DBX, "similar", lambda idt, *a, **k: [])
    assert "Nu am destule anunțuri" in scanner.bring_cmd(st, CFG, "200 eur germania iphone 14 128gb".split())


def test_feeds_keep_every_priced_offer_for_comparison_but_list_only_known_shops():
    xml = lambda name, price: f'<item><title>{name}</title><link>https://x/{name}</link><pepper:merchant name="{name}" price="{price}"/></item>'
    st = {}
    public_feeds.collect(st, lambda u: xml("Amazon", "50€") + xml("AliExpress", "60€") + xml("Fără", "") if "mydealz" in u else xml("Amazon.pl", "99zł") if "pepper.pl" in u else "", lambda u: True, scanner.Health({}), log=lambda *a: None)
    assert [i["merchant"] for i in st["eu"]] == ["Amazon", "AliExpress", "Amazon.pl"] and [i["merchant"] for i in st["items"]] == ["Amazon"]
