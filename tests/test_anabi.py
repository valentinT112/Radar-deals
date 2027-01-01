"""Licitațiile statului (ANABI): citire, filtrare, trimitere o singură dată. Pagini inventate, pe structura celor reale."""
import time
from datetime import datetime, timedelta

import pytest

import scanner
from radar import anabi
from radar.db import DB


def card(i, title, price, days=10, cat="autovehicule", started="0", bid="-"):
    when = (datetime.now(anabi.TZ) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    link = f'<div class="licitatie-box-category"><a href="https://anabi.just.ro/licitatiionline/category/{cat}">x</a></div>' if cat else ""
    return f"""<div class="licitatie-box"><a class="licitatie-box-title" title="{title}" href="https://anabi.just.ro/licitatiionline/auction/{i}/x">{title}</a>{link}
    <span class="licitatie-box-price"><b>Pret de pornire:</b> {price} lei,</span><span class="licitatie-box-price"><b>Oferta curenta:</b> {bid}</span><div class="countdown" data-expire-date="{when}" inceputa="{started}"></div></div>"""


def page(year="2011", km="230.311km", vat="21%", notes="- parbrizul prezintă fisuri; s-a constatat o bară zgâriată", papers="nu", round_="A TREIA"):
    return f"""<p>ANABI organizează la data de 27/01/2027, {round_} licitație publică</p><table>Anul fabricației {year} Rulaj {km} Carte de identitate {papers} Observații: {notes} *Regimul și cotele</table>
    <p>Cota TVA {vat} Garanție de participare 1208.45 lei Loc predare: Afumati, Ilfov Publicata la 28.12.2026 Expira la 27.01.2027</p>"""


def test_bad_signs_from_the_inspection():
    d = anabi.detail("An PIF 2018 Observații: kilometrajul a fost dat înapoi, are inscripționări UBER. Număr chei 0 *Regimul")
    assert d["year"] == 2018 and len(d["flags"]) == 3
    x = {**anabi.items(card(1, "Skoda Superb", "51,328.00"))[0], **d}
    assert "dați înapoi" in anabi.line(x, str) and "taxi" in anabi.line(x, str) and "fără chei" in anabi.line(x, str)
    assert anabi.detail("An fabricatie 2015 Număr chei 2 Observații: stare bună, kilometraj real *Regimul")["flags"] == []


def test_list():
    x = anabi.items(card(1, "LICITATIE WV PASSAT REDUS CU 50%", "12,084.50") + card(2, "Trecută", "9,000.00", days=-3) + card(3, "AUDI A6", "6,213.00", cat="") + card(4, "În desfășurare", "500.00", started="1", bid="700.00 lei"))
    assert [(a["id"], a["title"], a["price"], a["cat"]) for a in x[:2]] == [("1", "VW PASSAT", 12084.5, "autovehicule"), ("3", "AUDI A6", 6213.0, "autovehicule")]
    assert x[2]["live"] and x[2]["bid"] == 700 and anabi.cost(x[2]) == 700


def test_detail():
    d = anabi.detail(page())
    assert (d["year"], d["km"], d["guar"], d["vat"], d["county"], d["end"], d["round"]) == (2011, 230311, 1208.45, 21.0, "Ilfov", "27.01.2027", 3)
    assert "nu are carte de identitate" in d["papers"] and "s-a constatat" in d["notes"] and not d["broken"]
    assert anabi.detail(page(notes="Automobilul se prezintă în stare nesatisfăcătoare, bun nefuncțional."))["broken"]
    assert anabi.detail("<html></html>")["year"] is None


@pytest.fixture
def ready(tmp_path, monkeypatch):
    db = DB(tmp_path / "r.db")
    for k in range(8):
        db.c.execute("INSERT INTO cars(url, mk, title, price, year, km, ts) VALUES(?,?,?,?,?,?,?)", (f"u{k}", "volkswagen/passat", "t", 30000 + k, 2011, 220000 if k < 6 else 20000, int(time.time())))
    for n, f in (("DBX", db), ("ro_hour", lambda: 12), ("allowed_by_robots", lambda u: True), ("pulse", lambda st: None)):
        monkeypatch.setattr(scanner, n, f)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    return db


def test_sent_once_and_again_only_when_cheaper(ready, monkeypatch):
    home = {"h": card(1, "VW PASSAT", "12,084.50") + card(2, "VW Passat scump", "29,000.00") + card(3, "Loc de veci", "100.00") + card(4, "Mâine", "900.00", days=0.5)}
    monkeypatch.setattr(scanner, "fetch", lambda u: page() if "/auction/" in u else home["h"] if u.endswith("licitatiionline/") else "")
    sent = []
    monkeypatch.setattr(scanner, "auction_send", lambda st, t, **k: sent.append(t))
    st, c = {"settings": {}}, {"defaults": {"anabi": True}}
    assert scanner.scan_anabi(c, st) == 1 and "~30.002 lei (6 mașini, an ±1, rulaj apropiat)" in sent[0] and "+ TVA 21% = 14.622 lei" in sent[0] and "treia licitație" in sent[0] and "scump" not in sent[0]
    assert scanner.scan_anabi(c, st) == 0                                     # abia peste șase ore
    st["anabi"]["ts"] = 0
    assert scanner.scan_anabi(c, st) == 0 and len(sent) == 1
    home["h"], st["anabi"]["ts"] = card(1, "VW PASSAT", "9,000.00"), 0
    assert scanner.scan_anabi(c, st) == 1 and "9.000" in sent[1]


def test_changed_page_is_reported(ready, monkeypatch, capsys):
    monkeypatch.setattr(scanner, "fetch", lambda u: "<html>alt aspect</html>")
    st = {"settings": {}}
    assert scanner.scan_anabi({"defaults": {"anabi": True}}, st) == 0 and "nicio licitație" in capsys.readouterr().out and st["source_health"]["anabi"]["consec"] == 1


def test_off_in_config(ready):
    assert scanner.scan_anabi({"defaults": {}}, {"settings": {}}) == 0


def test_found_at_night_goes_out_after_eight(ready, monkeypatch):
    """O licitație găsită la 6 dimineața aștepta următoarea citire, peste 6 ore."""
    monkeypatch.setattr(scanner, "ro_hour", lambda: 6)
    monkeypatch.setattr(scanner, "fetch", lambda u: page() if "/auction/" in u else card(1, "VW PASSAT", "12,084.50") if u.endswith("licitatiionline/") else "")
    st = {"settings": {}}
    assert scanner.scan_anabi({"defaults": {"anabi": True}}, st) == 0
    assert abs(st["anabi"]["ts"] + 6 * 3600 - (time.time() + 2 * 3600)) < 60 and not st["anabi"]["seen"]
