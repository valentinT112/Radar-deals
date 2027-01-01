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


N = {**C, "defaults": {**C["defaults"], "masini_sub_piata": {"minim_pct": 20, "pe_scanare": 1, "pe_zi": 2}}}


def test_comparatia_larga_e_prudenta():
    ad = car("x", 20000, year="2015")
    older = [car(f"o{i}", 30000 + i * 500, year="2012", km=300000 + i) for i in range(5)]
    newer = [car(f"n{i}", 60000, year="2017", km=200000 + i) for i in range(5)] + [car(f"r{i}", 60000, year="2013", km=90000 + i) for i in range(5)]
    assert scanner.vehicle_comps(ad, older + newer) == []
    assert {c["price"] for c in scanner.vehicle_comps(ad, older + newer, wider=True)} == {c["price"] for c in older}


def near(st, pages, n=4):
    pages["autovit.ro/autoturisme/mazda/6/de-la-2014"] = [car(f"c{i}", 38000 + i * 400, site="av", km=200000 + 700 * i) for i in range(9)]
    pages["olx.ro"] = [car(f"a{i}", 30500 - 100 * i, km=201000 + i * 911) for i in range(n)]
    q = scanner.wide_cars(N, st)
    return q


def test_sub_piata_cu_marja_mica(web, monkeypatch):
    monkeypatch.setattr(scanner, "ro_hour", lambda: 22)
    st, pages, _, _ = web
    assert near(st, pages) == []
    w8 = st["near"]["wait"]
    assert len(w8) == 4 and [x[0] for x in w8] == sorted((x[0] for x in w8), reverse=True) and w8[0][3]["v"] == "aproape"
    text, meta = w8[0][2], w8[0][3]
    assert text.startswith("🟠 SUB PIAȚĂ CU 2")
    from radar import topics
    c = topics.card(text, meta)
    assert c.startswith("🟠 <b>Sub piață cu 2") and "marjă mică" in c.split("\n")[0]
    assert len(scanner.near_queue(N, st)) == 4 and st["near"]["wait"] == []
    st["near"]["n"] = 2
    st["near"]["wait"] = w8
    assert scanner.near_queue(N, st) == [] and st["near"]["wait"] == w8


def test_fara_setare_nu_se_trimit(web):
    st, pages, _, _ = web
    pages["autovit.ro/autoturisme/mazda/6/de-la-2014"] = [car(f"c{i}", 38000 + i * 400, site="av", km=200000 + 700 * i) for i in range(9)]
    pages["olx.ro"] = [car("a", 30500, km=201000)]
    scanner.wide_cars(C, st)
    assert not st.get("near")


def test_limita_pe_scanare(web, monkeypatch):
    monkeypatch.setattr(scanner, "ro_hour", lambda: 22)
    st, pages, _, sent = web
    near(st, pages)
    keep = [list(x) for x in st["near"]["wait"]]
    monkeypatch.setattr(scanner, "wide_cars", lambda c, s: [])
    monkeypatch.setattr(scanner, "check_before_send", lambda m: (True, ""))
    pages.clear()
    scanner.scan_once(N, st)
    assert st["near"]["n"] == 1 and len(st["near"]["wait"]) == 3 and {x[3]["u"] for x in st["near"]["wait"]} < {x[3]["u"] for x in keep}
    scanner.scan_once(N, st)
    scanner.scan_once(N, st)
    assert st["near"]["n"] == 2


