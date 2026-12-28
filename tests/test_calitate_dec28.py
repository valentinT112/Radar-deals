"""Greșeli găsite la verificarea zilnică din 28.12.2026."""
import json
import time

import pytest

import scanner
from radar import adcheck, variant
from radar import identify as I
from radar.db import DB

J = lambda d: adcheck.judge(d, "Samsung S23 Ultra")[0]
COMMON = {"garantie", "sigilat", "sigilata", "noua", "nou", "samsung", "fara", "set", "complet", "gaming"}


def m(a, b):
    return I.match(I.identify(a), I.identify(b))[0]


def test_varianta_lipsa():
    v = lambda t, ev, d="": variant.missing(t, d, ev, COMMON)
    lux = ["Cybex Balios S Lux 2 în 1", "Cybex Balios S Lux", "Cărucior Cybex Balios S Lux BLK"]
    assert v("Cărucior sport Cybex Balios S", lux) == "lux" and not v("Cybex Balios S Lux", lux) and not v("Cybex Balios S", lux, "modelul Lux, din 2023")
    assert v("Nintendo 3DS XL alb", ["New Nintendo 3DS XL, Modat", "Nintendo 3DS XL Modat, gata", "Nintendo 3ds modat"]) == "modat"
    assert not v("playstation 5 1tb", ["Playstation 5 disk", "Ps5 disk", "PS5 cu Disk"]) and not v("Dyson Nural", ["Uscator de par Dyson Nural"] * 4) and not v("Apple Watch 12", ["Apple watch 12 46mm"] * 4)
    assert not v("Cybex Balios S", lux[:2]) and not v("iPhone 17 Pro", ["iPhone 17 Pro cosmic orange garantie"] * 5)


def test_cuvinte_comune():
    rows = [(b, f"{b} garantie") for b in "abcdefgh"] + [("a", "a nural")] * 20
    assert variant.common_words(rows) == {"garantie"}


@pytest.mark.parametrize("a,b", [("Bormasina Hilti TE 6-A", "Hilti TE 6-A22 rotopercutor"), ("Hilti TE 6-A22", "Hilti TE 6-22 Nuron"), ("Uscator Dyson Supersonic nou", "Dyson Supersonic Nural sigilat"), ("Uscator Dyson Airwrap", "Dyson Airwrap i.d 6in1"), ("Uscator Dyson Airwrap", "Dyson Airwrap co-anda2x")])
def test_alta_generatie(a, b):
    assert m(a, b) != "exact"


@pytest.mark.parametrize("a,b", [("Flex Hilti AG 5D-22", "flex hilti nuron ag 5d 22 nou"), ("Hilti TE 6-A22", "Rotopercutor Hilti TE 6 A22"), ("Dyson Airwrap", "Vand Dyson Airwrap original"), ("Dyson Supersonic Nural HD16", "Dyson Supersonic HD16")])
def test_raman_la_fel(a, b):
    assert m(a, b) == "exact"


def test_primadonna_si_vehicule():
    assert not I.identify("Espressor Delonghi Primadonna").identifiable and I.identify("DeLonghi ESAM 6900 PrimaDonna").identifiable
    v = I.vehicle
    assert v("Suzuki Burgman 650") and v("Vând BMW e46") and v("Honda CBR 600RR") and not v("Generator Honda EU22i") and not v("Pian digital Yamaha P125") and not v("iPhone 15") and not v("Husa Vespa")


@pytest.mark.parametrize("d,why", [("Display-ul prezintă linii verticale colorate.", "ecran"), ("face id functional spate spart are husa", "spate"), ("Prezinta o crapatura in stanga jos", "crăpată"), ("brățară neagră. Calitate 1:1", "copie"), ("bateriile sunt vechi nu mai tin curent", "baterii"),
                                   ("Preț 1000 Lei Nu trimit fără avans", "avans"), ("Kontaktirinen ko WhatsApp: +33 7 12345647 vash", "străinătate")])
def test_opreste(d, why):
    assert why in J(d)


@pytest.mark.parametrize("d", ["Ecranul nu are nicio linie", "Nu are crapaturi sau zgarieturi", "nu prezinta fisuri", "Bateria tine doua zile", "Trimit prin curier cu verificare, fara avans", "WhatsApp +40 722 123 456", "tel 0040722123456", "Nu cer avans"])
def test_nu_opreste(d):
    assert not J(d)


def test_in_scaner(monkeypatch):
    db = DB(":memory:")
    monkeypatch.setattr(scanner, "DBX", db)
    monkeypatch.setitem(scanner._COMMON, "ts", 0.0)
    ev = []
    for i, t in enumerate(["Cybex Balios S Lux", "Cybex Balios S Lux 2 in 1", "Carucior Cybex Balios S Lux"]):
        db.c.execute("INSERT INTO listings(id,url,title) VALUES(?,?,?)", (str(i), f"u{i}", t))
        ev.append({"url": f"u{i}", "price": 1800})
    db.c.execute("INSERT INTO deal_analyses(id,listing_id,ts,evidence) VALUES(7,'x',?,?)", (int(time.time()), json.dumps(ev)))

    class R:
        status_code, url = 200, "https://www.olx.ro/d/oferta/x-IDabc.html"
        text = '<script type="application/ld+json">' + json.dumps({"description": "stare buna", "offers": {"price": 600, "priceCurrency": "RON"}}) + "</script>"
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R())
    go = lambda t, p=600: scanner.check_before_send({"u": R.url, "t": t, "p": p, "a": 7, "n": "Categorie Cărucioare"})
    assert go("Cybex Balios S") == (False, "comparat cu altă variantă") and go("Cybex Balios S Lux")[0]
    assert go("Suzuki Burgman 650 lux", 8800) == (False, "vehicul fără an")
