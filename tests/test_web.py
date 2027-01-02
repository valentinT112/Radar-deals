"""Radar 4.0: API-ul platformei, intrarea, tranzacțiile, importul, notificările, sincronizarea și recuperarea."""
import base64
import io
import json
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from radar import appsync, importer, ledger, opportunity, research, vision  # noqa: E402
from radar.web import notify  # noqa: E402
from radar.web.app import create  # noqa: E402
from radar.web.engine import Engine, motor  # noqa: E402
from radar.web.store import Store  # noqa: E402
from web_kit import TOKEN, memory, publish, remote  # noqa: E402

PASS, H = "parola-de-proba", {"X-Radar": "1"}


@pytest.fixture(autouse=True)
def motor_la_loc():
    """Platforma schimbă baza motorului; testele celelalte o găsesc cum era."""
    was = motor.DBX, motor.log, opportunity.KEEP
    yield
    motor.DBX, motor.log, opportunity.KEEP = was


@pytest.fixture
def web(tmp_path):
    memory(tmp_path / "m.db").c.close()
    (tmp_path / "st.json").write_text(json.dumps({"settings": {"capital": 5000}, "jurnal": []}))
    store = Store(tmp_path / "app.db")
    e = Engine(store, tmp_path, db_file=str(tmp_path / "m.db"), state_file=str(tmp_path / "st.json"))
    assert e.refresh()
    c = TestClient(create(store, e, background=False), headers=H)
    c.store, c.engine = store, e
    assert c.post("/api/setup", json={"code": store.setup_code(), "password": PASS}).status_code == 200
    return c


def fresh(c):
    return TestClient(c.app, headers=H)


# ---------- intrarea ----------
def test_first_password_needs_the_server_code(tmp_path):
    s = Store(tmp_path / "a.db")
    c = TestClient(create(s, Engine(s, tmp_path), background=False), headers=H)
    assert c.get("/api/me").json() == {"setup": True, "in": False}
    assert c.post("/api/setup", json={"code": "gresit", "password": PASS}).status_code == 401
    assert c.post("/api/setup", json={"code": s.setup_code(), "password": "scurta"}).status_code == 400
    assert c.post("/api/setup", json={"code": s.setup_code(), "password": PASS}).status_code == 200
    assert c.get("/api/me").json() == {"setup": False, "in": True}
    assert c.post("/api/setup", json={"code": s.setup_code(), "password": PASS}).status_code == 409      # nu se poate prelua un cont deja făcut


def test_nothing_is_readable_without_login(web):
    c, n = fresh(web), 0
    for r in web.app.routes:
        for m in getattr(r, "methods", None) or ():
            if r.path.startswith("/api/") and r.path not in ("/api/me", "/api/setup", "/api/login") and m != "HEAD":
                got = c.request(m, r.path.replace("{uid}", "x").replace("{cid}", "x").replace("{i}", "x"), json={} if m != "GET" else None)
                assert got.status_code == 401, (m, r.path)
                n += 1
    assert n >= 20 and c.get("/health").json() == {"ok": True}


def test_password_guessing_is_stopped(web):
    c = fresh(web)
    assert [c.post("/api/login", json={"password": "x"}).status_code for _ in range(6)] == [401] * 5 + [429]
    assert c.post("/api/login", json={"password": PASS}).status_code == 429
    assert web.get("/api/status").status_code == 200                            # cine e deja înăuntru rămâne
    web.store.run("UPDATE tries SET ts=ts-1000")
    assert c.post("/api/login", json={"password": PASS}).status_code == 200


def test_another_site_cannot_write(web):
    r = web.post("/api/deals", json={"title": "x"}, headers={"X-Radar": ""})
    assert r.status_code == 403
    k = fresh(web).post("/api/login", json={"password": PASS}).headers["set-cookie"].lower()
    assert "httponly" in k and "samesite=strict" in k


def test_new_password_logs_out_other_devices(web):
    other = fresh(web)
    other.post("/api/login", json={"password": PASS})
    assert web.post("/api/password", json={"old": "alta", "password": "noua-parola-1"}).status_code == 401
    assert web.post("/api/password", json={"old": PASS, "password": "noua-parola-1"}).status_code == 200
    assert other.get("/api/status").status_code == 401 and web.get("/api/status").status_code == 200
    web.post("/api/logout", json={"all": True})
    assert web.get("/api/status").status_code == 401


