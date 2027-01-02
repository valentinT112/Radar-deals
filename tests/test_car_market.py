"""Prețul unei mașini: mașini la fel, aduse la același an și rulaj, apoi verificate încă o dată cu aceeași cutie și caroserie (1.01.2027)."""
import json
import math

import pytest

import scanner
from radar import carcheck, vehicle as v, wide as w
from tests.test_bot_pipeline import CFG, bot  # noqa: F401
from tests.test_wide import C, car, web  # noqa: F401


# ---------- cutia și kilometrii ----------
@pytest.mark.parametrize("text,gear", [("BMW Seria 5 520d Aut. Luxury", "automata"), ("Peugeot 308 1.5 BlueHDi EAT8 Allure", "automata"), ("Volvo XC60 D4 Geartronic", "automata"), ("BMW X3 xDrive20d AT MHEV", "automata"),
                                       ("Mercedes-Benz C 220 d 9G-TRONIC", "automata"), ("Nissan Qashqai 1.3 Xtronic", "automata"), ("Peugeot 3008 1.2 BVM6", "manuala"), ("VW Golf 1.6 TDI manual", "manuala"),
                                       ("Audi A8 3.0 TDI", ""), ("Dacia Logan 1.5 dCi Laureate", ""), ("Skoda Octavia Combi", "")])
def test_gearbox_from_the_version(text, gear):
    assert v.gear(text) == gear


@pytest.mark.parametrize("km,year,real", [(230, 2021, 230000), ("198", 2020, 198000), (7, 2025, 7), (18, 2025, 18), (677, 2022, None), (2, 2016, None), (2500, 2018, None), (185000, 2016, 185000), (4700, 2018, 4700), (None, 2018, None)])
def test_short_mileage(km, year, real):
    assert v.real_km(km, year, 2027) == real


def test_short_mileage_in_ads_and_in_old_rows(web):
    a = v.olx_params({"params": [{"key": k, "value": x} for k, x in (("petrol", "diesel"), ("rulaj_pana", "230"), ("year", "2018"), ("engine_power", "120"), ("model", "focus"))], "category": {"id": 189}})
    assert a["km"] == 230000
    w.save(scanner.DBX, [car("x", 30000, year="2018", title="Mazda 6 2.2 Aut.", gear="")])
    scanner.DBX.c.execute("UPDATE cars SET km=230, gear=''")
    r = w.waiting(scanner.DBX)[0]
    assert (r["km"], r["gear"]) == (230000, "automata")


# ---------- prețul adus la același an și rulaj ----------
def one(**k):
    return {"url": "u", "title": "Mazda 6 2.2", "price": 50000, "year": 2016, "km": 200000, "fuel": "diesel", "hp": 150, "cc": 2191, "gear": "manuala", "body": "", "sport": "", "sport_desc": "", "var": "", "awd": 0, "rhd": 0, **k}


def test_bring_by_hand():
    me = one()
    assert v.bring(me, one(url="c")) == (50000, 1.0)                                        # aceeași mașină: același preț
    assert round(v.bring(me, one(url="c", year=2015))[0]) == round(50000 * math.exp(0.084))  # una mai veche cu un an costă mai puțin; adusă la anul ei, urcă
    assert round(v.bring(me, one(url="c", km=300000))[0]) == round(50000 * math.exp(0.16))   # una cu 100.000 km în plus, la fel
    assert round(v.bring(me, one(url="c", km=100000))[0]) == round(50000 * math.exp(-0.16))
    assert v.bring(me, one(url="c", hp=160))[0] < 50000 and v.bring(me, one(url="c", km=260000))[1] < 1


def test_market_keeps_only_the_same_car():
    me = one(url="me")
    pool = [one(url="a", price=52000), one(url="b", price=54000, year=2015, km=230000), one(url="automata", gear="automata"), one(url="mai noua", year=2017), one(url="prea veche", year=2013), one(url="me"),
            one(url="benzina", fuel="petrol"), one(url="alt motor", hp=184), one(url="4x4", awd=1), one(url="rs", sport="RS"), one(url="volan dreapta", rhd=1), one(url="departe", year=2014, km=390000)]
    got = v.market(me, pool)
    assert [c["url"] for c in got] == ["a", "b"] and got[1]["asked"] == 54000 and got[1]["price"] > 54000
    assert v.market(one(url="me", hp=None), pool) == []


