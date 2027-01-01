"""Radar 2.0, Market Price Intelligence: cele cinci prețuri, comparația doar pe aceeași configurație, catalogul, viteza de vânzare.
Cifrele așteptate sunt calculate de mână în comentarii, nu copiate din program."""
import time

import pytest

from radar import analyze, archive, catalog, identify as ident, pricing, survey
from radar.db import DB
from radar.models import normalize

CFG = {"scor": {"praguri": {"scor_min": 55, "incredere_min": 0.5, "roi_min": 25, "profit_net_min": 100}}, "profit": {"transport": 0, "curier": 0, "lei_pe_km": 0, "rezerva_risc_pct": 0.05, "reducere_preturi_cerute": 0.10}}
DAY = 86400


def ad(i, title, price, state="folosit", facts=""):
    return {"url": f"https://www.olx.ro/d/oferta/x-ID{i}.html", "title": title, "price": price, "source": "olx.ro", "state": state, "facts": facts}


def study(title, price, comps, facts="", state="folosit", **kw):
    lst = normalize({"url": "https://www.olx.ro/d/oferta/tinta-IDtt1.html", "title": title, "price": price, "location": "", "state": state, "facts": facts}, "t")
    return analyze.analyze(lst, [ad(i, *c) for i, c in enumerate(comps)], cfg=CFG, **kw)


def test_five_prices_are_different_things():
    # prețuri cerute 2000, 2100, 2200, 2300, 2400: mediana 2200, p25 2100
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)])
    v = an.prices
    assert v["cerut"] == 2200
    assert v["tranzactionare"] == 1980                                   # 2200 − 10%: estimare
    assert v["revanzare"] == 1935                                        # (2100 + 2200) / 2 × 0,9
    recond = round(0.05 * 1935, 2)                                       # stare neprecizată în titlu: 5% recondiționare
    assert v["minim"] == pytest.approx((1400 + recond) / 0.95, abs=0.02)
    # cumpărare: ca să rămână 25% din bani → 1935×0,95 / 1,25 − recondiționare
    assert v["cumparare"] == pytest.approx(1935 * 0.95 / 1.25 - recond, abs=0.02)
    assert an.profit.profit_net == pytest.approx(1935 - 1400 - recond - 0.05 * 1935, abs=0.02)
    assert v["cerut"] > v["tranzactionare"] > v["revanzare"] > v["minim"] > v["cumparare"] * 0.9


def test_disappeared_ads_lower_the_estimate_never_raise_it():
    comps = [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400)]
    low = study("iPhone 15 Pro 256GB", 1400, comps, gone=[1900, 1900, 1950, 2000, 2000])
    assert low.prices["tranzactionare"] == 1852.5 and low.prices["revanzare"] == 1852.5      # mediana 1950 − 5%
    high = study("iPhone 15 Pro 256GB", 1400, comps, gone=[2400] * 6)
    assert high.prices["revanzare"] == 1935
    assert study("iPhone 15 Pro 256GB", 1400, comps, gone=[1000] * 4).prices["revanzare"] == 1935      # sub 5 dispariții nu dovedesc nimic


def test_only_the_same_configuration_sets_the_price():
    comps = [("iPhone 15 Pro 256GB", p) for p in (2200, 2210, 2220, 2230, 2240)] + [("iPhone 15 Pro 128GB", 1900), ("iPhone 15 Pro Max 256GB", 2900), ("iPhone 15 256GB", 1700), ("Husa iPhone 15 Pro", 50),
             ("iPhone 15 Pro 256GB ecran spart", 900), ("iPhone 15 Pro", 2000)]
    an = study("iPhone 15 Pro 256GB", 1500, comps)
    assert an.estimate.median == 2220 and an.estimate.used == an.estimate.sure == 5


def test_unknown_capacity_is_priced_as_the_smallest():
    comps = [("iPhone 15 Pro 128GB", p) for p in (2000, 2010, 2020, 2030, 2040)] + [("iPhone 15 Pro 256GB", p) for p in (2400, 2410, 2420, 2430, 2440, 2450)]
    an = study("iPhone 15 Pro", 1400, comps)
    assert an.assumed == {"capacitatea": "128GB"} and an.gaps == [] and an.estimate.median == 2020
    few = study("iPhone 15 Pro", 1400, comps[3:])                       # doar două anunțuri cu 128 GB: nu sunt destule
    assert few.assumed == {"capacitatea": "256GB"}
    none = study("iPhone 15 Pro", 1400, [("iPhone 15 Pro", p) for p in (2000, 2010, 2020, 2030, 2040)])
    assert none.assumed == {} and none.gaps == ["capacitatea"]