def test_secrets_are_not_kept_in_clear(web, tmp_path):
    key = web.post("/api/keys", json={"name": "Chrome"}).json()["key"]
    web.store.c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    raw = (tmp_path / "app.db").read_bytes()
    assert PASS.encode() not in raw and key.encode() not in raw and web.cookies["radar"].encode() not in raw
    assert key not in web.get("/api/keys").text and not {"parola", "cod"} & set(json.dumps(web.store.extra()).split('"'))


def test_old_sessions_expire(web):
    web.store.run("UPDATE sessions SET seen=seen-31*86400")
    assert web.get("/api/status").status_code == 401


def test_headers_and_sizes(web):
    r = web.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"] and "unsafe" not in r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"
    assert web.get("/api/status").headers["cache-control"] == "no-store"
    assert web.post("/api/import/parse", content=b"x" * 70000).status_code == 413
    assert web.post("/api/deals", content=b"[1]").status_code == 400
    assert web.get("/../app.db").status_code == 404 and web.get("/docs").status_code == 404


# ---------- tranzacțiile ----------
def test_a_deal_from_offer_to_money(web):
    d = web.post("/api/deals", json={"title": "iPhone 13", "url": "https://www.olx.ro/d/oferta/x-IDq1.html", "asked": 700, "est_profit": 250, "status": "saved"}).json()
    again = web.post("/api/deals", json={"title": "iPhone 13", "url": "https://www.olx.ro/d/oferta/x-IDq1.html", "asked": 690, "status": "saved"}).json()
    assert again["uid"] == d["uid"] and len(web.get("/api/deals").json()["deals"]) == 1                 # aceeași ofertă nu se salvează de două ori
    u = f"/api/deals/{d['uid']}"
    assert web.post(u + "/costs", json={"amount": 10}).status_code == 400                                # costuri abia după cumpărare
    assert web.patch(u, json={"status": "purchased", "buy": 680}).json()["invested"] == 680
    assert web.get("/api/money").json()["summary"]["net"] == 0                                           # estimarea nu intră în câștig
    c = web.post(u + "/costs", json={"amount": "45.5", "kind": "transport"}).json()
    web.post(u + "/costs", json={"amount": 99, "kind": "altele"})
    extra = next(k["id"] for k in web.get("/api/deals").json()["deals"][0]["costs"] if k["suma"] == 99)
    assert c["cost_total"] == 45.5 and web.delete(f"{u}/costs/{extra}").json()["cost_total"] == 45.5
    web.patch(u, json={"status": "listed", "list_price": 1000})
    sold = web.patch(u, json={"status": "sold", "sell": 950, "fees": 20}).json()
    assert sold["realized"] == 204.5 and sold["estimated"] == 250 and sold["realized_roi"] == round(100 * 204.5 / 725.5, 1)
    m = web.get("/api/money").json()
    assert m["summary"]["vandute"] == 1 and m["summary"]["net"] == round(204.5) and m["months"][0]["vandute"] == 1 and m["accuracy"]["n"] == 1
    assert web.patch("/api/deals/nimic", json={}).status_code == 404
    assert web.patch(u, json={"buy": "abc"}).status_code == 400 and "număr" in web.patch(u, json={"buy": "abc"}).json()["error"]


def test_extension_key_sees_no_money(web):
    k = web.post("/api/keys", json={"name": "Chrome"}).json()
    x = TestClient(web.app, headers={"Authorization": "Bearer " + k["key"]})
    assert x.post("/api/import/parse", json={"text": "Canon R6\n5000 lei"}).json()["price"] == 5000
    assert x.post("/api/import/analyze", json={"title": "iPhone 13 128GB", "price": 650, "live": False}).status_code == 200
    got = x.post("/api/deals", json={"title": "iPhone 13", "status": "sold", "buy": 1, "sell": 99999}).json()
    assert got["status"] == "saved" and got["realized"] is None
    for m, p in (("GET", "money"), ("GET", "deals"), ("GET", "data"), ("GET", "imports"), ("GET", "keys"), ("POST", "keys"), ("POST", "password"), ("PATCH", "deals/" + got["uid"]), ("GET", "search?q=iphone"), ("POST", "research")):
        assert x.request(m, "/api/" + p, json={} if m != "GET" else None).status_code == 401, p
    web.delete("/api/keys/" + k["id"])
    assert x.post("/api/import/parse", json={"text": "Canon R6 5000 lei"}).status_code == 401


