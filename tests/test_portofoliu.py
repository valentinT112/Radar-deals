"""Capital Optimizer și Profit Intelligence (Radar 3.0, fazele 9 și 11): ce ofertă folosește mai bine banii și câștigul real, pe categorii, surse și luni."""
import itertools
import random
import time

import pytest

import scanner
from radar import capital as C, reports
from tests.test_bot_pipeline import bot  # noqa: F401

DAY = 86400
FMT = lambda n: f"{round(n):,}".replace(",", ".")  # noqa: E731
A, B = C.Option("A", 1000, 250, 10), C.Option("B", 3000, 600, 60)


def test_the_example_from_the_request():
    """5.000 de lei; A: 1.000 pentru 250 în 10 zile; B: 3.000 pentru 600 în 60 de zile."""
    assert A.low == 0 and B.low == -120                                       # vândute cu 20% mai ieftin: 1000×0,8 − 1000… = 250 − 250; 600 − 720
    assert A.expected == 187.5 and B.expected == 420                          # 0,75 × normal + 0,25 × rău
    assert A.month == pytest.approx(562.5) and B.month == pytest.approx(210)
    r = C.choose([B, A], 5000)
    assert [o.name for o in r["pick"]] == ["A", "B"] and (r["free"], r["net"], r["worst"]) == (1000, 850, -120)
    r = C.choose([B, A], 3000)                                                # nu încap amândouă: cea cu câștig mai mic în lei, dar mai rapidă
    assert [o.name for o in r["pick"]] == ["A"] and r["skip"] == [(B, "nu mai încape")]


def test_high_roi_alone_does_not_win():
    tiny, solid = C.Option("mică", 100, 60, 45), C.Option("solidă", 1000, 300, 10)
    assert tiny.net / tiny.cost > solid.net / solid.cost                       # randament dublu, dar banii stau o lună și jumătate
    assert C.choose([tiny, solid], 1050)["pick"] == [solid]


def test_losses_and_dead_money_are_left_out():
    bad, slow = C.Option("rea", 1000, 50, 5, worst=-600), C.Option("lentă", 2000, 120, 200, worst=0)
    r = C.choose([bad, slow], 10000)
    assert r["pick"] == [] and dict((o.name, w) for o, w in r["skip"]) == {"rea": "pe minus în medie", "lentă": "sub 3% pe lună"}


def test_choice_is_the_best_possible_one():
    rng = random.Random(4)
    for _ in range(40):
        opts = [C.Option(str(i), rng.randint(200, 3000), rng.randint(-100, 900), rng.randint(2, 70)) for i in range(7)]
        cash = rng.randint(500, 6000)
        r = C.choose(opts, cash, floor=0)
        want = max((sum(o.month for o in c) for k in range(8) for c in itertools.combinations([o for o in opts if o.expected > 0], k) if sum(o.cost for o in c) <= cash), default=0)
        assert sum(o.month for o in r["pick"]) == pytest.approx(want) and r["spent"] <= cash


def test_many_offers_do_not_freeze_the_bot():
    opts = [C.Option(str(i), 500 + i, 200, 10) for i in range(400)]
    t = time.time()
    r = C.choose(opts, 5000)
    assert time.time() - t < 1 and r["spent"] <= 5000 and len(r["pick"]) >= 8


def test_concentration_is_a_warning():
    a, b = C.Option("a", 2000, 500, 10, topic="telefoane"), C.Option("b", 500, 150, 10, topic="scule")
    assert C.choose([a, b], 3000)["heavy"][0][0] == "telefoane"
    assert C.choose([a], 3000, held={"scule": 3000})["heavy"] == []


def sold(ce, buy, sell, days=10, t=None, **kw):
    t = t or time.time()
    return {"ce": ce, "cumparat": buy, "vandut": sell, "t_cumparat": t - days * DAY, "t_vandut": t, **kw}


