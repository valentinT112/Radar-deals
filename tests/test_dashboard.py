"""Tabloul de bord: date reale, secțiuni care nu cad una din cauza alteia și titluri de anunț care nu pot strica pagina."""
import json
import re
import time

import scanner
from radar import dashboard
from radar.db import DB
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

NOW = int(time.time())
SECTIONS = ["ansamblu", "oferte", "piata", "licitatii", "preturi", "arbitraj", "laborator", "salvate", "portofoliu", "profit", "idei", "surse", "sistem", "setari"]
FILTERS = ["Categorie", "Sursă", "Țară", "Disponibilitate", "Risc", "Profit minim", "Randament minim", "Scor minim", "Capital, cel mult", "Se vinde în cel mult"]


def data(html):
    return json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)[1])


def deal(db, i, grade="B", title="iPhone 13 128GB", source="olx.ro", alerted=1, reasons=(), ts=None):
    db.c.execute("INSERT INTO listings(id, source, url, title, last_price, location, first_seen, last_seen) VALUES(?,?,?,?,?,?,?,?)", (f"x{i}", source, f"https://{source}/{i}", title, 1000, "Pitesti, Arges", NOW, NOW))
    db.c.execute("INSERT INTO deal_analyses(listing_id, ts, search, price, median, conservative, profit_net, roi, confidence, n_comparables, grade, score2, passed, alerted, reasons, evidence) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (f"x{i}", ts or NOW - 100, "Telefoane", 1000, 1500, 1350, 200, 20, 0.7, 9, grade, 70, 1, alerted, json.dumps(list(reasons)), json.dumps([{"price": 1500, "url": "https://olx.ro/c"}])))


def test_every_section_and_filter_is_there():
    t = dashboard.TEMPLATE.read_text(encoding="utf-8")
    assert all(re.search(rf"\n{s}:\[", t) for s in SECTIONS) and all(f in t for f in FILTERS)
    assert "prefers-color-scheme:dark" in t and "innerHTML" not in t and not re.search(r"(?:src|href)=[\"']https?://", t)      # nimic din afară


def test_an_ad_title_cannot_break_out_of_the_page():
    db = DB()
    evil = '</script><script>alert(1)</script><img src=x onerror=alert(2)>'
    deal(db, 1, title=evil)
    h = dashboard.render(db, {})
    assert h.count("<script") == 2 and "</script><script>alert" not in h and data(h)["deals"][0]["t"] == evil


def test_deals_have_what_the_filters_need():
    db = DB()
    deal(db, 1)
    deal(db, 2, "D", alerted=0, reasons=["neobișnuit de ieftin"])
    deal(db, 3, "REJECT")
    deal(db, 4, source="mydealz.de")
    deal(db, 5, ts=NOW - 20 * 86400)
    db.c.execute("INSERT INTO alert_checks VALUES('x1', 24, 0, ?)", (NOW,))
    d = {x["u"]: x for x in dashboard.collect(db, {}, now=NOW)["deals"]}
    assert set(d) == {"https://olx.ro/1", "https://olx.ro/2", "https://mydealz.de/4"}
    a = d["https://olx.ro/1"]
    assert (a["g"], a["v"], a["y"], a["s"], a["c"], a["l"], a["n"], a["o"], a["k"]) == ("B", 0, "România", "OLX", "Telefoane și ceasuri", "Pitesti", 200, 20, 70)
    assert d["https://mydealz.de/4"]["y"] == "Germania" and d["https://olx.ro/2"]["x"] == ["neobișnuit de ieftin"] and d["https://olx.ro/2"]["a"] == 0


def test_deals_show_scenarios_time_and_the_five_risks():
    db = DB()
    deal(db, 1)
    deal(db, 2)
    extra = {"s": {"produs": [1, ["nu scrie capacitatea"]], "vânzător": [None, []], "tranzacție": [0, []], "drum": [2, ["predă doar personal, la ~351 km"]], "piață": [0, []]},
             "f": {"bun": 420, "rau": -60, "zile": [5.1, 9.4], "sansa": [55, 80], "ieftine": 1, "km": 351, "curier": False}}
    db.c.execute("UPDATE deal_analyses SET extra=? WHERE listing_id='x1'", (json.dumps(extra),))
    d = {x["u"]: x for x in dashboard.collect(db, {}, now=NOW)["deals"]}
    a, old = d["https://olx.ro/1"], d["https://olx.ro/2"]
    assert (a["b"], a["w"], a["d"], a["h"], a["rl"], a["km"]) == (420, -60, [5.1, 9.4], [55, 80], 2, 351) and ["drum", 2, "predă doar personal, la ~351 km"] in a["z"]
    assert old["b"] is None and old["rl"] is None and old["z"] == []                      # ofertele dinainte de 3.0 rămân vizibile, doar fără predicție


def test_money_sections_use_only_what_was_noted(bot):
    st, page, sent = bot
    st["settings"]["capital"] = 5000
    st["jurnal"] = [{"ce": "a", "cumparat": 100, "t_cumparat": NOW - 40 * 86400, "vandut": 180, "t_vandut": NOW}, {"ce": "b", "cumparat": 300, "t_cumparat": NOW - 35 * 86400, "costuri": [{"suma": 20, "ts": NOW, "ce": "drum"}]}]
    st["lic_log"] = [[NOW - 5, "ANABI", "VW Passat", 14622, 29421, "https://anabi.just.ro/1"], [NOW - 40 * 86400, "UNPIR", "veche", 1, 2, ""]]
    st["watchlist"] = [{"t": "x", "u": "https://olx.ro/1", "p": 500, "now": 450}]
    d = dashboard.collect(scanner.DBX, {}, st, scanner.eff_cfg(CFG, st), now=NOW)
    assert d["errors"] == [] and d["money"]["net"] == 80 and d["money"]["liber"] == 5000 + 80 - 320 and d["stock"] == [{"t": "b", "p": 300, "c": 20, "z": 35, "e": None}]
    assert [a["t"] for a in d["auctions"]] == ["VW Passat"] and d["saved"][0]["n"] == 450 and d["sim"]["rows"] == [] and len(d["settings"]) == 12


def test_one_broken_section_does_not_hide_the_rest(monkeypatch):
    db = DB()
    deal(db, 1)
    monkeypatch.setattr(dashboard, "_products", lambda *a: 1 / 0)
    d = dashboard.collect(db, {}, now=NOW)
    assert d["products"] == [] and len(d["deals"]) == 1 and "prețuri: ZeroDivisionError" in d["errors"][0]


def test_demo_is_always_marked():
    assert "DATE DEMO" in dashboard.render(DB(), {}, demo=True) and "DATE DEMO" not in dashboard.render(DB(), {})
