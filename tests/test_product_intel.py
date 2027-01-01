"""Radar 2.0, Product Intelligence: curățarea titlului, identitatea, amprenta, potrivirea variantelor, detaliile din descriere.
Titlurile sunt inventate, în stilul celor reale: în repo-ul public nu punem anunțurile oamenilor."""
import pytest

from radar import adcheck, catalog, details, fakes, identify as ident, titles


def idt(title, facts=""):
    return ident.identify(details.full(title, facts))


@pytest.mark.parametrize("title,brand,codes,variants,storage", [
    ("Vând iPhone 14Pro 256 GB negru, bateria 89%", "apple", {"14"}, {"pro"}, {"256gb"}),
    ("Iphone 14 + husa si folie", "apple", {"14"}, set(), set()),                       # „+” înseamnă „și”, nu Plus
    ("iPhone 15 Plus 128GB", "apple", {"15"}, {"plus"}, {"128gb"}),
    ("iphone 17 e 256gb", "apple", {"17e"}, set(), {"256gb"}),
    ("Se vinde Samsung Galaxy S24 FE 8/256GB", "samsung", {"s24"}, {"fe"}, {"256gb"}),  # „Se vinde” nu e varianta SE
    ("Samsung S23FE 128", "samsung", {"s23"}, {"fe"}, {"128gb"}),
    ("PlayStation 5 1TB", "sony", {"ps5"}, {"slim"}, set()),                            # PS5 cu 1 TB există doar ca Slim
    ("PlayStation 5 PRO 2 TB plus un joc", "sony", {"ps5"}, {"pro"}, set()),
    ("Xbox Series S 512GB", "xbox", {"seriess"}, set(), {"512gb"}),
    ("DJI Mavic Mini, stare buna", "dji", {"mini1"}, set(), set()),
    ("Drona DJI Mini 2 SE", "dji", {"mini2"}, {"se"}, set()),
    ("Bormasina Bosch GSR 18V-55 cu 2 acumulatori", "bosch", None, set(), set()),
    ("ThinkPad T480 i5 16GB RAM 512GB SSD", "lenovo", {"t480"}, set(), {"512gb"}),
])
def test_identity(title, brand, codes, variants, storage):
    a = idt(title)
    assert a.brand == brand and a.variants == variants and a.storage == storage and a.identifiable
    if codes is not None:
        assert a.codes == codes


@pytest.mark.parametrize("title", ["Organizator premium pentru Dyson Airwrap", "Vand cutii iPhone 13", "Scaun Kukirin G2", "Husa Samsung S24 Ultra", "Navigatie Skoda Octavia 2", "Landou Cybex Priam", "Motor Kukirin G2 Max"])
def test_accessories_and_parts_are_not_the_product(title):
    assert idt(title).accessory and not catalog.keys(idt(title))


@pytest.mark.parametrize("title,missing", [("iPhone 15 Pro", "capacitatea"), ("PS5 Slim", "dacă are cititor de discuri"), ("DJI Mini Fly More", "generația"), ("DJI Osmo Action", "generația"), ("Dyson Airwrap nou", "modelul exact (HS01, HS05 sau mai nou)"),
                                           ("MacBook Air M2 256GB", "mărimea ecranului"), ("Bicicleta Cube Aim SL", "anul")])
def test_gaps_are_named(title, missing):
    a = idt(title)
    assert missing in a.gaps and a.certainty < 0.8


def test_memory_is_split_in_ram_and_storage():
    t = titles.clean("Xiaomi 13T 8GB RAM 256GB")
    assert (t.ram, t.storage) == ({"8gb"}, {"256gb"})
    t = titles.clean("Laptop HP 15 i5-1235U 16GB, SSD 512GB")
    assert (t.ram, t.storage) == ({"16gb"}, {"512gb"})


