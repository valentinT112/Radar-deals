"""Radar 3.0, pasul 1: drumul real până la vânzător, predarea doar personală și greșelile găsite în alertele din 1 ianuarie 2027."""
import json
import time

import pytest

import scanner
from radar import adcheck, ai, analyze, carcheck, geo
from radar.db import DB
from radar.models import norm_text, normalize

PAY = {"transport": 50, "lei_pe_km": 0.8, "curier": 35}


# ---------- distanța ----------
@pytest.mark.parametrize("place, low, high", [("Lugoj", 320, 380), ("Sighetu Marmatiei", 460, 520), ("Campulung Moldovenesc", 410, 470), ("Reghin", 280, 330), ("Pitesti, Arges", 12, 12),
                                              ("Campulung", 50, 50), ("Bucuresti, Sectorul 3", 125, 125), ("Cluj-Napoca", 330, 330), ("Otopeni, Ilfov", 135, 135)])
def test_every_town_has_a_distance(place, low, high):
    assert low <= geo.distance_km(place) <= high


def test_a_far_town_no_longer_costs_like_a_near_one():
    far = {**PAY, "curier": 0}
    assert geo.transport_cost("Lugoj", far) > 500                       # până la 3.0: 50 de lei, ca orice localitate necunoscută
    assert geo.transport_cost("Un sat inventat", far) == 50


def test_with_more_villages_of_the_same_name_the_nearest_counts_until_the_ad_is_read():
    spots = [geo.road_km(*p) for p in geo.places()["floresti"]]
    assert len(spots) > 2 and geo.distance_km("Floresti") == min(spots) < max(spots) - 100
    far = geo.road_km(46.75, 23.49)
    assert geo.transport_cost("Floresti", {**PAY, "curier": 0}, km=far) == geo.drive_cost(far, PAY)


def test_points_outside_romania_and_known_roads():
    assert geo.road_km(50.0, 14.4) is None and geo.road_km(*geo.HOME) == 0
    for name in ("iasi", "constanta", "oradea", "buzau", "sibiu"):       # orașele cunoscute ies aproape de kilometrii lor
        assert abs(geo.road_km(*geo.places()[name][0]) - geo.KM[name]) <= 0.08 * geo.KM[name] + 5


def test_no_courier_when_the_seller_does_not_ship():
    assert geo.transport_cost("Lugoj", PAY) == 35 and geo.transport_cost("Lugoj", PAY, ships=False) > 500
    assert geo.transport_cost("Pitesti", PAY, ships=False) == 19        # lângă tine nu contează


def test_coordinates_from_both_sites():
    olx = r'"ad":{\"map\":{\"lat\":45.6886,\"lon\":21.9031,\"radius\":2,\"zoom\":12},\"delivery\":{}}'
    assert adcheck.position(olx) == (45.6886, 21.9031) and adcheck.position('{"map":{"zoom":11,"lat":44.1,"lon":25}}') == (44.1, 25.0)
    assert adcheck.position("<html>fără hartă</html>") is None
    page = {"props": {"pageProps": {"advert": {"title": "Dacia Logan", "description": "x", "price": {"value": "4000", "currency": "EUR"}, "seller": {"location": {"city": "Lugoj", "map": {"latitude": 45.69, "longitude": 21.9, "zoom": 11}}}}}}}
    assert carcheck.parse_autovit(f'<script id="__NEXT_DATA__" type="application/json">{json.dumps(page)}</script>')["pos"] == (45.69, 21.9)


# ---------- cum se predă ----------
@pytest.mark.parametrize("text, how", [
    ("Predare personală în Lugoj!", "personal"), ("Nu trimit prin curier.", "personal"), ("nu trimit decât predare personală", "personal"), ("Vând doar f2f", "personal"), ("Nu se acceptă livrare curier, predare personală în oraș", "personal"),
    ("Nu fac livrări", "personal"), ("Fără curier, ridicare din Roman", "personal"), ("valabil doar în București", "personal"),
    ("Predare personală sau curier", "curier"), ("Trimit prin curier cu verificare", "curier"), ("Nu trimit în țară fără un avans", "curier"), ("Predare personală. La nevoie se poate expedia", "curier"), ("Nu trimit poze pe WhatsApp, livrez prin curier", "curier"),
    ("Prefer predare personală", ""), ("sarcina de ridicare de la 450 la 3500 kg", ""), ("Nu răspund la mesaje", ""), ("", "")])
def test_how_it_reaches_you(text, how):
    assert adcheck.handover(text) == how


