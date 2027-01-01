"""Nicio ofertă bună nu se pierde pentru că limita pe oră e atinsă. Pe 1 ianuarie 2027, din 29 de vehicule „de verificat” găsite, 26 nu plecaseră."""
import time
from collections import Counter

import pytest

import scanner
from radar import carcheck
from radar.db import DB

CFG = {"defaults": {"max_alerte_pe_ora": 20, "max_alerte_pe_scanare": 15, "de_verificat": {"max_pe_ora": 2}, "de_reparat": {"max_pe_ora": 1}, "masini_sub_piata": {"minim_pct": 20, "pe_scanare": 1, "pe_zi": 2, "moto_pe_zi": 2}}}


def item(k, score=7000.0, v="verificat", g="C", name=None, **kw):
    return (score, name or f"Categorie {k}", f"text {k}", {"n": name or f"Categorie {k}", "l": f"olx.ro:{k}", "a": None, "t": f"Produsul {k}", "p": 500, "u": f"https://www.olx.ro/d/oferta/x-ID{k}.html", "v": v, "g": g, "s": 70, "pr": 200, **kw})


@pytest.fixture
def box(monkeypatch, tmp_path):
    """Trimiterea adevărată, cu pagina anunțului și Telegram înlocuite."""
    sent, out = [], {}
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    monkeypatch.setattr(scanner, "ro_hour", lambda: 14)
    monkeypatch.setattr(scanner, "awake_hours", lambda since, now=None: ((now or time.time()) - since) / 3600)      # altfel testele ar depinde de ora la care rulează
    monkeypatch.setattr(scanner, "check_before_send", lambda m: (True, ""))
    monkeypatch.setattr(scanner, "final_deal", lambda st, cfg, meta, text, extra: (True, extra, text, {**meta, **out.get(meta["l"][7:], {})}))
    monkeypatch.setattr(scanner, "send_deal", lambda st, text, meta: sent.append(meta["l"][7:]))

    def run(st, queue, final=True):
        ctx = {"per": {}, "sent": 0, "near": {}, "dropped": Counter(), "keys": set()}
        left = scanner.dispatch(st, CFG, scanner.backlog(st) + list(queue) if final else list(queue), ctx, final=final)
        return left
    return {"settings": {}, "near": {}}, run, sent, out


def test_over_the_hourly_limit_it_waits_and_leaves_next(box):
    st, run, sent, _ = box
    run(st, [item("a", 7300), item("b", 7200), item("c", 7100), item("d", 7000)])
    assert sent == ["a", "b"] and [x[1] for x in st["backlog"]] == ["Categorie c", "Categorie d"]
    run(st, [])
    assert sent == ["a", "b"]                                            # aceeași oră: limita e tot atinsă
    st["tier2_times"] = []
    run(st, [])
    assert sent == ["a", "b", "c", "d"] and st["backlog"] == []


def test_repairs_wait_too(box):
    st, run, sent, _ = box
    run(st, [item("a", v="reparat", g=None), item("b", 6900, v="reparat", g=None)])
    assert sent == ["a"] and len(st["backlog"]) == 1
    st["fix_times"] = []
    run(st, [])
    assert sent == ["a", "b"]


def test_waiting_has_an_end(box):
    st, run, sent, _ = box
    st["tier2_times"] = [time.time()] * 2
    run(st, [item("a")])
    st["backlog"][0][4] -= 13 * 3600
    st["tier2_times"] = []
    run(st, [])
    assert sent == [] and st["backlog"] == []


def test_age_survives_every_round(box):
    st, run, sent, _ = box
    st["tier2_times"] = [time.time()] * 2
    run(st, [item("a")])
    st["backlog"][0][4] -= 5 * 3600
    at = st["backlog"][0][4]
    run(st, [])
    run(st, [])
    assert st["backlog"][0][4] == at and st["backlog"][0][3]["sc"] == 7000           # nici vechimea, nici punctajul nu se schimbă de la o rundă la alta


def test_newer_goes_first(box):
    st, run, sent, _ = box
    st["tier2_times"] = [time.time()] * 2
    run(st, [item("vechi", 7200)])
    st["backlog"][0][4] -= 6 * 3600
    st["tier2_times"] = [time.time()]
    run(st, [item("nou", 7000)])
    assert sent == ["nou"]