def test_console_without_drive_info_is_priced_as_digital():
    comps = [("PS5 Slim digital", p) for p in (2000, 2010, 2020, 2030, 2040)] + [("PS5 Slim cu disc", p) for p in (2600, 2610, 2620, 2630, 2640)]
    assert study("PS5 Slim", 1300, comps).assumed == {"dacă are cititor de discuri": "digital"}
    only_disc = study("PS5 Slim", 1300, comps[5:])
    assert only_disc.assumed == {} and only_disc.gaps                     # nu știm cât costă varianta ieftină, deci rămâne o lipsă


def test_description_details_are_used_for_both_sides():
    comps = [("iPhone 15 Pro", p, "folosit", "256gb") for p in (2400, 2410, 2420, 2430, 2440)] + [("iPhone 15 Pro", p, "folosit", "128gb") for p in (2000, 2010, 2020, 2030, 2040)]
    an = study("iPhone 15 Pro", 1500, comps, facts="256gb")
    assert an.estimate.median == 2420 and not an.gaps and not an.assumed


def test_outliers_do_not_move_the_price():
    v = pricing.remove_outliers([100, 2000, 2050, 2100, 2150, 2200, 9000])
    assert v == [2000, 2050, 2100, 2150, 2200]


# ---------- catalogul ----------
@pytest.fixture
def db(tmp_path):
    return DB(tmp_path / "c.db")


def put(db, i, title, price, now, state="folosit"):
    return db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/p-ID{i}.html", "title": title, "price": price, "location": "", "state": state}, "t"), now=now)


def test_index_finds_the_same_product_whatever_the_title(db):
    now = int(time.time())
    put(db, "a1", "iPhone 14 Pro 128GB", 2000, now)
    me = ident.identify("Apple iPhone 14Pro 128")
    assert [x["price"] for x in db.similar(me)] == [2000]
    put(db, "a2", "VAND IPHONE 14 PRO, 128 gb", 2100, now)               # adăugat după construirea indexului
    put(db, "a3", "iPhone 15 Pro 128GB", 2600, now)
    put(db, "a4", "iPhone 14 Pro 128GB", 1900, now - 60 * DAY)           # prea vechi
    assert sorted(x["price"] for x in db.similar(me)) == [2000, 2100]
    assert db.similar(me, exclude_id="olx.ro:a1") and all(x["price"] != 2000 for x in db.similar(me, exclude_id="olx.ro:a1"))


def test_daily_catalog_keeps_price_history_per_configuration(db):
    now = int(time.time())
    for k in range(4):
        put(db, f"m{k}", "iPhone 14 128GB", 1500 + 10 * k, now)
        put(db, f"n{k}", "iPhone 14 256GB", 1800 + 10 * k, now)
    put(db, "x", "iPhone 14 128GB defect", 300, now)
    put(db, "y", "Husa iPhone 14", 30, now)
    assert catalog.update(db, now) == 2
    rows = {r["fp"]: (r["n"], r["med"]) for r in db.c.execute("SELECT fp, n, med FROM product_prices")}
    assert rows == {"apple 14 128gb": (4, 1515), "apple 14 256gb": (4, 1815)}
    assert catalog.history(db, "apple 14 128gb", now=now) == [(catalog.day(now), 4, 1515)]


