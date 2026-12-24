import pytest

import scanner
from radar import imob as m
from tests.test_bot_pipeline import CFG, bot  # noqa: F401


def raw(i, eur, mp=55, cat=1165, city="Pitesti", title="Apartament 2 camere", desc="decomandat", **p):
    par = {"m": str(mp), "constructie": "1977-1990", "floor": "fl_2", **p}
    return {"url": f"https://www.olx.ro/d/oferta/a-ID{i}.html", "title": title, "description": desc, "category": {"id": cat}, "location": {"cityName": city}, "isBusiness": False,
            "price": {"regularPrice": {"value": eur, "currencyCode": "EUR"}}, "params": [{"key": k, "normalizedValue": v} for k, v in par.items()]}


def test_citirea_datelor():
    a = m.parse(raw(1, 71500, title="Apartament 2 camere Găvana 2", desc="confort 2, ultimul etaj"), "ap")
    assert (a["rooms"], a["ppm"], a["zone"], a["era"]) == (2, 1300, "Găvana", "vechi") and "confort 2" in a["warn"]
    for t, d in (("Vand cota parte apartament", ""), ("Apartament", "se vinde la licitatie"), ("Garsoniera", "fost camin"), ("Apartamente disponibile bloc nou", "")):
        assert m.parse(raw(1, 71500, title=t, desc=d), "ap") is None
    t = m.parse(raw(2, 50, 1000, 709, title="Teren casa", extravilan_interavilan="intravilan"), "teren")
    assert t["eur"] == 50000 and t["ppm"] == 50                                    # „50 €” = pe metru
    assert m.parse(raw(2, 1, 1470, 709, title="Teren", extravilan_interavilan="intravilan"), "teren") is None
    assert m.parse(raw(2, 50000, 1000, 709, title="Teren", extravilan_interavilan="extravilan"), "teren") is None


@pytest.fixture
def run(bot, monkeypatch):  # noqa: F811
    st, pages, sent = bot[0], {"ap": [], "teren": []}, []
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "fetch", lambda u: u)
    monkeypatch.setattr(m, "ads", lambda u: [] if "page=" in u else pages["teren" if "terenuri" in u else "ap"])
    monkeypatch.setattr(scanner, "send", lambda s, t, *a, **k: sent.append((t, k)) or True)
    c = {**CFG, "defaults": {**CFG["defaults"], "imobiliare": True}}
    return st, pages, sent, lambda: scanner.scan_imob(c, st)


def test_apartament_sub_pretul_zonei(run):
    st, pages, sent, go = run
    pages["ap"] = [raw(f"c{i}", 80000 + i * 1000) for i in range(8)] + [raw(f"n{i}", 130000 + i * 900, constructie="dupa-2000") for i in range(8)] + [raw("bun", 60000), raw("teapa", 20000)]
    assert go() == 1
    t, k = sent[0]
    assert "60.000 €" in t and "Sub prețul zonei" in t and "9 anunțuri" in t and "Proprietar" in t and k["topic"] == "imob"
    assert go() == 0                                                               # nu revine
    pages["ap"][-2] = raw("bun", 54000)
    assert go() == 1 and "era 60.000 €" in sent[1][0]                              # revine doar ieftinit


def test_acelasi_apartament_la_doua_agentii_nu_e_dovada(run):
    st, pages, sent, go = run
    pages["ap"] = [raw(f"c{i}", 80000) for i in range(8)] + [raw("bun", 60000)]
    assert go() == 0


def test_terenuri_pe_metru(run):
    st, pages, sent, go = run
    land = lambda i, e, mp=700, c="Albota": raw(i, e, mp, 709, c, "Teren pentru casa", "utilitati", extravilan_interavilan="intravilan")
    pages["teren"] = [land(f"t{i}", 28000 + i * 1000) for i in range(7)] + [land("bun", 15000)]
    assert go() == 1 and "Teren intravilan · 700 m²" in sent[0][0]


def test_localitatea_din_titlu_bate_campul(run):
    f = lambda t, c="Pitesti": (m.parse(raw(1, 40000, 700, 709, c, t, extravilan_interavilan="intravilan"), "teren") or {}).get("city")
    assert f("Teren Smeura str Prunilor") == "Smeura" and f("Teren Pitesti Trivale") == "Pitesti" and f("Teren intre Pitesti si Bradu") == "Bradu" and f("Loturi de 500 mp") is None
    st, pages, sent, go = run
    land = lambda i, e, z="": raw(i, e, 700, 709, "Pitesti", "Teren casa " + z, "utilitati", extravilan_interavilan="intravilan")
    pages["teren"] = [land(f"t{i}", 90000 + i * 1000) for i in range(9)] + [land("x", 45000)]
    assert go() == 0                                                               # Pitești fără cartier: nu ghicim
    pages["teren"] = [land(f"z{i}", 90000 + i * 1000, "Trivale") for i in range(9)] + [land("y", 45000, "Trivale"), land("y2", 45000, "Trivale")]
    assert go() == 1