def test_realised_profit_by_category_source_and_country():
    items = [sold("iPhone 13", 1000, 1300, sursa="olx.ro", cat="telefoane"), sold("iPhone 12", 800, 700, sursa="olx.ro", cat="telefoane", costuri=[{"suma": 50, "ce": "drum", "ts": 0}]),
             sold("PS5", 2000, 2500, sursa="Europa", tara="UE", cat="console"), {"ce": "Laptop Dell", "cumparat": 900, "t_cumparat": time.time(), "estimat": 400}]
    assert C.breakdown(items, "categorie") == [("🎮 Console și jocuri", 1, 500, 25, 10), ("📱 Telefoane și ceasuri", 2, 150, 8, 10)]       # 150 / 1.850; laptopul din stoc nu e profit
    assert [(n, net) for n, _, net, _, _ in C.breakdown(items, "sursa")] == [("Europa", 500), ("olx.ro", 150)]
    assert [n for n, *_ in C.breakdown(items, "tara")] == ["UE", "RO"]


def test_estimate_against_reality():
    assert C.accuracy([sold("x", 100, 200)]) == {}                              # notat de mână, fără estimare: nu avem ce compara
    a = C.accuracy([sold("x", 1000, 1200, days=12, estimat=300, zile_est=[4, 9]), sold("y", 1000, 1350, days=6, estimat=300, zile_est=[4, 8])])
    assert (a["n"], a["estimat"], a["realizat"], a["abatere"], a["zile"]) == (2, 600, 550, -25, (8, 9))


def test_month_report_counts_only_that_month():
    t = time.mktime((2026, 12, 20, 12, 0, 0, 0, 0, 0))
    items = [sold("iPhone 13", 1000, 1300, t=t, cat="telefoane"), sold("iPhone 14", 1000, 1900, t=t + 20 * DAY, cat="telefoane")]
    r = C.month_report(items, "2026-12")
    assert (r["cumparate"], r["vandute"], r["net"], r["roi"]) == (2, 1, 300, 30)


def test_commands(bot):  # noqa: F811
    st, ads, sent = bot
    t = scanner.choose_cmd(st, ["5000", "1000/250/10", "3000/600/60"])
    assert "1. Oferta A" in t and "2. Oferta B" in t and "de 8 ori mai bine" in t and "rămân 1.000 liberi" in t
    assert scanner.choose_cmd(st, []).startswith("Scrie așa") and scanner.choose_cmd(st, ["5000", "abc"]).startswith("Scrie așa")
    assert "Nu e nicio ofertă bună" in scanner.choose_cmd(st, ["5000"])
    assert "pornește de la prima cumpărare" in scanner.balance_text(st)
    st["jurnal"] = [sold("iPhone 13", 1000, 1300, cat="telefoane", sursa="olx.ro", estimat=250)]
    b = scanner.balance_text(st)
    assert "Pe categorii" in b and "+300 lei (30%)" in b and "Prea puține" in b
    m = reports.monthly(scanner.DBX, st, FMT, time.strftime("%Y-%m", time.gmtime(time.time() + 7200)))
    assert m.startswith("🗓 Luna ") and "câștig net realizat: 300 lei (30%)" in m


def test_bought_button_remembers_category_source_and_expected_days(bot):  # noqa: F811
    st, ads, sent = bot
    now = int(time.time())
    from radar import survey
    for k in range(60):
        survey.record(scanner.DBX, {"id": f"s{k}", "fp": "x", "brand": "x", "topic": "telefoane", "price": 900, "med": 1000, "first": now - 5 * DAY}, k < 30, now)
    st["fb_ctx"] = {"7": {"n": "Țintă iPhone 13", "t": "iPhone 13 128GB", "p": 1000, "pr": 250, "u": "https://www.olx.ro/d/oferta/a-IDa.html", "l": "olx.ro:a"}}
    code = next(k for k, v in scanner.FB_ACTIONS.items() if v[0] == "bought")
    scanner.handle_feedback(st, {"id": "1", "data": f"fb|{code}|7", "message": {"message_id": 1, "chat": {"id": 1}}})
    x = st["jurnal"][-1]
    assert (x["cat"], x["sursa"], x["tara"], x["estimat"]) == ("telefoane", "olx.ro", "RO", 250) and 0 < x["zile_est"][0] < x["zile_est"][1] < 60


