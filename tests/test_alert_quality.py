"""Alerte greșite reale, 20–22.12.2026: accesorii judecate ca produse întregi, ani amestecați, dubluri."""
import pytest

import scanner
from radar.identify import identify, match
from tests.test_bot_pipeline import CFG, alerts, bot, market  # noqa: F401


@pytest.mark.parametrize("acc,whole", [
    ("Sticla spate originală noua Apple iPhone 16 Pro Max Natural", "iPhone 16 Pro Max 256GB"),
    ("Bol de mixare pentru Thermomix TM7 - nou, original, sigilat", "Thermomix TM7"),
    ("Card de expansiune SSD Seagate Storage Expansion Card 1TB pentru Xbox Series X", "Xbox Series X"),
    ("Xbox Series X Card de Expansiune 1Tb", "Consola Xbox Series X 1TB"),
    ("Memorie Seagate Xbox Series X/S Storage Expansion Card 1 TB SSD", "Xbox Series X"),
    ("Volan Logitech Driving Force G29 pentru Playstation 5", "PlayStation 5"),
    ("Thrustmaster T300 Ferrari Integral Alcantara – PS5 / PS4 / PC", "PS5"),
    ("Super Mario 3D All-Stars - Sigilat Nintendo Switch / Switch 2", "Nintendo Switch 2"),
    ("PSVR2 pentru PS5", "Consola PS5"),
    ("PSVR , Move Motion Ps4, Ps5 Accesorii", "PS5"),
    ("PlayStation Portal Remote Player pentru PS5 black", "PS5"),
    ("PlayStation Portal", "PlayStation 5"),
    ('Magic Keyboard pentru iPad Air 13"/Sigilata', "iPad Air 13"),
    ("Valiză / Cutie transport Milwaukee M18 HKP", "Milwaukee M18 HKP"),
    ("Macbook Air 13 2020", "MacBook Air 13 M4"),
    ("PSVR2 pentru PS5", "Volan Logitech G29 pentru PS5"),
])
def test_accessory_never_matches_whole_product(acc, whole):
    assert match(identify(acc), identify(whole))[0] != "exact"
    assert match(identify(whole), identify(acc))[0] != "exact"


@pytest.mark.parametrize("title", [
    "Vand iPhone 14 Pro Max 256GB cu husa si cutie", "Consola PlayStation 5 Disc Sigilată Garantie", "Sony PlayStation 5 Slim",
    "Apple iPhone 15 Pro Blue Titanium", "Microsoft Xbox Series X impecabil", "Telefon Samsung Galaxy S24 Ultra 256 GB",
    "Playstation 5 cu GTA 6", "Robot bucatarie Thermomix TM6", "Consola Nintendo Switch OLED", "iPad Pro 11 M4 cu Magic Keyboard",
    "Laptop Apple MacBook Pro 14 M3", "Placa video Gigabyte RTX 3070 8GB", "Bormasina Bosch GSR 18V-55 cu 2 acumulatori",
    "PS5 si PS VR2", "Camera foto Canon EOS 2000D", "Camera GoPro HERO6", "Hope Amanet P13 / iPhone 14 / 128 GB",
    "Vând Nintendo switch oled full accesorii+Zelda", "BMW 320d Xenon Navi Incalzire volan", "Golf 6 VW 1.6 tdi comenzi pe volan",
    "Uscator profesional pentru par dyson supersonic hd07", "***STAR*** Shop: Iphone 15 Pro 5G - 128GB", "Vand iPhone 13 pentru ca mi-am luat altul"])
def test_whole_products_are_not_accessories(title):
    i = identify(title)
    assert not i.accessory and i.identifiable


def test_wheel_size_is_not_a_model():
    assert not identify("Vând bicicleta cube în stare buna are roti de 29").identifiable
    assert identify("Bicicleta Cube Aim 29").brand == "cube"


def test_same_age():
    comps = [{"title": "BMW 320d", "year": "2015"}, {"title": "BMW 320d 2004", "year": ""}, {"title": "BMW 320d", "year": ""}]
    me = {"title": "Bmw 320d 150 cp an fabricație 2003", "year": ""}
    assert [c["title"] for c in scanner.same_age(me, comps)] == ["BMW 320d 2004", "BMW 320d"]
    assert [c["title"] for c in scanner.same_age(me, comps, strict=True)] == ["BMW 320d 2004"]
    assert scanner.same_age({"title": "iPhone 14"}, comps) == comps
    assert scanner.same_age({"title": "BMW 320d"}, comps, strict=True) == []


def test_one_listing_from_many_searches_is_sent_once(bot):  # noqa: F811
    st, page, sent = bot
    cfg = {**CFG, "searches": [{"name": f"Căutare {i}", "q": "bosch gsr 18v", "cerere": "mare"} for i in range(4)]}
    scanner.scan_once(cfg, st)
    cheap = {"url": "https://www.olx.ro/d/oferta/x-IDdup1.html", "title": "Bormasina Bosch GSR 18V-55 cu 2 acumulatori",
             "price": 600, "location": "Pitesti", "promoted": False, "year": "", "km": ""}
    page["ads"] = market([cheap, {**cheap, "url": "https://www.olx.ro/d/oferta/x-IDdup2.html"}])
    scanner.scan_once(cfg, st)
    assert len(alerts(sent)) == 1


@pytest.mark.parametrize("a,b,same", [
    ("Dyson Airwrap Complete", "Vand Dyson Airwrap Complete ca nou", True), ("Dyson Supersonic", "Dyson Airstrait", False),
    ("Espressor De’Longhi Magnifica S", "Delonghi Magnifica S negru", True), ("DeLonghi Magnifica S", "DeLonghi Magnifica Evo", False),
    ("DeLonghi Magnifica", "DeLonghi Magnifica Evo", False), ("Robot aspirator Dreame D9", "Aspirator robot Dreame D9 alb", True),
    ("Robot aspirator Dreame D9", "Dreame L10 Plus", False), ("Trotineta Aovopro ES80", "Aovo ES80 trotineta", True)])
def test_new_brands_and_lines(a, b, same):
    assert (match(identify(a), identify(b))[0] == "exact") == same


def test_repair_poc():
    from radar import repair
    assert repair.fault("iPhone 13 Pro display spart") == "ecran" and repair.fault("Thermomix TM5 defect") == "nespecificat"
    for t in ("Ecran iPhone 13 defect", "iPhone 12 blocat icloud defect", "iPhone 13 impecabil", "PS5 defect pentru piese"):
        assert not repair.fault(t)
    assert repair.repair_budget(500, 1500) == 725