def test_at_night_only_sure_deals_leave_the_line(box, monkeypatch):
    """Cele „de verificat” de mai multe ore așteaptă dimineața, când se recitesc; cele abia intrate la rând pleacă imediat ce e loc."""
    st, run, sent, _ = box
    st["backlog"] = [[*item("c"), time.time() - 3 * 3600], [*item("b", 12000, v="", g="B"), time.time() - 3600]]
    monkeypatch.setattr(scanner, "ro_hour", lambda: 3)
    run(st, [])
    assert sent == ["b"] and [x[1] for x in st["backlog"]] == ["Categorie c"]
    st["backlog"].append([*item("d"), time.time() - 1800])
    run(st, [])
    assert sent == ["b", "d"] and [x[1] for x in st["backlog"]] == ["Categorie c"]
    monkeypatch.setattr(scanner, "ro_hour", lambda: 9)
    run(st, [])
    assert sent == ["b", "d", "c"]


def test_the_night_does_not_eat_the_waiting_time(box, monkeypatch):
    """Găsită la 20:00, cu limita atinsă: la 8 dimineața așteptase 12 ore și se pierdea, deși abia atunci putea pleca."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    monkeypatch.undo()
    at = lambda d, h, m=0: datetime(2027, 1, d, h, m, tzinfo=ZoneInfo("Europe/Bucharest")).timestamp()
    assert scanner.awake_hours(at(1, 20), at(2, 8)) == 3.0 and scanner.awake_hours(at(1, 23, 30), at(2, 7)) == 0.0 and scanner.awake_hours(at(1, 10), at(1, 12, 30)) == 2.5
    assert scanner.awake_hours(at(1, 20), at(3, 9)) == 3 + 15 + 1
    monkeypatch.setattr(scanner.time, "time", lambda: at(2, 8, 5)), monkeypatch.setattr(scanner, "ro_hour", lambda: 8)
    st = {"backlog": [[*item("seara"), at(1, 20)], [*item("sigura", v="", g="B"), at(1, 20)], [*item("ieri"), at(1, 9)]]}
    assert [x[1] for x in scanner.backlog(st)] == ["Categorie seara"] and st["backlog"] == []      # cea sigură putea pleca și noaptea; cea de ieri dimineață a avut 14 ore


@pytest.mark.parametrize("final", [True, False])
def test_sure_deal_lowered_after_reading_is_not_lost(box, final):
    st, run, sent, out = box
    out["a"] = {"v": "verificat", "g": "C", "s": 66}
    st["tier2_times"] = [time.time()] * 2
    left = run(st, [item("a", 17100, v="", g="B")], final)
    assert sent == []
    st["tier2_times"] = []
    out.clear()
    run(st, left)
    assert sent == ["a"]


def test_lowered_deal_loses_its_place_in_front(box):
    st, run, sent, out = box
    out["a"] = {"v": "verificat", "g": "C", "s": 66, "pr": 200}
    st["tier2_times"] = [time.time()] * 2
    run(st, [item("a", 17100, v="", g="B"), item("b", 7000)])
    assert [x[1] for x in st["backlog"]] == ["Categorie b", "Categorie a"] and st["backlog"][1][0] == 6602


def test_car_that_is_only_cheap_does_not_take_a_verify_place(box):
    st, run, sent, out = box
    for k in "abc":
        out[k] = {"v": "aproape", "g": None, "b": 31.0}
    cars = [item(k, 7300 - i, name=f"Mașini {k}") for i, k in enumerate("abcde")]
    run(st, cars)
    assert sent == ["a", "d", "e"]                                       # una „sub piață” pe scanare, apoi cele două „de verificat”
    assert [x[3]["l"][7:] for x in st["near"]["wait"]] == ["c", "b"] and st["near"]["wait"][0][0] == 31.0 and st["near"]["n"] == 1 and st["backlog"] == []


def test_cheap_car_that_turns_out_better_takes_a_verify_place(box):
    st, run, sent, out = box
    out["a"] = {"v": "verificat", "g": "C", "s": 72, "pr": 3000}
    st["tier2_times"] = [time.time()] * 2
    run(st, [item("a", 31.0, v="aproape", g=None, name="Mașini a")])
    assert sent == [] and st["backlog"][0][0] == 7230 and st["near"].get("n", 0) == 0 and not st["near"].get("wait")
    st["tier2_times"] = []
    run(st, [])
    assert sent == ["a"] and len(st["tier2_times"]) == 1


def test_cheap_cars_stay_in_line_at_night(box, monkeypatch):
    st, run, sent, out = box
    monkeypatch.setattr(scanner, "ro_hour", lambda: 2)
    out["a"] = {"v": "aproape", "g": None, "b": 28.0}
    run(st, [item("a", name="Mașini a")])
    assert sent == [] and len(st["near"]["wait"]) == 1


def test_already_sent_is_skipped_wherever_it_waited(box):
    st, run, sent, _ = box
    scanner.DBX.c.execute("INSERT INTO listings(id, source, url, title, alerted_price) VALUES('olx.ro:a', 'olx.ro', 'u', 't', 500)")
    run(st, [item("a"), item("b", v="aproape", g=None, name="Mașini b")])
    assert sent == ["b"]


def test_pages_read_per_scan_are_limited(box, monkeypatch):
    st, run, sent, _ = box
    monkeypatch.setattr(scanner, "MAX_READ", 3)
    monkeypatch.setattr(scanner, "check_before_send", lambda m: (False, "scos"))
    run(st, [item(f"k{i}", 7000 - i) for i in range(8)])
    assert len(st["backlog"]) == 5


def test_near_list_keeps_one_row_per_ad():
    st = {}
    scanner.near_add(st, [item("a", 25.0), item("b", 22.0)])
    scanner.near_add(st, [item("a", 27.0)])
    assert [(x[0], x[3]["l"]) for x in st["near"]["wait"]] == [(27.0, "olx.ro:a"), (22.0, "olx.ro:b")]


def test_new_rules_judge_recent_ads_again_once(monkeypatch, tmp_path):
    db, now = DB(tmp_path / "r.db"), int(time.time())
    monkeypatch.setattr(scanner, "DBX", db)
    for t in ("cars", "motos"):
        cols = {r[1] for r in db.c.execute(f"PRAGMA table_info({t})")}
        for url, first in (("nou", now - 3600), ("vechi", now - 5 * 86400)):
            db.c.execute(f"INSERT INTO {t}(url, first, ts, ev{', mk' if 'mk' in cols else ''}) VALUES(?,?,?,1{', ?' if 'mk' in cols else ''})", (url, first, first, *(["x/y"] if "mk" in cols else [])))
    db.looked(["p1", "p2"])
    st = {"wide_seen": {"Mașini OLX": ["a"], "Moto ATV": ["b"], "Categorie Telefoane": ["c"]}}
    assert scanner.again(st) == 4 and list(st["wide_seen"]) == ["Categorie Telefoane"]                                          # două vehicule și două produse
    assert [r[0] for r in db.c.execute("SELECT url FROM cars WHERE ev=0")] == ["nou"] and not db.looked_recently("p1")
    db.c.execute("UPDATE cars SET ev=1")
    assert scanner.again({}) == 0 and not db.c.execute("SELECT 1 FROM cars WHERE ev=0").fetchone()
    monkeypatch.setattr(scanner, "RULES", "alta")
    assert scanner.again({}) == 1                                          # mașina judecată între timp; motocicleta era deja la rând


@pytest.mark.parametrize("text, part", [
    ("Merge bine la drum, dar uneori se aprinde check-ul", "se aprinde check"), ("Are check-ul aprins de la o sondă", "check ul aprins"), ("Bordul nu mai indică viteza", "bordul nu mai indica"),
    ("Uneori întrerupe la rece, trebuie curățat carburatorul", "uneori intrerupe"), ("Când se încălzește nu stă la relanti", "nu sta la relanti"), ("Acte în regulă, ITP expirat", "itp expirat"), ("Are pierderi de lichid la radiator", "pierderi de lichid"),
    ("ABS-ul nu funcționează", "abs ul nu functioneaza"), ("Ambreiajul patinează la deal", "ambreiajul patineaza"), ("Mai trage puțin: trage ușor în dreapta", "trage usor in dreapta")])
def test_vehicle_faults_the_seller_admits(text, part):
    hard, warn = carcheck.judge(text, "Suzuki GSX 750", 6000)
    assert hard or any(part in w for w in warn), (hard, warn)


@pytest.mark.parametrize("text", ["Fără martori aprinși în bord, totul merge", "Nu are scurgeri de ulei sau antigel", "Motor curat, fără pierderi de lichide", "Farurile se aprind automat, sistem check control", "ITP valabil până în 2028, trage foarte bine", "Nu necesită investiții, nu trebuie schimbat nimic"])
def test_praise_is_not_a_fault(text):
    assert carcheck.judge(text, "Suzuki GSX 750", 6000) == ("", [])