# ---------- importul ----------
@pytest.mark.parametrize("text, title, price", [("Vând iPhone 13 128GB\nPreț: 1.250 lei\nlivrare 20 lei", "iPhone 13", 1250), ("Bicicleta Cube Attain\n€ 800\nPitesti", "Cube Attain", 4160), ("PlayStation 5 Slim 1450 lei, pret nou 2500 lei", "PlayStation 5", 1450), ("doar vorbe fara pret", "doar vorbe", None)])
def test_copied_text_is_read(text, title, price):
    got = importer.parse_text(text, 5.2)
    assert title in got["title"] and got["price"] == price and bool(got["unsure"]) == (price is None)


def test_import_uses_the_same_judgement(web):
    r = web.post("/api/import/analyze", json={"title": "iPhone 13 128GB", "price": "650", "description": "Telefon folosit, merge perfect", "how": "text"}).json()
    assert r["verdict"] == "analizat" and r["prices"]["cerut"] == pytest.approx(1200, abs=40) and r["profit"] > 0 and r["max_buy"] < r["prices"]["cerut"] and r["n"] >= 8
    assert "OLX nu a răspuns" in r["note"]                                        # fără rețea se spune cinstit, nu se tace
    euro = web.post("/api/import/analyze", json={"title": "iPhone 13 128GB", "price": 125, "currency": "EUR", "live": False}).json()
    assert euro["price"] == round(125 * web.engine.cfg["defaults"]["eur_to_lei"])
    hist = web.get("/api/imports").json()
    assert len(hist) == 2 and {h["origin"] for h in hist} == {"text", "formular"}


@pytest.mark.parametrize("x, why", [({"title": "Produs oarecare fara marca", "price": 100}, "fără preț"), ({"title": "Dacia Logan 2015 1.5 dci", "price": 15000}, "vehicul")])
def test_unknown_things_get_no_price(web, x, why):
    r = web.post("/api/import/analyze", json={**x, "live": False}).json()
    assert r["verdict"] == why and "profit" not in r and r["message"]


@pytest.mark.parametrize("url", ["http://www.olx.ro/d/oferta/x-ID1.html", "https://127.0.0.1/x", "https://localhost/", "https://169.254.169.254/latest", "https://olx.ro.exemplu.com/d/oferta/x-ID1.html", "https://a@olx.ro/x", "https://www.olx.ro:8443/x", "https://www.facebook.com/marketplace/item/1", "https://www.vinted.ro/items/1"])
def test_only_allowed_sites_are_opened(web, url, monkeypatch):
    monkeypatch.setattr(motor.requests, "get", lambda *a, **k: pytest.fail("nu avea voie să iasă în rețea"))
    monkeypatch.setattr(motor, "allowed_by_robots", lambda u: pytest.fail("nu avea voie nici la robots"))
    r = web.post("/api/import/analyze", json={"url": url})
    assert r.status_code == 400 and r.json()["error"]


def test_search_and_history(web):
    r = web.get("/api/search?q=iphone 13 128gb").json()
    assert r["known"] and r["n"] >= 8 and len(r["found"]) == 11 and all(a["url"].startswith("https://") for a in r["found"])
    assert web.get("/api/search?q=x").status_code == 400 and web.get("/api/search?q=%25%25_").status_code in (200, 400)
    web.engine.db.index = None
    assert "Pregătesc" in web.get("/api/search?q=iphone 13").json()["error"]


def test_live_deals_come_from_the_bot(web):
    d = web.get("/api/data").json()
    x = next(x for x in d["deals"] if x["a"])
    assert (x["p"], x["n"], x["g"], x["i"]) == (650, 250, "B", "a10") and not d.get("errors")


# ---------- cercetătorul ----------
def test_every_conclusion_has_proof(web, monkeypatch):
    monkeypatch.setattr(opportunity, "frequent", lambda *a, **k: [opportunity.item("sub piață des", "iPhone 13 128 GB", "6 oferte sub piață în 7 zile", profit=200, capital=700, n=6)])
    monkeypatch.setattr(opportunity, "fast", lambda *a, **k: 1 / 0)
    r = web.post("/api/research", json={"period": "saptamana"}).json()
    assert r["items"] and any("rotație: eroare" in m for m in r["missing"])
    for x in r["items"]:
        assert x["evidence"] and x["confidence_word"] in ("ipoteză", "mică", "medie", "bună") and x["confidence"] <= 0.8 and (x["sources"] or x["confidence_word"] == "ipoteză")
    top = next(x for x in r["items"] if x["kind"] == "sub piață des")
    assert any(s["url"].startswith("https://www.olx.ro") for s in top["sources"]) and top["confidence_word"] == "medie"
    assert web.get("/api/research?period=saptamana").json()["ts"] == r["ts"] and web.get("/api/research").json()["ts"] is None


