"""Mașinile se compară doar cu aceeași versiune, motor, putere și cutie."""
import json

import scanner
from radar import vehicle as v
from tests.test_bot_pipeline import CFG, bot  # noqa: F401


def car(i, price, title="Skoda Octavia 2.0 TDI", hp=150, year="2015", km=210000, desc="", **k):
    return v.enrich({"url": f"https://www.olx.ro/d/oferta/o-ID{i}.html", "title": title, "price": price, "year": year, "km": km, "fuel": "diesel", "hp": hp,
                     "cc": 1968, "gear": "manuala", "location": "Preajba", "promoted": False, **k}, desc)


def test_versiunea_sportiva_nu_e_pachet_de_aspect():
    for t, w in {"Skoda Octavia vRS 2015": "RS", "Octavia V RS": "RS", "Golf 7 GTD": "GTD", "Golf 7 R 300cp": "R", "Focus ST X": "ST", "Audi S6": "S"}.items():
        assert v.sport(t) == w, t
    for t in ("Golf 7 R-Line", "Audi A4 S line", "Focus ST-Line", "BMW 520d M pachet", "Octavia cu jante RS", "Octavia 1.6 TDI"):
        assert v.sport(t) == "", t


def test_octavia_obisnuita_nu_se_compara_cu_vrs():
    me = car("me", 28079)
    pool = [car(1, 45188, "Skoda Octavia 3 vRS 2.0 TDI", 184), car(2, 45470, "Skoda Octavia vRS", 150), car(3, 38000), car(4, 44000, "Octavia Scout"),
            car(5, 39000, gear="automata"), car(6, 30000, hp=105, cc=1598), car(7, 43000, desc="Skoda Octavia vRS full"), car(8, 37000, "Skoda Octavia Ambition")]
    assert {c["price"] for c in scanner.vehicle_comps(me, pool)} == {38000, 37000}
    rs = car("rs", 40000, "Skoda Octavia vRS", 184)
    assert [c["price"] for c in scanner.vehicle_comps(rs, pool)] == [45188]


def test_fara_putere_sau_combustibil_nu_se_compara():
    assert scanner.vehicle_comps(car("me", 1, hp=None), [car(1, 2)]) == [] and scanner.vehicle_comps(car("me", 1), [car(1, 2, hp=None)]) == []


def test_avariata_si_volan_dreapta():
    assert car(1, 1, "Logan usor avariat")["bad"] and car(1, 1, desc="Se vinde cu motorul defect")["bad"]
    assert not car(1, 1, desc="Masina nu a fost avariata, fara lovituri").get("bad")
    assert scanner.vehicle_comps(car("me", 1), [car(1, 2, rhd=True)]) == []


def test_datele_tehnice_din_pagina_olx():
    p = [{"key": k, "normalizedValue": x} for k, x in {"petrol": "diesel", "rulaj_pana": "237362", "engine_power": "140", "enginesize": "1968", "gearbox": "manual", "year": "2012", "steering_wheel": "lhd"}.items()]
    st = json.dumps(json.dumps({"listing": {"listing": {"ads": [{"url": "https://www.olx.ro/d/oferta/x-IDabc.html", "description": "ok", "params": p}]}}}))
    a = scanner.add_state([{"url": "https://www.olx.ro/d/oferta/x-IDabc.html", "title": "Skoda Octavia", "price": 1, "year": "", "km": None}], f"window.__PRERENDERED_STATE__= {st};")[0]
    assert (a["fuel"], a["hp"], a["cc"], a["gear"], a["year"], a["km"]) == ("diesel", 140, 1968, "manuala", "2012", 237362)
    assert v.olx_params({"params": [{"key": "state", "value": "used"}]}) == {}


def test_alerta_spune_cu_ce_a_comparat(bot):  # noqa: F811
    st, page, sent = bot
    cfg = {**CFG, "searches": [{"q": "skoda octavia", "name": "OLX Skoda Octavia", "group_by_year": True, "deal_pct": 20, "max_below": 50, "min_profit": 1500, "min_roi": 15, "cerere": "mare"}]}
    base = [car(i, p) for i, p in enumerate([38000, 38500, 37500, 39000, 38200, 37900, 38800, 38100])] + [car(f"r{i}", 60000 + i, "Skoda Octavia vRS", 184) for i in range(8)]
    page["ads"] = base
    scanner.scan_once(cfg, st)
    page["ads"] = base + [car("bun", 24000)]
    scanner.scan_once(cfg, st)
    m = [d["text"] for k, d in sent if k == "sendMessage" and "reply_markup" in d]
    assert len(m) == 1 and "150 CP" in m[0] and "Mașini la fel" in m[0] and "210.000 km" in m[0] and "60.0" not in m[0]


def test_nimic_care_umfla_pretul():
    me = car("me", 26250, "Ford Kuga 2.0 TDCi", 163, "2012", 264000)
    k = lambda i, p, **x: car(i, p, x.pop("title", "Ford Kuga 2.0 TDCi"), 163, x.pop("year", "2012"), x.pop("km", 260000), **x)
    pool = [k(1, 45000, year="2013"), k(2, 44000, km=150000), k(3, 43000, title="Ford Kuga 2.0 TDCi 4x4"), k(4, 30000), k(5, 29000, year="2011"), k(6, 31000, gear="")]
    assert {c["price"] for c in scanner.vehicle_comps(me, pool)} == {30000, 29000, 31000}
    assert not v.comparable(k(1, 1, title="Dacia Sandero"), k(2, 1, title="Dacia Sandero Stepway"))
    assert not v.comparable(k(1, 1, gear=""), k(2, 1, gear="automata"))


def test_piata_masinii_se_cauta_filtrat_o_data(bot, monkeypatch):  # noqa: F811
    urls = []
    monkeypatch.setattr(scanner, "fetch", lambda u: urls.append(u) or "")
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "get_listings", lambda h, u, e: [car(1, 38000), {**car(2, 100), "bad": "avariată"}])
    cfg = {**CFG, "autopilot": [{"autovit": "skoda/octavia?x=1", "name": "Autovit Skoda Octavia"}]}
    b = {"left": 1}
    for _ in range(2):
        assert [x["price"] for x in scanner.car_market(cfg, "OLX Skoda Octavia", car("me", 1), b)] == [38000]
    assert len(urls) == 1 and "skoda/octavia/de-la-2014?" in urls[0] and "to%5D=2015" in urls[0] and "from%5D=132" in urls[0] and b["left"] == 0
    assert scanner.car_market(cfg, "OLX Alta", car("me", 1), {"left": 1}) == []


def test_anul_din_titlu_nu_e_pret():
    card = lambda i, t, p: f'<div><div><a href="/d/oferta/x-ID{i}.html"><h4>{t}</h4></a><p>{p}</p><p>Ploiesti - Azi la 10:00</p><span>2015 - 243 756 km</span></div></div>'
    html = card("a", "Opel Astra J 1.6 Cdti 2015 EURO 6", "3 890 €") + card("b", "Golf 2010 EURO 5", "Schimb") + card("c", "Golf 7", "20 000 lei")
    ads = {a["url"][-6]: a["price"] for a in scanner.parse_listings(f"<html><body>{html}</body></html>", "https://www.olx.ro/oferte/q-x/", 5.0)}
    assert ads == {"a": 19450, "c": 20000}


def test_aceeasi_masina_pe_celalalt_site_nu_e_comparabila():
    assert scanner.vehicle_comps(car("me", 1, km=243756), [car(1, 19450, km=243756), car(2, 20000, km=250000)])[0]["price"] == 20000
