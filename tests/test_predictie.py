"""Predicția de revânzare (Radar 3.0, faza 4): șansă, timp, concurență și trei scenarii cu câștig net."""
import math
import random
import time
from types import SimpleNamespace

import pytest
from test_price_intel import study

from radar import deals, details, resale, survey
from radar.db import DB

DAY, FMT = 86400, lambda n: f"{n:,.0f}".replace(",", ".")


@pytest.fixture
def db():
    return DB(":memory:")


def checks(db, topic, n, gone, *, days=5, ratio=0.9, fp="apple 15 128gb", now=None, tag=""):
    now = int(now or time.time())
    for k in range(n):
        survey.record(db, {"id": f"{topic}{fp}{tag}{k}", "fp": fp, "brand": "x", "topic": topic, "price": 1000 * ratio, "med": 1000, "first": now - days * DAY}, k < gone, now)


# ---------- modelul ----------
def test_cheaper_ads_go_faster_and_the_curve_never_goes_back():
    v = [resale.price_effect(r / 100) for r in range(40, 260)]
    assert all(a >= b - 1e-9 for a, b in zip(v, v[1:])) and v[0] == 4.5 and v[-1] == pytest.approx(0.4)
    assert resale.price_effect(0.95) == pytest.approx(2.7) and resale.price_effect(1.05) == pytest.approx(1.05)


def test_chance_is_an_interval_and_grows_with_time():
    for ratio in (0.6, 0.86, 1.0, 1.3, 2.0):
        last = (0.0, 0.0)
        for d in (1, 3, 7, 14, 30, 90):
            lo, hi = resale.chance(d, ratio, 1.43)
            assert 0 <= lo <= hi < 1 and lo >= last[0] and hi > last[1]
            last = (lo, hi)
    assert resale.sold_share(1.3) == pytest.approx(0.0, abs=0.07) and resale.sold_share(2.0) == 0.0      # la un preț mult peste piață nu socotim nicio dispariție drept vânzare


def test_days_and_chance_are_two_sides_of_the_same_model():
    for share in (0.2, 0.5, 0.8):
        d = resale.days_until(share, 0.86, 1.43)
        assert resale.chance(d, 0.86, 1.43)[1] == pytest.approx(share)
        assert resale.days_until(share, 0.86, 1.43, True) > d
    assert resale.days_until(0.5, 2.0, 1.0, True) == math.inf                      # la dublul prețului nu promitem nicio vânzare


def test_known_values_by_hand():
    # telefon la 86% din mediană, 30 de zile: 0,0584 × 1,43 × 3,1377 × 30^0,58 = 1,884 → 1 − e^−1,884 = 84,8%; partea sigură 1 − 0,95/3,1377 = 69,7%
    lo, hi = resale.chance(30, 0.86, 1.43)
    assert hi == pytest.approx(0.848, abs=0.002) and lo == pytest.approx(0.848 * 0.697, abs=0.003)


def test_pace_follows_the_checks_but_few_checks_change_little(db):
    now = int(time.time())
    checks(db, "telefoane", 40, 16, fp="a", now=now)
    base = resale.pace(db, "telefoane", now=now)
    assert base["level"] == "categorie" and base["n"] == 40 and 1.0 < base["x"] < 1.9
    fresh = DB(":memory:")
    checks(fresh, "telefoane", 400, 380, fp="a", now=now)                          # aproape toate dispar: ritmul categoriei crește mult
    assert resale.pace(fresh, "telefoane", now=now)["x"] > 2 * base["x"]
    checks(db, "telefoane", 8, 8, fp="b", now=now)                                  # opt din opt la un produs: crește, dar nu de câteva ori
    one = resale.pace(db, "telefoane", "b", now=now)
    assert one["level"] == "produs" and base["x"] < one["x"] < 1.5 * base["x"]


def test_no_speed_is_promised_without_enough_checks(db):
    assert resale.pace(db, "telefoane") == {} and resale.pace(db, "") == {} and resale.pace(None, "telefoane") == {}
    checks(db, "scule", 24, 10)
    db.c.execute("DELETE FROM meta WHERE k='ritm'")
    assert resale.pace(db, "scule") == {}                                          # sub 25 de verificări nu spunem nimic


