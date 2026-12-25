"""Greșeli găsite la verificarea zilnică din 25.12.2026."""
import json
import time

import pytest

from radar import adcheck, laptop
from radar import identify as I
from radar.db import DB


def m(a, b):
    return I.match(I.identify(a), I.identify(b))[0]


@pytest.mark.parametrize("a,b", [("Telefon mobil Apple iPhone 12, 64GB, 5G, Black", "Smartwatch Apple Watch seria 12 46mm"), ("Samsung Galaxy S9", "Samsung Galaxy Tab S9"), ("Drona dji neo 2 sigilata", "DJI Neo 2 Fly More Combo sigilata"),
                                 ("Vand tank alimentate DJI Osmo pocket", "DJI Osmo Pocket"), ("vand laptop hp 15", "Laptop gaming HP Victus 15 Ryzen 7"), ("Vind laptop Lenovo IdeaPad 3", "Laptop gaming Lenovo IdeaPad Gaming 3"),
                                 ("Carucior gemeni, dublu, Bugaboo Donkey", "Bugaboo Donkey 3 Twins")])
def test_nu_sunt_la_fel(a, b):
    assert m(a, b) != "exact" and m(b, a) != "exact"


@pytest.mark.parametrize("a,b", [("iPhone 12 64GB", "Vand iPhone 12 64gb negru"), ("Apple Watch seria 12", "Apple watch 12"), ("Drona DJI Neo 2", "DJI Neo 2 noua"), ("DJI Mini 4 Pro Fly More Combo", "Drona DJI Mini 4 Pro combo"), ("Laptop HP Victus 15", "HP Victus 15 gaming"),
                                 ("Laptop Dell Latitude 7490 i5", "Dell Latitude 7490"), ("Bugaboo Donkey 3", "Carucior Bugaboo Donkey 3"), ("Samsung Galaxy S23", "Telefon Samsung S23")])
def test_raman_la_fel(a, b):
    assert m(a, b) == "exact"


def test_laptop_doar_cu_i5_nu_se_identifica():
    assert not I.identify("Laptop Dell I5 stare buna").identifiable and not I.identify("Leptop Gaming Asus i7.").identifiable


def test_specificatii_laptop():
    s = laptop.specs
    assert s("Intel Core i7-12700H, RTX 3050") == {"cpu": ("intel", 12), "gpu": "rtx3050"} and s("i5-8350U")["cpu"] == ("intel", 8) and s("i5-1135G7")["cpu"] == ("intel", 11) and s("i5 7200U")["cpu"] == ("intel", 7)
    assert s("AMD Ryzen 7 4800H GTX 1650") == {"cpu": ("ryzen", 4), "gpu": "gtx1650"} and s("i5 8th gen")["cpu"] == ("intel", 8) and s("GTX 1050 Ti")["gpu"] == "gtx1050ti" and not s("Laptop bun, 15 inch, 512 GB")
    assert laptop.exact("Dell Latitude 7490") and laptop.exact("Asus TUF FX707ZC") and laptop.exact("Lenovo ThinkPad T480") and not laptop.exact("Acer Nitro 5 i5-8300H GTX 1050 512GB 144Hz") and not laptop.exact("Asus tuf gaming a17")


def test_laptop_vechi_nu_ia_pretul_celor_noi():
    new = [("Asus TUF A17 Ryzen 7 7445HS RTX 4050", 3700), ("ASUS TUF Gaming A17 Ryzen 7 7445HS RTX 4050", 3500), ("Asus TUF A17", 3900)]
    old = [("Asus TUF A17 Ryzen 7 4800H GTX 1650", 2600), ("Asus TUF A17 Ryzen 5 4600H", 2500), ("Laptop TUF A17 GTX 1650", 2700)]
    p = laptop.problem
    assert p("Asus tuf gaming a17", "Amd ryzen 7 4800h Nvidia Geforce gtx 1650", 1850, new)
    assert not p("Asus tuf gaming a17", "Amd ryzen 7 4800h Nvidia Geforce gtx 1650", 1850, new + old)
    assert p("Asus tuf gaming a17", "Amd ryzen 7 4800h Nvidia Geforce gtx 1650", 2400, old)
    assert p("Laptop Acer nitro 5", "merge bine", 900, new) and not p("Laptop Dell Latitude 7490", "merge bine", 400, [("Dell Latitude 7490", 800)]) and not p("iPhone 13", "", 900, [])


def test_descrierea():
    j = lambda d, t="", p=0: adcheck.judge(d, t, p)[0]
    assert j("BMW E46 facelift, 318i. Preț 4800€.Negociabil!!", "Vând BMW e46", 4800) and j("pret 4.800 euro", "", 4800) and not j("Pret 4800 lei, costa 1200 euro nou", "", 4800) and not j("4800 lei", "", 4800)
    assert j("rama, spatele si camera sunt intr o stare foarte buna doar ecranul cum se vede in poza") and not j("Ecranul este impecabil, se vede in poze")
    assert j("KuKirin M4 Max. Schimb cu trotinetă, prefer schimbul decât vânzarea") and j("", "SCHIMB Trotineta kukirin") and not j("Accept si schimb cu diferenta", "Trotineta kukirin")


def test_aceeasi_masina_pe_doua_site_uri():
    from radar import wide
    db = DB(":memory:")
    db.c.executescript(wide.SCHEMA)
    for u, km, p in (("https://www.olx.ro/a", 181000, 63000), ("https://www.autovit.ro/b", 181000, 63000), ("https://www.autovit.ro/c", 192000, 63000)):
        db.c.execute("INSERT INTO cars(url,mk,year,km,price) VALUES(?,?,?,?,?)", (u, "velar", 2019, km, p))
    db.c.execute("INSERT INTO listings(id,url) VALUES('x','https://www.olx.ro/a')")
    assert not db.car_twin("https://www.autovit.ro/b")
    db.c.execute("INSERT INTO deal_analyses(listing_id,ts,alerted,evidence) VALUES('x',?,1,?)", (int(time.time()), json.dumps([{"url": "https://www.olx.ro/a", "price": 5}])))
    assert db.car_twin("https://www.autovit.ro/b") and not db.car_twin("https://www.autovit.ro/c") and not db.car_twin("https://www.olx.ro/a")
    assert db.evidence_titles(1)[0][1] == 5
