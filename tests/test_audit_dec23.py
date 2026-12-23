"""Audit 23 dec: greșeli găsite în alertele reale și în scenariile de avarie. Fiecare test pornește de la un caz văzut."""
import json

import pytest

import scanner
from radar import adcheck, identify as I
from radar.db import DB
from tests.test_bot_pipeline import CFG, bot  # noqa: F401


@pytest.mark.parametrize("title,desc", [
    ("Samsung galaxy S26 Ultra 512 GB", "Vand telefon Samsung Galaxy S23 Ultra 512 GB. Utilizat"),
    ("Apple Watch ultra 4", "Ceas inteligent nou Arata 1:1 ca cel original Functioneaza"),
    ("Drona DJI Avata 2 cu Care Refresh", "ATENTIE! SE VINDE DOAR DRONA! RESTUL ACCESORIILOR S-AU VANDUT!"),
    ("IPHONE 13 128 GB", "Capacitate 74 GB * iCloud: de verificat * Se vinde asa"),
])
def test_descrierea_contrazice_titlul(title, desc):
    assert adcheck.judge(desc, title)[0]


def test_descrierea_buna_nu_e_respinsa():
    for t, d in [("iPhone 15 128GB", "Vand iPhone 15, fac schimb cu iphone 14 pro"), ("iPhone 13", "Vând IPhone 13 impecabil, baterie 91%"),
                 ("Samsung S24 Ultra", "Samsung Galaxy S24 este un smartphone"), ("Drona DJI Mini 4", "Vand drona cu doar 2 zboruri")]:
        assert adcheck.judge(d, t)[0] == "", d


def test_defectele_marunte_apar_ca_avertisment():
    for d in ("sănătatea bateriei este de 69% și funcționează", "are display ul ars", "ecranul prezintă o dungă albă", "controllerului ii lipseste un buton"):
        assert adcheck.judge(d)[1], d
    assert adcheck.judge("baterie 91%, ca nou")[1] == []


def test_cutia_defecta_la_masini():
    from radar import vehicle as v
    assert v.enrich({"title": "Skoda Octavia 1.6 TDI"}, "Cutia automată DSG este defectă, restul bun")["bad"]
    assert not v.enrich({"title": "Skoda Octavia"}, "cutie automata fara defecte").get("bad")


def test_macbook_dupa_an_si_cip():
    m = lambda a, b: I.match(I.identify(a), I.identify(b))[0] == "exact"
    assert not I.identify("Vand Macbook Pro").identifiable
    assert not m("Macbook Air 13 2020, SSD 256 Gb", "Vand MacBook Air (13 inchi, M5)")
    assert not m("Macbook pro M1 2020", "MacBook Pro 14 M1 Pro 16GB")
    assert not m("Macbook Pro 2014", "Macbook Pro 2019")
    assert m("Macbook pro M1 2020", "Apple MacBook Pro 13 M1") and m("Macbook Pro 14 M1 Pro", "MacBook Pro 14 inch M1 Pro 512GB")


def test_piesa_auto_nu_e_masina():
    x = I.identify("Motor complet fara anexe CBAB Volkswagen Passat B6 (2005 - 2010) nou sigilat")
    assert x.accessory or not x.identifiable


def test_preturile_citite_din_an_se_sterg_o_data(tmp_path):
    db = DB(tmp_path / "a.db")
    ins = "INSERT INTO listings(id,source,url,title,last_price,first_price) VALUES(?,?,?,?,?,?)"
    for i, t, p in [("1", "Ford Focus 2017 euro 6", 10085), ("2", "Ford Focus 2017 euro 6", 32000), ("3", "Masina 2010", 10050)]:
        db.c.execute(ins, (i, "olx.ro", "u" + i, t, p, p))
    db.c.execute("DELETE FROM meta WHERE k='an_pret'")
    db.c.commit()
    db = DB(tmp_path / "a.db")
    assert {r["id"] for r in db.c.execute("SELECT id FROM listings")} == {"2", "3"}


def test_canalul_il_schimba_doar_proprietarul(monkeypatch):
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "7")
    upd = lambda who, status, cid: {"update_id": 1, "my_chat_member": {"from": {"id": who}, "chat": {"id": cid, "type": "channel", "title": "T"}, "new_chat_member": {"status": status}}}
    st = {"channel": {"id": 1}, "settings": {}}
    for u, want in [(upd(99, "administrator", 666), 1), (upd(99, "left", 666), 1), (upd(7, "left", 666), 1), (upd(7, "administrator", 2), 2)]:
        monkeypatch.setattr(scanner, "tg", lambda m, **k: {"result": [u]} if m == "getUpdates" else {"ok": True})
        scanner.process_updates(st, CFG)
        assert st["channel"]["id"] == want


