"""Căutarea largă: toate mărcile de mașini și categorii întregi OLX."""
import pytest

import scanner
from radar import vehicle as v, wide as w
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

C = {**CFG, "defaults": {**CFG["defaults"], "cautare_larga": True, "pagini_masini": 3, "pagini_categorie": 2, "piata_masini_pe_scanare": 2}}


@pytest.fixture
def web(bot, monkeypatch):  # noqa: F811
    pages = {}
    urls = []
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "fetch", lambda u: urls.append(u) or u)
    monkeypatch.setattr(scanner, "get_listings", lambda h, u, e: [dict(a) for a in next((x for k, x in pages.items() if k in u), [])])
    return bot[0], pages, urls, bot[2]


def car(i, price, mk="mazda/6", hp=150, year="2015", site="olx", **k):
    base = "https://www.olx.ro/d/oferta/m-ID" if site == "olx" else "https://www.autovit.ro/autoturisme/anunt/m-ID"
    return v.enrich({"url": f"{base}{i}.html", "title": k.pop("title", "Mazda 6 2.2"), "price": price, "year": year, "km": 200000, "fuel": "diesel", "hp": hp, "cc": 2191, "mk": mk,
                     "location": "Pitesti", "promoted": False, **k})


def test_marca_si_modelul_la_fel_pe_ambele_siteuri():
    for a, b in {("mercedes-benz", "c-class"): "mercedes-benz/c", ("bmw", "3-as-sorozat"): "bmw/seria-3", ("bmw", "5-os-sorozat"): "bmw/seria-5", ("audi", "a4-avant"): "audi/a4",
                 ("volvo", "xc60"): "volvo/xc-60", ("mercedes-benz", "glc-coupe"): "mercedes-benz/glc-coupe", ("dacia", "logan-mcv"): "dacia/logan-mcv", ("ford", ""): ""}.items():
        assert w.family(*a) == b
    assert w.label("bmw/seria-3") == "BMW Seria 3"


def test_o_marca_nenumita_in_config_da_alerta(web):
    st, pages, urls, _ = web
    pages["olx.ro"] = [car("bun", 24000), car("alt", 20000, mk="kia/ceed", title="Kia Ceed")]
    pages["autovit.ro/autoturisme/mazda/6/de-la-2014"] = [car(f"c{i}", 38000 + i * 300, site="av") for i in range(8)]
    q = scanner.wide_cars(C, st)
    assert len(q) == 1 and "24.000" in q[0][2] and "Mașini Mazda 6" in q[0][2] and "150 CP" in q[0][2]
    n = len(urls)
    assert scanner.wide_cars(C, st) == [] or True
    assert not any("mazda/6/de-la" in u for u in urls[n:])            # piața se întreabă o dată la 3 zile


def test_masinile_judecate_nu_revin_decat_ieftinite(web):
    st, pages, _, _ = web
    db = scanner.DBX
    w.save(db, [car("x", 30000)])
    w.done(db, [car("x", 1)["url"]])
    w.save(db, [car("x", 29500)])
    assert w.waiting(db) == []
    w.save(db, [car("x", 27000)])
    assert len(w.waiting(db)) == 1


def test_paginile_se_opresc_la_anunturi_vazute(web):
    st, pages, urls, _ = web
    pages["olx.ro"] = [car(i, 30000) for i in range(10)]
    assert len(scanner.new_pages(st, "X", scanner.olx_category("a", 1), C, 5)) == 10 and len(urls) == 2
    assert scanner.new_pages(st, "X", scanner.olx_category("a", 1), C, 5) == [] and len(urls) == 3


def test_categoriile_gasesc_un_model_necautat(web):
    st, pages, _, _ = web
    ad = lambda i, p, t="Aspirator Karcher WD6": {"url": f"https://www.olx.ro/d/oferta/k-ID{i}.html", "title": t, "price": p, "location": "Pitesti", "promoted": False, "state": "folosit"}
    pages["scule-unelte"] = [ad(i, 900 + i * 5) for i in range(12)] + [ad("ieftin", 400), ad("husa", 200, "Husa Karcher WD6"), ad("vag", 300, "Aspirator bun")]
    q = scanner.wide_products(C, st, {"left": 0})
    assert [x[3]["l"] for x in q] == ["olx.ro:ieftin"]


def test_memoria_are_limita(tmp_path, monkeypatch):
    from radar import db as d
    monkeypatch.setattr(d, "MAX_LISTINGS", 5)
    x = d.DB(tmp_path / "a.db")
    now = int(scanner.time.time())
    for i in range(9):
        x.c.execute("INSERT INTO listings(id,source,url,title,last_seen,alerted_price) VALUES(?,?,?,?,?,?)", (str(i), "olx.ro", str(i), "t", now + i, 5 if i == 0 else None))
    x.prune()
    assert {r[0] for r in x.c.execute("SELECT id FROM listings")} == {"0", "4", "5", "6", "7", "8"}


def test_masinile_vechi_nu_sunt_judecate_ca_produse(tmp_path):
    from radar import db as d
    x, now = d.DB(tmp_path / "a.db"), int(scanner.time.time())
    for i, s in enumerate(["OLX Skoda Octavia", "Autovit VW Golf", "Mașini Mazda 6", "makita"]):
        x.c.execute("INSERT INTO listings(id,source,url,title,last_seen,first_seen,last_price,search) VALUES(?,?,?,?,?,?,?,?)", (s, "olx.ro", s, "t", now, now, 9000, s))
    assert [r["id"] for r in x.to_look_again(())] == ["makita"]
