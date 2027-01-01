"""Banii: fiecare cifră e verificată cu o socoteală făcută de mână."""
import pytest

from radar import capital as cap

D = 86400
T = 1_798_761_600                               # 1 ianuarie 2027, ora 00:00 UTC


def item(buy, sold=None, costs=(), fees=0, day=0, sold_day=None, **kw):
    x = {"ce": "x", "cumparat": buy, "t_cumparat": T + day * D, "costuri": [{"suma": c, "ce": "drum", "ts": T + day * D} for c in costs], **kw}
    if sold is not None:
        x.update(vandut=sold, t_vandut=T + (sold_day if sold_day is not None else day + 10) * D, taxe=fees)
    return x


def test_gain_subtracts_every_cost():
    assert cap.gain(item(1000, 1500, costs=(50, 30), fees=20)) == 400        # 1500 − 20 − 1000 − 80
    assert cap.gain(item(1000)) is None
    assert cap.gain(item(1000, costs=(50,), pierdut=True)) == -1050
    assert cap.gain(item(1000, 0)) == -1000                                  # dat gratis


def test_summary_separates_gross_net_and_stock():
    items = [item(1000, 1500, costs=(50, 30), fees=20), item(2000, 1900, costs=(100,), day=5), item(500, day=1), item(300, costs=(20,), day=-40), item(200, pierdut=True)]
    s = cap.summary(items, capital=5000, now=T + 20 * D)
    assert s["brut"] == 500 - 100 - 200                                      # vânzare − cumpărare, fără costuri
    assert s["net"] == 400 - 200 - 200                                       # 400; 1900−2000−100; pierdut 200
    assert s["costuri"] == 200 and s["pierderi"] == 400 and s["vandute"] == 2 and s["pierdute"] == 1
    assert s["roi"] == round(0 / (1080 + 2100 + 200) * 100, 1) == 0.0
    assert s["investit"] == 820 and s["in_stoc"] == 2 and len(s["vechi"]) == 1
    assert s["liber"] == 5000 + 0 - 820
    assert s["zile"] == 10


def test_empty_journal():
    s = cap.summary([], None)
    assert s["net"] == 0 and s["roi"] is None and s["liber"] is None and s["zile"] is None and cap.cash_flow([]) == []


def test_cash_flow_by_month():
    items = [item(1000, 1500, costs=(50,), fees=10, day=0, sold_day=40), item(300, day=35)]
    assert cap.cash_flow(items) == [("2027-01", 1050, 0), ("2027-02", 300, 1490)]


def deal(i, day, cost, net, sell=10, resale=None):
    return {"id": i, "ts": T + day * D, "cost": cost, "net": net, "sell_days": sell, "resale": resale or cost + net, "topic": "telefoane"}


def test_simulation_rotates_the_same_money():
    # 1.000 lei: cumperi cu 900 în ziua 0, vinzi în ziua 10 (+100), cumperi cu 1.000 în ziua 12, vinzi în ziua 22 (+200)
    r = cap.simulate([deal("a", 0, 900, 100), deal("b", 5, 900, 100), deal("c", 12, 1000, 200)], 1000, catch=1.0)
    assert (r["cumparate"], r["vandute"], r["net"], r["in_stoc"]) == (2, 2, 300, 0) and r["roi"] == 30.0 and r["rotatie"] == 1.9


def test_simulation_lower_prices_and_stock():
    d = [deal("a", 0, 1000, 200, resale=1300), deal("b", 25, 1000, 200, resale=1300)]
    r = cap.simulate(d, 5000, catch=1.0, drop=0.10)
    assert r["net"] == 70 and r["in_stoc"] == 1 and r["blocat"] == 1000        # 200 − 10% din 1300; a doua nu s-a vândut încă
    assert cap.simulate(d, 5000, catch=1.0, drop=0.20)["net"] == -60


def test_simulation_is_repeatable_and_takes_part_of_the_deals():
    d = [deal(f"x{i}", i % 30, 100, 50, sell=1) for i in range(1000)]
    a, b = cap.simulate(d, 10**6), cap.simulate(d, 10**6)
    assert a == b and 250 < a["cumparate"] < 350
    assert cap.simulate([], 1000)["cumparate"] == 0 and cap.simulate(d, 50)["cumparate"] == 0


def test_categories_are_ranked_by_total_gain():
    d = [deal(1, 0, 1000, 300), deal(2, 0, 1000, 100), {**deal(3, 0, 500, 500, sell=None), "topic": "foto"}]
    assert cap.by_category(d) == [("foto", 1, 500, 100, 14), ("telefoane", 2, 200, 20, 10)]