# produse care NU au voie să fie comparate între ele, oricât de mult seamănă titlurile
DIFFERENT = [("iPhone 14 128GB", "iPhone 14 Plus 128GB"), ("iPhone 14 Pro 128GB", "iPhone 14 Pro Max 128GB"), ("iPhone 14 Pro 128GB", "iPhone 14 Pro 256GB"), ("iPhone 12", "Apple Watch 12"), ("iPhone 13 mini", "iPhone 13"),
             ("Samsung S24", "Samsung S24 Ultra"), ("Samsung S23 FE", "Samsung S23"), ("Samsung A14 4G", "Samsung A14 5G"), ("PS5 Slim", "PS5 Pro"), ("PS5 Slim Digital", "PS5 Slim cu disc"), ("Xbox Series S", "Xbox Series X"), ("Xbox One S", "Xbox Series S"),
             ("Nintendo Switch OLED", "Nintendo Switch Lite"), ("Nintendo Switch 2", "Nintendo Switch OLED"), ("RTX 4070", "RTX 4070 Ti"), ("RTX 4070 Super", "RTX 4070"), ("RTX 3070 8GB", "PC gaming Ryzen 5 5600 RTX 3070"),
             ("MacBook Air M1 2020", "MacBook Air M2"), ("MacBook Pro 14 M1 Pro", "MacBook Pro 14 M1 Max"), ("DJI Mini 3", "DJI Mini 3 Pro"), ("DJI Mini 2", "DJI Mini 2 Fly More Combo"), ("DJI Mavic Mini", "DJI Mini 2"),
             ("Dyson V11", "Dyson V15"), ("DeLonghi Magnifica S", "DeLonghi Magnifica Evo"), ("Makita DHP484 solo", "Makita DHP484 cu 2 acumulatori"), ("Bosch GSR 18V-55", "Bosch GSB 18V-55"), ("Garmin Fenix 7", "Garmin Fenix 7 Pro"),
             ("Apple Watch Series 9 41mm", "Apple Watch Series 9 45mm"), ("iPad Air 4", "iPad Air 5"), ("Casti Sony WH-1000XM4", "Casti Sony WF-1000XM4"), ("Sony WH-1000XM4", "Sony WH-1000XM5"), ("Kukirin G2", "Kukirin G2 Max"),
             ("JBL Charge 5", "JBL Flip 5"), ("iPhone 14 display spart", "iPhone 14"), ("Husa iPhone 14", "iPhone 14"), ("Steam Deck LCD 256GB", "Steam Deck OLED 512GB")]


@pytest.mark.parametrize("a,b", DIFFERENT)
def test_incompatible_variants_never_match(a, b):
    for x, y in ((a, b), (b, a)):
        assert ident.match(idt(x), idt(y))[0] != "exact"


@pytest.mark.parametrize("a,b", [("iPhone 14 Pro 128GB negru", "Vând iPhone 14 Pro, 128 gb, garantie"), ("PlayStation 5 Slim 1TB cu disc", "Consola Sony PS5 slim disc edition"), ("Samsung Galaxy S24 Ultra 256GB", "S24 Ultra 256 Samsung impecabil"),
                                 ("Nintendo Switch OLED alb", "Consola Nintendo Switch OLED"), ("Dyson V15 Detect Absolute", "Aspirator Dyson V15 Detect"), ("Kukirin G2 Max", "Trotineta electrica Kukirin G2 Max")])
def test_same_product_matches_both_ways(a, b):
    assert ident.match(idt(a), idt(b))[0] == ident.match(idt(b), idt(a))[0] == "exact"


def test_unknown_capacity_lowers_the_confidence():
    assert ident.match(idt("iPhone 15 Pro"), idt("iPhone 15 Pro 256GB"))[1] == 0.7
    assert ident.match(idt("iPhone 15 Pro 256GB"), idt("iPhone 15 Pro 256GB blue"))[1] == 0.95


def test_fingerprint_is_the_same_however_the_title_is_written():
    a = {idt(t).fingerprint for t in ("iPhone 14 Pro 128GB negru", "Vând IPHONE 14PRO, 128 Gb!!", "Apple iPhone 14 Pro 128 gb + husa", "iPhone 14 Pro - 128GB - bateria 91%")}
    assert a == {"apple 14 pro 128gb"}
    assert idt("Husa iPhone 14 Pro").fingerprint == "" and idt("Vand telefon bun").fingerprint == ""


# ---------- descrierea completează titlul ----------
@pytest.mark.parametrize("title,desc,want", [
    ("iPhone 15 Pro", "Vând telefonul, are 256 GB și baterie 90%.", "256gb"),
    ("iPhone 15 Pro", "128GB sau 256GB, la alegere", ""),                                  # două capacități: nu ghicim
    ("iPhone 15 Pro", "Accept schimb cu Samsung S24 512GB", ""),                          # capacitatea altui telefon
    ("iPhone 15 Pro", "Stare bună. Alte produse: iPhone 14 128GB", ""),
    ("PS5 Slim", "Consola cu unitate de disc, 2 manete", "disc"),
    ("PS5 Slim", "Varianta digitală, fără disc", "digital"),
    ("Apple Watch Series 9", "carcasa de 45 mm, versiunea cu sim", "45mm lte"),
    ("Drona DJI Mini", "DJI Mini 3 Pro cu telecomandă", "mini 3 pro"),
    ("Dyson Airwrap", "modelul HS05, complet", "hs05"),
    ("Makita DHP484", "se vinde fără acumulatori", "solo"), ("Makita 9557", "se vinde fără acumulatori", "")])
