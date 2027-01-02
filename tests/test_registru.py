"""Radar 4.0: registrul tranzacțiilor și sincronizarea dintre bot și web."""
import json
import random
import time

import pytest

from radar import capital, ledger as L
from radar.db import DB

NOW = 1798900000.0


@pytest.fixture
def db(tmp_path):
    return DB(tmp_path / "r.db")


def deal(**k):
    d = L.change(None, {"title": "iPhone 13 128GB", **k}, NOW)
    return L.fold([L.event("d1", d, "web", NOW)])["d1"]


def step(d, **k):
    return L.fold([L.event("d1", {x: y for x, y in d.items() if x in L.FIELDS}, "web", NOW), L.event("d1", L.change(d, k, NOW + 10 * 86400), "web", NOW + 1)])["d1"]


def test_realized_profit_counts_every_cost_and_never_the_estimate():
    d = deal(status="purchased", buy=1000, est_profit=400)
    k1, c1 = L.cost(50, "transport")
    k2, c2 = L.cost(120.5, "reparatii", "ecran")
    d = L.fold([L.event("d1", {**{x: y for x, y in d.items() if x in L.FIELDS}, k1: c1, k2: c2}, "web", NOW)])["d1"]
    v = L.view(d, NOW + 86400)
    assert v["estimated"] == 400 and v["realized"] is None and v["realized_roi"] is None and v["invested"] == 1170.5 and v["days"] == 1.0
    sold = L.fold([L.event("d1", {**{x: y for x, y in d.items() if x in L.FIELDS}, k1: c1, k2: c2}, "web", NOW), L.event("d1", L.change(d, {"status": "sold", "sell": 1500, "fees": 29.5}, NOW + 10 * 86400), "web", NOW + 1)])["d1"]
    v = L.view(sold)
    assert v["realized"] == 300 and v["realized_roi"] == round(100 * 300 / 1170.5, 1) and v["days"] == 10 and v["estimated"] == 400
    assert v["cost_by"] == {"transport": 50, "reparatii": 120.5, "altele": 0}
    assert capital.gain(L.to_item(sold)) == v["realized"]                # aceeași formulă ca în bot


@pytest.mark.parametrize("data, why", [({"status": "purchased"}, "cu cât ai cumpărat"), ({"status": "sold", "buy": 10}, "cu cât ai vândut"), ({"title": ""}, "numele"), ({"buy": -1}, "între 0"), ({"buy": "abc"}, "număr"), ({"buy": float("nan")}, "între 0"),
                                       ({"status": "x"}, "Stare"), ({"hack": 1}, "necunoscut"), ({"url": "javascript:alert(1)"}, "https"), ({"t_buy": time.time() + 9e6}, "viitor")])
def test_nonsense_is_refused(data, why):
    with pytest.raises(L.Bad, match=why):
        L.change(None, {"title": "iPhone", **data})


def test_states_can_be_corrected():
    d = deal(status="purchased", buy=1000)
    with pytest.raises(L.Bad, match="deja cumpărat"):
        L.change(d, {"status": "cancelled"})
    with pytest.raises(L.Bad, match="înaintea"):
        L.change(d, {"status": "sold", "sell": 1200, "t_sell": NOW - 86400})
    sold = step(d, status="sold", sell=1300)
    back = L.change(sold, {"status": "listed"})
    assert back["sell"] is None and back["t_sell"] is None and back["t_list"]
    assert L.change(d, {"status": "saved"})["buy"] is None
    lost = step(d, status="lost")
    assert L.view(lost)["realized"] == -1000 and L.view(step(deal(status="saved"), status="lost"))["realized"] is None      # o ocazie ratată nu e o pierdere de bani


def test_merge_gives_the_same_result_in_any_order():
    k, c = L.cost(30)
    ev = [L.event("a", {"title": "X", "status": "purchased", "buy": 100}, "web", 1), L.event("a", {k: c}, "bot", 2), L.event("a", {"buy": 110}, "web", 3), L.event("a", {k: None}, "bot", 4), L.event("b", {"title": "Y"}, "bot", 2)]
    want = L.fold(ev)
    for i in range(20):
        v = ev + random.Random(i).sample(ev, 3)
        random.Random(i).shuffle(v)
        uniq = list({e["id"]: e for e in v}.values())
        assert L.fold(uniq) == want
    assert want["a"]["buy"] == 110 and not want["a"]["costs"]


def journal():
    return {"settings": {}, "jurnal": [{"ce": "iPhone 12", "cumparat": 700, "t_cumparat": NOW - 86400 * 9, "pid": None, "estimat": 150}, {"ce": "PS5", "cumparat": 1500, "t_cumparat": NOW - 86400, "costuri": [{"suma": 45, "ce": "drum", "ts": NOW}]}]}


