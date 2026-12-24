import time
from datetime import datetime, timezone

import scanner
from radar import executari as x
from tests.test_bot_pipeline import CFG, bot  # noqa: F401


def raw(i, price=50000, days=10, name="teren intravilan", typ="IMO", cat="LND", county="Arges", city="Albota", desc="", **p):
    return {"id": i, "caseId": "C", "status": "ACT", "fileNo": f"{i}/2026", "date": datetime.fromtimestamp(time.time() + days * 86400, timezone.utc).strftime("%Y-%m-%dT%H:%M"),
            "asset": {"name": name, "description": desc, "type": typ, "category": cat, "address": {"city": city, "county": county}, "price": {"value": price, "currency": "RON"}, "guarantee": {"value": price / 10},
                      "properties": [{"propertyType": k, "value": v} for k, v in p.items()]}}


def test_ce_ne_intereseaza():
    w = lambda **k: x.wanted(x.item(raw("a", **k)))
    assert w() and not w(days=1) and not w(county="Cluj") and not w(name="cota 3/8 casa albota") and not w(name="1/2 din Teren intravilan")
    assert w(typ="AMA", cat="CAR", county="Buzau", name="AUDI A6") and not w(typ="MOB", cat="ELE", county="Alba", name="strung")


def test_fara_date_personale():
    i = x.item(raw("a", desc="Casa de locuit P+1, proprietatea lui Popescu Ion, CNP 1"))
    assert "Popescu" not in x.line(i, str) and "Casa de locuit P+1" in i["desc"]


def test_mesajul_si_revenirea_la_pret_mai_mic(bot, monkeypatch):  # noqa: F811
    st, sent, rows = bot[0], [], [raw("a", LTY="URBAN", SUR="700"), raw("b", county="Buzau", city="Buzau", typ="AMA", cat="CAR", name="AUDI A6 <x>")]
    R = lambda e: type("R", (), {"raise_for_status": lambda s: None, "encoding": "", "json": lambda s: {"totalCount": len(e), "entries": e}})()
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R(rows))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "send", lambda s, t, *a, **k: sent.append((t, k)) or True)
    for k in range(6):
        scanner.DBX.c.execute("INSERT INTO imob(url,kind,city,m,eur,ppm,ts) VALUES(?,?,?,?,?,?,?)", (f"u{k}", "teren", "Albota", 700, 28000, 40, int(time.time())))
    c = {**CFG, "defaults": {**CFG["defaults"], "executari": True, "eur_to_lei": 5.0}}
    assert scanner.scan_executari(c, st) == 2
    t, k = sent[0]
    assert k["topic"] == "licitatii" and t.index("Albota") < t.index("AUDI A6 &lt;x&gt;") and "50.000 lei" in t and "14 €/m²" in t and "~40 €/m²" in t and "garanție 5.000" in t
    st["exec"]["sent"] = 0
    assert scanner.scan_executari(c, st) == 0
    rows[0] = raw("a", price=37500)
    assert scanner.scan_executari(c, st) == 1 and "era 50.000" in sent[1][0]