def test_market_same_car_on_the_other_site_and_twins():
    me = one(url="me", km=201337)
    assert v.market(me, [one(url="geamăna", km=201337, price=49900)]) == []                     # aceiași kilometri la unitate: e chiar ea
    assert len(v.market(me, [one(url="x", km=150321), one(url="y", km=150321)])) == 1           # aceeași mașină, pusă de două ori
    assert len(v.market(me, [one(url="x", price=50000), one(url="x", price=50600)])) == 1        # același anunț, citit la alt curs
    assert len(v.market(one(url="me"), [one(url=str(i), km=150000 + 100 * i) for i in range(60)])) == 20


def test_cheap_car_compared_with_cars_from_other_years(web):
    st, pages, _, _ = web
    pages["olx.ro"] = [car("bun", 24000, km=180000)]
    w.save(scanner.DBX, [car(f"c{i}", 36000 + 400 * i, year=str(2013 + i % 3), site="av") | {"km": 170000 + 9000 * i} for i in range(9)])
    q = scanner.wide_cars(C, st)
    assert len(q) == 1 and "24.000" in q[0][2] and "adus la anul și kilometrii acesteia" in q[0][2]


# ---------- TVA ----------
@pytest.mark.parametrize("desc,eur,net", [("Pret 13.000 + TVA", 13000, True), ("Prețul: 32937€+TVA 21% = 39854€", 39854, False), ("15 500 euro plus TVA", 15500, True), ("TVA inclus, deductibil", 20000, False),
                                          ("Preturi intre 13 000 si 14 400 plus TVA", 13000, None), ("pret fara TVA", 9000, None), ("fara discutii", 9000, False),
                                          ("Pret fără TVA: 22.290 euro . . Pret (TVA inclus): 26.970 euro", 22290, True), ("Pret fără TVA: 22.290 euro . . Pret (TVA inclus): 26.970 euro", 26970, False),
                                          ("carte service. Pretul este fara TVA. Nu raspund la mesaje", 6900, True), ("18 400 euro fara TVA", 18400, True), ("Prețul este fără TVA, adică 12 000 + TVA", 15000, None)])
def test_price_without_vat(desc, eur, net):
    assert carcheck.without_vat(desc, eur) is net


# ---------- a doua verificare, cu aceeași cutie și caroserie ----------
def sheet(gear="manual", body="combi", ticks=("no_accident",), seller="PRIVATE", desc="Masina ingrijita", price="5000"):
    ad = {"description": f"<p>{desc}</p>", "price": {"value": price, "currency": "EUR"}, "seller": {"type": seller}, "details": [{"key": k, "value": "Da"} for k in ticks] + [{"key": "transmission", "value": "Fata"}],
          "parametersDict": {"gearbox": {"values": [{"value": gear, "label": "x"}]}, "body_type": {"values": [{"value": body, "label": "x"}]}}}
    return '<script id="__NEXT_DATA__" type="application/json">' + json.dumps({"props": {"pageProps": {"advert": ad}}}) + "</script>"


def test_sheet_facts():
    i = carcheck.info(sheet())
    assert (i["gear"], i["body"], i["seller"], i["yes"], i["no"]) == ("manuala", "combi", "particular", ["fără accident"], ["primul proprietar", "carte service"])
    assert carcheck.info("<html>") == {} and carcheck.info(sheet(body='x"><script>'))["body"] == ""


@pytest.fixture
def last(web, monkeypatch):
    """O ofertă găsită la prima vedere, apoi drumul ei până la trimitere, cu pagina și căutarea exactă puse de test."""
    st, pages, urls, _ = web
    u = car("bun", 24000, site="av")["url"]
    pages["sort"], pages["created_at_first"] = [], [car("bun", 21000, site="av")]
    w.save(scanner.DBX, [car(f"c{i}", 38000 + i * 300, site="av", km=190000 + 1000 * i) for i in range(8)])
    q = scanner.wide_cars(C, st)
    assert len(q) == 1

    def go(html, exact, desc="Masina ingrijita"):
        pages["enum_gearbox"] = exact
        scanner.DBX.c.execute("DELETE FROM comp_cache WHERE q LIKE 'exact:%'")
        scanner._PAGE[u] = {"desc": desc, "name": "", "lei": None, "car": 21000, "info": carcheck.info(html)}
        return scanner.final_deal(st, C, q[0][3], q[0][2], "")
    go.urls = urls
    return go


