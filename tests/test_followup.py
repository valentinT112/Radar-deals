"""Mașini comparate pe date, verificare la 24/72 h, rezumatul de seară, motivele licitațiilor. Date simulate."""
import base64
import json
import time
import zlib

import pytest

import scanner
from radar import quality
from radar.analyze import analyze
from radar.models import normalize
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

H = 3600


def car(i, price, year="2016", km=150000, fuel="diesel", hp=110, title="Volkswagen Golf 1.6 TDI Comfortline"):
    return {"url": f"https://www.autovit.ro/autoturisme/anunt/golf-ID{i}.html", "title": title, "price": price, "year": year,
            "km": km, "fuel": fuel, "hp": hp, "location": "Pitesti", "promoted": False}


def test_vehicle_comps_filters():
    me = car("me", 28000)
    pool = [me, car("ok", 40000, "2015", 170000), car("an", 60000, "2020"), car("km", 25000, km=290000),
            car("benzina", 39000, fuel="petrol"), car("putere", 52000, hp=184), car("farakm", 40000, km=None),
            car("partial", 41000, fuel="", hp=None)]
    got = {c["url"].split("ID")[1]: c["match"] for c in scanner.vehicle_comps(me, pool)}
    assert got == {"ok.html": 0.85}                          # fără combustibil și putere nu știm dacă e aceeași mașină
    assert scanner.vehicle_comps({**me, "km": None}, pool) == []


def test_vehicle_analysis_ignores_title_but_not_defects():
    prices = [40000, 41000, 39500, 42000, 40500, 41500, 39000]
    comps = scanner.vehicle_comps(car("me", 1), [car(i, p, title=f"VW Golf varianta {i}") for i, p in enumerate(prices)])
    lst = normalize(car("me", 28000, title="Dacia Duster"), "x")
    assert analyze(lst, comps, cfg={}).profit is None
    an = analyze(lst, comps, cfg={}, vehicle=True)
    assert an.estimate.median == 40500 and an.profit.profit_net > 0
    broken = normalize(car("me", 28000, title="Golf defect motor"), "x")
    assert not analyze(broken, comps, cfg={}, vehicle=True).passed


def test_autovit_alert_end_to_end(bot):  # noqa: F811
    st, page, sent = bot
    cfg = {**CFG, "searches": [{"autovit": "volkswagen/golf", "name": "Autovit VW Golf", "group_by_year": True, "deal_pct": 20,
                                "max_below": 50, "min_profit": 1500, "cerere": "mare"}]}
    base = [car(i, p) for i, p in enumerate([40000, 41000, 39500, 42000, 40500, 41500, 39000, 40000])]
    page["ads"] = base
    scanner.scan_once(cfg, st)
    page["ads"] = base + [car("bun", 24000), car("vechi", 23000, km=400000)]
    scanner.scan_once(cfg, st)
    msgs = [d["text"] for m, d in sent if m == "sendMessage" and "reply_markup" in d]
    assert len(msgs) == 1 and "24.000" in msgs[0]


def test_pool_is_kept_and_expires(bot):  # noqa: F811
    now = time.time()
    scanner.vehicle_pool("G", [car(1, 1)], now)
    assert len(scanner.vehicle_pool("G", [car(2, 2)], now + 86400)) == 2
    assert len(scanner.vehicle_pool("G", [car(3, 3)], now + 50 * 86400)) == 1


def add_alert(db, i, age_h, passed=1, score=80, price=500.0):
    ts = int(time.time() - age_h * H)
    url = f"https://www.olx.ro/d/oferta/x-ID{i}.html"
    db.c.execute("INSERT OR IGNORE INTO listings(id,source,url,title) VALUES(?,?,?,?)", (f"olx.ro:{i}", "olx.ro", url, f"Titlu {i}"))
    return db.c.execute("INSERT INTO deal_analyses(listing_id,ts,search,price,profit_net,score,passed,alerted,reasons) "
                        "VALUES(?,?,?,?,?,?,?,1,'[]')", (f"olx.ro:{i}", ts, "s", price, 300.0, score, passed)).lastrowid


