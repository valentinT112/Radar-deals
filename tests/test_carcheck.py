"""Descrierile și câmpurile Autovit (semnalat de utilizator pe 26.12.2026: o cesiune de leasing trimisă drept chilipir)."""
import json

import pytest

import scanner
from radar import carcheck as C


def page(desc="Masina ingrijita", details=(), price="25500"):
    ad = {"description": f"<p>{desc}</p>", "price": {"value": price, "currency": "EUR"}, "details": [{"key": k, "value": v} for k, v in details]}
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"advert": ad}}}) + "</script>"


@pytest.mark.parametrize("d,why", [("Pret cesiune leasing 25.500E", "leasing"), ("Preluare contract de leasing", "leasing"), ("predare leasing auto, 43 rate ramase", "leasing"), ("Defect /motor Avariat. Motorul pornește, dar are o bătaie!", "motor"), ("anvelope de iarna  Probleme la motor", "motor"),
                                   ("Motorul consuma ulei și necesită completare periodică", "ulei"), ("Motorul consumă aproape 1 litru de ulei la un plin", "ulei"), ("Autoturism ușor avariat.", "avariat"), ("masina nu pornește", "pornește"), ("#VolanPeDreapta", "volan")])
def test_opreste(d, why):
    assert why in C.judge(d)[0]


@pytest.mark.parametrize("d", ["Provin din flote de leasing operational", "Posibilitate leasing pe 5 ani, finantare fara avans, rate fixe", "Motorul nu consuma ulei, porneste la cheie", "Fara probleme la motor sau cutie", "Masina nu este avariata, fara accidente", "Neavariata, fara daune",
                               "Volan reglabil, senzori spate dreapta", "intorc volanul maxim stanga sau dreapta", "Motorul și cutia merg bine, nu are nicio bataie", "Consum mediu 6 l/100 km, schimb ulei facut recent", "Oglinda dreapta nu functioneaza", "Se preda din leasing cu acte in regula"])
def test_nu_opreste(d):
    assert not C.judge(d)[0]


def test_avertismente():
    assert "martor" in C.judge("Mașina funcționează, însă are un martor de avertizare aprins în bord.")[1][0]
    assert "lovit" in " ".join(C.judge("Auto fost lovit in partea dreapta spate")[1])
    assert not C.judge("Fara niciun martor aprins. Avans 0, rate fixe, se accepta orice venit")[1]


def test_campurile_autovit():
    p = C.parse_autovit
    assert p(page()) == {"desc": " . Masina ingrijita . ", "name": "", "price": 25500.0, "cur": "EUR", "flag": ""}
    assert p(page(details=[("leasing_concession", "Da")]))["flag"] == "leasing de preluat" and p(page(details=[("damaged", "Da")]))["flag"] == "avariată" and p(page(details=[("rhd", "Pe dreapta")]))["flag"] == "volan pe dreapta"
    assert not p(page(details=[("damaged", "Nu"), ("rhd", "Pe stânga"), ("registered", "Da")]))["flag"]
    assert p("<html></html>") == {} and p('<script id="__NEXT_DATA__">{"props":{}}</script>') == {}


def test_inainte_de_alerta(monkeypatch):
    box = {}

    class R:
        status_code, url = 200, "https://www.autovit.ro/autoturisme/anunt/bmw-seria-5-ID7abc.html"
        text = property(lambda self: box["html"])
    monkeypatch.setattr(scanner, "DBX", None)
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R())
    go = lambda h: (box.update(html=h), scanner.check_before_send({"u": R.url, "t": "BMW Seria 5", "p": 127500, "n": "Mașini BMW Seria 5"}))[1]
    assert go(page(details=[("leasing_concession", "Da")])) == (False, "leasing de preluat") and go(page("Pret cesiune leasing 25.500E"))[0] is False
    assert go(page()) == (True, "") and go(page(price="31000")) == (False, "preț crescut")
    ok, note = go("<html>alt format</html>")
    assert ok and "Nu am putut citi descrierea" in note
