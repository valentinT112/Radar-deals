"""Radar 3.0, faza 2: titluri pe care botul nu le citea. Toate sunt inventate, după tiparele văzute în anunțuri."""
import pytest

from radar import identify as I


def fp(title):
    x = I.identify(title)
    return "" if x.high_risk or x.broken else x.fingerprint


@pytest.mark.parametrize("a, b", [
    ("iPhone12Plus Rose 128GB", "iPhone 12 Plus 128GB"), ("iPhone13Pro_256 _Graphite", "iPhone 13 Pro 256GB"), ("Iphone14 ProMax 256gb gold", "iPhone 14 Pro Max 256GB"), ("IiPhone 13 128 gb", "iPhone 13 128GB"),
    ("iPhone 13 / 128 GB / Bat. 85% / Garantie", "iPhone 13 128GB"), ("iPhone 13/128GB", "iPhone 13 128GB"), ("iPhone 14 256GB Baterie Originala:81% Pret fix", "iPhone 14 256GB"), ("Redmi Note 12 / 256", "Redmi Note 12 256GB"),
    ("Vand PlayStation5 digital", "PS5 Digital"), ("Ps5 cu disk si doua manete", "PS5 disc"), ("Xbox seres S 512 gb", "Xbox Series S 512GB"), ("Samsung Galaxi 6 flip 256gb", "Samsung Galaxy Z Flip 6 256GB"),
    ("Placa video RTX 3070 Gigabyte", "RTX 3070"), ("RTX 3070 Ti Asus TUF", "Placa video RTX 3070 Ti"), ("Placa video rtx 3090 strix oc 24gb asus rog", "RTX 3090 placa video"),
    ("Garmin phenix 7 x", "Garmin Fenix 7X"), ("MacBook Pro 14 M2 Pro 16GB SSD 512GB", "Macbook Pro 14 inch M2 Pro 16GB/512GB"), ("Ipad A 16 128 GB", "iPad 11 128GB 2025"),
    ("iPad Pro 11 gen 3 256GB", "iPad Pro 11 M1 256GB"), ("iPad Pro 12.9 2018 256GB", "iPad Pro 12,9 inch gen 3 256GB"), ("Sony Xperia 5 III 128GB", "Sony Xperia 5 mark III 128gb"), ("Dyson Gen5 Detect", "aspirator dyson gen 5")])
def test_two_ways_of_writing_the_same_product(a, b):
    assert fp(a) and fp(a) == fp(b)


@pytest.mark.parametrize("a, b", [("Garmin Fenix 7X", "Garmin Fenix 7"), ("iPad Pro 11 gen 2 256GB", "iPad Pro 12.9 gen 2 256GB"), ("PS5 disc", "PS5 digital"), ("Nintendo Switch", "Nintendo Switch OLED"), ("Nintendo Switch", "Nintendo Switch 2"),
                                  ("Laptop Asus TUF i5-11400H RTX 3050", "Placa video RTX 3050 Asus TUF"), ("Specialized Rockhopper Comp 2021", "Specialized Rockhopper Sport 2021"), ("Logitech G Pro X Superlight", "Logitech G Pro X Superlight 2"),
                                  ("Tissot Seastar 1000 Powermatic 80", "Tissot Seastar 1000 chronograph"), ("Samsung S24 12/256", "Samsung S24 8/128")])
def test_variants_that_must_never_be_compared(a, b):
    assert I.match(I.identify(a), I.identify(b))[0] != "exact"


def test_a_shop_called_service_is_not_a_repair_ad():
    assert not I.identify("iPhone 13 Pro 128Gb 2 Ani Garantie Gsm Store&Service").high_risk and I.identify("Service telefoane iPhone 13").high_risk


@pytest.mark.parametrize("title, gap", [("Vand Nintendo Switch", "Lite"), ("JBL Partybox", "numărul"), ("Bicicleta Scott Spark", "versiunea"), ("Bicicleta Scott Spark", "anul")])
def test_what_is_missing_is_said(title, gap):
    assert any(gap in g for g in I.identify(title).gaps)