def test_learning_recovers_a_known_pace(db):
    """Simulăm anunțuri cu un ritm știut și verificăm că îl regăsim: altfel formula ar fi greșită, nu datele."""
    rng, now = random.Random(5), int(time.time())
    for k in range(3000):
        days, ratio = rng.uniform(1, 14), rng.choice([0.8, 0.9, 1.0, 1.3, 1.8])
        gone = rng.random() < 1 - math.exp(-2.0 * resale._unit(days, ratio))
        survey.record(db, {"id": str(k), "fp": f"p{k % 300}", "brand": "x", "topic": "casa", "price": 1000 * ratio, "med": 1000, "first": int(now - days * DAY)}, gone, now)
    assert resale.learn(db, now)["casa"][0] == pytest.approx(2.0, rel=0.08)
    got = resale.calibration(db, now=now)
    assert got["n"] == 3000 and got["real"] > got["prezis"]                        # constantele zic 0,70; realitatea simulată e 2,0, iar verificarea o arată


# ---------- scenariile ----------
def test_three_scenarios_use_the_same_costs_and_stay_ordered(db):
    checks(db, "telefoane", 60, 30, fp="apple 15 pro 256gb")
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)])
    f = resale.forecast(an, db, "telefoane")
    a, b, c = f.scenarios
    assert [x.name for x in f.scenarios] == ["optimist", "realist", "pesimist"]
    assert b.net == an.profit.profit_net and b.price == an.estimate.conservative == 1935      # realist = chiar câștigul din alertă
    recond = round(0.05 * 1935, 2)
    assert a.price == pytest.approx(2070) and a.net == pytest.approx(2070 - 1400 - recond, abs=0.02)            # 2300 cerut − 10%, fără rezervă de risc
    assert c.price == pytest.approx(2200 * 0.8 * 0.95) and c.net == pytest.approx(1672 * 0.9 - 1400 - recond, abs=0.02)   # lichidare, cu rezervă dublă
    assert a.net > b.net > c.net and a.days[0] < b.days[0] < c.days[1]
    assert f.cheaper == 0 and f.active == 5 and f.rivals == "mică" and 0.3 < f.month[0] < f.month[1] < 1


def test_falling_market_lowers_only_the_bad_scenario(db):
    checks(db, "telefoane", 60, 30)
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)])
    calm, down = resale.forecast(an, db, "telefoane"), resale.forecast(an, db, "telefoane", trend=-9.0)
    assert down.worst.price < calm.worst.price and down.scenarios[1] == calm.scenarios[1]


def test_without_speed_data_the_scenarios_have_money_but_no_dates(db):
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)])
    f = resale.forecast(an, db, "telefoane")
    assert f.month is None and all(s.days is None for s in f.scenarios)
    assert "șanse" not in " ".join(resale.text(f, FMT)) and "Câștig" in resale.text(f, FMT)[1]
    assert resale.forecast(SimpleNamespace(profit=None, estimate=None, vehicle=False, identity=an.identity), db) is None


def test_competition_counts_who_sells_cheaper_than_you():
    an = study("iPhone 15 Pro 256GB", 1200, [("iPhone 15 Pro 256GB", p) for p in (1500, 1550, 1600, 1650, 1690, 2200, 2210, 2220, 2230, 2240, 2250)])
    f = resale.forecast(an)
    assert f.cheaper == sum(p < an.estimate.conservative for p in (1500, 1550, 1600, 1650, 1690)) and f.cheaper >= 3
    assert "mai ieftine" in resale.text(f, FMT)[0]


def test_alert_text_never_sounds_certain(db):
    checks(db, "telefoane", 60, 30)
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)])
    sell, money = resale.text(resale.forecast(an, db, "telefoane"), FMT)
    assert sell.startswith("⏳ ") and "% șanse să-l vinzi în 30 de zile" in sell and "–" in sell and "100%" not in sell
    assert money.startswith("🎲 Câștig: +") and "dacă stă" in money