def test_telegram_and_web_see_the_same_deals(db):
    st = journal()
    assert L.bot_sync(st, db, now=NOW)["trimise"] == 2
    assert L.bot_sync(st, db, now=NOW + 1)["trimise"] == 0                                       # nimic schimbat, niciun eveniment
    a, b = (x["uid"] for x in st["jurnal"])
    web = L.fold(L.get(db.c))
    assert web[b]["costs"] and next(iter(web[b]["costs"].values()))["fel"] == "transport"
    # pe web: PS5 scos la vânzare, apoi vândut; iPhone-ul primește o reparație; apare un produs nou
    k, c = L.cost(80, "reparatii", "baterie")
    remote = [L.event(b, L.change(web[b], {"status": "listed", "list_price": 2200}, NOW + 5), "web", NOW + 5), L.event(b, {"status": "sold", "sell": 2100, "t_sell": NOW + 6}, "web", NOW + 6), L.event(a, {k: c}, "web", NOW + 7),
              L.event("nou", L.change(None, {"title": "Drujbă Stihl", "status": "purchased", "buy": 600}, NOW + 8), "web", NOW + 8)]
    assert L.bot_sync(st, db, remote, NOW + 10)["primite"] == 4 and L.bot_sync(st, db, remote, NOW + 11) == {"trimise": 0, "primite": 0, "tranzactii": 3}
    j = st["jurnal"]
    assert [x["ce"] for x in j] == ["iPhone 12", "PS5", "Drujbă Stihl"]                           # numerele din /profit rămân
    assert capital.gain(j[1]) == 2100 - 1500 - 45 and capital.costs(j[0]) == 80 and j[0]["estimat"] == 150
    assert db.stats(3000)["vandute"] == 1 and db.stats(3000)["profit_realizat"] == 555
    # în Telegram: /vandut 1
    j[0].update(vandut=1000, t_vandut=NOW + 20, taxe=10)
    L.bot_sync(st, db, remote, NOW + 20)
    assert L.view(L.fold(L.get(db.c))[a])["realized"] == 1000 - 10 - 700 - 80


def test_a_mistake_corrected_on_the_web_leaves_the_journal(db):
    st = journal()
    L.bot_sync(st, db, now=NOW)
    d = L.fold(L.get(db.c))[st["jurnal"][0]["uid"]]
    L.bot_sync(st, db, [L.event(d["uid"], L.change(d, {"status": "saved"}), "web", NOW + 5)], NOW + 6)
    assert [x["ce"] for x in st["jurnal"]] == ["PS5"] and db.c.execute("SELECT COUNT(*) FROM purchases").fetchone()[0] == 1
    assert len(L.get(db.c)) == 3                                                                  # istoria rămâne


def test_watchlist_goes_both_ways(db):
    st = {"settings": {}, "watchlist": [{"u": "https://www.olx.ro/d/oferta/a-IDa.html", "t": "iPhone 13", "p": 900, "pr": 200, "l": "olx.ro:a"}]}
    L.bot_sync(st, db, now=NOW)
    uid = st["watchlist"][0]["uid"]
    L.bot_sync(st, db, [L.event("w", L.change(None, {"title": "Cub Trek", "status": "saved", "url": "https://www.olx.ro/d/oferta/b-IDb.html", "asked": 1500}), "web", NOW + 1)], NOW + 2)
    assert [w["t"] for w in st["watchlist"]] == ["iPhone 13", "Cub Trek"]
    st["jurnal"].append({"ce": "iPhone 13", "cumparat": 850, "t_cumparat": NOW + 3, "url": "https://www.olx.ro/d/oferta/a-IDa.html"})      # 🛒 sub alertă
    L.bot_sync(st, db, now=NOW + 3)
    d = L.fold(L.get(db.c))
    assert d[uid]["status"] == "purchased" and len(d) == 2 and [w["t"] for w in st["watchlist"]] == ["Cub Trek"]      # aceeași tranzacție, nu alta
    st["watchlist"] = []                                                                          # /salvate gol
    L.bot_sync(st, db, now=NOW + 4)
    assert L.fold(L.get(db.c))["w"]["status"] == "cancelled" and st["watchlist"] == []


def test_remote_garbage_is_ignored(db):
    st = journal()
    bad = [None, {}, {"id": "x", "deal": "d", "ts": "azi", "origin": "web", "data": {}}, {"id": "y", "deal": "d", "ts": 1, "origin": "web", "data": {"evil": 1}}, {"id": "z", "deal": "d", "ts": float("inf"), "origin": "web", "data": {}}]
    assert L.bot_sync(st, db, bad, NOW)["primite"] == 0
    json.dumps(st)