def test_description_fills_what_the_title_lacks(title, desc, want):
    assert details.facts(title, desc)[0] == want


def test_description_contradicting_the_title_is_reported():
    _, clash = details.facts("iPhone 15 Pro 256GB", "Telefonul are 128GB, merge perfect")
    assert clash and "256GB" in clash[0] and "128GB" in clash[0]
    assert details.facts("iPhone 15 Pro 256GB", "Telefonul are 256GB, merge perfect")[1] == []


def test_seller_account_age():
    assert details.account_days({"created": "2026-12-01T10:00:00+02:00", "name": "Ion"}, now=1798761600) in (30, 31)
    assert details.account_days({}) is None and details.account_days(None) is None
    assert details.seller_risk(None)["risk"] == 0 and details.seller_risk(3, 40)["risk"] == 0.8 and details.seller_risk(2000, 60)["risk"] == 0


# ---------- copii ----------
def test_probable_copies():
    pods, watch, phone = idt("Casti AirPods Pro 3 sigilate"), idt("Apple Watch Series 11 46mm"), idt("iPhone 15 128GB")
    assert fakes.check(pods, 150, "nou", 950)[0] == 2 and fakes.check(pods, 800, "nou", 950)[0] == 0
    assert fakes.check(pods, 650, "nou", 950)[0] == 1 and fakes.check(pods, 650, "nou", 950, signs=1)[0] == 2
    assert fakes.check(watch, 320, "nou", 1900)[0] == 2 and fakes.check(watch, 1200, "folosit", 1900)[0] == 0
    assert fakes.check(phone, 500, "nou", 2500) == (0, "")              # telefoanele au alte reguli
    assert fakes.check(pods, 150, "nou", None) == (0, "")
    assert fakes.hints("AirPods Pro 3", "Calitate AAA, la mai multe bucăți reducere, merg și pe Android") >= 2
    assert fakes.hints("AirPods Pro 3", "Cumpărate de la iStyle în martie, le vând fiindcă am primit altele.") == 0


def test_one_earbud_working_is_a_defect():
    assert adcheck.judge("Funcționează doar o cască, cea stângă", "AirPods Pro 3", 200)[0] == "merge doar o cască"
    assert adcheck.judge("Funcționează perfect ambele căști", "AirPods Pro 3", 900)[0] == ""


# ---------- ce am învățat din verificarea de mână a ofertelor reale (1 ianuarie 2027) ----------
@pytest.mark.parametrize("title,brand,codes,storage", [
    ("Placa video GTX 1070", "nvidia", {"1070"}, set()), ("XFX RX 580 8GB", "amd", {"580"}, {"8gb"}), ("Procesor i5 12400F", "intel", {"12400f"}, set()),
    ("Kit memorie RAM DDR5 6000MHz 32GB (2x16GB)", "ram", {"ddr5"}, {"32gb"}), ("DDR4 ECC RDIMM 16GB x 8", "ram", {"ddr4"}, {"128gb"}),
    ("Volan Logitech G920 PC si Xbox", "logitech", {"g920"}, set()), ("Tastatura mecanica Corsair K100 RGB, switch OPX", "corsair", {"k100"}, set()),
    ("Insta360 X4", "insta360", {"x4"}, set()), ("Drona Holy Stone HS720E 4K", "holy-stone", {"hs720e"}, set()), ("iPhone XR 64GB", "apple", {"iphonexr"}, {"64gb"}),
    ("Laptop Dell Latitude 5490 SSD 256GB", "dell", {"5490"}, {"256gb"}), ("Samsung Galaxy S24 SM-S921B 128GB", "samsung", {"s24"}, {"128gb"}), ("Trotineta Kugoo Kirin M4 Pro", "kukirin", {"m4"}, set())])
def test_more_products_are_recognised(title, brand, codes, storage):
    a = idt(title)
    assert (a.brand, a.codes, a.storage) == (brand, codes, storage) and a.identifiable and catalog.keys(a) and a.query