def test_reports_run_once_a_day(web):
    day = 1799046000                                                              # luni, 04.01.2027, ora 9 în România
    assert web.app.state.tick(day - 3 * 3600)["rapoarte"] == []
    assert web.app.state.tick(day)["rapoarte"] == ["zi", "saptamana"] and web.app.state.tick(day + 600)["rapoarte"] == []
    assert web.app.state.tick(day + 86400)["rapoarte"] == ["zi"]


# ---------- pozele ----------
def photo(size=(2000, 1500), fmt="JPEG"):
    Image = pytest.importorskip("PIL.Image")
    b, ex = io.BytesIO(), Image.Exif()
    ex[0x010E] = "LOC-SECRET"
    Image.new("RGB", size, "gray").save(b, fmt, **({"exif": ex} if fmt == "JPEG" else {}))
    return b.getvalue()


def test_photos_are_off_until_approved(web):
    assert web.get("/api/status").json()["vision"] is False
    assert web.post("/api/inspect", json={"photos": []}).status_code == 409


def test_photo_answers_separate_seen_from_guessed(monkeypatch):
    sent = {}

    class R:
        def raise_for_status(self): pass

        def json(self):
            obs = [{"poza": 1, "unde": "colț", "ce": "zgârietură", "fel": "zgarietura", "siguranta": "clar"}, {"poza": 1, "unde": "ecran", "ce": "pată", "fel": "ecran", "siguranta": "posibil"}, {"poza": 9, "unde": "x", "ce": "inventat", "fel": "uzura", "siguranta": "clar"}]
            return {"stop_reason": "end_turn", "usage": {"input_tokens": 1000, "output_tokens": 200}, "content": [{"type": "text", "text": json.dumps({"produs": "telefon", "observatii": obs, "nu_se_vede": ["ecranul aprins"]})}]}
    r = vision.inspect([photo()], "merge perfect", {}, post=lambda url, **k: sent.update(k) or R())
    assert [x["where"] for x in r["visible"]] == ["colț"] and [x["where"] for x in r["possible"]] == ["ecran"] and r["cannot_tell"] and r["usd"] > 0
    img = base64.b64decode(sent["json"]["messages"][0]["content"][0]["source"]["data"])
    assert b"LOC-SECRET" not in img and len(img) < 300_000                       # pleacă fără datele ascunse din poză
    with pytest.raises(ValueError):
        vision.inspect([b"<svg/>"], "", {}, post=lambda *a, **k: pytest.fail("nu trebuia trimis"))
    with pytest.raises(ValueError):
        vision.inspect([], "", {})