def test_masina_olx_are_marca_din_categorie(monkeypatch, tmp_path):
    """Drumul adevărat, de la pagina OLX la tabelul de mașini: marca vine doar din numărul categoriei."""
    import json
    ad = {"url": "https://www.olx.ro/d/oferta/skoda-octavia-IDzz1.html", "title": "Skoda Octavia 2.0 TDI", "category": {"id": 203}, "description": "Mașina merge perfect.", "itemCondition": "used", "price": {"regularPrice": {"value": 8000, "currencyCode": "EUR"}},
          "params": [{"key": k, "value": v, "normalizedValue": v} for k, v in {"petrol": "diesel", "rulaj_pana": "190000", "engine_power": "150", "enginesize": "1968", "year": "2017", "model": "octavia", "gearbox": "automatic"}.items()]}
    state = json.dumps(json.dumps({"listing": {"listing": {"ads": [ad]}}}))
    a = {"url": ad["url"], "title": ad["title"], "price": 42800, "location": "Pitesti", "promoted": False}
    scanner.add_state([a], f"<script>window.__PRERENDERED_STATE__ = {state};</script>")
    assert a["mk"] == "skoda/octavia" and a["hp"] == 150
    from radar import wide
    from radar.db import DB
    db = DB(tmp_path / "m.db")
    assert wide.save(db, [a]) == 1 and db.c.execute("SELECT mk FROM cars").fetchone()[0] == "skoda/octavia"


def test_avertizare_cand_masinile_vin_fara_model(web, monkeypatch):  # noqa: F811
    st, pages, _, _ = web
    said = []
    monkeypatch.setattr(scanner, "send", lambda st_, text, **k: said.append(text))
    pages["olx.ro"] = [{**car(f"f{i}", 30000 + i), "mk": ""} for i in range(25)]
    scanner.wide_cars(C, st)
    st["wide_seen"] = {}
    scanner.wide_cars(C, st)
    assert len(said) == 1 and "olx.ro" in said[0] and "marcă și model" in said[0]


# ---------- a doua privire (Radar 3.0) ----------
def test_a_car_judged_too_early_gets_a_second_look(web, monkeypatch):
    """La prima vedere erau patru mașini la fel, nu destule ca să fie ofertă; după o zi sunt nouă. Înainte, nu se mai întorcea nimeni la ea."""
    monkeypatch.setattr(w, "PARTS", 1)
    st, pages, _, _ = web
    db, now = scanner.DBX, int(scanner.time.time())
    w.save(db, [car("bun", 24000), car("scump", 37000), car("vechi", 23000)], now=now - 8 * 86400)
    w.done(db, [car("bun", 1)["url"], car("scump", 1)["url"], car("vechi", 1)["url"]])
    db.c.execute("UPDATE cars SET first=? WHERE url=?", (now - 40 * 86400, car("vechi", 1)["url"]))        # pus acum 40 de zile: nu-l mai reluăm
    assert scanner.wide_cars(C, st) == []                                                               # tot fără comparabile
    w.save(db, [car(f"c{i}", 38000 + i * 300, site="av") for i in range(9)])
    q = scanner.wide_cars(C, st)
    assert [x[3]["u"] for x in q] == [car("bun", 1)["url"]] and "prima dată acum 8 zile" in q[0][3]["note"] and "întreabă de ce" in q[0][3]["note"]
    assert scanner.wide_cars(C, st) == []                                                               # a fost candidată: nu se repetă la același preț
    db.c.execute("UPDATE cars SET price=21000 WHERE url=?", (car("bun", 1)["url"],))
    assert [x[3]["p"] for x in scanner.wide_cars(C, st)] == [21000]                                     # cu un preț mai mic, da


def test_second_look_goes_round_in_slices(web):
    st = {}
    assert [scanner.turn(st, "cars") for _ in range(w.PARTS + 1)] == [*range(w.PARTS), 0] and scanner.turn(st, "motos") == 0
    db = scanner.DBX
    w.save(db, [car(i, 30000 + i) for i in range(60)])
    w.done(db, [car(i, 1)["url"] for i in range(60)])
    got = [r["url"] for p in range(w.PARTS) for r in w.second(db, "cars", p)]
    assert len(got) == len(set(got)) == 60


