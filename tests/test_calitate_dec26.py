"""Greșeli găsite la verificarea zilnică din 26.12.2026."""
import json
import time

import pytest

import scanner
from radar import adcheck
from radar import identify as I
from radar.db import DB

J = lambda d: adcheck.judge(d)[0]


@pytest.mark.parametrize("d", ["Model Esim blocat în rețea străină telefonul este functional", "Este blocat pe o retea din america", "telefonul este Fisurat Spate, bateria 89%", "Spatele este putin spart jos ,telefonu functioneaza perfect", "Sticla din spate crapata",
                               "Ecran defect in interior. Ecran fata bun", "Se vinde pt piese sau se poate folosi"])
def test_probleme_din_descriere(d):
    assert J(d)


@pytest.mark.parametrize("d", ["Nu este blocat in retea, liber", "Neblocat, merge in orice retea", "Spatele nu e spart, nici zgariat", "Doar folia e sparta, se vede in poze", "husa de spate sparta, primiti alta noua", "Ecran fara defecte, spatele impecabil", "Spatele are husa, folia sparta",
                               "Spatele e perfect, ecranul la fel"])
def test_descrieri_bune(d):
    assert not J(d)


def test_piesa_nu_e_produsul():
    m = lambda a, b: I.match(I.identify(a), I.identify(b))[0]
    assert m("iPhone 14 Pro  Placă Bază Liberă /// FACE ID", "Vand iPhone 14 Pro") != "exact" and m("Landou Cybex Priam Platinum", "Set cybex platinum/priam") != "exact"
    assert m("Iphone 15 promax 256gb", "iPhone 15 256gb") != "exact" and m("Iphone 15 promax 256gb", "iPhone 15 Pro Max 256gb") == "exact"
    assert not I.identify("Carucior Cybex Priam cu landou").accessory


def test_plus_tva():
    r = adcheck.PLUS_TVA.search
    assert r("Bmw X4 | Pret. 23.099€ + Tva ( 27.990€)") and r("pret fără TVA") and not r("BMW X4 TVA inclus") and not r("TVA deductibil")


def test_masina_pusa_de_doua_ori_e_o_singura_dovada():
    car = lambda u, km, p: {"url": u, "title": "BMW X1 xDrive18d", "price": p, "year": 2013, "km": km, "fuel": "diesel", "hp": 143, "cc": 1995, "gear": "", "body": "", "sport": "", "sport_desc": "", "var": "", "awd": 1, "rhd": 0, "mk": "bmw x1"}
    pool = [car("https://www.olx.ro/a", 231000, 38250), car("https://www.autovit.ro/a", 231000, 38250), car("https://www.olx.ro/b", 245000, 38950)]
    assert len(scanner.vehicle_comps(car("https://www.olx.ro/x", 224600, 19900), pool)) == 2


def test_anunt_repostat(monkeypatch):
    a = "iPhone 16 Pro Max telefonul se folosește zilnic fara probleme sanatatea bateriei este de 89% functional fara cont se da resetare la momentul vanzarii pretul este usor negociabil"
    page = {"t": a}

    class R:
        status_code = 200
        url = "https://www.olx.ro/d/oferta/x-IDabc.html"

        @property
        def text(self):
            return '<script type="application/ld+json">' + json.dumps({"description": page["t"], "offers": {"price": 1850, "priceCurrency": "RON"}}) + "</script>"
    monkeypatch.setattr(scanner, "DBX", DB(":memory:"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *x, **k: R())
    go = lambda i, p=1850: scanner.check_before_send({"u": f"https://www.olx.ro/d/oferta/x-ID{i}.html", "t": "iPhone 16 Pro Max", "p": p})
    assert go("a")[0] and go("a")[0]
    page["t"] = a + " mai exact pe wi-fi"
    assert go("b") == (False, "repostat")
    page["t"] = "Vand iPhone 16 Pro Max negru cumparat din magazin acum un an, cutie, cablu si factura, predare personala in Craiova sau curier"
    assert go("c")[0]