# ---------- notificările ----------
SUB = {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": "a", "auth": "b"}}


def test_alerts_go_once_and_only_new_ones(web):
    got = []
    post = lambda sub, text: got.append(json.loads(text))
    assert web.post("/api/push", json=SUB).status_code == 200 and len(web.get("/api/push").json()["key"]) > 80
    assert notify.alerts(web.store, web.engine, post=post) == 0 and not got        # la prima pornire nu vine nimic din urmă
    for g, sent in (("A", 1), ("C", 1), ("B", 0)):
        web.engine.db.c.execute("INSERT INTO deal_analyses(listing_id, ts, price, profit_net, roi, alerted, grade) VALUES('a1',?,500,300,50,?,?)", (time.time() - 7000, sent, g))
    assert notify.alerts(web.store, web.engine, post=post) == 1 and "clasa A" in got[0]["body"] and "estimat" in got[0]["body"]
    assert notify.alerts(web.store, web.engine, post=post) == 0 and len(got) == 1


def test_push_only_to_browser_services(web):
    for e in ("https://exemplu.com/x", "http://fcm.googleapis.com/x", "https://127.0.0.1/x", "https://fcm.googleapis.com.exemplu.com/x"):
        assert web.post("/api/push", json={**SUB, "endpoint": e}).status_code == 400
    web.post("/api/push", json=SUB)

    def gone(*a):
        raise type("E", (Exception,), {"response": type("R", (), {"status_code": 410})})()
    assert notify.send(web.store, {}, gone) == 0 and web.get("/api/push").json()["devices"] == 0


# ---------- sincronizarea și recuperarea ----------
def server(tmp_path, git, name="srv"):
    d = tmp_path / name
    d.mkdir()
    s = Store(d / "app.db")
    return s, Engine(s, d, token=TOKEN, git=git)


def test_both_ways_through_github(tmp_path):
    g_web, g_bot = remote(tmp_path)
    db, st = memory(tmp_path / "bot.db"), {"jurnal": [], "settings": {}}
    ledger.setup(db.c)
    publish(g_bot, db, st)
    store, e = server(tmp_path, g_web)
    assert e.refresh() and not e.error and e.refresh() is False                   # aceeași memorie nu se mai descarcă
    d = store.write("w1", ledger.change(None, {"title": "iPhone 13", "status": "purchased", "buy": 700}))
    assert d["status"] == "purchased" and e.sync() and e.sync()
    head, events, _ = appsync.pull(g_bot, TOKEN)
    assert ledger.bot_sync(st, db, events)["primite"] == 1 and st["jurnal"][0]["cumparat"] == 700
    assert appsync.pull(g_bot, TOKEN, head)[1] is None
    st["jurnal"][0].update(vandut=1000, t_vandut=time.time())                     # vândut din Telegram
    ledger.bot_sync(st, db, ())
    publish(g_bot, db, st)
    assert e.refresh() and store.deals()["w1"]["status"] == "sold" and ledger.view(store.deals()["w1"])["realized"] == 300
    plain = g_web("show", f"{head}:events.enc").stdout
    assert b"iPhone" not in plain                                                  # pe GitHub e doar criptat


def test_index_is_kept_between_copies(tmp_path, monkeypatch):
    from radar import catalog
    g_web, g_bot = remote(tmp_path)
    db = memory(tmp_path / "bot.db")
    publish(g_bot, db, {})
    _, e = server(tmp_path, g_web)
    e.refresh()
    first = dict(e.db.index.by_key)
    db.c.execute("UPDATE listings SET last_price=999 WHERE id='a1'")
    db.c.execute("UPDATE listings SET title='Samsung Galaxy S23 256GB' WHERE id='a2'")
    publish(g_bot, db, {})
    n, real = [], catalog.ident.identify
    monkeypatch.setattr(catalog.ident, "identify", lambda *a: n.append(a) or real(*a))
    monkeypatch.setattr(Engine, "_collect", staticmethod(lambda db, st, cfg: {"gata": 1}))
    assert e.refresh() and len(n) == 1 and e.db.index.rows["a1"][2] == 999 and e.db.index.old is None
    k = next(iter(first))
    assert e.db.index.by_key[k] == first[k] - {"a2"}
    assert e._data and e.data() is e._data                                         # tabloul e gata înainte să-l ceară cineva


def test_a_broken_memory_never_replaces_a_good_one(tmp_path):
    g_web, g_bot = remote(tmp_path)
    db = memory(tmp_path / "bot.db")
    _, e = server(tmp_path, g_web)
    assert not e.refresh() and "GitHub" in e.error
    publish(g_bot, db, {"settings": {}})
    assert e.refresh() and not e.error
    good = e.db
    publish(g_bot, db, {}, token="alt-token")
    assert not e.refresh() and e.error and e.db is good and good.c.execute("SELECT COUNT(*) FROM listings").fetchone()[0] == 11


def test_a_new_server_gets_everything_back(tmp_path):
    g_web, g_bot = remote(tmp_path)
    publish(g_bot, memory(tmp_path / "bot.db"), {})
    s1, e1 = server(tmp_path, g_web)
    s1.write("w1", ledger.change(None, {"title": "Bormașină", "status": "purchased", "buy": 300}))
    s1.remember("text", {"title": "x"})
    s1.set_password(PASS)
    assert e1.sync()
    s2, e2 = server(tmp_path, g_bot, "nou")
    assert e2.recover() == 1 and s2.deals()["w1"]["buy"] == 300 and len(s2.rows("SELECT * FROM imports")) == 1 and not s2.has_password()
    assert e2.recover() == 0


def test_bot_runs_fine_without_a_web_platform(tmp_path):
    _, g_bot = remote(tmp_path)
    assert appsync.pull(g_bot, TOKEN) == ("", None, {})


def test_health_turns_red_when_memory_is_old(web):
    web.engine.loaded -= 7 * 3600
    assert fresh(web).get("/health").status_code == 503
    assert research.confidence("sezon", 500)[1] == "ipoteză"


def test_extension_download_is_complete(web):
    import zipfile
    names = zipfile.ZipFile(io.BytesIO(web.get("/api/extension.zip").content)).namelist()
    assert {"radar-extensie/" + f for f in ("manifest.json", "popup.js", "read.js", "options.html", "api.js", "icon-128.png")} <= set(names)