def market(tmp_path, monkeypatch, price=1000, usual=2000, where="Lugoj", spot=(45.69, 21.9), desc="Consolă în stare bună. Predare personală în orașul meu."):
    """Un Xbox ieftin, cu 20 la fel în memorie, dus până la ultima verificare."""
    db = DB(tmp_path / f"{len(list(tmp_path.iterdir()))}.db")
    monkeypatch.setattr(scanner, "DBX", db)
    for i in range(20):
        db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": f"Xbox Series S {'alb ' * (i % 2)}nr {i}", "price": usual + 5 * i, "location": "Bucuresti", "state": "folosit"}, "x"))
    url = "https://www.olx.ro/d/oferta/vand-IDoferta.html"
    lst = normalize({"url": url, "title": "Vand Xbox Series S", "price": price, "location": where, "state": "folosit"}, "Categorie Periferice")
    db.upsert_listing(lst)
    scanner._PAGE[url] = {"desc": desc, "name": "Vand Xbox Series S", "lei": price, "car": None, "info": {}, "pos": spot}
    cfg = scanner.eff_cfg({**CFG, "profit": {**CFG["profit"]}}, {"settings": {}})
    return scanner.final_deal({"settings": {}}, cfg, {"n": "Categorie Periferice", "l": lst.id, "a": None, "t": lst.title, "p": price, "u": url, "v": "", "g": "A"}, "text", "")


CFG = __import__("yaml").safe_load(open("config.yaml", encoding="utf-8"))


def test_hand_over_only_and_far_away_becomes_a_question(tmp_path, monkeypatch):
    ok, _, text, meta = market(tmp_path, monkeypatch)
    assert ok and meta["g"] == "C" and meta["v"] == "verificat"
    assert "predă doar personal, la ~351 km" in text and "Întreabă dacă trimite prin curier" in text and "Lugoj · la ~351 km · predă doar personal" in text


def test_a_drive_that_eats_the_whole_gain_is_not_an_offer(tmp_path, monkeypatch):
    """Pe date reale, o bicicletă de 750 de lei, la 405 km, doar cu predare personală: după drum rămâneau minus 21 de lei."""
    ok, why, _, _ = market(tmp_path, monkeypatch, usual=1700)
    assert not ok and "profit net sub" in why


def test_hand_over_only_but_close_stays_a_sure_deal(tmp_path, monkeypatch):
    ok, _, text, meta = market(tmp_path, monkeypatch, where="Pitesti", spot=(44.86, 24.87))
    assert ok and meta["g"] in ("A", "B") and "predă doar personal" in text and "Întreabă dacă trimite" not in text


def test_a_big_gain_survives_the_drive_and_the_drive_is_subtracted(tmp_path, monkeypatch):
    ok, _, text, meta = market(tmp_path, monkeypatch, price=2000, usual=4000)
    assert ok and meta["g"] in ("A", "B")
    shipped = market(tmp_path, monkeypatch, price=2000, usual=4000, desc="Consolă în stare bună. Trimit prin curier.")
    assert 480 < shipped[3]["pr"] - meta["pr"] < 560                     # drumul la Lugoj în loc de curier


def test_cars_use_the_exact_distance():
    ad = {"url": "https://www.olx.ro/d/oferta/x-IDa.html", "title": "Dacia Logan 2016", "price": 15000, "location": "Floresti"}
    near, far = analyze.road(normalize(ad)), analyze.road(normalize({**ad, "km_to": 340}))
    assert far == " · la ~340 km" and near != far and analyze.road(normalize({**ad, "location": "Mioveni"})) == " · lângă tine"


# ---------- greșelile găsite citind alertele ----------
@pytest.mark.parametrize("text, bad", [("Merge bine, cu excepția cititorului de discuri, care nu citea discurile", True), ("unitatea de disc este defectă", True), ("nu mai citește discurile", True),
                                       ("Cititorul de discuri funcționează perfect", False), ("Consola citește discuri fără probleme, nu are defecte", False), ("Fără probleme la cititorul de discuri", False), ("cu cititor de discuri, maneta stricată", False)])
def test_a_console_that_no_longer_reads_discs_is_not_a_deal(text, bad):
    assert (adcheck.judge(text, "PlayStation 4", 350)[0] == "cititor de discuri defect") is bad


@pytest.mark.parametrize("text, bad", [("Funcționează perfect, nu suportă resetare sau update soft", True), ("nu se poate reseta", True), ("Telefonul este resetat, gata de folosire", False), ("Se poate reseta pe loc", False), ("Nu a fost niciodată resetat", False)])
def test_a_phone_that_must_not_be_reset_is_locked(text, bad):
    assert (adcheck.judge(text, "Samsung Galaxy S25 128GB", 1400)[0] == "nu suportă resetare") is bad


class Cut:
    """Răspuns AI oprit la limita de lungime."""
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass

    def json(self):
        return {"stop_reason": "max_tokens", "content": [{"type": "text", "text": self.text}], "usage": {"input_tokens": 1, "output_tokens": 900}}