def test_second_look_confirms(last):
    ok, _, text, meta = last(sheet(), [car(f"e{i}", 37000 + i * 300, site="av", km=185000 + 1000 * i) for i in range(7)])
    assert ok and "verificată cu 7 mașini cu aceeași cutie și caroserie" in text and "nebifat în fișă: primul proprietar, carte service" in text and "Vinde un particular" in text
    assert meta["g"] in ("A", "B") and "anunțul nu a fost citit" not in text
    url = next(u for u in last.urls if "enum_gearbox" in u)
    assert "enum_gearbox%5D=manual" in url and "enum_body_type%5D=combi" in url and "float_mileage%3Afrom%5D=120000" in url and "float_mileage%3Ato%5D=280000" in url and "/de-la-2013?" in url and meta["u"].endswith("bun.html")


def test_second_look_stops_a_false_bargain(last):
    """La prima vedere părea cu 45% sub piață, dar celelalte erau automate; cu aceeași cutie costă la fel."""
    ok, why, _, _ = last(sheet(), [car(f"e{i}", 22000 + i * 200, site="av", km=185000 + 1000 * i) for i in range(7)])
    assert not ok and "aceeași cutie" in why


def test_second_look_without_enough_cars_is_never_sure(last):
    ok, _, text, meta = last(sheet(), [car("e1", 37000, site="av")])
    assert ok and meta["g"] == "C" and meta["v"] and "doar 1 mașină cu aceeași cutie și rulaj apropiat" in text
    assert "clasa A" not in text and "clasa B" not in text


def test_second_look_uses_our_own_cars_with_the_same_gearbox(last):
    """Autovit are doar două; celelalte, cu cutia scrisă, le-am adunat de pe OLX."""
    w.save(scanner.DBX, [car(f"o{i}", 37000 + 200 * i, gear="manuala") | {"km": 192000 + 1111 * i} for i in range(5)])
    ok, _, text, meta = last(sheet(), [car(f"e{i}", 37500 + 300 * i, site="av", km=186000 + 999 * i) for i in range(2)])
    assert ok and "verificată cu 7 mașini cu aceeași cutie" in text and "și caroserie" not in text and meta["g"] in ("A", "B")


def test_second_look_ignores_similar_cars_outside_the_filters(last):
    """Autovit completează lista cu mașini „asemănătoare”: alți ani, alt rulaj, poate altă cutie. Nu țin loc de dovadă."""
    exact = [car(f"e{i}", 37500 + 300 * i, site="av", km=186000 + 999 * i) for i in range(4)] + [car(f"v{i}", 30000, site="av", year="2009", km=300000 + 999 * i) for i in range(6)]
    ok, _, text, meta = last(sheet(), exact)
    assert ok and "nicio mașină cu aceeași cutie" in text and meta["g"] == "C"
    named = [car(f"n{i}", 37500 + 300 * i, site="av", km=186000 + 999 * i, title="Mazda 6 2.2 manual") for i in range(5)] + exact[4:]
    assert "verificată cu 5 mașini" in last(sheet(), named)[2]


def test_short_mileage_does_not_look_like_another_mileage(web):
    w.save(scanner.DBX, [car("x", 30000, year="2018")])
    scanner.DBX.c.execute("UPDATE cars SET km=230")
    u = car("x", 1)["url"]
    assert scanner.car_km(u) == 230000 and not carcheck.judge("Rulaj 230.000 km reali", "Mazda 6", 30000, "", scanner.car_km(u))[0]


def test_unreadable_car_page_is_never_sure(last):
    scanner._PAGE.clear()
    meta = {"n": "Mașini Mazda 6", "u": "https://www.autovit.ro/autoturisme/anunt/m-IDbun.html", "g": "B", "v": "", "l": "x", "a": 1, "p": 21000, "t": "Mazda"}
    ok, _, text, m = scanner.final_deal({}, C, meta, "🟢 Bună · clasa B · scor 80/100", "")
    assert ok and m["g"] == "C" and "clasa C" in text


@pytest.mark.parametrize("mk,part", [("mazda/6", "/autoturisme/mazda/6/de-la-2014?"), ("mercedes-benz/e", "/autoturisme/mercedes-benz/de-la-2014?search%5Bfilter_enum_model%5D%5B0%5D=e&"), ("volvo/v-40", "%5B0%5D=v40&"),
                                     ("volvo/xc-60", "%5B0%5D=xc-60&"), ("audi/a4", "%5B0%5D=a4&search%5Bfilter_enum_model%5D%5B1%5D=a4-avant&")])
def test_autovit_address_of_a_model(mk, part):
    assert part in w.autovit_url(mk, 2014)


