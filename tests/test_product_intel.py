"""Radar 2.0, Product Intelligence: curățarea titlului, identitatea, amprenta, potrivirea variantelor, detaliile din descriere.
Titlurile sunt inventate, în stilul celor reale: în repo-ul public nu punem anunțurile oamenilor."""
import pytest

from radar import adcheck, catalog, details, fakes, identify as ident, repair, titles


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


# ---------- greșelile găsite pe setul 5 (titluri inventate pe același tipar) ----------
@pytest.mark.parametrize("title,brand,codes,variants", [
    ("AirPods Pro 3, carcasa MagSafe, noi", "apple", {"3"}, {"pro"}), ("Apple / Airpods Pro3 / Sigilat", "apple", {"3"}, {"pro"}), ("Trotineta Kugoo Kukirin M4 Pro", "kukirin", {"m4"}, {"pro"}),
    ("Generator Pramac ES5000 motor Honda GX270 230V", "pramac", {"es5000"}, set()), ("SSD 2TB Verbatim Vi550 S3 2.5 SATA3", "verbatim", {"vi550", "s3"}, set()), ("Masina de spalat rufe Miele W 3741, 6 kg", "miele", {"w3741"}, set()),
    ("Boxa de centru Jamo S62 CEN, 75 w, 8 ohmi", "jamo", {"s62"}, set()), ("Telefon TCL K70 SE 64 gb", "tcl", {"k70"}, {"se"}), ("Laptop Dell XPS 13 13.4\" Core 5 320 16GB 512GB SSD", "dell", {"xps13"}, set()),
    ("Surface Pro 9 i7, 16GB, 512GB", "surface", {"9"}, {"pro"}), ("Ceas Apple Watch Ultra 3 49mm Bateria 100", "apple", {"3"}, {"ultra"}), ("Sursa PC Corsair HX Series HX750, 750W", "corsair", {"hx750"}, set()),
    ("Scaun auto Joie i-Spin 360 rotativ", "joie", {"ispin"}, set()), ("scaun auto BeSafe iZi Plus, 0-25 kg", "besafe", {"iziplus"}, set()), ("Amplificator lampi Audio Space AS-3i EL34", "audiospace", {"as3i"}, set())])
def test_lessons_from_the_fifth_sample(title, brand, codes, variants):
    a = ident.identify(title)
    assert (a.brand, a.codes, a.variants) == (brand, codes, variants) and a.identifiable and not a.accessory


@pytest.mark.parametrize("title", ["Televizor Samsung Smart curbat 123 cm, seria 7", "Vand smart philips diagonala 139", "2 Sifoniere Ikea", "DVR 16ch Dahua Pentabrid + 8ch IP", "Samsung Z Flip 5g 256gb"])
def test_what_is_not_a_model(title):
    a = ident.identify(title)
    assert not a.identifiable or a.accessory


def test_flip_5g_is_not_flip5():
    """Galaxy Z Flip 5G e din 2020; Flip5 e din 2023 și costă dublu."""
    assert ident.identify("Samsung Z Flip 5g 256gb").vague and not ident.identify("Samsung Z Flip5 5G 256GB").vague and not ident.identify("Samsung Z Flip 5 5G 256GB").vague


def test_three_capacities_for_one_price():
    a = ident.identify("Samsung S26 / sigilat / 128/256/512 GB")
    assert not a.storage and "capacitatea" in a.gaps


def test_whole_computer_listed_by_parts():
    a = ident.identify("Calculator procesor ryzen 5600x Placa video rtx 4060 32gb ram ssd 1tb placa de baza gigabyte b550")
    assert a.brand == "pc" and a.codes == {"cpu5600x", "rtx4060"} and not a.accessory
    assert ident.identify("Kit placa de baza B550 + procesor Ryzen 5600X").accessory


def test_ram_kind_from_the_description():
    """Memoria de server sau de laptop nu se compară cu cea de calculator."""
    desk = ident.identify("Memorie RAM 32GB (2x16GB) DDR4 2666MHz")
    add, _ = details.facts("Memorie RAM DELL 32GB (2x16GB) DDR4 2666MHz", "Tip memorie: DDR4 SDRAM, ECC Registered (RDIMM), nu merg in calculatoare obisnuite")
    assert add == "ecc" and ident.match(ident.identify("Memorie RAM DELL 32GB (2x16GB) DDR4 2666MHz " + add), desk)[0] != "exact"
    assert details.facts("Memorie RAM 16GB DDR4 3200MHz", "Memorie SO-DIMM, scoasa din laptop")[0] == "sodimm" and details.facts("Memorie RAM 16GB DDR4 3200MHz", "non-ECC, pentru calculator")[0] == ""
    assert ident.identify("Kit 64GB DDR5 Corsair Dominator 6000mhz CL30").brand == "ram"