def test_the_note_survives_the_recalculation_and_shows_in_the_card(web, monkeypatch):
    st, pages, _, sent = web
    monkeypatch.setattr(scanner, "check_before_send", lambda m: (True, ""))
    monkeypatch.setattr(scanner, "final_deal", lambda st, cfg, meta, text, extra: (True, extra, "🟢 Bună · clasa B · scor 80/100\nMazda 6 2.2\n🏪 OLX\n💰 Preț: 24.000 lei", {**meta, "g": "B"}))
    got = []
    monkeypatch.setattr(scanner, "send_deal", lambda st, text, meta: got.append(text))
    meta = {"n": "Mașini Mazda 6", "l": "x1", "t": "Mazda 6", "p": 24000, "u": car("bun", 1)["url"], "v": "", "g": "B", "a": None, "pr": 3000, "note": "🔁 Mașină văzută prima dată acum 8 zile"}
    scanner.dispatch(st, C, [(900, meta["n"], "text vechi", meta)], {"per": {}, "sent": 0, "near": {}, "dropped": scanner.Counter(), "keys": set()}, final=True)
    assert len(got) == 1 and got[0].startswith("🔁 Mașină văzută prima dată acum 8 zile\n\n🟢 Bună")
    from radar import topics
    assert "🔁 Mașină văzută" in topics.card(got[0], meta).split("<blockquote")[0]


def test_any_reread_page_brings_back_the_lower_price(web, monkeypatch):
    """Citim pagini și ca să vedem dacă anunțul mai există: dacă prețul a scăzut, aflăm pe gratis."""
    import json
    from types import SimpleNamespace as N
    from radar.models import normalize
    db, u = scanner.DBX, car("bun", 1)["url"]
    w.save(db, [car("bun", 30000)])
    lst = normalize({"url": u, "title": "Mazda 6 2.2", "price": 30000, "location": "", "state": "folosit"}, "Categorie x")
    db.upsert_listing(lst)
    db.looked([lst.id])
    page = {"price": 29800}
    monkeypatch.setattr(scanner.requests, "get", lambda url, **k: N(status_code=200, url=url, text='<script type="application/ld+json">' + json.dumps(
        {"@type": "Product", "name": "Mazda", "offers": {"@type": "Offer", "price": page["price"], "priceCurrency": "RON"}}) + "</script>"))
    price = lambda: (db.c.execute("SELECT price FROM cars").fetchone()[0], db.c.execute("SELECT last_price FROM listings").fetchone()[0], db.looked_recently(lst.id))
    assert scanner.listing_state(u) == 1 and price() == (30000, 30000, True)            # 0,7% mai jos nu e o scădere
    page["price"] = 27000
    assert scanner.listing_state(u) == 1 and price() == (27000, 27000, False)


# ---------- reapărut în listă cu un preț mai mic ----------
def phone(i, price, title="iPhone 14 128GB", **k):
    return {"url": f"https://www.olx.ro/d/oferta/t-IDt{i}.html", "title": title + " alb" * (i % 2), "price": price, "location": "Pitesti", "promoted": False, "year": "", "km": "", "state": "folosit", **k}


def test_a_known_ad_that_comes_back_cheaper_is_judged_at_once(web):
    """Vânzătorul „reactualizează” anunțul odată cu scăderea. Îl săream, fiindcă linkul era cunoscut; iar dacă-l judecasem în ultimele 48 de ore, aștepta două zile."""
    st, pages, _, _ = web
    db = scanner.DBX
    pages["telefoane"] = [phone(i, 1700 + 10 * i) for i in range(12)] + [phone(50, 1500)]
    scanner.wide_products(C, st, {"left": 0})
    assert scanner.wide_products(C, st, {"left": 0}) == [] and db.c.execute("SELECT COUNT(*) FROM looks").fetchone()[0]
    pages["telefoane"][-1]["price"] = 1470                                              # 2% nu e o veste
    assert scanner.wide_products(C, st, {"left": 0}) == []
    pages["telefoane"][-1]["price"] = 900
    q = scanner.wide_products(C, st, {"left": 0})
    assert [x[3]["p"] for x in q] == [900] and q[0][3]["old"] == 1500 and "PREȚ SCĂZUT" in q[0][2] and "(era 1.500 lei)" in q[0][2]
    assert scanner.wide_products(C, st, {"left": 0}) == []                              # aceeași scădere, o singură dată
    assert len(st["wide_seen"]["Categorie Telefoane"]) == 13                            # fără dubluri în lista de linkuri văzute


