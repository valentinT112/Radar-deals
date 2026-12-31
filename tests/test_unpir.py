import time

import scanner
from radar import unpir
from radar.db import DB


def card(i, title, price, state="scheduled", days=10, meta=("Arges", "An 2011"), href="auto/autoturisme/x"):
    return f"""<div class="ua-card"><div class="ua-card__body"><a class="ua-card__title" href="https://www.licitatii-unpir.ro/{href}{i}/">{title}</a><div class="ua-card__code">COD: UN-{i}</div>
    <div class="ua-card__meta">{''.join(f'<span>{m}</span>' for m in meta)}<span>Se poate viziona</span></div><div class="ua-card__price"><div class="ua-amount"><bdi><span>{price}</span>&nbsp;Lei</bdi></div>
    <div class="ua-card__aside">Garanție<b><bdi><span>1,489.00</span>&nbsp;Lei</bdi></b></div></div><div data-auction-state="{state}" data-auction-target="{int(time.time()) + days * 86400}"></div></div></div>"""


def test_citire():
    x = unpir.items(card(1, "Autoturism Dacia Duster, an 2011", "14,890.00") + card(2, "Vândută", "9,000.00", "sold") + card(3, "Fără preț", ""), "auto/autoturisme")
    assert len(x) == 1 and (x[0]["price"], x[0]["guar"], x[0]["year"], x[0]["county"], x[0]["see"], x[0]["id"]) == (14890.0, 1489.0, 2011, "Arges", True, "UN-1")
    assert unpir.items(card(1, "Remorca", "10,313.25", meta=()), "auto/camioane")[0]["county"] == ""


def test_filtru():
    one = lambda t="Audi", p="5,000.00", **k: unpir.items(card(1, t, p, **k), "auto/autoturisme")[0]
    assert unpir.wanted(one()) and not unpir.wanted(one(days=0)) and not unpir.wanted(one(p="0.90")) and not unpir.wanted(one(t="Utilaj la preț de fier vechi")) and not unpir.wanted(one(state="active"))


def test_trimite_o_data_si_revine_la_scadere(tmp_path, monkeypatch):
    db = DB(tmp_path / "r.db")
    monkeypatch.setattr(scanner, "DBX", db), monkeypatch.setattr(scanner, "ro_hour", lambda: 12), monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None), monkeypatch.setattr(scanner, "pulse", lambda st: None)
    for k in range(6):
        db.c.execute("INSERT INTO cars(url, mk, title, price, year, ts) VALUES(?,?,?,?,?,?)", (f"u{k}", "dacia/duster", "t", 30000 + k, 2011, int(time.time())))
    page = {"p": card(1, "Moara veche", "20,000.00") + card(2, "Autoturism Dacia Duster B-1-APT, an 2011", "14,890.00") + card(3, "Dacia Duster nefuncțională, an 2011", "4,000.00")}
    monkeypatch.setattr(scanner, "fetch", lambda u: page["p"] if "autoturisme" in u else "")
    sent, canal = [], []
    monkeypatch.setattr(scanner, "auction_send", lambda st, t, **k: sent.append(t)), monkeypatch.setattr(scanner, "publish_auctions", lambda st, c, pool: canal.append(pool))
    st, c = {"settings": {}}, {"defaults": {"unpir": True}}
    assert scanner.scan_unpir(c, st) == 3 and sent[0].index("Duster B-1") < sent[0].index("Moara") and "~30.00" in sent[0] and "Anunțată cu probleme" in sent[0] and len(canal[0]) == 3
    assert scanner.scan_unpir(c, st) == 0 and len(sent) == 1                    # abia peste două ore
    st["unpir"]["ts"] = 0
    assert scanner.scan_unpir(c, st) == 0 and len(sent) == 1                    # nimic nou
    page["p"], st["unpir"]["ts"] = page["p"].replace("14,890.00", "12,000.00"), 0
    assert scanner.scan_unpir(c, st) == 1 and "12.000" in sent[1]


def test_pagina_schimbata_se_vede(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db")), monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None), monkeypatch.setattr(scanner, "pulse", lambda st: None), monkeypatch.setattr(scanner, "fetch", lambda u: "<html>alt aspect</html>")
    assert scanner.scan_unpir({"defaults": {"unpir": True}}, {"settings": {}}) == 0 and "nicio licitație" in capsys.readouterr().out