@pytest.mark.parametrize("desc,why", [
    ("Estetic este impecabil. Displayul interior a incetat sa mai functioneze de cateva zile.", "nu funcționează"), ("Samsung Galaxy Flip ecran principal defect, cu urme mici de uzura", "ecran defect"),
    ("Livrare prin curier, după confirmarea plății și emiterea facturii fiscale.", "cere bani în avans"), ("Portul de incarcare USB-C s-a ars si trebuie inlocuit", "nu funcționează")])
def test_descriptions_that_stop_the_alert(desc, why):
    assert adcheck.judge(desc, "Samsung Z Flip5 512GB")[0] == why


@pytest.mark.parametrize("desc", ["iPhone 16 in culoare roz, cu ecran frontal negru si forma dreptunghiulara", "Ecranul principal nu are defecte", "Livrez prin curier cu verificare la livrare, plata la curier", "Ecranul mare este impecabil, spatele la fel"])
def test_descriptions_that_are_fine(desc):
    assert adcheck.judge(desc, "Samsung Z Flip5 512GB")[0] == ""


def test_port_to_replace_goes_to_repairs():
    d = repair.check("Asus ROG Ally Z1 Extreme – port USB-C de înlocuit", "Funcționează perfect în rest. Defect: portul de încărcare USB-C s-a ars și trebuie înlocuit.")
    assert d and d["why"]
    assert repair.check("Asus ROG Ally Z1 Extreme", "Funcționează perfect, fără defecte") is None


# ---------- greșelile găsite pe setul 6 (titluri inventate pe același tipar) ----------
@pytest.mark.parametrize("title,brand,codes,variants", [
    ("Kukirin G2 Master noua", "kukirin", {"g2"}, {"master"}), ("Casti JBL Live Pro 2", "jbl", {"live2"}, {"pro"}), ("Mouse Logitech G Pro X Superlight 2", "logitech", {"superlight2"}, {"pro"}),
    ("Ceas Apple Watch 12 GPS 46", "apple", {"watch12"}, set()), ("Videoproiector Vivitek DX281-ST, schimb cu macbook", "vivitek", {"dx281"}, set()), ("Aspirator Roborock S6MaxV sigilat", "roborock", {"s6"}, {"maxv"}),
    ("SSD Kingston DC500M 480GB SATA-III 2.5 inch", "kingston", {"dc500m"}, set()), ("Uscator Dyson Supersonic 5 componente", "dyson", {"supersonic"}, set()), ("Laptop Dell Latitude 5410 Intel i5 16gb ram 512 gb ssd ecran 14", "dell", {"5410"}, set()),
    ("Iph 17 pro max 512gb alb", "apple", {"17"}, {"pro", "max"}), ("Consola Nintendo Game Cube", "nintendo", {"gamecube"}, set()), ("Vand kukirin g2 km 312", "kukirin", {"g2"}, set()), ("Tractoras John Deere S120 22 CP", "john-deere", {"s120"}, set())])
def test_lessons_from_the_sixth_sample(title, brand, codes, variants):
    a = ident.identify(title)
    assert (a.brand, a.codes, a.variants) == (brand, codes, variants) and a.identifiable and not a.accessory


@pytest.mark.parametrize("title", ["Brat complet drona DJI Mini 4 Pro", "Coturi Dyson pentru V12", "Shifter pentru volan Logitech G29", "DJI RC Plus 2 noua", "Lumina DJI pentru Matrice 4T", "Jamo S 606 si S 506, set boxe", "Cadru pentru drona Q450 F450 DJI",
                                   "Televizor Samsung Neo QLED 138cm", "Masina de tuns iarba Black & Decker 1200 W 32", "Radio JBL 2"])
def test_parts_lots_and_half_names(title):
    a = ident.identify(title)
    assert a.accessory or not a.identifiable


def test_versions_that_cost_differently():
    """G2 Master are două motoare; RX 7900 XT nu e RX 7900 XTX; un preț „de la” nu e reper pentru o capacitate."""
    m = lambda a, b: ident.match(ident.identify(a), ident.identify(b))[0]
    assert m("Kukirin G2 Master", "Kukirin G2") == "different"
    assert ident.identify("PC i9-13900KF | RX 7900 XT 20 GB | 64 GB DDR5").codes == {"cpu13900kf", "rx7900xt"}
    assert m("iPhone 12 Pro Max 256GB", "iPhone 12 Pro Max 128/256 GB magazin") == "similar" and not ident.identify("iPhone 12 Pro Max 128/256 GB").ram