def test_month_report_goes_out_once_on_the_first_day(bot, monkeypatch):  # noqa: F811
    st, ads, sent = bot
    st["evening_day"] = st["morning_day"] = "2027-02-01"
    monkeypatch.setattr(scanner, "today", lambda: "2027-02-01")
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    scanner.maybe_send_digest(st, {"defaults": {}})
    scanner.maybe_send_digest(st, {"defaults": {}})
    got = [d["text"] for m, d in sent if m == "sendMessage"]
    assert len(got) == 1 and got[0].startswith("🗓 Luna ianuarie 2027")


# ---------- verificarea ofertelor salvate și a stocului ----------
def test_changed_description_is_reported_with_what_is_new(bot, monkeypatch):  # noqa: F811
    import json
    from types import SimpleNamespace
    st, ads, sent = bot
    page = {"desc": "Telefon bun, folosit cu grijă, cutie completă și încărcător original."}
    url = "https://www.olx.ro/d/oferta/iphone-IDabc1.html"
    monkeypatch.setattr(scanner.requests, "get", lambda u, **k: SimpleNamespace(status_code=200, url=u, text='<script type="application/ld+json">' + json.dumps(
        {"@type": "Product", "name": "iPhone 13", "description": page["desc"], "offers": {"price": 1000, "priceCurrency": "RON"}}) + "</script>"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    st["watchlist"] = [{"t": "iPhone 13 128GB", "p": 1000, "u": url}]
    said = lambda: [d["text"] for m, d in sent if "schimbat descrierea" in d.get("text", "")]
    scanner.saved_step(st)
    st["watchlist"][0]["chk"] = 0
    page["desc"] = page["desc"].upper() + "  "                                 # aceleași cuvinte, scrise altfel: nu e o schimbare
    scanner.saved_step(st)
    assert said() == [] and "desc" not in st["watchlist"][0]                     # textul vânzătorului nu se păstrează
    st["watchlist"][0]["chk"] = 0
    page["desc"] += " Display schimbat, nu mai ține bateria."
    scanner.saved_step(st)
    assert len(said()) == 1 and "⚠️ Nou în text" in said()[0]
    st["watchlist"][0]["chk"] = 0
    scanner.saved_step(st)
    assert len(said()) == 1


def test_stock_risk_is_told_once(bot, monkeypatch):  # noqa: F811
    st, ads, sent = bot
    market = {"cerut": 1500, "n": 12, "rapid": 1140}
    monkeypatch.setattr(scanner, "stock_price", lambda t: dict(market))
    st["jurnal"] = [{"ce": "iPhone 13 128GB", "cumparat": 1000, "t_cumparat": time.time() - 2 * DAY}, sold("iPhone 12", 800, 900)]
    assert scanner.stock_risks(st) == 0                                          # prima zi: ține minte prețul pieței
    market.update(cerut=1290, rapid=980)
    assert scanner.stock_risks(st) == 1 and scanner.stock_risks(st) == 0
    t = [d["text"] for m, d in sent if "Risc în stoc" in d.get("text", "")]
    assert len(t) == 1 and "a scăzut cu 14%" in t[0] and "1.500 → 1.290" in t[0] and "~980" in t[0]
    st["jurnal"][0]["t_cumparat"] -= 40 * DAY
    assert scanner.stock_risks(st) == 1 and scanner.stock_risks(st) == 0


# ---------- ce a ieșit la repetiția pe date reale (1 ianuarie 2027) ----------
def test_sure_offers_get_the_money_first():
    """Una „de verificat”, cu un preț de piață poate greșit, pare mereu cea mai bună. Nu primește bani înaintea celor sigure."""
    sure, maybe = C.Option("Xbox Series S", 1138, 530, 6, grade="A"), C.Option("Nintendo Wii modat", 276, 322, 5, grade="C", sure=False, ask="doar 4 produse identice")
    r = C.choose([maybe, sure], 1300)
    assert maybe.rate > sure.rate and r["pick"] == [sure] and r["maybe"] == [] and r["net"] == 530
    assert dict((o.name, why) for o, why in r["skip"])["Nintendo Wii modat"] == "nu mai încape"
    r = C.choose([maybe, sure], 2000)
    assert r["pick"] == [sure] and r["maybe"] == [maybe] and r["spent"] == 1138 and r["skip"] == []


def test_choose_text_keeps_the_uncertain_ones_apart(bot, monkeypatch):
    st, ads, sent = bot
    monkeypatch.setattr(C, "current", lambda db: [C.Option("Xbox Series S", 1138, 530, 6, topic="console", grade="A"), C.Option("Nintendo Wii modat", 276, 322, 5, topic="console", grade="C", sure=False, ask="doar 4 produse identice")])
    t = scanner.choose_cmd(st, ["5000"])
    assert "Ia-o pe asta:" in t and "Ia -" not in t and "banii se întorc în ~6 zile" in t and "pe lună" not in t
    assert t.index("Xbox") < t.index("De verificat, în banii rămași") < t.index("Nintendo") and "🟡 întâi lămurește: doar 4 produse identice" in t and "câștig total ~530" in t.lower()
    monkeypatch.setattr(C, "current", lambda db: [C.Option("Nintendo Wii modat", 276, 322, 5, grade="C", sure=False, ask="doar 4 produse identice")])
    t = scanner.choose_cmd(st, ["5000"])
    assert "Nicio ofertă sigură acum." in t and "Nu pune bani în ele până nu le lămurești" in t
    assert "100 de lei aduc" in scanner.choose_cmd(st, ["5000", "1000/250/10", "3000/600/60"])


def test_simulation_uses_only_offers_judged_by_todays_rules(bot):
    st, ads, sent = bot
    db, now = scanner.DBX, int(time.time())
    def row(i, grade, days):
        db.c.execute("INSERT INTO deal_analyses(listing_id, ts, search, price, conservative, profit_net, roi, grade, passed, alerted) VALUES(?,?,?,?,?,?,?,?,1,1)", (f"s{i}", now - int(days * 86400), "x", 500, 900, 300, 60, grade))
    for i in range(20):
        row(i, None, i)                                                    # dinainte de clase: multe aveau prețul pieței greșit
    assert C.from_db(db) == [] and "prea puține oferte" in scanner.simulate_text(st, [])
    for i in range(20, 32):
        row(i, "A", 0.1)
    t = scanner.simulate_text(st, [])
    assert len(C.from_db(db)) == 12 and "12, din 1 zile" in t and "minimum 5 zile" in t            # destule, dar toate din aceeași zi
    for i in range(32, 36):
        row(i, "B", i - 26)
    assert "SIMULARE" in scanner.simulate_text(st, [])


def test_numbers_read_like_speech():
    from radar.models import polish
    assert polish("65 anunțuri, în ~1 zile, 14–62 zile, 101 anunțuri, 120 zile, 1.200 oferte") == "65 de anunțuri, în ~1 zi, 14–62 de zile, 101 anunțuri, 120 de zile, 1.200 de oferte"
    assert polish("(1.5%) · 11.4/15 · de 5.1 ori · 2.022,9 lei · 1.000 lei") == "(1,5%) · 11,4/15 · de 5,1 ori · 2.022,9 lei · 1.000 lei"
    assert polish("„30 zile garanție” https://x.ro/a-21 zile 24 de ore 0 alerte 3 zile") == "„30 zile garanție” https://x.ro/a-21 zile 24 de ore 0 alerte 3 zile"      # textul din anunț și linkurile rămân cum sunt


def test_exporting_for_nothing_is_called_out(bot):
    st, ads, sent = bot
    st["eur_rate"] = {"day": scanner.today(), "value": 5.35}
    t = scanner.send_cmd(st, "1200 300 eur germania iphone 14 128gb".split())
    assert "🛒 Cumperi de aici cu: 1.200 lei" in t and "= te costă cu totul" in t and "ajunge la tine" not in t and "⛔ Nu merită" in t
    t = scanner.send_cmd(st, "600 300 eur germania iphone 14 128gb".split())
    assert "Îți rămân ~" in t and "⛔" not in t