class R:
    def __init__(self, rc=0, out=b""):
        self.returncode, self.stdout, self.stderr = rc, out, b""


@pytest.fixture
def cloud(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_ACTIONS", "1")
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.setattr(scanner, "DATA_DIR", tmp_path)
    monkeypatch.setattr(scanner, "DB_FILE", tmp_path / "r.db")
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)


def test_memoria_nu_se_pierde_cand_nu_se_poate_aduce(cloud, monkeypatch):
    for fetch, ls in ((1, R(0, b"abc\trefs/heads/data")), (1, R(128))):        # ramura există / GitHub nu răspunde
        monkeypatch.setattr(scanner, "_git", lambda *a, **k: ls if a[0] == "ls-remote" else R(fetch))
        with pytest.raises(SystemExit):
            scanner.data_pull()
    monkeypatch.setattr(scanner, "_git", lambda *a, **k: R(0) if a[0] == "ls-remote" else R(1))
    scanner.data_pull()                                                         # chiar nu există: pornire curată


def test_memoria_stricata_opreste_pornirea(cloud, monkeypatch):
    monkeypatch.setattr(scanner, "_git", lambda *a, **k: R(0, b"gunoi"))
    with pytest.raises(SystemExit):
        scanner.data_pull()


def test_nu_salvam_o_memorie_golita(cloud, monkeypatch, tmp_path):
    db = DB(tmp_path / "x.db")
    monkeypatch.setattr(scanner, "DBX", db)
    monkeypatch.setitem(scanner._LOADED, "listings", 1000)
    calls = []
    monkeypatch.setattr(scanner, "_git", lambda *a, **k: calls.append(a) or R(0, b"sha"))
    scanner.git_save()
    assert not any(a[0] == "push" for a in calls)


def test_robots_cazut_inseamna_nu(monkeypatch):
    class Rsp:
        def __init__(self, code, text=""):
            self.status_code, self.text = code, text
    for rsp, want in ((Rsp(503), False), (Rsp(404), True), (Rsp(200, "User-agent: *\nDisallow: /x"), True)):
        monkeypatch.setattr(scanner, "_robots", {})
        monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: rsp)
        assert scanner.allowed_by_robots("https://exemplu.ro/a") is want
    monkeypatch.setattr(scanner, "_robots", {})
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: (_ for _ in ()).throw(scanner.requests.Timeout()))
    assert scanner.allowed_by_robots("https://exemplu.ro/a") is False


def test_o_sursa_stricata_nu_opreste_botul(monkeypatch):
    def boom(*a):
        raise KeyError("x")
    assert scanner.safe("magazine", boom, 1) is None


def test_alerta_netrimisa_se_reincearca(bot, monkeypatch):  # noqa: F811
    monkeypatch.setattr(scanner, "tg", lambda m, **k: {})
    assert scanner.send({"owner": "1"}, "x") is False


def test_pagina_schimbata_e_semnalata():
    from radar.sources import Health
    h = Health({})
    for i in range(8):
        h.success("olx.ro", 0)
    assert h.blind("olx.ro")
    h.success("olx.ro", 5)
    assert not h.blind("olx.ro")


def test_negatia_tine_toata_propozitia():
    for d in ("Nu prezintă urme de utilizare, zgarieturi sau alte defecte. Full box", "fără probleme tehnice sau defecte ascunse", "nu are fisuri, crăpături sau lovituri", "bine îngrijită și nu necesită nicio investiție"):
        assert adcheck.judge(d) == ("", []), d
    assert any(adcheck.judge("Nu are zgârieturi, dar carcasa e crăpată. Restul ok")) and any(adcheck.judge("Fără încărcător. Ecran fisurat"))


def test_defecte_spuse_altfel():
    assert adcheck.judge("Baterie 73%, spart ecran fata, capac spate")[0]
    for d in ("trebuie doar schimbată mufa de încărcare", "se poate suna, dar are ceva nu stiu din ce cauza"):
        assert adcheck.judge(d)[1], d


def test_schimbul_nu_e_reparatie():
    assert not scanner.REPAIR.search("⚠️ Din descriere: „accept si schimb dau si diferenta”")
    assert scanner.REPAIR.search("⚠️ Din descriere: „trebuie doar schimbata mufa”")


def test_defecte_care_mananca_profitul():
    for d in ("Ecranul e pocnit ( am dat cu catarama). In schimb functioneaza perfect", "ecranul prezintă o dungă albă în partea de jos",
              "se poate suna, dar nu imi citeste datele (internetul)", "are linii verzi pe ecran"):
        assert adcheck.judge(d)[0], d
    for d in ("telefonul nu este spart sau fisurat", "ecranul nu are linii sau pete", "ecran cu margini subtiri, fara dungi"):
        assert adcheck.judge(d) == ("", []), d