def test_old_prices_are_rebuilt_once_with_the_price_of_that_day(db):
    now = (catalog.day() * DAY) + 12 * 3600
    for k in range(4):
        put(db, f"m{k}", "iPhone 14 128GB", 1500 + 10 * k, now - 6 * DAY)
        put(db, f"m{k}", "iPhone 14 128GB", 1300 + 10 * k, now - 2 * DAY)        # toți au ieftinit cu 200 lei acum două zile
        put(db, f"x{k}", "iPhone 14 128GB defect", 300, now - 6 * DAY)
    db.c.execute("INSERT INTO product_prices VALUES('apple 14 128gb',?,'folosit',9,1,999,1)", (catalog.day(now) - 3,))      # o zi notată atunci rămâne cum e
    assert catalog.backfill(db, now, since=0) == 5
    got = {catalog.day(now) - d: med for d, _, med in catalog.history(db, "apple 14 128gb", now=now)}
    assert got == {6: 1515, 5: 1515, 4: 1515, 3: 999, 2: 1315, 1: 1315}           # ziua de azi o scrie pasul zilnic
    assert catalog.backfill(db, now, since=0) == 0                                # a doua oară nu mai face nimic
    assert db.c.execute("SELECT first_day, last_day FROM products").fetchone()[:] == (catalog.day(now) - 6, catalog.day(now) - 1)


def test_a_small_sample_is_not_a_trend(db):
    d = catalog.day()
    for fp, n in (("apple 14 128gb", 60), ("apple 15 128gb", 6), ("lenovo 3 laptop", 60)):
        for k, med in enumerate((1000, 1000, 1020, 1060, 1100, 1120, 1150, 1180)):
            db.c.execute("INSERT INTO product_prices VALUES(?,?,'folosit',?,?,?,?)", (fp, d - 7 + k, n, med * 0.9, med, med * 1.1))
    assert catalog.moved(db, "apple 14 128gb") == (16.5, 1000, 1165, 7)           # mijlocul primelor două zile față de mijlocul ultimelor două
    assert catalog.trend(db, "apple 15 128gb") == 0.0                             # aceeași mișcare pe 6 anunțuri încape în împrăștierea prețurilor
    assert catalog.trend(db, "lenovo 3 laptop") is None                           # la laptopuri prețul ține de configurație


def test_lowest_and_mean_price_ignore_the_absurd_ones():
    an = study("iPhone 15 Pro 256GB", 1400, [("iPhone 15 Pro 256GB", p) for p in (2000, 2100, 2200, 2300, 2400, 9000)])
    assert (an.estimate.low, an.estimate.mean, an.estimate.median) == (2000, 2200, 2200)


def test_price_trend_needs_a_week_of_data(db):
    now, d = time.time(), catalog.day()
    for k, med in enumerate((2000, 2000, 1950, 1900, 1800, 1700)):
        db.c.execute("INSERT INTO product_prices VALUES('apple 14 128gb',?,'folosit',12,1,?,1)", (d - 10 + 2 * k, med))
        db.c.execute("INSERT INTO product_prices VALUES('apple 14 256gb',?,'folosit',5,1,?,1)", (d - 10 + 2 * k, med))
    assert catalog.trend(db, "apple 14 128gb", now=now) == -12.5          # de la 2000 la 1750
    assert catalog.trend(db, "apple 14 256gb", now=now) == 0               # pe date reale, cu 5–7 anunțuri „scădeau” cu 36% în 8 zile produse care nu se mișcaseră
    assert catalog.trend(db, "altceva", now=now) is None and catalog.trend(db, "", now=now) is None


def test_old_daily_prices_go_to_the_archive_not_to_the_bin(db):
    d = catalog.day()
    for k in range(95, 110):
        db.c.execute("INSERT INTO product_prices VALUES('apple 14 128gb',?,'folosit',5,1,2000,1)", (d - k,))
    before = db.c.execute("SELECT COUNT(*) FROM product_prices").fetchone()[0]
    catalog.prune(db)
    left = db.c.execute("SELECT COUNT(*) FROM product_prices").fetchone()[0]
    assert left == sum((d - k) % 7 == 0 for k in range(95, 110)) and archive.pending(db) == before - left