def test_same_processor_with_another_video_card_is_another_computer():
    m = lambda a, b: ident.match(ident.identify(a), ident.identify(b))[0]
    a = "PC gaming Ryzen 5 3600 GTX 1050"
    assert m(a, "PC Gaming RTX 2060 Super | Ryzen 5 3600 | 16GB") == m(a, "calculator gaming, Ryzen 5 3600, MSI 1650") == "different"
    assert m(a, "Unitate PC gaming Ryzen 5 3600, GTX 1050, 16GB RAM") == "exact"
    assert m("PC Gaming Intel i7-2600 / RX 480 / 16GB", "PC Gaming Ryzen 5 2600 | RX 480 | 16GB") == "different"      # 2011 și 2018


def test_state_of_the_product_not_of_its_extras():
    from radar import compare
    assert compare.state_of("PS5 512 gb ca si nou, fara manete") == "folosit" and compare.state_of("Trotineta Xiaomi Pro 2 + 2 cauciucuri de rezerva noi") == ""
    assert compare.state_of("iPhone 13 + husa noua") == "" and compare.state_of("Trotineta electrica noua, cu garantie") == "nou"


def test_sold_ads_and_games_are_left_out():
    assert adcheck.reserved("Oferta iPhone 14 PRO MAX - S A DAT", "") and adcheck.reserved("VANDUT iPhone 13", "") and not adcheck.reserved("iPhone 13 de vanzare", "")
    assert ident.identify("PES 2021 xbox one").accessory and not ident.identify("Xbox One S cu PES 2021 si FIFA").accessory


def test_console_without_controller_is_checked_first():
    assert ident.identify("PS5 512gb fara manete").missing == ["manete"]


# ---------- greșelile găsite citind 419 oferte din 12 zile (texte inventate pe același tipar) ----------
@pytest.mark.parametrize("title", ["Pachet 9 jocuri PS4 sigilate", "Pachet 2 jocuri PS4: God of War Ragnarok + God of War", "[PS3/PS4] Vand SONY Motion si Navigation Controller", "Capat de curatare umeda compatibil Dyson cu led", "Ansamblu complet MacBook Air M2 Midnight",
                                   "Accesorii pt gimbal DJI Osmo Pocket 3", "Samsung Note 10 Plus, display nefunctional", "Ofer 400 Ron fix pe un Honor Magic 7 Lite", "iPhone 15 128GB negru, functional, dunga pe ecran"])
def test_what_only_looks_like_the_product(title):
    a = ident.identify(title)
    assert a.accessory or not a.identifiable or a.broken or a.high_risk


def test_console_with_games_is_still_a_console():
    assert not ident.identify("PS4 Slim 500GB + 3 jocuri").accessory and not ident.identify("Consola PS4 cu 9 jocuri").accessory


@pytest.mark.parametrize("desc,price,stop", [
    ("Pret fix!!! Produs sigilat. Pret 7800 Ron", 4200, True), ("Pret : 7.500 Lei, livram in tara", 3700, True), ("Am platit pretul de 2000 lei pe el, nou", 1200, False), ("Pretul de 1.200 lei este negociabil", 1200, False),
    ("Se poate vinde cu obiectiv la pretul de 690 lei", 590, False), ("Pret magazin 3000 lei", 1500, False)])
def test_another_price_in_the_description(desc, price, stop):
    """Anunțul e pus cu 3.700 lei, dar în text scrie 7.500: un preț momeală."""
    assert (adcheck.judge(desc, "iPhone 18 Pro Max 256GB", price)[0] == "în descriere scrie alt preț") is stop


def test_series_x_with_512gb_is_a_series_s():
    assert details.facts("Consola Xbox Series X", "Nu acceptam schimburi. Perfect functional, controller, stocare 512GB")[1] and not details.facts("Consola Xbox Series X", "Stocare 1TB, controller")[1]


@pytest.mark.parametrize("a,b,same", [("Garmin Instinct 2", "Garmin Instinct 2 Solar", False), ("Garmin Fenix 7 Sapphire Solar", "Garmin Fenix 7 Sapphire Solar 47mm", True), ("Trotineta Kukirin G2 aproape noua", "Kukirin G2", True)])
def test_garmin_solar_and_almost_new(a, b, same):
    from radar import compare
    assert (ident.match(ident.identify(a), ident.identify(b))[0] == "exact") is same
    assert compare.state_of("Trotineta Kukirin G2 2025, aproape noua") == "folosit"