@pytest.mark.parametrize("title", ["Nintendo Switch Neon 32GB", "Consola Nintendo Switch V2 cu joy-con"])
def test_a_standard_switch_has_no_gap(title):
    assert I.identify(title).fingerprint and not I.identify(title).gaps


@pytest.mark.parametrize("title", ["Dulap IKEA alb 80x180 cm", "Aspirator Bosch 2100 wati", "Uscator rufe Bosch seria 8", "Tractoras gazon MTD 22 cai", "Joc Nintendo Switch Mario", "Husa Nintendo Switch", "MTB 27er negru"])
def test_sizes_and_powers_are_not_models(title):
    assert not I.identify(title).fingerprint


def test_a_wheel_with_pedals_is_not_a_bundle_with_a_console():
    assert I.identify("Volan Logitech G29 + Pedale + Schimbator (PS5 / PS4 / PC)").fingerprint == "logitech g29"


def test_a_bar_code_names_the_product(tmp_path):
    from radar import catalog, shopdb
    from radar.db import DB
    db = DB(tmp_path / "e.db")
    shopdb.record(db, "tp:1", "magazin", "Bosch GSR 12V-15 solo", "https://m.ro/1", 300, ean="4006381333931")
    assert catalog.valid_ean("4006381333931") and not catalog.valid_ean("4006381333932") and not catalog.valid_ean("0712345678")
    assert catalog.by_ean(db, "2 x 4006381333931 bucati") == "Bosch GSR 12V-15 solo" and catalog.by_ean(db, "4006381333932") == "" and catalog.by_ean(db, "fara cod") == ""


def test_a_pallet_list_with_bar_codes(tmp_path, monkeypatch):
    import scanner
    from radar import shopdb
    from radar.db import DB
    db = DB(tmp_path / "p.db")
    shopdb.record(db, "tp:1", "magazin", "Bosch GSR 12V-15 solo", "https://m.ro/1", 300, ean="4006381333931")
    monkeypatch.setattr(scanner, "DBX", db)
    asked = []
    monkeypatch.setattr(scanner, "estimate_price", lambda st, cfg, q: asked.append(q) or (200, 9))
    out = scanner.palet_text({}, {}, "/palet 500\n4006381333931;3\n2 x Makita DHP484")
    assert "Bosch" in asked[0] and "Makita" in asked[1] and "3× Bosch GSR 12V-15 solo" in out


@pytest.mark.parametrize("title, want", [
    ("iPhone 12 64GB baterie nouă", "apple 12 64gb"), ("iPhone 13 Pro Max 256GB | Baterie Nouă 100% | Garanție", "apple 13 max pro 256gb"), ("iPhone 12 negru 64gb baterie schimbată", "apple 12 64gb"),
    ("Appel watch seria 10 46mm", "apple watch10 ceas"), ("MacBook Neo 8/256", "apple macbook neo 256gb"), ("Macbook Neo 13 inch 512GB", "apple macbook neo 512gb"), ("AirPods Max USB-C (A3184)", "apple max casti"),
    ("Aspirator robot DEEBOT T20 OMNI Ecovacs6000Pa", "ecovacs t20"), ("Aspirator Dreame N20 Steam 17000Pa", "dreame n20"), ("Aspirator robot Proscenic Q10, compatibil Google Home", "proscenic q10"), ("Air fryer Cosori CS158", "cosori cs158")])
def test_third_round_of_real_mistakes(title, want):
    """Greșeli găsite pe 218 titluri nevăzute, la 1 ianuarie 2027: telefoane cu bateria schimbată luate drept baterii, puterea de aspirare luată drept model."""
    assert I.identify(title).fingerprint == want


@pytest.mark.parametrize("title", ["Baterie iPhone 12 64GB nouă", "iPhone 7 și iPhone X 64gb", "Teava, tub aspirator Dyson V12", "Docking station Lenovo Thunderbolt 4", "Ebike Amflow PL Carbon DJI Avinox M1"])
def test_these_are_not_one_known_product(title):
    assert not I.identify(title).fingerprint


def test_a_vacuum_sold_with_its_tube_is_still_a_vacuum():
    assert I.identify("Aspirator Dyson V12 cu tub nou").fingerprint == "dyson v12"
