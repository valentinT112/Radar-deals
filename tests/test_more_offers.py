"""A doua privire, verificarea descrierii, produse noi din magazine sub prețul OLX, promoții, mașini OLX pe km."""
import json
import time

import pytest

import scanner
from radar import adcheck, twoperformant as tp
from tests.test_auto_sources import FakeTP, Resp
from tests.test_bot_pipeline import CFG, alerts, bot, market  # noqa: F401


@pytest.mark.parametrize("desc,hard", [
    ("Telefonul nu mai pornește, îl vând așa", "nu funcționează"), ("Se vinde pentru piese", "pentru piese"), ("Are display spart în colț", "ecran spart"),
    ("Blocat pe iCloud, restul perfect", "blocat"), ("Vând doar cutia", "nu e produsul întreg"), ("REPLICĂ de calitate", "copie"),
    ("Funcționează perfect, fără defecte, nu e blocat iCloud", ""), ("Nu are display spart, impecabil", ""), ("Liber de rețea, iCloud curat", "")])
def test_judge_hard(desc, hard):
    assert adcheck.judge(desc)[0] == hard


def test_judge_soft_keeps_context():
    hard, warn = adcheck.judge("BMW 320d, mici zgârieturi și bara față cu defecte. Turbina refăcută. Accept schimb.")
    assert not hard and len(warn) <= 2 and "bara fata cu defecte" in warn[0]
    assert adcheck.judge("Stare perfectă, fără defecte, fără probleme") == ("", [])


def page(desc, price=600, url="https://www.olx.ro/d/oferta/x-IDcheap1.html"):
    r = Resp(200, f'<html><script type="application/ld+json">{json.dumps({"@type": "Product", "description": desc, "offers": {"price": price, "priceCurrency": "RON"}})}</script></html>')
    r.url, r.text = url, r._b.decode()
    return r


@pytest.mark.parametrize("resp,n,has", [
    (page("Merge perfect"), 1, ""), (page("Nu mai pornește"), 0, ""), (page("Are o crăpătură mică lângă lovitură"), 1, "Din descriere"),
    (page("ok", 900), 0, ""), (page("ok", url="https://www.olx.ro/unelte/"), 0, "")])
def test_ad_is_opened_before_alert(bot, monkeypatch, resp, n, has):  # noqa: F811
    st, pg, sent = bot
    scanner.scan_once(CFG, st)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: resp)
    pg["ads"] = market([{"url": "https://www.olx.ro/d/oferta/x-IDcheap1.html", "title": "Bormasina Bosch GSR 18V-55 cu 2 acumulatori", "price": 600,
                         "location": "Pitesti", "promoted": False, "year": "", "km": ""}])
    scanner.scan_once(CFG, st)
    a = alerts(sent)
    assert len(a) == n and (not n or has in a[0]["text"])


def seed(db, title, prices, prefix="h", age_h=2):
    now = int(time.time())
    for i, p in enumerate(prices):
        db.c.execute("INSERT INTO listings(id,source,url,title,search,location,last_price,first_seen,last_seen) VALUES(?,?,?,?,?,?,?,?,?)",
                     (f"olx.ro:{prefix}{i}", "olx.ro", f"https://www.olx.ro/d/oferta/{prefix}-ID{prefix}{i}.html", title, "Scule Bosch", "Pitesti", p, now - 9 * 3600, now - age_h * 3600))


def test_second_look_finds_old_listing_once(bot):  # noqa: F811
    st, _, _ = bot
    db = scanner.DBX
    seed(db, "Fierastrau Makita DHS680 18V", [1000, 1010, 990, 1005, 995, 1020, 980, 1000, 1000, 1000])
    seed(db, "Fierastrau circular Makita DHS680 18V", [500], "ieftin")
    seed(db, "Fierastrau circular Makita DHS680 18V defect", [300], "stricat")
    seed(db, "Makita DHS680 18V", [400], "disparut", age_h=60)
    got = scanner.second_look(CFG, st)
    assert [g[3]["l"] for g in got] == ["olx.ro:ieftin0"] and "Anunț mai vechi" in got[0][2]
    assert scanner.second_look(CFG, st) == []
    st["settings"]["pauza"] = True
    assert scanner.second_look(CFG, st) == []


def test_shop_product_below_olx_price(bot):  # noqa: F811
    st, _, sent = bot
    seed(scanner.DBX, "Makita DHS680 18V nou sigilat", [1000, 1010, 990, 1005, 995, 1020, 980, 1000])
    state = {"programs": {"1": {"name": "Magazin", "unique": "u", "cur": "RON", "public": True}}}
    rows = [{"id": 1, "title": "Fierastrau Makita DHS680 18V", "price": "500", "url": "https://mag.ro/p1", "_prog": "1"},
            {"id": 2, "title": "Husa pentru Makita DHS680", "price": "160", "url": "https://mag.ro/p2", "_prog": "1"},
            {"id": 3, "title": "Makita DHS680 18V", "price": "980", "url": "https://mag.ro/p3", "_prog": "1"}]
    assert scanner.shop_resale(CFG, st, rows, state) == 1
    a = alerts(sent)
    assert len(a) == 1 and "https://mag.ro/p1" in a[0]["text"] and "Produs NOU" in a[0]["text"]
    assert scanner.shop_resale(CFG, st, rows, state) == 0


