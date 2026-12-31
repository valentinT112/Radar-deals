"""Greșeli găsite la verificarea zilnică din 29.12.2026."""
import json

import pytest

import scanner
from radar import adcheck, carcheck as C, laptop
from radar import identify as I
from radar.db import DB


def m(a, b):
    return I.match(I.identify(a), I.identify(b))[0]


@pytest.mark.parametrize("a,b", [("DJI Osmo Action Sigilat", "Camera DJI Osmo Action 4 Sigilata"), ("Consola Sony PlayStation Portal Remote Play PS5", "Playstation 5 PS5"), ("Dualsense PS5 Grand Theft Auto VI Limited Edition", "Vand PlayStation 5"),
                                 ("Powercase Samsung S23", "Samsung S23"), ("Amanet - Soundbar Xiaomi Pro 2.0", "Trotineta Xiaomi Pro 2")])
def test_nu_sunt_la_fel(a, b):
    assert m(a, b) != "exact"


@pytest.mark.parametrize("a,b", [("DJI Osmo Action 4 noua", "Camera DJI Osmo Action 4 Sigilata"), ("PlayStation 5 cu 2 manete dualsense", "Vand PlayStation 5"), ("Trotineta Xiaomi Pro 2", "Xiaomi Mi Pro 2")])
def test_raman_la_fel(a, b):
    assert m(a, b) == "exact"


@pytest.mark.parametrize("d,why", [("corp cu forme rotunjite. Nu este original", "original"), ("iPhone 18 Pro Max 1:1, Android, se misca foarte ok", "copie"), ("Pentru reparat sau piese nu este spart", "piese"), ("Pe display are 2 puncte de presiune", "ecran"),
                                   ("Câștigă un Thermomix TM7 GRATUIT!", "vânzare"), ("are folia spartă dar o dau jos, cer avans!!!", "avans")])
def test_opreste(d, why):
    assert why in adcheck.judge(d, "iPhone")[0]


@pytest.mark.parametrize("d", ["Totul este original", "Trimit cu plata transportului in avans", "Nu cer avans", "Transport gratuit in tara", "Primesti husa gratuit"])
def test_nu_opreste(d):
    assert not adcheck.judge(d, "iPhone")[0]


def test_kilometraj():
    k = C.mileage
    assert "mile" in k("BMW X5, an 2009, cu 156.000 de mile, adus din Anglia", 156000) and k("Cutie automata 350.000 km - Istoric service", 299999) and k("Kilometraj: 290.000 km reali", 92846)
    for d, km in [("Distributie schimbata la 180.000 km", 120000), ("Garantie in limita a 200.000 km", 60000), ("Km reali 254.188 km", 254188), ("revizie peste 200 000 km facuta", 150000), ("81.360 km", 81360), ("autonomie 900 km", 50000), ("275.000 km", 274555), ("schimb ulei la fiecare 100.000 km", 60000)]:
        assert not k(d, km), d
    assert C.judge("cu 156.000 de mile", km=156000)[0] and not C.judge("cu 156.000 km", km=156000)[0]


def test_avertismente_masini():
    w = lambda d: " ".join(C.judge(d)[1])
    assert "accident" in w("Autoturismul a fost implicat într-un accident acum 2 ani") and "dauna" in w("Auto are daună in istoric") and "nu da caldura" in w("La momentul actual masina nu da caldura") and "volanul" in w("Import Anglia, stare buna")
    assert not w("Fara accidente, fara daune, carte service") and not w("Nu are daune in istoric")


def test_macbook_alta_marime():
    ev = [('MacBook Pro 16” 2019 i7', 2290), ('MacBook Pro 16" 2019', 2290), ("Macbook Pro i7 2019", 2300)]
    assert laptop.other_size("MacBook Pro 2019", "MacBook Pro 2019, 13”, i5, 8 Gb", ev) and not laptop.other_size("MacBook Pro 2019", "ecran 16 inch", ev) and not laptop.other_size('MacBook Pro 13" 2019', "13 inch", ev) and not laptop.other_size("MacBook Pro 2019", "stare buna", ev)
    assert laptop.problem("MacBook Pro 2019", "13 inch", 1250, ev) == "MacBook de altă mărime"


def test_acelasi_titlu_si_pret_e_repostare(monkeypatch):
    page = {}

    class R:
        status_code, url = 200, "https://www.olx.ro/d/oferta/x-IDabc.html"
        text = property(lambda s: '<script type="application/ld+json">' + json.dumps({"description": page["d"], "offers": {"price": 1200, "priceCurrency": "RON"}}) + "</script>")
    monkeypatch.setattr(scanner, "DBX", DB(":memory:"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R())

    def go(i, d, t="Iphone 16 pro folosit", p=1200):
        page["d"] = d
        return scanner.check_before_send({"u": f"https://www.olx.ro/d/oferta/x-ID{i}.html", "t": t, "p": p})
    assert go("a", "Telefonul e folosit de 3 luni")[0] and go("b", "Telefon în stare bună") == (False, "repostat") and go("c", "stare buna", p=1300)[0] and go("d", "stare buna", t="Iphone 16 pro")[0]
    assert go("e", "sigilat, finisaj bordo", t="iPhone 18 pro - Sigilat", p=3000)[0] and go("f", "sigilat, margini rotunjite", t="iPhone 18 pro - Sigilat", p=2900) == (False, "repostat")      # 31.12: aceeași ofertă, două anunțuri
