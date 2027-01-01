"""Anii în care s-au vândut două generații: cea veche costă mai puțin, iar anunțurile OLX nu spun care e (1.01.2027: un Audi Q5 din 2017, 8R, comparat cu FY)."""
import json

import pytest

import scanner
from radar import carcheck, generation as g, wide as w
from tests.test_bot_pipeline import bot  # noqa: F401
from tests.test_car_market import last, sheet  # noqa: F401
from tests.test_wide import car, web  # noqa: F401

TABLE = {"audi/q5": [["gen-8r-2008-2016", "8R [2008 - 2016]", 2008, 2016], ["gen-fy-2016", "FY [2016 - Prezent]", 2016, 9999]],
         "volkswagen/golf": [["gen-vi-2008-2013", "VI [2008 -2013]", 2008, 2013], ["gen-vii-2012-2020", "VII [2012 - 2020]", 2012, 2020], ["gen-viii-2020", "VIII [2020 - Prezent]", 2020, 9999]],
         "volkswagen/tiguan": [["gen-i", "I [2007 -2015]", 2007, 2015], ["gen-ii", "II [2016 - Prezent]", 2016, 9999]],
         "skoda/octavia": [["gen-ii", "II [2004 - 2013]", 2004, 2013], ["gen-iii", "III [2013 - 2019]", 2013, 2019]],
         "bmw/seria-3": [["gen-e90", "E90/E91/E92/E93 [2005 - 2013]", 2005, 2013], ["gen-f30", "F30/F31/F34 [2011 - 2019]", 2011, 2019], ["gen-g20", "G20/G21 [2018 - 2026]", 2018, 2026]],
         "opel/astra": [["gen-j", "J [2009 - 2018]", 2009, 2018], ["gen-k", "K [2015 - 2021]", 2015, 2021]], "ford/focus": [["gen-3", "MK3 [2010 - 2018]", 2010, 2018], ["gen-4", "MK4 [2018 - Prezent]", 2018, 9999]],
         "mazda/6": [["gen-gh", "GH1 [2007 - 2015]", 2007, 2015], ["gen-gj", "GJ1 [2015 - Prezent]", 2015, 9999]]}


def search_page(*models):
    """O pagină de căutare Autovit: filtrele au generațiile tuturor modelelor."""
    states = [{"filterId": "filter_enum_generation", "conditions": [{"filterId": "filter_enum_make", "value": mk.split("/")[0]}, {"filterId": "filter_enum_model", "value": mk.split("/")[1]}],
               "values": [{"values": [{"id": i, "name": n} for i, n in gens]}]} for mk, gens in models]
    body = {"props": {"pageProps": {"urqlState": {"1": {"data": json.dumps({"advertSearch": {"filters": {"states": states}}})}, "2": {"data": "{stricat"}}}}}
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(body) + "</script>"


def test_lista_generatiilor_din_pagina():
    t = g.parse(search_page(("bmw/x1", [("gen-e84", "E84 [ 2009 - 2015]"), ("gen-f48", "F48 [2015 - Prezent]")]), ("renault/clio", [("gen-iv", "IV [2012 - 2019"), ("x", "fără ani")]), ("mercedes-benz/cla-250", [("c174", "C174 (2025-Present)")])))
    assert t == {"bmw/x1": [["gen-e84", "E84 [ 2009 - 2015]", 2009, 2015], ["gen-f48", "F48 [2015 - Prezent]", 2015, 9999]], "renault/clio": [["gen-iv", "IV [2012 - 2019", 2012, 2019]], "mercedes-benz/cla-250": [["c174", "C174 (2025-Present)", 2025, 9999]]}
    assert g.parse("<html>") == {} and g.parse("") == {} and [g.name(x[0]) for x in t.values()] == ["E84", "IV", "C174"]


@pytest.mark.parametrize("mk,year,names", [("audi/q5", 2015, ["8R"]), ("audi/q5", 2016, ["8R", "FY"]), ("audi/q5", 2017, ["8R", "FY"]), ("audi/q5", 2018, ["FY"]), ("volkswagen/golf", 2013, ["VI", "VII"]), ("volkswagen/golf", 2016, ["VII"]), ("volkswagen/golf", 2014, ["VII"]), ("bmw/seria-3", 2020, ["G20/G21"]), ("volkswagen/golf", 2021, ["VII", "VIII"]), ("volkswagen/golf", 2022, ["VIII"]), ("renault/kadjar", 2017, [])])
def test_din_ce_generatie_poate_fi(mk, year, names):
    assert [g.name(x) for x in g.at(TABLE, mk, year)] == names


@pytest.mark.parametrize("mk,year,text,name", [
    ("audi/q5", 2017, "Audi Q5 2.0 Tdi 190 cp", ""), ("audi/q5", 2017, "Audi Q5 FY S-line", "FY"), ("audi/q5", 2017, "Q5 8R facelift", "8R"), ("audi/q5", 2017, "Nu e 8R, e FY", ""),
    ("volkswagen/golf", 2013, "Golf 7 1.6 TDI", "VII"), ("volkswagen/golf", 2013, "VW Golf VI 2.0", "VI"), ("volkswagen/golf", 2013, "Golf 1.6 TDI", ""), ("volkswagen/golf", 2020, "Golf MK8 1.5", "VIII"),
    ("volkswagen/tiguan", 2016, "Tiguan 2.0 TDI", ""), ("volkswagen/tiguan", 2016, "Tiguan 2 2.0 TDI", "II"), ("volkswagen/tiguan", 2016, "Tiguan II 2016", "II"), ("skoda/octavia", 2013, "Octavia 3 1.6 tdi", "III"),
    ("skoda/octavia", 2013, "Octavia 2.0 TDI", ""), ("skoda/octavia", 2013, "Octavia 2 2013", "II"), ("bmw/seria-3", 2019, "BMW 320d F31 touring", "F30/F31/F34"), ("bmw/seria-3", 2019, "BMW 320d G20", "G20/G21"),
    ("opel/astra", 2016, "Astra K 1.6", "K"), ("opel/astra", 2016, "Opel Astra 1.6 CDTI", ""), ("ford/focus", 2018, "Ford Focus mk4", "MK4"), ("ford/focus", 2018, "Ford Focus 1.5", "")])
