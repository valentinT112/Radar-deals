"""Radar 2.0, scorul și clasele A/B/C/D/REJECT: fiecare regulă cu un caz care o arată."""
import pytest

from radar import analyze, deals
from tests.test_price_intel import CFG, study

COMPS = [("iPhone 15 Pro 256GB", 2400 + 10 * i) for i in range(12)]


def graded(price=1400, comps=COMPS, title="iPhone 15 Pro 256GB", state="folosit", **kw):
    return deals.grade(study(title, price, comps, state=state), score_min=55, **kw)


def test_weights_are_one_hundred():
    assert sum(deals.WEIGHTS.values()) == 100 and set(deals.NAMES) == set(deals.WEIGHTS)


def test_a_needs_the_ad_to_be_read():
    assert graded(page=True).grade == "A"
    b = graded()
    assert b.grade == "B" and "anunțul nu a fost citit încă" in b.need
    c = graded(page=False)
    assert c.grade == "C" and "nu am putut citi anunțul" in c.need


def test_every_point_is_explained():
    d = graded(page=True)
    assert d.score == round(sum(p for p, _ in d.parts.values())) and all(0 <= p <= m for p, m in d.parts.values())
    text = deals.explain(d)
    assert all(n in text for n in deals.NAMES.values()) and d.why and "sub prețul cerut" in d.why[0]


@pytest.mark.parametrize("kw,why", [({"warn": ["zgârieturi pe ecran"]}, "în descriere sunt lucruri de lămurit"), ({"clash": ["titlul spune 256GB, descrierea 128GB"]}, "titlul spune 256GB, descrierea 128GB"),
                                    ({"seller": {"risk": 0.5, "why": ["cont OLX făcut acum 5 zile"]}}, "vânzător cu semne de risc"), ({"fake": (1, "se vând multe copii")}, "se vând multe copii")])
def test_one_doubt_means_c(kw, why):
    d = graded(page=True, **kw)
    assert d.grade == "C" and why in d.need


def test_two_serious_doubts_mean_d():
    d = graded(page=True, clash=["titlul spune altceva"], seller={"risk": 0.8, "why": ["cont nou"]})
    assert d.grade == "D" and not d.sendable


def test_probable_copy_or_low_profit_is_rejected():
    d = graded(page=True, fake=(2, "probabil copie: 20% din prețul originalului"))
    assert d.grade == "REJECT" and "probabil copie" in d.need[0]
    low = graded(price=2050, page=True)
    assert low.grade == "REJECT" and any(x.startswith(("profit net sub", "ROI sub")) for x in low.need)


def test_few_or_uncertain_comparables_are_never_sure():
    assert graded(comps=COMPS[:4], page=True).grade == "C"
    d = graded(title="iPhone 15 Pro 512GB", comps=[("iPhone 15 Pro", 2400 + 10 * i) for i in range(12)], page=True)
    assert d.grade == "C" and "anunțurile comparate nu spun toate ce configurație au" in d.need


def test_assumed_capacity_caps_the_grade_at_b():
    comps = [("iPhone 15 Pro 128GB", 2400 + 10 * i) for i in range(12)]
    d = graded(title="iPhone 15 Pro", comps=comps, page=True)
    assert d.grade == "B" and any("am socotit 128GB" in r for r in d.risks)


def test_unusually_cheap_is_suspicious():
    d = graded(price=850, page=True)                                      # 65% sub piață
    assert d.grade == "C" and any("neobișnuit de ieftin" in x for x in d.need) and any("țeapă" in r for r in d.risks)


def test_falling_market_and_slow_sales_block_a():
    assert graded(page=True, trend=-12).grade == "B" and graded(page=True, speed={"days": 30, "n": 9, "level": "produs"}).grade == "B"
    assert graded(page=True, trend=4, speed={"days": 4, "n": 9, "level": "produs"}).grade == "A"


def test_no_price_means_reject():
    an = study("iPhone 15 Pro 256GB", 1500, COMPS[:2])
    assert deals.grade(an).grade == "REJECT"


# ---------- bani ceruți înainte ----------
ASK = "cere bani înainte: trimit cu curier doar la achitarea unui avans de 100 lei"


def test_money_first_from_far_away_at_half_the_price_is_the_classic_scam():
    far, near, dear = graded(1000, page=True, warn=[ASK], road=(450, True)), graded(1000, page=True, warn=[ASK], road=(30, True)), graded(1500, page=True, warn=[ASK], road=(450, True))
    assert far.grade == "D" and "rețeta clasică de țeapă" in far.need[0] and graded(1000, page=True, warn=[ASK]).grade == "D"      # nu știm unde e: ca și cum ar fi departe
    assert near.grade == "C" and dear.grade == "C"                                                # aproape te duci personal; la un preț firesc întrebi
    assert near.sides["tranzacție"][0] == 2 and "cere bani înainte" in near.sides["tranzacție"][1]


def test_many_copies_and_another_serious_sign_is_not_worth_the_trip():
    fake = (1, "se vând multe copii: cere factura și verifică seria")
    assert graded(1000, page=True, fake=fake).grade == "C" and graded(1000, page=True, fake=fake, age=246).grade == "D"