def test_due_checks_windows(bot, monkeypatch):  # noqa: F811
    st, _, _ = bot
    db = scanner.DBX
    for i, age in {"nou": 5, "zi": 30, "trei": 80, "vechi": 400}.items():
        add_alert(db, i, age)
    add_alert(db, "zi", 29)                       # același anunț alertat de două ori: o singură verificare
    assert [(x["listing_id"], x["hours"]) for x in db.due_checks()] == [("olx.ro:trei", 72), ("olx.ro:zi", 24)]
    monkeypatch.setattr(scanner, "listing_state", lambda u: 0 if "zi" in u else None)
    assert scanner.check_alerted(st) == 2 and scanner.check_alerted(st) == 0
    assert db.check_summary() == {24: {"gone": 1, "active": 0, "unknown": 0}, 72: {"gone": 0, "active": 0, "unknown": 1}}


@pytest.mark.parametrize("code,url,body,exp", [
    (404, None, "", 0), (410, None, "", 0), (403, None, "", None), (503, None, "", None),
    (200, None, '{"@type":"Product","offers":{"@type":"Offer","price":1}}', 1), (200, None, "pagină fără date", None),
    (200, "https://www.olx.ro/electronice/", '"@type":"Offer"', 0)])
def test_listing_state_only_on_clear_evidence(monkeypatch, code, url, body, exp):
    u = "https://www.olx.ro/d/oferta/x-ID1.html"
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda x: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: type("R", (), {"status_code": code, "url": url or u, "text": body})())
    assert scanner.listing_state(u) == exp


