"""Costul adus din altă țară: fiecare caz e calculat de mână, la un curs rotund."""
import pytest

from radar import landed as L

R = {"RON": 1.0, "EUR": 5.0, "GBP": 6.0, "USD": 4.5}


def parts(x):
    return {w.split(" (")[0]: v for w, v, _ in x.lines}


def test_shop_in_germany():
    x = L.compute(238, "EUR", "DE", R, ship=10)
    # 238 € cu 19% → 242 € cu 21%; 1,5% schimb; transport 10 €; 3% retur
    assert x.price == 1190 and parts(x) == {"schimb valutar la bancă": 17.85, "diferența de TVA": 20.0, "transport": 50.0, "rezervă pentru retur și garanție": 35.7}
    assert x.total == 1190 + 17.85 + 20 + 50 + 35.7


def test_lower_vat_at_home_is_not_counted_as_a_gain():
    assert "diferența de TVA" not in parts(L.compute(100, "EUR", "HU", R))


def test_private_seller_has_no_vat_line_but_a_warning():
    x = L.compute(200, "EUR", "AT", R, kind="particular", size="mediu")
    assert not any("TVA" in w for w in parts(x)) and parts(x)["transport"] == 125 and any("protejează" in n for n in x.notes)


def test_auction_fee_and_vat():
    x = L.compute(100, "EUR", "NL", R, kind="licitatie", fee_pct=18, ship=0, fx_pct=0)
    assert parts(x) == {"comisionul casei": 90.0, "TVA 21% la preț și comision": 123.9} and x.total == 713.9


def test_small_parcel_from_outside_the_eu():
    x = L.compute(100, "EUR", "CN", R, ship=0, fx_pct=0, return_pct=0, items=2)
    # 2 articole × 5 € = 50 lei; TVA 21% la 500 + 50
    assert parts(x) == {"taxă vamală și de procesare": 50.0, "TVA la import 21%": 115.5} and x.total == 665.5


def test_big_parcel_from_outside_the_eu():
    x = L.compute(300, "GBP", "UK", R, ship=10, fx_pct=0, return_pct=0, family="bicicleta")
    duty = (1800 + 50) * 0.14
    assert parts(x)["taxă vamală 14%"] == round(duty, 2) and parts(x)["vămuirea făcută de curier"] == 60
    assert parts(x)["TVA la import 21%"] == round((1800 + 50 + duty) * 0.21, 2)


def test_car_from_germany():
    x = L.compute(8000, "EUR", "DE", R, kind="masina", fx_pct=0)
    assert x.extra == 600 * 5 + 770 + 116 + 150 + 500 and all(g for _, _, g in x.lines)


def test_bought_at_home_costs_nothing_extra():
    assert L.compute(1000, "RON", "RO", R).total == 1000


@pytest.mark.parametrize("text,code", [("Germania", "DE"), ("franța", "FR"), ("de", "DE"), ("UK", "UK"), ("Anglia", "UK"), ("narnia", "")])
def test_country_names(text, code):
    assert L.country(text) == code


def test_text_marks_every_guess():
    t = L.explain(L.compute(100, "EUR", "DE", R), lambda n: f"{n:.0f}")
    assert "transport: 75 lei (estimare)" in t and "ajunge la tine cu" in t and "diferența de TVA (19% → 21%): 8 lei" in t and "TVA (19% → 21%): 8 lei (estimare)" not in t