def test_generatia_scrisa_in_anunt(mk, year, text, name):
    gens = g.at(TABLE, mk, year)
    hit = next((x for x in gens if x[0] == g.said(mk, gens, text)), None)
    assert (g.name(hit) if hit else "") == name


def test_tabelul_se_citeste_o_data_si_rezista_la_o_pagina_goala(web, monkeypatch):
    _, _, urls, _ = web
    many = search_page(*((f"m/{i}", [("a", "I [2010 - 2015]"), ("b", "II [2015 - Prezent]")]) for i in range(60)))
    monkeypatch.setattr(scanner, "fetch", lambda u: urls.append(u) or many)
    assert len(scanner.generations()) == 60 == len(scanner.generations()) and len(urls) == 1
    scanner.DBX.cache_put("alt", 1)                            # cache-ul obișnuit se curăță la 7 zile; tabelul rămâne
    scanner.DBX.keep_put("generatii", scanner.generations(), 1)
    scanner.DBX.c.execute("UPDATE meta SET v=json_set(v, '$.ts', CAST(strftime('%s','now') AS INTEGER) - 30*86400) WHERE k='generatii'")
    monkeypatch.setattr(scanner, "fetch", lambda u: urls.append(u) or "<html>")
    assert len(scanner.generations()) == 60 == len(scanner.generations()) and len(urls) == 2


# ---------- a doua verificare, într-un an cu două generații ----------
def gen_sheet(gen=""):
    return sheet().replace('"body_type":', f'"generation": {{"values": [{{"value": "{gen}", "label": "x"}}]}}, "body_type":') if gen else sheet()


def cars(tag, price, n=7):
    return [car(f"{tag}{i}", price + i * 300, site="av", km=185000 + 1000 * i) for i in range(n)]


@pytest.fixture
def two(last, web):  # noqa: F811
    """Anul mașinii are două generații; fiecare căutare pe generație întoarce mașinile ei."""
    pages = web[1]

    def go(old, new, html=None, desc="Masina ingrijita", mixed=None):
        scanner.DBX.keep_put("generatii", TABLE)
        for k in ("enum_gearbox", "=gen-gh", "=gen-gj"):
            pages.pop(k, None)
        pages["=gen-gh"], pages["=gen-gj"] = old, new
        return last(html or sheet(), mixed if mixed is not None else old + new, desc)
    return go


def test_fisa_spune_generatia(two, last):
    ok, _, text, meta = two(cars("v", 20000), cars("n", 37000), gen_sheet("gen-gj"))
    assert ok and meta["g"] in ("A", "B") and "aceeași generație (GJ1)" in text and "două generații" not in text
    assert any("enum_generation%5D=gen-gj" in u for u in last.urls) and not any("=gen-gh" in u for u in last.urls)


def test_generatia_veche_nu_e_comparata_cu_cea_noua(two):
    """Exact greșeala de la Q5: la prețul generației noi părea un chilipir, la prețul generației ei e normală."""
    ok, why, _, _ = two(cars("v", 21500), cars("n", 37000), gen_sheet("gen-gh"))
    assert not ok and "nu e sub piață" in why


def test_nu_stim_generatia_dar_e_ieftina_si_ca_veche(two):
    ok, _, text, meta = two(cars("v", 35000), cars("n", 45000))
    assert ok and meta["g"] in ("A", "B") and "sub piață chiar dacă e din generația veche (GH1)" in text


def test_nu_stim_generatia_si_ca_veche_e_la_pret(two):
    ok, _, text, meta = two(cars("v", 21500), cars("n", 37000), mixed=cars("n", 37000))
    assert ok and meta["g"] == "C" and meta["v"] and "s-au vândut două generații (GH1 și GJ1)" in text and "clasa B" not in text


def test_generatia_din_descriere(two):
    ok, _, text, meta = two(cars("v", 21500), cars("n", 37000), desc="Mazda 6 GJ1, primul proprietar")
    assert ok and meta["g"] in ("A", "B") and "aceeași generație (GJ1)" in text


def test_prea_putine_din_generatia_veche(two):
    ok, _, text, meta = two(cars("v", 35000, 2), cars("n", 37000), gen_sheet("gen-gh"), mixed=cars("n", 37000))
    assert ok and meta["g"] == "C" and "prea puține mașini din generația ei (GH1)" in text


def test_intr_un_an_cu_o_singura_generatie_nu_se_schimba_nimic(last, web):
    scanner.DBX.keep_put("generatii", {"mazda/6": [["gen-gj", "GJ1 [2012 - Prezent]", 2012, 9999]]})
    ok, _, text, meta = last(sheet(), cars("e", 37000))
    assert ok and meta["g"] in ("A", "B") and "generați" not in text and not any("enum_generation" in u for u in web[2])
    assert carcheck.info(gen_sheet("gen-e90-e91-e92-e93-2005-2013"))["gen"] == "gen-e90-e91-e92-e93-2005-2013" and w.label("mazda/6")
