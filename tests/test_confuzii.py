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