def test_quick_price_is_always_below_the_prudent_one():
    for med in (200, 1000, 5000):
        for cons in (0.5 * med, 0.8 * med, 0.9 * med):
            assert resale.quick_price(med, cons) < cons


# ---------- cele cinci riscuri ----------
def risk(an, **kw):
    return deals.sides(an, **{"seller": details.seller_risk(900), **kw})


def test_five_risks_each_with_its_own_reason():
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in range(2000, 2400, 40)])
    x = risk(an, page=True)
    assert list(x) == ["produs", "vânzător", "tranzacție", "drum", "piață"] and all(lvl == 0 for lvl, _ in x.values())
    assert deals.risk_line(x) == "mic la produs, vânzător, tranzacție, drum, piață"
    x = risk(an, road=(351, False))
    assert x["drum"] == (2, ["predă doar personal, la ~351 km"]) and deals.risk_line(x).startswith("mare la drum (predă doar personal, la ~351 km)")
    x = risk(an, clash=["model"], age=12, trend=-12, speed={"days": 30, "n": 40, "level": "categorie"})
    assert x["produs"][0] == 2 and x["piață"][0] == 2 and "scade" in x["piață"][1][0]
    few = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300)])
    assert risk(few)["piață"][0] == 2


def test_unknown_seller_is_not_a_safe_seller():
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in range(2000, 2400, 40)])
    x = risk(an, seller=details.seller_risk(None))
    assert x["vânzător"][0] is None and deals.risk_line(x).endswith("necunoscut la vânzător")
    assert risk(an, seller=details.seller_risk(3, 40))["vânzător"][0] == 2
    assert risk(an, seller=details.seller_risk(None, 0, bad=1))["vânzător"][0] == 2      # un cont marcat de tine rămâne riscant și fără vechime


def test_a_cheap_ad_is_not_a_safe_deal():
    an = study("iPhone 15 Pro 256GB", 950, [("iPhone 15 Pro 256GB", p) for p in range(2000, 2400, 40)])
    assert risk(an)["tranzacție"] == (2, [f"cu {an.below_pct:.0f}% sub piață: poate fi țeapă"])


def test_late_findings_join_their_side():
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in range(2000, 2400, 40)])
    d = deals.grade(an, page=True, seller=details.seller_risk(900))
    deals.note(d, ["ecran zgâriat: „zgârietură” (observat de AI)"])
    deals.note(d, ["predă doar personal, la ~200 km"], "drum", 2)
    assert d.sides["produs"][0] == 1 and d.sides["drum"][0] == 2 and len(d.risks) >= 2
    assert deals.risk_line(d.sides).index("mare la drum") < deals.risk_line(d.sides).index("mediu la produs")


# ---------- /pret ----------
@pytest.fixture
def market(db, monkeypatch):
    import scanner
    from radar.models import normalize
    now = int(time.time())
    monkeypatch.setattr(scanner, "DBX", db)
    monkeypatch.setattr(scanner, "olx_comparables", lambda cfg, q: ([], "https://www.olx.ro/oferte/q-x/"))
    for k, p in enumerate((1900, 1950, 2000, 2010, 2050, 2100, 2150)):
        db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/u-IDu{k}.html", "title": "Apple Watch Ultra 2", "price": p, "location": "", "state": "folosit"}, "t"), now=now)
    for k in range(6):
        db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/w-IDw{k}.html", "title": "Apple Watch Ultra", "price": 1200 + k, "location": "", "state": "folosit"}, "t"), now=now)
    checks(db, "telefoane", 60, 30)
    return scanner


def test_price_command_shows_seven_prices_and_keeps_the_number_in_the_name(market):
    t = market.pret_text({}, {}, "apple watch ultra 2")
    assert t.startswith("🔎 Apple Watch Ultra 2 · 7 anunțuri la fel, folosite")            # „2” nu se pierde: Ultra și Ultra 2 au prețuri diferite
    assert "cel mai mic: 1.900 lei" in t and "de obicei: 2.010 lei" in t and "în medie: 2.023 lei" in t
    for name in ("se vinde cu", "revânzare prudentă", "repede", "Cumpără cu cel mult"):
        assert name in t
    assert "zile" in t and "Nimeni nu publică prețurile de vânzare reale" in t


