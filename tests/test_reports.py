"""Rapoarte și oportunități: doar din date măsurate, cu dovezi; nimic inventat când datele lipsesc. Plus produsele salvate și vânzătorii marcați."""
import datetime
import time

import pytest

import scanner
from radar import details, identify as ident, opportunity as O, reports
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

NOW = 1_798_761_600                               # 1 ianuarie 2027
D = 86400
F = lambda n: f"{n:,.0f}".replace(",", ".")
IDT = ident.identify("iPhone 13 128GB")


def prices(db, fp, meds, state="folosit", n=12):
    for i, m in enumerate(meds):
        db.c.execute("INSERT INTO product_prices VALUES(?,?,?,?,?,?,?)", (fp, int(NOW // D) - len(meds) + 1 + i, state, n, round(m * 0.9), m, round(m * 1.1)))
    db.c.execute("INSERT OR REPLACE INTO products VALUES(?,?,?,?,?,?,?)", (fp, "apple", "apple iphone13", "iPhone 13", 1, 1, n))


def analysis(db, lid, fp="apple 13 128gb", grade="B", price=1000, net=250, ts=NOW - D, alerted=1, search="Telefoane", title="iPhone 13 128GB"):
    db.c.execute("INSERT OR IGNORE INTO listings(id, source, url, title, last_price, first_seen, last_seen) VALUES(?,?,?,?,?,?,?)", (lid, "olx.ro", f"https://u/{lid}", title, price, ts, ts))
    db.c.execute("INSERT INTO deal_analyses(listing_id, ts, search, price, conservative, profit_net, roi, grade, passed, alerted, fp) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (lid, ts, search, price, 1400, net, 25, grade, 1, alerted, fp))


def test_nothing_is_claimed_without_data(bot):
    db = scanner.DBX
    assert O.frequent(db, now=NOW) == O.fast(db, now=NOW) == O.regional(db, now=NOW) == O.moving(db, now=NOW) == O.categories(db, now=NOW) == []
    assert "nu am destule date" in O.text([], F) and "nu am destule date" in reports.under(db, F)
    assert "Nicio alertă" in reports.weekly(db, {}, F, now=NOW) and "Nu am notat încă" in reports.evolution(db, IDT, F, now=NOW)
    assert "Scrie produsul întreg" in reports.evolution(db, ident.identify("telefon"), F)


def test_frequent_underpriced_products(bot):
    db = scanner.DBX
    for i in range(4):
        analysis(db, f"a{i}", net=200 + 20 * i)
    analysis(db, "b", fp="alt produs")                                     # o singură apariție nu e un tipar
    for i, alive in enumerate((0, 0, 1)):
        db.c.execute("INSERT INTO alert_checks VALUES(?,?,?,?)", (f"a{i}", 24, alive, NOW))
    x, = O.frequent(db, now=NOW)
    assert x["n"] == 4 and x["profit"] == 230 and "2 din 3 verificate au dispărut" in x["evidence"] and x["title"] == "iPhone 13 128 GB"


def test_fast_sellers_need_their_own_measurements(bot):
    db = scanner.DBX
    db.c.execute("INSERT INTO product_prices VALUES('apple 13 128gb', ?, 'folosit', 12, 1200, 1500, 1700)", (int(NOW // D),))
    for i in range(7):
        db.c.execute("INSERT INTO survey VALUES(?,?,?,?,?,?,?,?,?)", (f"s{i}", "apple 13 128gb", "apple", "telefoane", 1400, 1500, NOW - 5 * D, NOW, 1))
    assert O.fast(db, now=NOW) == []                                       # 7 verificări nu ajung
    for i in range(7, 10):
        db.c.execute("INSERT INTO survey VALUES(?,?,?,?,?,?,?,?,?)", (f"s{i}", "apple 13 128gb", "apple", "telefoane", 1400, 1500, NOW - 5 * D, NOW, 0))
    x, = O.fast(db, now=NOW)
    assert x["capital"] == pytest.approx(1080) and x["profit"] == pytest.approx(1350 * 0.92 - 1080 - 35)      # cumperi cu 10% sub sfertul ieftin
    assert "din 10 anunțuri urmărite" in x["evidence"]


def test_fast_sellers_without_margin_are_not_an_opportunity(bot):
    db = scanner.DBX
    db.c.execute("INSERT INTO product_prices VALUES('x', ?, 'folosit', 12, 1480, 1500, 1600)", (int(NOW // D),))
    for i in range(10):
        db.c.execute("INSERT INTO survey VALUES(?,?,?,?,?,?,?,?,?)", (f"s{i}", "x", "apple", "telefoane", 1400, 1500, NOW - 5 * D, NOW, 1))
    assert O.fast(db, now=NOW) == []


def test_regions(bot):
    db = scanner.DBX
    def ad(i, price, city):
        db.c.execute("INSERT INTO listings(id, source, url, title, last_price, location, condition, first_seen, last_seen) VALUES(?,?,?,?,?,?,?,?,?)", (f"r{i}", "olx.ro", f"u{i}", "iPhone 13 128GB", price, city, "folosit", NOW, NOW))
    for i in range(6):
        ad(i, 1000 + i, "Cluj-Napoca")
    for i in range(6, 18):
        ad(i, 1400 + i, "Bucuresti - Sectorul 3" if i % 2 else "Iasi")
    x, = O.regional(db, now=NOW)
    assert "din Cluj" in x["title"] and "6 anunțuri" in x["evidence"] and x["effort"] == "mediu" and x["profit"] > 80
    assert O.region("Bucuresti, Sectorul 6") == "București și Ilfov" and O.region("Sat necunoscut") == ""
    assert O.regions(db, now=NOW) == [x]                                    # păstrate o jumătate de zi: recitirea durează ~25 s pe baza reală
    db.c.execute("DELETE FROM listings")
    assert O.regions(db, now=NOW + 3600) == [x] and O.regions(db, now=NOW + 15 * 3600) == []


def test_price_moves_need_several_days(bot):
    db = scanner.DBX
    prices(db, "a b", [1000, 1000, 1010, 1050, 1080, 1100, 1120, 1150, 1180], n=60)
    prices(db, "e f", [1000, 1000, 1010, 1050, 1080, 1100, 1120, 1150, 1180], n=6)   # aceeași mișcare pe 6 anunțuri încape în împrăștierea prețurilor
    prices(db, "lenovo 3 laptop", [1000, 1000, 1010, 1050, 1080, 1100, 1120, 1150, 1180], n=60)   # laptopurile diferă prin configurație, nu prin dată
    prices(db, "c d", [1000, 1200])                                        # două zile nu sunt o tendință
    x, = O.moving(db, now=NOW)
    assert x["kind"] == "preț în creștere" and "1.000 → 1.150 lei" in x["evidence"] and ".0 " not in x["evidence"] and "9 zile" not in x["evidence"]


def test_season_is_called_a_hypothesis():
    x = O.season(datetime.datetime(2027, 1, 15).timestamp())
    assert x and all("ipoteză" in i["evidence"] for i in x) and "bicicletele" in x[0]["title"].lower()


def test_report_mixes_kinds_and_has_every_part(bot):
    db = scanner.DBX
    for i in range(4):
        analysis(db, f"a{i}")
    t = O.text(O.report(db, now=NOW), F)
    for part in ("Dovezi:", "câștig posibil", "capital", "randament", "dificultate", "🛒", "🏷", "⚠️", "👉"):
        assert part in t


def test_regional_gap_says_where_to_buy_where_to_sell_and_gives_the_links(bot):
    db = scanner.DBX
    def ad(i, price, city):
        db.c.execute("INSERT INTO listings(id, source, url, title, last_price, location, condition, first_seen, last_seen) VALUES(?,?,?,?,?,?,?,?,?)", (f"z{i}", "olx.ro", f"https://u/{i}", "iPhone 13 128GB", price, city, "folosit", NOW - D, NOW - 3600))
    for i in range(6):
        ad(i, 1000 + i, "Cluj-Napoca")
    for i in range(6, 18):
        ad(i, (1500 if i % 2 else 1400) + i, "Bucuresti - Sectorul 3" if i % 2 else "Iasi")
    x, = O.regional(db, now=NOW)
    assert x["buy"].startswith("OLX Cluj, ~") and "km de tine" in x["buy"] and x["sell"].startswith("OLX București și Ilfov, unde se cere 1.5")
    assert x["links"] == ["https://u/0", "https://u/1", "https://u/2"] and x["roi"] == round(100 * x["profit"] / x["capital"])


def test_repairs_say_how_much_room_is_left_not_a_profit(bot):
    db, day = scanner.DBX, int(NOW // D)
    prices(db, "apple 13 128gb", [1200], n=20)
    for i, (t, p) in enumerate((("iPhone 13 128GB ecran spart", 400), ("iPhone 13 128GB defect, nu porneste", 300), ("iPhone 13 128GB pentru piese", 350), ("iPhone 13 128GB", 1100), ("iPhone 13 128GB display spart", 1000))):
        db.c.execute("INSERT INTO listings(id, source, url, title, last_price, location, condition, first_seen, last_seen) VALUES(?,?,?,?,?,?,?,?,?)", (f"q{i}", "olx.ro", f"https://u/q{i}", t, p, "Iasi", "folosit", NOW - D, NOW - 3600))
    x, = O.broken(db, now=NOW)
    assert x["capital"] == 350 and x["n"] == 3 and x["profit"] is None and x["links"][0] == "https://u/q1"      # cel de 1.000 de lei nu lasă loc de reparație
    assert f"{(0.855 * 1200 - 350) * 0.6:.0f} lei" in x["advice"] and "3 defecte" in x["evidence"]


def test_evolution_has_a_small_chart(bot):
    prices(scanner.DBX, IDT.fingerprint, [1500, 1480, 1450, 1400, 1380, 1350, 1330, 1300])
    t = reports.evolution(scanner.DBX, IDT, F, now=NOW)
    assert "█" in t and "▁" in t and "1.500 → 1.300 lei" in t and "nu vânzări" in t
    assert reports.spark([5, 5, 5]) == "▄▄▄"


def test_weekly_report(bot):
    db = scanner.DBX
    for i in range(4):
        analysis(db, f"a{i}", grade="A" if i == 0 else "B")
        db.feedback(None, f"a{i}", "good" if i < 3 else "false", now=NOW)
    st = {"lat": [[NOW - 100, 12], [NOW - 100, 20], [NOW - 30 * D, 900]], "jurnal": [{"ce": "x", "cumparat": 100, "t_cumparat": NOW - 5 * D, "vandut": 150, "t_vandut": NOW - D}]}
    t = reports.weekly(db, st, F, now=NOW)
    for part in ("4 alerte: 1 clasa A, 3 clasa B", "precizie 75%", "16 minute", "Câștig net realizat până acum: 50 lei", "Oportunități"):
        assert part in t


def test_weekly_goes_out_once_on_sunday_evening(bot, monkeypatch):
    st, page, sent = bot
    monkeypatch.setattr(scanner, "ro_hour", lambda: 19)
    monkeypatch.setattr(scanner, "today", lambda: "2027-01-03")            # duminică
    for _ in range(2):
        scanner.maybe_send_digest(st, CFG)
    assert sum("Raportul săptămânii" in d.get("text", "") for m, d in sent) == 1
    monkeypatch.setattr(scanner, "today", lambda: "2027-01-04")
    scanner.maybe_send_digest(st, CFG)
    assert sum("Raportul săptămânii" in d.get("text", "") for m, d in sent) == 1


# ---------- produse salvate ----------
def test_saved_item_price_drop_and_disappearance(bot, monkeypatch):
    st, page, sent = bot
    url = "https://www.olx.ro/d/oferta/iphone-IDabc1.html"
    html = {"p": 900, "code": 200}

    class R:
        status_code, text = 200, ""

    def get(u, **k):
        r = R()
        r.url = u
        r.status_code = html["code"]
        r.text = f'<script type="application/ld+json">{{"@type":"Product","name":"iPhone","description":"x","offers":{{"price":{html["p"]},"priceCurrency":"RON"}}}}</script>'
        return r
    monkeypatch.setattr(scanner.requests, "get", get)
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    st["watchlist"] = [{"t": "iPhone 13", "p": 1000, "r": 1300, "u": url}, {"t": "de pe alt site", "p": 5, "u": "https://alt.ro/x"}]
    assert scanner.saved_step(st) == 1
    msg = [d["text"] for m, d in sent if "ieftinit" in d.get("text", "")]
    assert len(msg) == 1 and "1.000 → 900 lei" in msg[0]
    assert scanner.saved_step(st) == 0                                     # din nou abia peste 12 ore
    st["watchlist"][0]["chk"] = 0
    html["p"] = 890                                                        # 10 lei nu merită un mesaj
    scanner.saved_step(st)
    assert len([1 for m, d in sent if "ieftinit" in d.get("text", "")]) == 1
    st["watchlist"][0]["chk"], html["code"] = 0, 404
    scanner.saved_step(st)
    assert st["watchlist"][0]["gone"] and "nu mai e activ" in scanner.handle_command(st, CFG, "/salvate") and "1.000 → 890" in scanner.handle_command(st, CFG, "/salvate")


# ---------- vânzători marcați ----------
def test_seller_mark_reveals_nothing_and_is_remembered(bot, monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "secret")
    k = details.seller_key(123456789)
    assert len(k) == 12 and "123456789" not in k and k == details.seller_key("123456789") and k != details.seller_key(123456788)
    monkeypatch.setenv("TELEGRAM_TOKEN", "")
    assert details.seller_key(123456789) == ""
    st, page, sent = bot
    fid = scanner.deal_buttons(st, {"n": "x", "l": "olx.ro:1", "a": None, "t": "x", "p": 1, "u": "https://u", "r": 1, "pr": 1, "sk": k})["inline_keyboard"][0][0]["callback_data"].split("|")[2]
    scanner.handle_feedback(st, {"id": "1", "data": f"fr|pret|{fid}", "message": {"chat": {"id": 42}, "message_id": 7}})
    assert scanner.DBX.seller_bad(k) == 0                                  # „preț greșit” nu e vina vânzătorului
    scanner.handle_feedback(st, {"id": "1", "data": f"fr|fals|{fid}", "message": {"chat": {"id": 42}, "message_id": 7}})
    assert scanner.DBX.seller_bad(k) == 1 and scanner.DBX.seller_bad("") == 0
    r = details.seller_risk(900, 10, 1)
    assert r["risk"] >= 0.5 and "același vânzător" in r["why"][0]


def test_new_commands_answer(bot):
    st, page, sent = bot
    for c in ("/oportunitati", "/subevaluate", "/evolutie", "/evolutie iphone 13 128gb"):
        assert len(scanner.handle_command(st, CFG, c)) > 20


def test_cars_are_never_compared_without_year_and_km(bot):
    db = scanner.DBX
    for i in range(20):
        db.c.execute("INSERT INTO listings(id, source, url, title, last_price, location, condition, first_seen, last_seen) VALUES(?,?,?,?,?,?,?,?,?)", (f"c{i}", "olx.ro", f"u{i}", "BMW 320d", 20000 + 1500 * i, "Pitesti" if i < 7 else "Iasi", "folosit", NOW, NOW))
    from radar import catalog
    assert O.regional(db, now=NOW) == [] and catalog.update(db, now=NOW) == 0


@pytest.mark.parametrize("fp,name", [
    ("apple 16 max pro 256gb", "iPhone 16 Pro Max 256 GB"), ("apple 13 128gb", "iPhone 13 128 GB"), ("apple iphonexr 64gb", "iPhone XR 64 GB"), ("apple 3 pro casti", "AirPods Pro 3"), ("apple 2 ultra ceas", "Apple Watch Ultra 2"), ("apple watch7 ceas", "Apple Watch 7"), ("apple se ceas", "Apple Watch SE"),
    ("apple ipad11 128gb tableta", "iPad 11 128 GB"), ("sony ps5 slim", "Sony PS5 Slim"), ("sony ps5 digital slim", "Sony PS5 Slim Digital"), ("sony ps5 disc slim", "Sony PS5 Slim cu disc"), ("xbox seriess 512gb", "Xbox Series S 512 GB"), ("nintendo oled", "Nintendo Switch OLED"), ("nintendo 2", "Nintendo Switch 2"),
    ("samsung s26 fe 128gb", "Samsung S26 FE 128 GB"), ("samsung watch6 ceas", "Samsung Watch 6"), ("samsung fold7 512gb", "Samsung Fold 7 512 GB"), ("garmin fenix8", "Garmin Fenix 8"), ("dji mini3", "DJI mini 3"), ("makita dhp484", "Makita DHP484"), ("lg oled55c4", "LG OLED55C4"), ("cod ap400x2", "AP400X2"), ("bose quietcomfort", "Bose Quietcomfort"), ("", "")])
def test_product_names_look_right(fp, name):
    assert O.pretty(fp) == name


# ---------- ce se vede în jurnalul public ----------
def test_own_searches_and_addresses_stay_out_of_the_public_log(bot, monkeypatch, capsys):
    st, page, sent = bot
    st["custom"] = [{"q": "secretul meu", "max_price": None}]

    def boom(u):
        e = scanner.requests.HTTPError(f"404 Client Error for url: {u}")
        e.response = type("R", (), {"status_code": 404})()
        raise e
    monkeypatch.setattr(scanner, "fetch", boom)
    scanner.scan_once(CFG, st)
    out = capsys.readouterr().out
    assert "secret" not in out and "căutare proprie" in out and "HTTPError 404" in out


@pytest.mark.parametrize("code,ok", [(200, True), (404, True), (401, False), (403, False), (429, False), (503, False)])
def test_robots_that_cannot_be_read_mean_no(monkeypatch, code, ok):
    monkeypatch.setattr(scanner, "_robots", {})
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: type("R", (), {"status_code": code, "text": ""})())
    assert scanner.allowed_by_robots("https://exemplu.ro/x") is ok


def test_errors_never_print_addresses_or_the_token():
    R = scanner.requests
    for e in (R.ConnectionError("HTTPSConnectionPool(host='api.telegram.org', port=443): Max retries exceeded with url: /bot123:ABC/sendMessage"), ValueError("nu merge https://feed.ro/?key=SECRET acum"), RuntimeError("Max retries exceeded with url: /bot123:ABC/x")):
        t = scanner.why(e)
        assert "ABC" not in t and "SECRET" not in t and type(e).__name__ in t


def test_a_repeated_word_shows_once():
    from radar.names import pretty
    assert pretty("delonghi magnifica magnifica-s") == "Delonghi Magnifica S" and pretty("apple 13 128gb") == "iPhone 13 128 GB"