def test_unknown_brand_is_identified_by_its_maker_code():
    a, b = idt("Purificator Zorblax AP400X2 alb"), idt("Zorblax AP400X2, purificator de aer, nou")
    assert a.brand == "cod" and a.codes == {"ap400x2"} and ident.match(a, b)[0] == "exact"
    assert idt("Pompa apa 2200W").brand == "" and idt("Friteuza 1700W 5L").brand == ""


@pytest.mark.parametrize("title", ["PS4 Saga of the Lost Kingdom", "Google Pixel 11 256GB si Pixel 10a 256GB", "Cybex Priam doar landou", "kukirin g2 max cadru", "Hilti te 7, te 6, te 30 pret de la", "Placa de baza Asus + procesor i5 12400F, pachet"])
def test_not_a_single_whole_product(title):
    assert idt(title).accessory


def test_incomplete_computer_has_no_price():
    assert not idt("PC gaming Ryzen 5 7600X RTX 5060, fara placa video si ram").identifiable


@pytest.mark.parametrize("a,b", [("Nikon D5300 body", "Nikon D5300 cu obiectiv 18-55"), ("Husqvarna 365 Special", "Husqvarna 365 X-Torq"), ("Cybex Balios S 3 in 1", "Cybex Balios S doar sport"), ("Cybex Sirona", "Cybex Sirona SX2"), ("Samsung Tab A 8.0", "Samsung Tab A8"),
                                 ("Trek Slash 9", "Trek Slash 9.8"), ("Makita DHP484 solo", "Makita DHP484"), ("Memorie DDR4 16GB", "Memorie DDR5 16GB"), ("Memorie RAM laptop DDR4 16GB", "Memorie RAM DDR4 16GB"), ("Philips seria 9000 epilator", "Philips 9000 periuta de dinti")])
def test_category_rules_keep_different_things_apart(a, b):
    assert ident.match(idt(a), idt(b))[0] != "exact" and ident.match(idt(b), idt(a))[0] != "exact"


@pytest.mark.parametrize("title,missing", [("Nikon D5300", "dacă are și obiectiv"), ("Cybex Priam", "ce conține setul"), ("Bosch GSB 18V-21", "cu sau fără acumulator"), ("iPhone SE 64GB", "generația")])
def test_category_gaps(title, missing):
    assert missing in idt(title).gaps


def test_vehicles_without_year_are_not_products():
    assert ident.vehicle("Vand atv linhai 300cc 4x4") and ident.vehicle("Motocicleta Yamaha 600") and not ident.vehicle("ATV electric pentru copii") and not ident.vehicle("Scuter electric Xiaomi")


# ---------- descrierea ----------
@pytest.mark.parametrize("desc,why", [
    ("telefonul are baypas, merge folosit doar prin wifi", "ocolire de blocare"), ("Are MDM, se resetează automat", "ocolire de blocare"), ("Are pixeli morți pe partea stângă", "pixeli morți"),
    ("mici zgârieturi și ecranul ciobit jos", "ecran sau spate ciobit"), ("doar că e spart față și spate", "spart față sau spate"), ("Face ID nefuncțional, în rest ok", "fără Face ID"),
    ("se aude dar nu se vede imaginea pe TV", "fără imagine"), ("am uitat parola de la iCloud", "blocat cu parolă"), ("Telefonul este în recovery mode", "blocat în recovery")])
def test_hidden_defects_stop_the_alert(desc, why):
    assert adcheck.judge(desc, "iPhone 15 128GB", 1000)[0] == why


@pytest.mark.parametrize("desc", ["Ecran fără crăpături, spatele impecabil", "Nu are ecranul spart sau alte probleme", "fără sticlă crăpată sau spate spart", "Nu are pixeli morți", "Face ID funcționează perfect", "Nu este blocat iCloud", "liber de rețea, nu e blocat"])
def test_defects_mentioned_only_to_be_denied(desc):
    assert adcheck.judge(desc, "iPhone 15 128GB", 1000) == ("", [])


@pytest.mark.parametrize("text,health", [("Sănătate baterie: 77", 77), ("bateria 91%", 91), ("70 baterie perfect funcțional", 70), ("capacitatea bateriei este de 90 la sută", 90), ("baterie 5000 mAh", 0), ("bateria ține 2 zile", 0), ("", 0)])
def test_battery_health(text, health):
    assert adcheck.battery(text) == health