def test_a_cut_answer_keeps_the_whole_problems(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    desc = "Cititorul nu citea discurile. Vine fără controller."
    row = json.dumps({"fel": "defect", "citat": "nu citea discurile"})
    v = ai.ask("PS4", "PS4", desc, {}, lambda *a, **k: Cut('{"probleme": [' + row + ", " + row + ', {"fel": "piesa_lipsa", "citat": "Vine fără'))
    assert v["kept"] == [("defect", "nu citea discurile")] and not v["error"]
    assert "max_tokens" in ai.ask("PS4", "PS4", desc, {}, lambda *a, **k: Cut('{"probleme": [{"fel": "def'))["error"]


def test_motor_is_the_motorcycle_not_a_missing_part():
    text = "Vând motor Honda din 2004 în perfectă stare. Nu are faruri."
    assert not ai.verified("piesa_lipsa", "Vând motor Honda din 2004 în perfectă stare", text) and ai.verified("piesa_lipsa", "Nu are faruri", text)


def test_one_unreadable_eu_category_does_not_stop_the_rest(monkeypatch, tmp_path):
    """Numele funcției `why` era refolosit mai jos în aceeași funcție: la prima pagină necitită, toată scanarea licitațiilor UE cădea."""
    asked = []
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "e.db"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "fetch", lambda u: asked.append(u) or (_ for _ in ()).throw(TimeoutError("nu răspunde")))
    cfg = {**CFG, "licitatii_ue": {**CFG["licitatii_ue"], "activ": True}}
    assert scanner.scan_eu_auctions(cfg, {"settings": {}}, now=int(time.time())) == 0 and len(asked) >= 2


def test_places_are_clean():
    assert len(geo.places()) > 5000 and all(k == norm_text(k) and v for k, v in geo.places().items())


# ---------- contul vânzătorului, de pe pagina anunțului ----------
def page_of(days, uid=7):
    import json
    when = lambda d: scanner.time.strftime("%Y-%m-%dT00:00:00+02:00", scanner.time.gmtime(scanner.time.time() - d * 86400))
    made = when(days)
    return "<html><script>window.__PRERENDERED_STATE__= " + json.dumps(json.dumps({"ad": {"ad": {"createdTime": when(1), "user": {"id": uid, "created": made, "name": "Ion"}}}})) + ";</script></html>"


def test_the_account_age_comes_from_the_ad_page(monkeypatch):
    from radar import details
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    who = details.on_page(page_of(10))
    assert who["acc"] in (9, 10) and len(who["sk"]) == 12 and who["born"].startswith("20") and "Ion" not in str(who)
    assert details.on_page("<html></html>") == {} and details.on_page('window.__PRERENDERED_STATE__ = "{}"') == {} and details.on_page("") == {}


def test_an_offer_taken_back_from_memory_still_meets_the_new_account_check(tmp_path, monkeypatch):
    """Pe date reale, același telefon cu 47% sub piață ieșea „de verificat” din listă (cont făcut acum 10 zile) și „sigur” când era reluat din memorie."""
    def run(days):
        db = DB(tmp_path / f"c{days}.db")
        monkeypatch.setattr(scanner, "DBX", db)
        for i in range(20):
            db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": f"iPhone 15 128GB {'alb ' * (i % 2)}", "price": 2000 + 5 * i, "location": "Bucuresti", "state": "folosit"}, "x"))
        url = "https://www.olx.ro/d/oferta/vand-IDoferta.html"
        lst = normalize({"url": url, "title": "iPhone 15 128GB", "price": 1050, "location": "Pitesti", "state": "folosit"}, "Categorie Telefoane")
        db.upsert_listing(lst)
        from radar import details
        scanner._PAGE[url] = {"desc": "Telefon în stare bună, merge perfect. Trimit prin curier cu verificare.", "name": "iPhone 15 128GB", "lei": 1050, "car": None, "info": {}, "pos": None, "who": details.on_page(page_of(days))}
        return scanner.final_deal({"settings": {}}, scanner.eff_cfg(CFG, {"settings": {}}), {"n": "Categorie Telefoane", "l": lst.id, "a": None, "t": lst.title, "p": 1050, "u": url, "v": "", "g": "B"}, "text", "")
    ok, why, _, _ = run(3)
    assert not ok and "semnul clasic de țeapă" in why                       # cont de trei zile, la jumătate de preț: nu mai pleacă deloc
    ok, _, text, meta = run(20)
    assert ok and meta["g"] == "C" and "cont OLX făcut acum" in text
    ok, _, text, meta = run(900)
    assert ok and meta["g"] in ("A", "B") and "cont OLX făcut acum" not in text