def test_evening_summary_once_with_votes(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    db = scanner.DBX
    monkeypatch.setattr(scanner, "today", lambda: "2027-01-05")          # o marți: duminica pleacă și raportul săptămânii, iar pe 1 raportul lunii
    st["morning_day"] = scanner.today()
    for i, (p, sc) in {"a": (1, 70), "b": (1, 90), "c": (0, 99), "d": (0, 60)}.items():
        add_alert(db, i, 2, p, sc)
    add_alert(db, "b", 1, 1, 90)
    monkeypatch.setattr(scanner, "ro_hour", lambda: 19)
    scanner.maybe_send_digest(st, CFG)
    assert not sent
    monkeypatch.setattr(scanner, "ro_hour", lambda: 21)
    scanner.maybe_send_digest(st, CFG)
    scanner.maybe_send_digest(st, CFG)
    msgs = [d for m, d in sent if m == "sendMessage"]
    assert len(msgs) == 1
    t, kb = msgs[0]["text"], msgs[0]["reply_markup"]["inline_keyboard"]
    assert t.index("Titlu b") < t.index("Titlu a") < t.index("Titlu c") and "Titlu d" not in t and len(kb) == 3
    adj = json.dumps(st["settings"])
    press = lambda b: scanner.handle_feedback(st, {"id": "1", "data": b["callback_data"], "message": {
        "chat": {"id": 42}, "message_id": 7, "reply_markup": {"inline_keyboard": kb}}})
    press(kb[0][0])
    press(kb[0][1])                               # se răzgândește: rămâne un singur vot
    assert [tuple(r) for r in db.c.execute("SELECT listing_id, action FROM deal_feedback")] == [("olx.ro:b", "would_not")]
    rows = sent[-1][1]["reply_markup"]["inline_keyboard"]
    assert len(rows) == 3 and rows[0][0]["callback_data"] == "noop" and rows[1] == kb[1]
    assert json.dumps(st["settings"]) == adj      # votul de seară nu schimbă praguri


def test_quality_report_has_nothing_in_clear(bot, monkeypatch, tmp_path):  # noqa: F811
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa
    k = rsa.generate_private_key(65537, 2048)
    pem = tmp_path / "k.pem"
    pem.write_bytes(k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setattr(quality, "KEY", pem)
    add_alert(scanner.DBX, "secret", 2)
    out = quality.encrypted_report(scanner.DBX)
    assert "Titlu" not in "".join(out)
    w, c = "".join(x.removeprefix("CALITATE-ENC:") for x in out).split(".", 1)
    fk = k.decrypt(base64.b64decode(w), padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    assert json.loads(zlib.decompress(Fernet(fk).decrypt(c.encode())))["alerte"][0]["title"] == "Titlu secret"


def test_shipped_public_key_loads():
    from cryptography.hazmat.primitives import serialization
    assert serialization.load_pem_public_key(quality.KEY.read_bytes()).key_size >= 3072


@pytest.mark.parametrize("roi,expected", [(None, 0), (15, 1)])
def test_own_roi_threshold_for_cars(bot, roi, expected):  # noqa: F811
    st, page, sent = bot
    s = {"autovit": "volkswagen/golf", "name": "Autovit VW Golf", "group_by_year": True, "deal_pct": 20, "max_below": 50,
         "min_profit": 1500, "cerere": "mare", **({"min_roi": roi} if roi else {})}
    base = [car(i, p) for i, p in enumerate([40000, 41000, 39500, 42000, 40500, 41500, 39000, 40000])]
    page["ads"] = base
    scanner.scan_once({**CFG, "searches": [s]}, st)
    page["ads"] = base + [car("bun", 27000)]
    scanner.scan_once({**CFG, "searches": [s]}, st)
    assert len([1 for m, d in sent if m == "sendMessage" and "reply_markup" in d]) == expected


def test_only_cars_have_lower_roi():
    import yaml
    auto = yaml.safe_load(scanner.CONFIG_FILE.read_text(encoding="utf-8"))["autopilot"]
    assert not [x for x in auto if x.get("autovit") or x.get("min_roi")]      # mașinile vin din lista cu toate mărcile
    from radar import wide
    assert {wide.limits(p)["roi_min"] for p in (8000, 60000)} == {15}


def test_morning_message_always_and_near_misses(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    db = scanner.DBX
    monkeypatch.setattr(scanner, "ro_hour", lambda: 8)
    a = add_alert(db, "aproape", 1)
    b = add_alert(db, "blocat", 1)
    db.c.execute("UPDATE deal_analyses SET alerted=0, passed=0, reasons=? WHERE id=?", ('["ROI sub 25%"]', a))
    db.c.execute("UPDATE deal_analyses SET alerted=0, passed=0, reasons=? WHERE id=?", ('["ROI sub 25%", "preț anormal"]', b))
    scanner.maybe_send_digest(st, CFG)
    scanner.maybe_send_digest(st, CFG)
    msgs = [d["text"] for m, d in sent if m == "sendMessage"]
    assert len(msgs) == 1 and "Titlu aproape" in msgs[0] and "ROI sub 25%" in msgs[0] and "Titlu blocat" not in msgs[0]


def test_history_fills_missing_comparables(bot):  # noqa: F811
    st, page, sent = bot
    db = scanner.DBX
    for i, p in enumerate([700, 720, 690, 710, 705, 715, 695, 40]):
        t = "Fierastrau Makita DHS680 18V" if p > 40 else "Husa pentru Makita DHS680"
        db.c.execute("INSERT INTO listings(id,source,url,title,last_price,last_seen) VALUES(?,?,?,?,?,?)",
                     (f"olx.ro:h{i}", "olx.ro", f"https://www.olx.ro/d/oferta/h-IDh{i}.html", t, p, int(time.time()) - 86400))
    ad = {"url": "https://www.olx.ro/d/oferta/n-IDn1.html", "title": "Makita DHS680 18V", "price": 350, "location": "Pitesti"}
    lst = normalize(ad, "makita")
    idt = scanner.rident.identify(lst.title)
    assert scanner.ranalyze.analyze(lst, [], cfg=CFG).profit is None
    an = scanner.with_history(lst, idt, [], ad, CFG)
    assert an.estimate.median == 705 and an.estimate.used == 7
