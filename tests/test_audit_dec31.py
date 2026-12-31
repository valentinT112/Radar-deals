"""Auditul general din 31.12.2026."""
import time

import scanner
from radar import db as D, laptop, unpir
from radar.db import DB


def test_pc_cu_alta_placa():
    ev = [("PC Gaming Ryzen 7 7800X3D RTX 5080", 12000), ("PC gaming 7800x3d rtx 4070 ti", 12000), ("Pc Gaming Ryzen 7 7800x3d", 10500)]
    p = laptop.problem
    assert p("Pc gaming ryzen 7 7800x3d", "Procesor 7800X3D, NVIDIA GeForce RTX 4060", 5500, ev) == "PC cu altă placă video" and p("PC gaming i5", "merge bine", 900, ev)
    assert not p("PC Gaming RTX 5080", "", 7000, [("PC gaming rtx 5080", 12000)] * 3) and not p("Monitor gaming pc 27 inch", "", 300, ev) and not p("Calculator birou Dell", "", 300, ev)


def test_unpir_doar_sub_piata(tmp_path):
    db = DB(tmp_path / "r.db")
    for k in range(6):
        db.c.execute("INSERT INTO cars(url, mk, title, price, year, ts) VALUES(?,?,?,?,?,?)", (f"u{k}", "volkswagen/tiguan", "t", 60000, 2017, int(time.time())))
    m = unpir.market(db, x := {"cat": "auto/autoturisme", "title": "AUTOTURISM WOLKSWAGEN TIGUAN TR06YBV", "year": 2017, "price": 64200})
    assert m == (60000, 6) and not unpir.worth(x, m) and unpir.worth({**x, "price": 43300}, m) and unpir.worth(x, None)


def test_acelasi_link_nu_apare_de_doua_ori_in_canal(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db")), monkeypatch.setattr(scanner, "TOKEN", "x"), monkeypatch.setattr(scanner, "tg", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(scanner.time, "gmtime", lambda *a: time.struct_time((2026, 12, 31, 12, 0, 0, 3, 365, 0)))
    st = {"channel": {"id": 1}, "settings": {}}
    assert scanner.post_channel(st, "a", kind="feed", ref="l")
    st["ch_last"] = {}
    assert not scanner.post_channel(st, "a", kind="feed", ref="l") and scanner.post_channel(st, "b", kind="feed", ref="m")


def test_paznicul_spune_ce_tace(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db")), monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    sent, now = [], time.time()
    monkeypatch.setattr(scanner, "send", lambda st, t, *a, **k: sent.append(t))
    st = {"settings": {}, "eur_rate": {"day": scanner.today(), "value": 5.3}, "source_health": {"olx": {"last_ok": now}, "executari": {"last_ok": now}}}
    scanner.watch_sources(st)
    assert not sent
    st["source_health"]["executari"]["last_ok"] = now - 20 * 3600
    st.pop("eur_rate")
    scanner.watch_sources(st), scanner.watch_sources(st)
    assert len(sent) == 1 and "executari" in sent[0] and "cursul euro" in sent[0] and "olx" not in sent[0]


def test_memoria_se_taie_inainte_de_limita(tmp_path, monkeypatch):
    db = DB(tmp_path / "r.db")
    for age in (1, 4):
        db.c.execute("INSERT INTO comp_cache VALUES(?,?,?)", (f"k{age}", int(time.time() - age * 86400), "[]"))
    db.save_encrypted(tmp_path / "a", "t")
    assert db.c.execute("SELECT count(*) FROM comp_cache").fetchone()[0] == 2
    monkeypatch.setattr(D, "SOFT_LIMIT", 10)
    db.save_encrypted(tmp_path / "a", "t")
    assert db.c.execute("SELECT q FROM comp_cache").fetchall()[0][0] == "k1" and DB.load_encrypted(tmp_path / "a", tmp_path / "b.db", "t").c.execute("SELECT count(*) FROM comp_cache").fetchone()[0] == 1