def test_promotions_once_only_current(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    d = scanner.today()

    class P(FakeTP):
        def get(self, url, params=None, headers=None, timeout=0):
            if "advertiser_promotions" not in url:
                return super().get(url, params, headers, timeout)
            mk = lambda i, **k: {"id": i, "name": f"Promo <{i}>", "promotion_start": "2026-01-01T00:00:00", "promotion_end": "2099-01-05", "landing_page_link": "https://mag1.ro/x", "program": {"id": 1}, **k}
            rows = [mk(1), mk(2, promotion_end="2020-01-01"), mk(3, promotion_start="2098-01-01"), mk(4, program={"id": 77})]
            return Resp(js={"advertiser_promotions": rows if params["page"] == 1 else []}, headers=self._h())
    cli = tp.Client("e", "bun", P(), pause=0)
    state = {"aff": "AFF", "programs": {"1": {"name": "M1", "unique": "u1", "public": True, "cur": "RON"}}}
    scanner.show_promotions(CFG, st, cli, state)
    scanner.show_promotions(CFG, st, cli, state)
    m = [x for _, x in sent if "Promoții active" in x.get("text", "")]
    assert len(m) == 1 and "Promo &lt;1&gt;" in m[0]["text"] and "05.01" in m[0]["text"] and m[0]["text"].count("•") == 1 and d
    assert len(st["promo_queue"]) == 1 and "aff_code=AFF" in st["promo_queue"][0]["u"]


def test_olx_cars_use_year_and_km(bot):  # noqa: F811
    st, pg, sent = bot
    cfg = {**CFG, "searches": [{"q": "volkswagen golf", "name": "OLX VW Golf", "group_by_year": True, "deal_pct": 20, "max_below": 50, "min_profit": 1500,
                                "min_roi": 15, "must": r"\bgolf\b", "cerere": "mare"}]}
    car = lambda i, p, km=200000, t="Vand Golf 7 stare buna": {"url": f"https://www.olx.ro/d/oferta/g-ID{i}.html", "title": t, "price": p, "location": "Pitesti",
                                                                "promoted": False, "year": "2014", "km": km, "fuel": "diesel", "hp": 110}
    base = [car(i, p) for i, p in enumerate([35000, 36000, 34500, 37000, 35500, 36500, 34000, 35000, 35200, 34800])]
    pg["ads"] = base
    scanner.scan_once(cfg, st)
    pg["ads"] = base + [car("bun", 22000), car("fals", 21000, t="Jetta 2014"), car("km", 21000, km=420000)]
    scanner.scan_once(cfg, st)
    a = alerts(sent)
    assert len(a) == 1 and "IDbun" in a[0]["text"]


def _prog(i, usage="yes", **k):
    return {"id": i, "name": f"m{i}.ro ", "status": "active", "products_count": 500, "default_sale_commission_rate": "5.0", "approved_commission_count_rate": "90",
            "auto_approve_affiliates": True, "category": {"name": "Automotive"}, "balance_indicator": "green",
            "advertiser_traffic_sources": [{"name": "Other socials", "usage": usage, "status": "active"}], **k}


def test_regula_other_socials_si_sugestii():
    from radar import twoperformant as tp
    assert tp.social_rule(_prog(1)) == "yes" and tp.social_rule({}) is None
    assert tp.may_post({"social": "yes", "tos": ""}) and not tp.may_post({"social": "maybe"}) and not tp.may_post({"social": "yes", "tos": "Telegram este interzis"})
    c = tp.Client("a", "b")
    c.pages = lambda *a, **k: [_prog(1), _prog(2, "maybe"), _prog(3, affrequest={"status": "accepted"}), _prog(4, category={"name": "Beauty"}),
                               _prog(5, balance_indicator="red"), _prog(6, auto_approve_affiliates=False),
                               _prog(7, category={"name": "Home & Garden"}, subcategory={"name": "Furniture"})]
    assert [x["name"] for x in c.suggestions()] == ["m1.ro", "m6.ro"]


def test_magazinele_de_profil_primesc_cota_mai_mare():
    from radar import twoperformant as tp
    q = tp.quotas([{"id": "a", "prog": "1"}, {"id": "b", "prog": "2"}], {"1": {"cat": "Electronics"}, "2": {"cat": "Books"}}, 40000)
    assert q == {"a": 30000, "b": 10000}


def test_calculatorul_nu_e_placa_si_false_excluse():
    from radar.identify import identify as I, match
    assert match(I("Desktop Ryzen 7 2700x"), I("Calculator Ryzen 7 5800x RTX 3070"))[0] == "different"
    assert not I("Desktop Ryzen 7").identifiable
    assert match(I("Placa video RTX 5070"), I("PC gaming RTX 5070 Ryzen 7 7800x3d"))[0] == "different"
    assert match(I("Placa video Asus RTX 3070"), I("Laptop Asus ROG RTX 3070"))[0] == "different"
    assert match(I("DJI Osmo Mobile 6"), I("DJI Osmo Pocket 6"))[0] == "different"
    assert I("Grip Sony VG-C3EM pentru A9").accessory
    ad = lambda t: {"title": t, "price": 500, "promoted": False}
    assert scanner.is_junk(ad("Casti Sony WH-1000XM5 nu sunt originale"), {}, {}) and not scanner.is_junk(ad("Casti Sony WH-1000XM5 originale"), {}, {})


def test_configul_are_filtre_valide():
    import re, yaml
    c = yaml.safe_load(open("config.yaml"))
    for x in c["autopilot"]:
        if x.get("must"):
            assert re.search(x["must"], (x.get("name") or x["q"]).lower().replace("olx ", "").replace("autovit ", "")), x["must"]


def test_raspuns_gol_de_la_2performant_nu_strica_nimic():
    from radar import twoperformant as tp
    c = tp.Client("a", "b")
    seq = iter([None, {"programs": [_prog(1)]}, {"programs": []}, []])
    c.get = lambda *a, **k: next(seq)
    assert [x["id"] for x in c.pages("/x", "programs")] == [1]