def test_price_command_without_speed_says_nothing_about_days(market, db):
    db.c.execute("DELETE FROM survey")
    db.c.execute("DELETE FROM meta WHERE k='ritm'")
    t = market.pret_text({}, {}, "apple watch ultra 2")
    assert "pleacă în" not in t and "se vinde cu" in t


# ---------- vehicule ----------
def test_vehicles_stay_for_months_at_any_price(db):
    assert 70 < resale.half_life("masini") < 85                                    # 16% dispărute după ~8 zile → jumătate după ~78
    now = int(time.time())
    for k in range(40):
        survey.record(db, {"id": f"v{k}", "fp": "bmw/320", "brand": "bmw", "topic": "masini", "price": 60 if k % 2 else 130, "med": 100, "first": now - 8 * DAY}, k < 6, now)
    p = resale.pace(db, "masini", now=now)
    assert p["level"] == "categorie" and 0.7 < p["x"] < 1.1                         # prețul nu intră în socoteală
    assert survey.speed(db, "", "", "masini", now)["days"] == pytest.approx(resale.half_life("masini", p["x"]), abs=0.1)
    assert resale.typical("masini", 0.95)[0] == resale.typical("masini", 0.95)[1]


def test_vehicle_forecast_has_money_and_time_but_no_chance(db):
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)])
    an.vehicle = True
    f = resale.forecast(an, db, "moto")
    t = " ".join(resale.text(f, FMT))
    assert f.month is None and f.stay > 60 and "motociclete sunt încă la vânzare după ~3 luni" in t and "șanse" not in t and "🎲" in t


def test_survey_includes_a_few_vehicles_with_their_market_price(db, monkeypatch):
    from radar import vehicle, wide
    now = int(time.time())
    rows = [{"url": f"https://www.autovit.ro/a{k}", "mk": "dacia/logan", "title": "Dacia Logan", "price": 20000 + k, "year": 2015, "km": 100000, "fuel": "benzina", "hp": 90} for k in range(6)]
    for r in rows:
        db.c.execute("INSERT INTO cars(url, mk, title, price, year, km, fuel, hp, ts, first, ev) VALUES(?,?,?,?,?,?,?,?,?,?,0)", (*r.values(), now, now - 5 * DAY))
    monkeypatch.setattr(vehicle, "market", lambda ad, pool: [{"price": p} for p in (21000, 22000, 23000, 24000, 25000)])
    got = survey.pick_vehicles(db, 3, now)
    assert len(got) == 2 and all(x["topic"] == "masini" and x["med"] == 23000 and x["fp"] == "dacia/logan" for x in got)
    for x in got:
        survey.record(db, x, False, now)
    assert not {x["id"] for x in got} & {x["id"] for x in survey.pick_vehicles(db, 3, now)}      # verificate azi: nu se iau din nou
    monkeypatch.setattr(vehicle, "market", lambda ad, pool: [{"price": 1}] * 4)
    assert survey.pick_vehicles(db, 3, now) == [] and wide.ready


def test_active_autovit_ad_is_active(monkeypatch):
    import json

    import scanner
    page = '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"advert": {"title": "Dacia Logan", "description": "merge", "price": {"value": 5000, "currency": "EUR"}}}}}) + "</script>"
    url = "https://www.autovit.ro/autoturisme/anunt/dacia-logan-ID7abc.html"

    def get(u, **kw):
        return SimpleNamespace(status_code=200, url=u, text=page if "ID7abc" in u else "<html>altceva</html>")
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", get)
    assert scanner.listing_state(url) == 1                                          # până la 3.0 ieșea „nu știm”
    assert scanner.listing_state(url.replace("ID7abc", "ID7xyz")) is None