# ---------- viteza de vânzare ----------
def test_selling_speed_from_ads_that_disappear(db):
    now = int(time.time())
    for k in range(10):                                                   # 10 anunțuri verificate după 4 zile, 5 dispărute
        survey.record(db, {"id": f"s{k}", "fp": "apple 14 128gb", "brand": "apple", "topic": "telefoane", "price": 1500, "med": 1600, "first": now - 4 * DAY}, k < 5, now)
    # Modelul se aștepta la 4 dispărute din 10 (40%); au fost 5, deci produsul merge cu ~4% mai repede decât telefoanele în general, nu cu 25%: zece verificări dovedesc puțin.
    # Calcul de mână: 0,0584 × 1,43 × 1,036 × 2,93 = 0,2535 pe zi^0,58; (ln2 / 0,2535)^(1/0,58) = 5,7 zile
    assert survey.speed(db, "apple 14 128gb", "apple", "telefoane", now) == {"days": 5.7, "n": 10, "level": "produs"}
    assert survey.speed(db, "altul", "apple", "telefoane", now) == {}      # pe categorie cerem 25 de verificări
    assert survey.gone_prices(db, "apple 14 128gb", now=now) == [1500] * 5
    assert survey.gone_prices(db, "") == []


def test_survey_picks_ordinary_ads_at_ordinary_prices(db):
    now = int(time.time())
    for k in range(6):
        put(db, f"q{k}", "iPhone 14 128GB", 1500, now - 2 * DAY)
    put(db, "cheap", "iPhone 14 128GB", 700, now - 2 * DAY)
    db.c.execute("INSERT INTO product_prices VALUES('apple 14 128gb',?,'folosit',6,1500,1500,1500)", (catalog.day(now),))
    got = survey.pick(db, 20, now)
    assert len(got) == 6 and all(x["price"] == 1500 and x["fp"] == "apple 14 128gb" for x in got)
    for x in got:
        survey.record(db, x, False, now)
    assert survey.pick(db, 20, now) == [] and len(survey.pick(db, 20, now + 5 * DAY)) == 0        # cele active se verifică din nou abia când prețul e proaspăt


# ---------- garanția (măsurată pe 1.658 de telefoane, 1 ianuarie 2027) ----------
def _phone_market(title_extra="", n=10, shops=5, base=1500):
    from radar.analyze import analyze
    from radar.models import normalize
    lst = normalize({"url": "https://www.olx.ro/d/oferta/x-IDx.html", "title": "iPhone 13 128GB" + title_extra, "price": 900, "location": "Pitesti", "state": "folosit"}, "t")
    comps = [{"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": f"iPhone 13 128GB {'garanție 12 luni' if i < shops else 'stare bună'} nr {i}", "price": base + 20 * i, "source": "olx.ro", "state": "folosit"} for i in range(n)]
    return analyze(lst, comps, cfg={"profit": {"transport": 20, "curier": 20}})


def test_a_shop_warranty_is_taken_out_of_the_market_price():
    from radar import analyze as A
    plain, mixed = _phone_market(shops=0), _phone_market(shops=5)
    assert plain.estimate.median == 1590 and 0.90 * 1590 < mixed.estimate.median < 1590
    shown = [e for e in mixed.estimate.evidence if e.get("why")]
    assert shown and all(e["why"] == "cu garanție" and e["price"] == pytest.approx(e["asked"] / A.WARRANTY, abs=0.01) for e in shown) and mixed.estimate.brought == 0
    assert "cu garanție – https" in A.alert_text(__import__("radar.models", fromlist=["normalize"]).normalize({"url": "https://www.olx.ro/d/oferta/x-IDx.html", "title": "iPhone 13 128GB", "price": 900, "location": "", "state": "folosit"}, "t"), mixed)
    assert _phone_market(" cu garanție 2 ani", shops=5).estimate.median == 1590          # și al tău are garanție: se compară ca atare


@pytest.mark.parametrize("title, has", [("iPhone 13 128GB garanție 12 luni", True), ("iPhone 13 128GB fără garanție", False), ("iPhone 13 128GB garantat original", False), ("iPhone 13 fără cutie și factură", False),
                                        ("iPhone 13 fără încărcător, cu cutie și factură", False), ("Samsung S23 garanție expirată", False), ("iPhone 13, nu are garanție", False), ("iPhone 13 cu garanția valabilă", True)])
def test_no_warranty_is_not_a_warranty(title, has):
    from radar.identify import identify
    assert ("garanție" in identify(title).accessories) is has


def test_a_missing_box_is_not_listed_as_included():
    from radar.identify import identify
    assert identify("iPhone 13 fără cutie și factură").accessories == [] and identify("iPhone 13 fără încărcător, cu cutie și factură").accessories == ["cutie", "factură"]
