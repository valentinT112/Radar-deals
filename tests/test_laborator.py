"""Laboratorul de strategii (Radar 3.0, faza 8): hotărârea nu vede viitorul, rezultatul vine din piața de după, nimic nu pornește singur."""
import dataclasses

import pytest

from radar import catalog, lab
from radar.db import DB
from radar.models import normalize

DAY, T = 86400, 20900
FMT = lambda n: f"{round(n):,}".replace(",", ".")  # noqa: E731


@pytest.fixture
def db():
    return DB(":memory:")


def price(db, day, med, fp="apple 13 128gb", state="folosit", n=20):
    db.c.execute("INSERT OR REPLACE INTO product_prices VALUES(?,?,?,?,?,?,?)", (fp, day, state, n, round(med * 0.9), med, round(med * 1.1)))


def ad(db, k, day, p, title="iPhone 13 128GB", hour=12):
    db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/l-IDl{k}.html", "title": title, "price": p, "location": "Iasi", "state": "folosit"}, "t"), now=day * DAY + hour * 3600)


def test_money_is_the_same_formula_as_in_alerts():
    # revânzare (900 + 1000) / 2 × 0,9 = 855; costuri 600 + 35 + 25,65; rezervă 42,75 → 855 − 660,65 − 42,75 = 151,60
    res, net, roi = lab.money(600, 900, 1000)
    assert res == 855 and net == pytest.approx(151.60) and roi == pytest.approx(100 * 151.60 / 660.65, abs=0.01)


def test_the_decision_never_sees_the_future(db):
    for d in range(T - 4, T):
        price(db, d, 1000)
    ad(db, 1, T, 600)
    before = lab.offers(db, T)
    assert len(before) == 1 and before[0][2].med == 1000 and before[0][2].price == 600
    price(db, T, 300)                                                     # piața din ziua aceea și de după: nu aveau cum să fie știute dimineața
    for d in range(T + 1, T + 20):
        price(db, d, 300)
    ad(db, 1, T + 5, 450)                                                  # vânzătorul ieftinește abia peste cinci zile
    after = lab.offers(db, T)
    assert after == before
    assert "later" not in {f.name for f in dataclasses.fields(lab.Offer)}


def test_result_comes_from_the_market_a_week_later(db):
    for d in range(T - 4, T):
        price(db, d, 1000)
    ad(db, 1, T, 600)
    ad(db, 2, T, 900)                                                      # prea aproape de piață: nicio regulă nu o ia
    assert lab.run_day(db, T, "hartie") > 0
    rows = {r["strategy"]: r for r in db.c.execute("SELECT * FROM paper")}
    assert "sub60" in rows and all(r["listing_id"].endswith("l1") for r in rows.values())
    price(db, T + 3, 2000)
    assert lab.settle(db, T + 6) == 0                                       # nu a trecut săptămâna
    price(db, T + 7, 800)
    assert lab.settle(db, T + 7) == len(rows)
    r = db.c.execute("SELECT later, net FROM paper WHERE strategy='sub60'").fetchone()
    assert r["later"] == 800 and r["net"] == pytest.approx(lab.money(600, 720, 800)[1], abs=0.01) and r["net"] < 0      # piața a scăzut: pe hârtie se pierde


def test_no_later_price_means_no_result_not_a_win(db):
    for d in range(T - 4, T):
        price(db, d, 1000)
    ad(db, 1, T, 600)
    lab.run_day(db, T, "hartie")
    assert lab.settle(db, T + 7) == 0 and lab.settle(db, T + 10) > 0
    x = next(x for x in lab.results(db, now=(T + 10) * DAY) if x["key"] == "sub60")
    assert x["n"] == 1 and x["done"] == 0 and "prea devreme" in lab.verdict(x, x)


def test_wrong_products_and_absurd_prices_stay_out(db):
    for d in range(T - 4, T):
        price(db, d, 1000)
    for k, (t, p) in enumerate((("iPhone 13 128GB ecran spart", 500), ("Husa iPhone 13 128GB", 300), ("iPhone 13 128GB", 200), ("iPhone 13 128GB", 1100))):
        ad(db, k, T, p, t)
    assert lab.offers(db, T) == []


