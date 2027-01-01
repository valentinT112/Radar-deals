"""Produse care ajungeau sub același nume, deși costă cu totul altfel. Găsite căutând, pe 44.000 de anunțuri reale, numele cu prețuri prea împrăștiate (1.01.2027).
Titlurile de aici sunt scrise pentru test."""
import pytest

from radar import analyze as an, brands, identify as I, names
from radar.models import normalize


def kind(a, b):
    return I.match(I.identify(a), I.identify(b))[0]


@pytest.mark.parametrize("a,b", [
    ("Xiaomi Redmi 13 256GB", "Xiaomi 13 256GB"), ("Redmi 12 128GB", "Xiaomi 12 128GB"), ("Redmi 13 C", "Redmi 13"), ("Xiaomi 13 T Pro 256GB", "Xiaomi 13 Pro 256GB"), ("Redmi Buds 5 Pro", "Xiaomi Buds 5 Pro"),
    ("Honor 600 Smart 128GB", "Honor 600 128GB"), ("Samsung Galaxy S25 Edge 256GB", "Samsung Galaxy S25 256GB"), ("Samsung S7 Edge", "Samsung S7"), ("Motorola Edge 50 Fusion", "Motorola Edge 50"), ("Motorola G54 Power", "Motorola G54"),
    ("Oppo Reno 12 F", "Oppo Reno 12"), ("Samsung Watch 8 Clasic", "Samsung Watch 8"),
    ("Casti Bose QuietComfort Earbuds", "Casti Bose QuietComfort"), ("AirPods 4 cu anularea zgomotului", "AirPods 4"), ("Mouse Razer DeathAdder V2", "Casti Razer BlackShark V2"), ("Microfon DJI Mic Mini 2", "Drona DJI Mini 2"), ("Gimbal DJI Mini 2", "Drona DJI Mini 2"),
    ("Bosch GBH 18V-22", "Bosch GBH 18V - 34 CF"), ("Bosch GSR 12V-15", "Bosch GSR 12V-15 FC"), ("Milwaukee C12 PXP", "Milwaukee C12 HZ"), ("Burghiu Hilti TE 1000", "Ciocan Hilti TE 1000"),
    ("Tissot PRC 200 automatic", "Tissot PRC 200"), ("Laptop Lenovo Legion Pro 5", "Laptop Lenovo Legion 5 Pro"), ("iPad 9.7 2017 32GB", "iPad 9 32GB"), ("iPad Pro 12,9 gen 5", "iPad 9"),
    ("Bicicleta Orbea Occam H30", "Bicicleta Orbea Laufey H30"), ("Cube Nuroad C:62", "Cube Reaction C:62"), ("Cube Aim Race 2023", "Cube Aim 2023"), ("Cube Acid de copii 6-9 ani", "Cube Acid"),
    ("Laptop Acer Aspire 16 GB RAM DDR5 Windows 11", "Memorie RAM 16GB DDR5 laptop"), ("Laptop cu i5, 8 GB RAM DDR4", "Memorie RAM 8GB DDR4 SODIMM"), ("Racire originala RTX 4090", "Placa video RTX 4090"), ("Controlere PS5 noi", "Consola PS5")])
def test_different_products(a, b):
    assert kind(a, b) != "exact" and kind(b, a) != "exact"


@pytest.mark.parametrize("a,b", [
    ("Redmi 13C 128GB", "Xiaomi Redmi 13 C 128 GB"), ("Xiaomi 13T Pro 256GB", "Xiaomi 13 T Pro 256 GB"), ("Huawei Honor X7b", "Honor X7b"), ("Xiaomi Roborock S6", "Roborock S6"), ("Samsung Watch 8 Classic", "Samsung Watch8 Cassic"),
    ("Bosch GBH 18V-34 CF", "Bosch GBH 18V - 34 CF"), ("Razer DeathAdder V2 mouse", "Mouse Razer Deathadder v2"), ("Cube Reaction C:62 2023", "MTB Cube Reaction C62 2023"), ("PS5 Slim disc, doua controlere", "PS5 Slim Disc"),
    ("Memorie RAM laptop 16GB DDR4 3200", "Memorie laptop DDR4 16 GB 3200MHz"), ("Calculator gaming Ryzen 7 5700G RTX 2060, racire cu lichid", "PC gaming RTX 2060 Ryzen 7 5700G")])
