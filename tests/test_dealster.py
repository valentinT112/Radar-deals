import time
from email.utils import formatdate

import scanner
from radar import dealster as d
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

IT = "<item><title>{t}</title><link>https://dealster.ro/deal/{i}</link><guid isPermaLink=\"false\">g{i}</guid><pubDate>{p}</pubDate><category>{c}</category></item>"
PG = '<script type="application/ld+json">{"@type":"Product","name":"x","offers":{"@type":"Offer","price":"%s","priceCurrency":"RON","availability":"https://schema.org/InStock","seller":{"@type":"Organization","name":"Altex"}}}</script>'


def rss(*xs):
    return "<rss>" + "".join(IT.format(t=t, i=i, c=c, p=formatdate(time.time() - age * 86400)) for i, t, c, age in xs) + "</rss>"


def test_lista_si_filtrul():
    x = d.items(rss((1, "Drujba Stihl MS 261", "Scule &amp; Grădină", 0), (2, "LEGO City", "Copii &amp; Jucării", 0), (3, "Monitor vechi", "IT", 9)))
    assert [i["title"] for i in x if d.wanted(i)] == ["Drujba Stihl MS 261"] and x[0]["cat"] == "Scule & Grădină"
    assert d.page(PG % "999.00") == {"price": 999.0, "shop": "Altex"} and d.page("<html>") is None


def test_verdict():
    assert d.verdict(700, {"nou": 1000, "folosit": None}) == "revanzare" and d.verdict(900, {"nou": 1000, "folosit": None}) == ""
    assert d.verdict(1000, {"nou": 900, "folosit": None}) == "slab" and d.verdict(100, {"nou": None, "folosit": None}) == ""


def test_mesajul(bot, monkeypatch):  # noqa: F811
    st, sent, now = bot[0], [], int(time.time())
    for i in range(6):
        scanner.DBX.c.execute("INSERT INTO listings(id,source,url,title,last_seen,first_seen,last_price,condition) VALUES(?,?,?,?,?,?,?,?)", (f"o{i}", "olx.ro", f"https://www.olx.ro/o{i}", f"Drujba Stihl MS 261 {'abc'[i % 3]}", now, now, 2000 + i, "Utilizat"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "model_comparables", lambda *a: [])
    monkeypatch.setattr(scanner, "fetch", lambda u: rss((1, "Drujba Stihl MS 261", "Scule", 0), (2, "Aspirator bun", "Casa", 0)) if u.endswith("xml") else PG % ("1500" if u.endswith("1") else "300"))
    monkeypatch.setattr(scanner, "send", lambda s, t, *a, **k: sent.append(t))
    c = {**CFG, "defaults": {**CFG["defaults"], "dealster": True}}
    monkeypatch.setattr(scanner, "ro_hour", lambda: 3)
    assert scanner.scan_dealster(c, st) == 0                              # noaptea nu trimite
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    assert scanner.scan_dealster(c, st) == 2
    assert "Bune de revândut" in sent[0] and "folosit ~2." in sent[0] and "Alese de comunitatea" in sent[0]
    st["dealster"]["ts"] = 0
    assert scanner.scan_dealster(c, st) == 0 and len(sent) == 1          # aceeași ofertă nu vine de două ori