def test_second_look_listens_to_autovit(last):
    """Dacă însuși Autovit spune că prețul e în medie, oferta nu mai e sigură."""
    exact = [car(f"e{i}", 37000 + i * 300, site="av", km=185000 + 1000 * i) for i in range(7)] + [{**car("bun", 21000, site="av"), "ind": "IN"}]
    ok, _, text, meta = last(sheet(), exact)
    assert ok and "Autovit îi trece prețul „în medie”" in text and meta["g"] == "C"


def test_second_look_reads_the_warnings(last):
    """„Martor aprins” o coboară; zgârieturile normale și schimbul de ulei nu."""
    exact = [car(f"e{i}", 37000 + i * 300, site="av", km=185000 + 1000 * i) for i in range(7)]
    assert last(sheet(), exact, "Mașina are un martor de avertizare aprins în bord.")[3]["g"] == "C"
    assert last(sheet(), exact, "Mici defecte estetice, normale pentru vârstă. Revizie cu schimb de ulei și filtre. Accept schimb cu auto mai ieftin.")[3]["g"] in ("A", "B")


def test_under_market_keeps_the_final_numbers(last):
    """La „sub piață” rămâne scris calculul făcut după citirea fișei, nu cel de la prima vedere, ca să putem măsura ulterior."""
    near = {**C["defaults"], "masini_sub_piata": {"minim_pct": 20, "pe_scanare": 2, "pe_zi": 15}}
    C["defaults"], keep = near, C["defaults"]
    try:
        ok, _, _, meta = last(sheet(), [car(f"e{i}", 28500 + i * 100, site="av", km=185000 + 1000 * i) for i in range(7)])
    finally:
        C["defaults"] = keep
    r = scanner.DBX.c.execute("SELECT median, grade FROM deal_analyses WHERE id=?", (meta["a"],)).fetchone()
    assert ok and meta["v"] == "aproape" and r["grade"] is None and r["median"] < 31000


def test_second_look_listens_to_the_ai(last, monkeypatch):
    """AI-ul poate doar să coboare o mașină, cu un citat din anunț; fără cheie nu e întrebat."""
    exact = [car(f"e{i}", 37000 + i * 300, site="av", km=185000 + 1000 * i) for i in range(7)]
    asked = []
    monkeypatch.setattr(scanner.ai, "ask", lambda *a, **k: asked.append(a) or {"kept": [("defect", "turbina fluiera")], "dropped": 0, "tin": 900, "tout": 40, "error": ""})
    assert last(sheet(), exact, "Masina merge bine, turbina fluiera putin")[3]["g"] in ("A", "B") and not asked
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setitem(C, "ai", {"enabled": True})
    ok, _, text, meta = last(sheet(), exact, "Masina merge bine, turbina fluiera putin")
    assert ok and meta["g"] == "C" and "„turbina fluiera” (observat de AI)" in text and len(asked) == 1
    assert scanner.DBX.c.execute("SELECT changed FROM ai_log").fetchone()[0] == 1


def test_second_look_adds_the_vat(last):
    exact = [car(f"e{i}", 37000 + i * 300, site="av", km=185000 + 1000 * i) for i in range(7)]
    eur = round(21000 / scanner.DBX_EUR["v"])
    ok, _, text, meta = last(sheet(), exact, f"Pret {eur} euro + TVA")
    assert ok and meta["p"] == round(21000 * 1.21) and "fără TVA" in text


def test_waiting_cars_are_judged_fast(web):
    """Câteva mii de mașini așteaptă la fiecare scanare; azi durează ~1 s pentru 3.000."""
    import random
    import time
    st, pages, _, _ = web
    r = random.Random(4)
    w.save(scanner.DBX, [car(f"z{i}", r.randint(20000, 60000), mk=f"mazda/{i % 12}", hp=r.choice((110, 150, 184)), year=str(r.randint(2012, 2020)), site="av") | {"km": r.randint(90000, 280000)} for i in range(3000)])
    t = time.perf_counter()
    scanner.wide_cars(C, st)
    assert time.perf_counter() - t < 15


def test_euro_rate_is_right_from_the_first_page(monkeypatch):
    monkeypatch.setitem(scanner.DBX_EUR, "v", 5.1)
    scanner.eff_cfg({"defaults": {"eur_to_lei": 5.35}}, {"settings": {}})
    assert scanner.DBX_EUR["v"] == 5.35
    scanner.eff_cfg({"defaults": {"eur_to_lei": 5.35}}, {"settings": {}, "eur_rate": {"value": 5.29}})
    assert scanner.DBX_EUR["v"] == 5.29