def test_same_products(a, b):
    assert kind(a, b) == "exact"


def test_what_cannot_be_known():
    assert "Xbox" in I.identify("Xbox One series X").vague and not I.identify("Xbox One X 1TB").vague and not I.identify("Xbox Series X").vague
    assert I.identify("Bosch GBH 18V-26 si GBH 18V-34").accessory == "mai multe modele" and not I.identify("Bicicleta Orbea H30").identifiable
    assert brands.ram_kit("kit ram laptop 32gb ddr4 2x16gb")[:3] == ("ddr4", 32, "sodimm") and brands.ram_kit("laptop gaming rtx4050 16gb ram ddr5") is None
    assert names.pretty(I.identify("Redmi 13 128GB").fingerprint) == "Xiaomi Redmi 13 128 GB"


# ---------- același telefon, altă memorie ----------
@pytest.mark.parametrize("a,b,step", [("iPhone 15 Pro 256GB", "iPhone 15 Pro 128GB", 1), ("Samsung S26 128GB", "Samsung S26 512GB", -2), ("iPhone 15 Pro 256GB", "iPhone 15 Pro Max 128GB", 0), ("iPhone 15 1TB", "iPhone 15 128GB", 0),
                                      ("iPad Air 5 256GB", "iPad Air 5 64GB", 2), ("SSD Samsung 990 Pro 1TB", "SSD Samsung 990 Pro 2TB", 0), ("SSD Samsung T7 1TB", "SSD Samsung T7 2TB", 0), ("MacBook Air M2 256GB", "MacBook Air M2 512GB", 0),
                                      ("Steam Deck 512GB", "Steam Deck 256GB", 0), ("iPhone 13 128GB", "iPhone 13", 0), ("iPhone 13", "iPhone 13 128GB", 0)])
def test_capacity_step(a, b, step):
    assert I.capacity_step(I.identify(a), I.identify(b)) == step


def phones(title, prices, tag):
    return [{"url": f"https://www.olx.ro/d/oferta/{tag}-ID{tag}{i}.html", "title": f"{title} varianta {w}", "price": p} for i, (p, w) in enumerate(zip(prices, "ca nou|impecabil|cu cutie|negru|albastru|verde|garantie|urgent".split("|")))]


def judge(title, price, comps):
    return an.analyze(normalize({"url": "https://www.olx.ro/d/oferta/x-IDx1.html", "title": title, "price": price}, "s"), comps, cfg={})


def test_price_is_brought_from_another_capacity():
    assert an.at_capacity(1000, 1) == 1073 and an.at_capacity(1000, -1) == 905 and an.at_capacity(1000, 2) == 1150
    few, many = phones("Samsung Galaxy S26 512GB", [3100, 3200], "a"), phones("Samsung Galaxy S26 256GB", [2800, 2850, 2900, 2950, 3000, 3050], "b")
    a = judge("Samsung Galaxy S26 512GB", 1900, few + many)
    assert a.estimate.used == 8 and a.estimate.brought == 6 and 3100 <= a.estimate.median <= 3200
    assert all(e["asked"] < e["price"] and e["gb"] == "256GB" for e in a.estimate.evidence if e.get("gb"))
    down = judge("Samsung Galaxy S26 128GB", 1500, many)                 # în jos scădem mai mult decât am măsurat
    assert down.estimate.brought == 6 and down.estimate.median == pytest.approx(2925 * 0.905, rel=0.01)