def test_daily_step_goes_through_history_once_then_only_finished_days(db):
    for d in range(T - 9, T + 1):
        price(db, d, 1000)
    for k, d in enumerate(range(T - 8, T + 1)):
        ad(db, k, d, 600)
    now = T * DAY + 9 * 3600
    lab.step(db, now)
    modes = {r[0]: r[1] for r in db.c.execute("SELECT mode, COUNT(DISTINCT day) FROM paper GROUP BY mode")}
    assert modes["istoric"] == 7 and modes["hartie"] == 1                    # ziua de azi nu s-a încheiat, deci nu intră
    n = db.c.execute("SELECT COUNT(*) FROM paper").fetchone()[0]
    assert lab.step(db, now)["cumparate"] == 0 and db.c.execute("SELECT COUNT(*) FROM paper").fetchone()[0] == n
    price(db, T + 1, 1000)
    assert lab.step(db, now + DAY)["cumparate"] > 0
    assert db.c.execute("SELECT MAX(day) FROM paper").fetchone()[0] == T


def test_verdicts_ask_for_enough_cases():
    base = {"key": "acum", "done": 50, "win": 90, "net": 200, "month": 1000}
    assert "merită urmărită" in lab.verdict({"key": "x", "done": 40, "win": 90, "net": 150, "month": 1200}, base)
    assert "sub regulile de azi" in lab.verdict({"key": "x", "done": 40, "win": 90, "net": 150, "month": 500}, base)
    assert "nu merge" in lab.verdict({"key": "x", "done": 40, "win": 60, "net": 150, "month": 5000}, base)
    assert "prea devreme" in lab.verdict({"key": "x", "done": 29, "win": 100, "net": 900, "month": 9000}, base)


def test_report_compares_and_does_not_promise_money(db):
    for d in range(T - 9, T + 1):
        price(db, d, 1000)
    for k in range(120):
        ad(db, k, T - 8 + k % 7, 570)                                       # randament 29%: intră și în regulile de azi
    lab.step(db, T * DAY + 9 * 3600)
    lab.settle(db, T + 10)
    t = lab.text(db, FMT, T * DAY + 9 * 3600)
    assert "PE ISTORIC" in t and "termenul de comparație" in t and "nu e o vânzare" in t and "fără acordul tău" in t
    assert "pe lună" not in t                                               # nicio promisiune de genul „1.000 de lei aduc X pe lună”


def test_lab_never_touches_alerts():
    """Laboratorul nu are voie să trimită nimic: în modul nu apare nici Telegram, nici coada de alerte, nici setările."""
    import pathlib
    src = pathlib.Path(lab.__file__).read_text(encoding="utf-8")
    assert not any(w in src for w in ("send(", "telegram", "settings", "deal_analyses", "mark_alerted"))


def test_few_results_are_listed_without_any_numbers(db):
    """3 din 3 pe plus nu înseamnă nimic: până la 30 de rezultate nu se vede niciun câștig."""
    for i in range(3):
        db.c.execute("INSERT INTO paper VALUES('roi',?,?,'istoric','fp','folosit','telefoane',500,900,300,5,900,1379,1)", (f"a{i}", T - 9))
    db.c.execute("INSERT INTO paper VALUES('acum','z',?,'hartie','fp','folosit','telefoane',500,900,300,5,NULL,NULL,0)", (T - 1,))
    t = lab.text(db, FMT, T * DAY + 9 * 3600)
    assert "Randament mare: 3 cumpărate, 3 cu rezultat" in t and "Regulile de azi: 1 cumpărat, 0 cu rezultat" in t and "Prea devreme" in t
    assert "1379" not in t and "1.379" not in t and "% pe plus" not in t and "de la pornirea laboratorului" in t


def test_a_price_cut_is_a_new_chance_on_the_day_it_happens(db):
    """Pe datele reale, strategia „au scăzut prețul” avea zero încercări: laboratorul se uita la un anunț doar în prima lui zi, când nu avea cum să se fi ieftinit."""
    for d in range(T - 4, T + 4):
        price(db, d, 1000)
    ad(db, 1, T, 900)
    ad(db, 2, T, 950)
    ad(db, 1, T + 2, 640)
    ad(db, 2, T + 2, 990)                                                  # s-a scumpit: nu e o veste
    assert [o.price for _, _, o in lab.offers(db, T)] == [900, 950] and lab.offers(db, T + 1) == []
    (lid, _, o), = lab.offers(db, T + 2)
    assert lid.endswith("l1") and o.price == 640 and o.drop == pytest.approx(1 - 640 / 900)
    assert lab.run_day(db, T + 2, "hartie") and "ieftinite" in {r[0] for r in db.c.execute("SELECT strategy FROM paper")}