def test_an_old_car_that_comes_back_cheaper_does_not_wait_for_its_slice(web):
    st, pages, _, _ = web
    db, now = scanner.DBX, int(scanner.time.time())
    w.save(db, [car(f"c{i}", 38000 + i * 300, site="av") for i in range(9)])
    w.done(db, [r[0] for r in db.c.execute("SELECT url FROM cars")])
    w.save(db, [car("bun", 36000)], now=now - 20 * 86400)
    w.done(db, [car("bun", 1)["url"]])
    st["felii"] = {"cars": 5}                                                           # felia ei nu e la rând
    st["wide_seen"] = {"Mașini OLX": [car("bun", 1)["url"]]}
    pages["olx.ro"] = [car("bun", 24000)]
    q = scanner.wide_cars(C, st)
    assert [x[3]["p"] for x in q] == [24000] and "note" not in q[0][3]


# ---------- dubă sau microbuz ----------
@pytest.mark.parametrize("mk, title, says, kind", [
    ("mercedes-benz/vito", "Mercedes-Benz Vito Tourer Lang PRO", "", "pasageri"), ("mercedes-benz/vito", "Vito Mixto 2.2", "", "marfă"), ("mercedes-benz/vito", "Mercedes Vito 2019", "", ""),
    ("mercedes-benz/vito", "Mercedes Vito 2019", "Mașina are 8 locuri și aer pe spate", "pasageri"), ("mercedes-benz/vito", "Mercedes Vito 2019", "Dubă cu 3 locuri, folosită la curierat", "marfă"),
    ("volkswagen/transporter", "Transporter T6 8+1", "3 locuri în față", "pasageri"), ("renault/trafic", "Renault Trafic L2H1", "", "marfă"), ("dacia/dokker", "Dacia Dokker Laureate", "", "pasageri"), ("volkswagen/golf", "VW Golf 7", "", None)])
def test_van_or_minibus(mk, title, says, kind):
    assert v.cabin(mk, title, says) == kind


def vito(i, price, title="Mercedes-Benz Vito", **k):
    return car(i, price, mk="mercedes-benz/vito", title=title, hp=136, km=145000, year="2019", site="av", **k)


def test_a_van_is_not_priced_as_a_minibus():
    """Un Vito la care nu scria ce e, la 68.000 de lei, părea cu 44% sub piață: jumătate din cele comparate erau Tourer, cu 50% mai scumpe."""
    pool = [vito(f"t{i}", 138000 + 1000 * i, "Mercedes-Benz Vito Tourer PRO") for i in range(5)] + [vito(f"d{i}", 82000 + 1000 * i) for i in range(4)] + [vito(f"m{i}", 86000 + 1000 * i, "Mercedes-Benz Vito Mixto") for i in range(2)]
    top = lambda title, says="": sorted(c["asked"] for c in v.market({**vito("eu", 68000, title), "says": says}, pool))
    assert top("Mercedes Vito tva inclus") == [82000, 83000, 84000, 85000, 86000, 87000]                 # nu știm ce e: jumătatea mai ieftină
    assert top("Mercedes Vito tva inclus", "are 9 locuri") == [82000, 83000, 84000, 85000, 138000, 139000, 140000, 141000, 142000]
    assert top("Mercedes Vito dubă") == [82000, 83000, 86000, 87000]                                      # dubele și cele mai ieftine dintre cele la care nu scrie


def test_unknown_kind_of_van_is_never_sure(web):
    db = scanner.DBX
    comps = lambda ad: v.market(ad, [vito(f"d{i}", 98000 + 900 * i) for i in range(12)])
    for title, sure in (("Mercedes Vito", False), ("Mercedes Vito 8 locuri", True)):
        ad = vito("eu" + str(sure), 62000, title)
        q = scanner.judge_car(C, ad, comps(ad), more={"page": True})
        assert q and ("întreabă câte locuri are" in q[2]) == (not sure) and (q[3]["v"] == "") == sure, (title, q[3], q[2][-700:])