def test_same_capacity_wins_when_there_is_enough():
    same, other = phones("Samsung Galaxy S26 512GB", [3100, 3150, 3200, 3250, 3300], "a"), phones("Samsung Galaxy S26 256GB", [2000] * 1 + [2100, 2200, 2300], "b")
    a = judge("Samsung Galaxy S26 512GB", 1900, same + other)
    assert a.estimate.used == 5 and a.estimate.brought == 0 and a.estimate.median == 3200


def test_unknown_capacity_is_priced_as_the_smallest_and_never_sure():
    comps = phones("Samsung Galaxy S26 256GB", [2800, 2900, 3000], "a") + phones("Samsung Galaxy S26 512GB", [3300, 3400, 3500], "b")
    a = judge("Samsung Galaxy S26", 1500, comps)
    assert a.estimate.used == 6 and a.estimate.median < 3100 and "capacitatea" in a.gaps


def test_bicycle_without_a_year_is_compared_with_the_cheaper_half():
    comps = phones("Bicicleta Trek Marlin 5", [1500, 1600, 1700, 1800, 1900, 3800, 4000, 4200], "a")
    assert judge("Bicicleta Trek Marlin 5", 1000, comps).estimate.median == 1700


# ---------- găsite când am citit ofertele una câte una (1.01.2027) ----------
@pytest.mark.parametrize("title, gpu", [("Laptop gaming HP Omen 17 5060", "rtx5060"), ("Laptop Lenovo Legion 7, 3060, Ryzen 5", "rtx3060"), ("Asus ROG Strix 16 cu i7 și 5080", "rtx5080"), ("Laptop de gaming Acer, placă 4060 8gb", "rtx4060"), ("Laptop Alienware 17 cu 3080ti", "rtx3080ti"),
                                        ("Dell OptiPlex 3080 cu i5", ""), ("PC Dell OptiPlex 3050 gaming", ""), ("Laptop Acer cu Celeron 3050", ""), ("Laptop gaming Asus ROG RTX 4070", "rtx4070")])
def test_gpu_written_only_as_a_number(title, gpu):
    from radar import laptop
    assert laptop.specs(title).get("gpu", "") == gpu


def test_gpu_number_is_not_the_model():
    assert kind("Laptop gaming HP Omen 17 5060", "Laptop gaming HP Omen 17 RTX 3050") != "exact"
    a, b = I.identify("PC de gaming Ryzen 7 5800X, 3070, 32GB"), I.identify("PC de gaming Ryzen 7 5800X, RTX 3070, 32GB")
    assert a.fingerprint == b.fingerprint and "rtx3070" in a.fingerprint


def test_old_nintendo_is_not_a_switch():
    f = lambda t: I.identify(t).fingerprint
    assert f("Nintendo Wii RVL-001") == f("Consola Nintendo Wii") and kind("Nintendo Wii Mini", "Nintendo Wii") != "exact"
    show = lambda t: names.pretty(f(t))
    assert show("Nintendo Wii modat") == "Nintendo Wii modat" and show("Nintendo Wii U 32GB") == "Nintendo Wii U 32 GB" and show("New Nintendo 3DS XL").startswith("Nintendo 3DS") and show("Nintendo Switch OLED") == "Nintendo Switch OLED"


def test_car_listed_under_another_model():
    from radar import wide
    names_ = {"audi": {"audi/a4": "a4", "audi/a6": "a6"}, "volkswagen": {"volkswagen/golf": "golf", "volkswagen/passat": "passat"}, "renault": {"renault/clio": "clio"}, "bmw": {"bmw/seria-3": "seria 3", "bmw/x5": "x5"}}
    bad = lambda mk, t: wide.misfiled(names_, mk, t)
    assert bad("audi/a6", "VW Arteon R-Line") == "volkswagen" and bad("audi/a4", "Audi A6 S-line 2014") == "a6" and bad("renault/4", "Renault Clio IV 2019") == "clio"
    for mk, t in (("audi/a6", "Audi A6 quattro, accept schimb cu A4"), ("volkswagen/golf", "Vând mașină de familie, 2016"), ("bmw/seria-3", "BMW 320d, nu X5"), ("volkswagen/golf", "Golf 7 Variant"), ("audi/a6", "A6 Avant S-tronic"), ("land-rover/discovery", "Range Rover Discovery")):
        assert not bad(mk, t), t


