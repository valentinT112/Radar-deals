"""Greșeli găsite la verificarea zilnică din 27.12.2026."""
import json

import pytest

import scanner
from radar import adcheck
from radar import identify as I


def m(a, b):
    return I.match(I.identify(a), I.identify(b))[0]


@pytest.mark.parametrize("a,b", [("Motor de kukirin g2 max", "Vând kukirin g2 max"), ("Xbox one series s", "Xbox Series S"), ("Vând specialized 29", "Specialized Epic Carbon 29"), ("Xbox One X", "Xbox Series X")])
def test_nu_sunt_la_fel(a, b):
    assert m(a, b) != "exact"


@pytest.mark.parametrize("a,b", [("Trotineta Kukirin G2 Max", "Vând kukirin g2 max"), ("Xbox Series S 512GB", "Consola xbox series s"), ("Xbox One S", "Consola Xbox One S"), ("Xiaomi Pro 2 trotineta", "Vand trotineta Xiaomi Mi Pro 2")])
def test_raman_la_fel(a, b):
    assert m(a, b) == "exact"


@pytest.mark.parametrize("t", ["Vând specialized 29", "Ceas Seiko 5 Sports Style , automatic, nou, la cutie", "Rolex Datejust 36"])
def test_prea_vag(t):
    assert not I.identify(t).identifiable


def test_motorola_nu_e_motor():
    assert not I.identify("Motorola Edge 50").accessory and not I.identify("Vand Motorola Edge 50 si Xiaomi").accessory


def test_spatele_cum_se_vede():
    j = lambda d: adcheck.judge(d)[0]
    assert j("in stare foarte buna de functinare cu spatele telefonului cum se vede in imagine") and not j("Spatele este impecabil, se vede in poze")


def test_titlu_schimbat_dupa_citire(monkeypatch):
    c = scanner.title_changed
    assert c("Iphone 18 PROMAX 256 gb", "Iphone 16 PROMAX 256 gb") and c("Iphone 13 pro", "Iphone 13 pro pentru piese")
    assert not c("Iphone 13 pro", "Iphone 13 pro 128GB pret fix") and not c("Dyson airwrap nou", "Dyson Airwrap nou, sigilat")

    class R:
        status_code, url = 200, "https://www.olx.ro/d/oferta/x-IDabc.html"
        text = '<script type="application/ld+json">' + json.dumps({"name": "Iphone 16 PROMAX 256 gb", "description": "ca nou", "offers": {"price": 3350, "priceCurrency": "RON"}}) + "</script>"
    monkeypatch.setattr(scanner, "DBX", None)
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R())
    go = lambda t: scanner.check_before_send({"u": R.url, "t": t, "p": 3350})
    assert go("Iphone 18 PROMAX 256 gb") == (False, "titlu schimbat") and go("Iphone 16 PROMAX 256 gb")[0]
