import scanner
from radar import scade as s
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

ART = '''<article><span>-7% vs medie</span><h3><a href="https://scade.ro/produs/{slug}-{i}">{t}</a></h3><div><span>Resigilat eMAG</span><span>-1.297 Lei</span></div><div>{p} <span>Lei</span></div>
<div>Nou de la <strong>4.421 Lei</strong></div><div>Minim resigilat: <strong>120 Lei</strong></div><footer><span title="Ultima verificare a prețului">{w}</span></footer></article>'''


def art(i, p, w="2 h", t="Telefon mobil Apple iPhone 15, 128GB, 5G, Black"):
    return ART.format(slug="x", i=i, t=t, p=p, w=w)


def test_citirea_cardului():
    x = s.items(art(5, "2.150"))[0]
    assert (x["price"], x["shop"], x["id"], x["age"]) == (2150.0, "eMAG", "5", 2)
    assert s.items(art(5, "2.150", "3 z.")) == [] and s.items(art(5, "2.150", "")) == []        # vechi sau fără dată: poate e deja vândut
    assert [s.age_h(t) for t in ("22 min", "acum 5 sec", "5 ore", "1 z.", "2 luni")] == [0, 0, 5, 24, 1440]


def test_doar_sub_olx(bot, monkeypatch):  # noqa: F811
    st, sent = bot[0], []
    rows = [{"url": f"https://www.olx.ro/{i}", "title": f"iPhone 15 128GB {'abcdef'[i]}", "price": 2400 + i, "state": "Utilizat"} for i in range(6)]
    monkeypatch.setattr(scanner, "model_comparables", lambda *a: rows)
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    monkeypatch.setattr(scanner.time, "sleep", lambda x: None)
    monkeypatch.setattr(scanner, "fetch", lambda u: art(1, "2.000") + art(2, "2.900") if "telefoane" in u else "")
    monkeypatch.setattr(scanner, "send", lambda s_, t, *a, **k: sent.append(t))
    c = {**CFG, "defaults": {**CFG["defaults"], "scade": True}}
    assert scanner.scan_scade(c, st) == 1 and "2.000 lei" in sent[0] and "2.900" not in sent[0] and "folosit ~2.40" in sent[0]
    st["scade"].update(ts=0, cur=0)
    assert scanner.scan_scade(c, st) == 0


def test_titlul_ca_pe_olx():
    f = s.short
    assert f("Telefon OPPO A6 Pro 5G, 256GB, 8GB RAM, Dual SIM, Lunar Titanium") == "OPPO A6 Pro 256GB"
    assert f("Laptop Apple MacBook Pro 14\" cu procesor Apple M5 Pro, 18 nuclee CPU, 24GB RAM, 1TB SSD, Tastatura") == "Apple MacBook Pro 14 M5 Pro 1TB"
    assert f("Monitor Gaming LED ASUS ROG Strix XG27ACS, 27\", WQHD, 180Hz") == "Monitor asus XG27ACS"
    assert f("Apple iPad Air 11, M4, 128GB Wi-Fi, Purple") == "Apple iPad Air 11 M4 128GB" or f("Apple iPad Air 11, M4, 128GB Wi-Fi, Purple") == "iPad Air 11 M4 128GB"
    assert s.no_ram("Samsung S25 12GB 256GB negru") == "Samsung S25 256GB negru" and s.no_ram("Laptop 16GB RAM") == "Laptop 16GB RAM"


def test_verdict_resigilat():
    v = lambda p, nou, fol: s.verdict(p, {"nou": nou, "folosit": fol})
    assert v(2000, None, 2400) == "revanzare" and v(5040, None, 5149) == "pentru tine" and v(5400, None, 5149) == ""
    assert v(900, 950, 1100) == "" and v(700, 1000, None) == "revanzare" and v(900, 1000, None) == ""