def test_worn_camera_and_several_cars_in_one_ad():
    from radar import adcheck, carcheck
    assert adcheck.frames("Aparat cu 173.000 cadre, stare bună") == 173000 and adcheck.frames("Are doar 12.500 de cadre") == 12500 and adcheck.frames("preț 1.500 lei") == 0
    assert any("obturator" in w for w in adcheck.judge("Canon folosit, 173000 cadre", "Canon 6D", 1500)[1]) and not adcheck.judge("Canon folosit, 22.000 cadre", "Canon 6D", 1500)[1]
    assert carcheck.judge("3 bucăți BMW Seria 3. Cea gri 6300 euro, cea neagră 6999 euro", "BMW Seria 3", 29000)[1] and not carcheck.judge("Mașina are 2 chei și 4 anvelope noi", "BMW Seria 3", 29000)[1]


# ---------- citite în alertele trimise la 1.01.2027 ----------
@pytest.mark.parametrize("title, what", [("Cd PS4 Minecraft în cutie", "joc"), ("CD PS4 - Red Dead, ca nou", "joc"), ("Discuri Xbox 360 diverse", "joc"), ("Camera VR PS4 cu garanție", "camera"), ("Camera Sony PS5", "camera"),
                                         ("Corp principal cu motor, aspirator Dyson V11", "corp"), ("Tablete ipad 8 și ipad 5 mini", "mai multe modele")])
def test_not_the_whole_product(title, what):
    i = I.identify(title)
    assert i.accessory == what and not i.fingerprint


@pytest.mark.parametrize("title, fp", [("PS5 disc edition", "sony ps5 disc"), ("Disc Edition PS5 Slim 1TB", "sony ps5 disc slim"), ("PS4 cu cameră și 2 manete", "sony ps4"), ("PlayStation 4 + 5 CD-uri", "sony ps4"), ("Camera Sony A7 III", "sony a7 gen3"), ("Corp Canon 6D", "canon 6d")])
def test_still_the_whole_product(title, fp):
    i = I.identify(title)
    assert i.fingerprint == fp and not i.accessory


def test_cracked_screen_said_in_other_words():
    from radar import adcheck
    j = lambda d: adcheck.judge(d, "iPhone 16 Pro 256GB", 2900)[0]
    assert j("Singurul defect: fisură de pe ecran, telefonul merge perfect") == "sticlă crăpată" and j("Are o problemă, o crăpătură pe spate") == "sticlă crăpată"
    assert j("Folie spartă și ecranul crăpat") == "ecran spart"
    for ok in ("Folia e spartă, ecranul e perfect", "Folia de sticlă este crăpată, telefonul e impecabil", "Fără fisuri pe ecran", "Nu prezintă fisuri pe sticlă", "Ecranul nu are fisuri"):
        assert j(ok) == "", ok


def test_very_cheap_and_unsold_for_weeks_is_not_sent():
    """Un produs căutat, cu mult sub piață, nevândut de peste trei săptămâni: nu e o ofertă, e altceva la mijloc."""
    from radar import deals
    from tests.test_price_intel import study
    an = lambda p: study("iPhone 17 Pro 256GB", p, [("iPhone 17 Pro 256GB", 4900 + 10 * i) for i in range(12)])
    assert deals.grade(an(1700), page=True, age=150).grade == "D" and not deals.grade(an(1700), page=True, age=150).sendable
    assert deals.grade(an(1700), page=True, age=2).grade == "C" and deals.grade(an(3000), page=True, age=30).grade == "C"        # doar unul dintre semne: rămâne „de verificat”
