"""Radar 2.0, pasul 1: copii de siguranță restaurate de probă și arhivă în loc de ștergere. Totul pe un depozit git adevărat, local."""
import json
import subprocess
import time

import pytest

import scanner
from radar import archive, backup
from radar.db import DB, _zip, decrypt, encrypt
from radar.models import normalize

T = "token-de-test"
DAY = 86400


@pytest.fixture
def git(tmp_path, monkeypatch):
    """Botul lucrează într-o clonă a unui depozit local gol, exact ca pe GitHub."""
    subprocess.run(["git", "init", "-q", "--bare", tmp_path / "origin.git"], check=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", tmp_path / "origin.git", work], check=True, capture_output=True)
    data = work / "data"
    data.mkdir()
    monkeypatch.setattr(scanner, "ROOT", work)
    monkeypatch.setattr(scanner, "DATA_DIR", data)
    monkeypatch.setattr(scanner, "DB_FILE", data / "radar.db")
    monkeypatch.setattr(scanner, "STATE_FILE", data / "state.json")
    monkeypatch.setattr(scanner, "LEGACY_STATE", work / "state.json")
    monkeypatch.setattr(scanner, "ENC_FILES", {"state.json.enc": data / "state.json", "radar.db.enc": None})
    monkeypatch.setattr(scanner, "TOKEN", T)
    monkeypatch.setattr(scanner, "_LOADED", {"listings": 0})
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setenv("GITHUB_ACTIONS", "1")
    return scanner._git


def fill(db, n, start=0, now=None):
    for i in range(start, start + n):
        db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/telefon-ID{i:05d}.html", "title": f"iPhone 14 nr {i}", "price": 1000 + i}, "test"), now=now)


def branches(git):
    return {x.split("refs/heads/")[1] for x in git("ls-remote", "--heads", "origin").stdout.decode().splitlines()}


def start(monkeypatch, n=30, **state):
    scanner.data_pull()
    fill(scanner.DBX, n)
    scanner.save_state({"seen": {}, "prices": {}, "custom": [], "settings": {}, "owner": "77", **state})


def test_salvarea_face_copii_verificate_pe_zile(git, monkeypatch):
    start(monkeypatch)
    scanner.git_save()
    assert {"data", "data-backup", backup.slots()[0]} <= branches(git)
    assert any(b.startswith("backup-sapt") for b in branches(git))
    c = json.loads(scanner.DBX.c.execute("SELECT v FROM meta WHERE k='copie'").fetchone()[0])
    assert c["ok"] and c["anunturi"] == 30


def test_trei_zile_la_rand_ajung_pe_trei_ramuri():
    now = 1_800_000_000
    assert len({backup.slots(now + i * DAY, week_done=0)[0] for i in range(3)}) == 3
    assert backup.slots(now, week_done=backup.week(now)) == [backup.slots(now)[0]]                       # săptămâna e deja salvată
    assert backup.slots(now)[1] != backup.slots(now + 7 * DAY)[1]


def test_memoria_stricata_se_reface_singura_din_copie(git, monkeypatch):
    start(monkeypatch, 40)
    scanner.git_save()
    blob = git("hash-object", "-w", "--stdin", inp=b"stricat").stdout.decode().strip()                    # pe „data” ajunge gunoi
    tree = git("mktree", inp=f"100644 blob {blob}\tradar.db.enc\n".encode()).stdout.decode().strip()
    bad = git("commit-tree", tree, "-m", "x").stdout.decode().strip()
    git("push", "-q", "-f", "origin", f"{bad}:refs/heads/data")
    scanner.data_pull()
    assert scanner._count() == 40 and scanner.load_state()["owner"] == "77" and scanner._LOADED["recuperat"]


def test_fara_nicio_copie_buna_nu_suprascriem_nimic(git, monkeypatch):
    start(monkeypatch)
    scanner.git_save()
    before = git("ls-remote", "origin", "refs/heads/data").stdout
    monkeypatch.setattr(scanner, "TOKEN", "alt token")
    with pytest.raises(SystemExit):
        scanner.data_pull()
    assert git("ls-remote", "origin", "refs/heads/data").stdout == before


def test_baza_care_nu_se_deschide_nu_devine_una_goala(tmp_path):
    (tmp_path / "x.enc").write_bytes(encrypt(_zip(b"SQLite format 3\x00" + b"\x00" * 4000), T))
    with pytest.raises(Exception):
        DB.load_encrypted(tmp_path / "x.enc", tmp_path / "x.db", T, strict=True)


def test_stare_pierduta_nu_se_salveaza(git, monkeypatch):
    start(monkeypatch, settings={str(i): 1 for i in range(8)})
    scanner.git_save()
    scanner.data_pull()
    before = git("ls-remote", "origin", "refs/heads/data").stdout
    scanner.save_state({"seen": {}, "prices": {}, "custom": [], "settings": {}})                          # proprietarul a dispărut
    scanner.git_save()
    assert git("ls-remote", "origin", "refs/heads/data").stdout == before
    assert backup.lost({"owner": 1, "custom": 10}, {"owner": 1, "custom": 1}) == "custom"
    assert backup.lost({"owner": 1, "custom": 3}, {"owner": 1, "custom": 0}) == ""                       # ai șters tu câteva


def test_copie_cu_mai_putine_date_nu_e_acceptata():
    good = {"ok": True, "counts": {"listings": 95, "purchases": 3}}
    assert backup.compare(good, {"listings": 100, "purchases": 3}) == ""
    assert "purchases" in backup.compare(good, {"listings": 100, "purchases": 4})
    assert "listings" in backup.compare(good, {"listings": 200, "purchases": 3})


def test_restaurarea_manuala_pastreaza_memoria_de_acum(git, monkeypatch):
    start(monkeypatch, 20)
    scanner.git_save()
    slot = backup.slots()[0]
    fill(scanner.DBX, 15, 100)
    monkeypatch.setitem(scanner._LOADED, "backup", scanner.today())
    scanner.git_save()                                                                                  # „data” are acum 35, copia 20
    scanner.restore(slot)
    scanner.data_pull()
    assert scanner._count() == 20
    scanner.restore("data-inainte-de-restaurare")
    scanner.data_pull()
    assert scanner._count() == 35


def test_ce_iese_din_baza_ajunge_in_arhiva(git, monkeypatch):
    scanner.data_pull()
    db, old = scanner.DBX, int(time.time()) - 200 * DAY
    fill(db, 5, now=old)
    fill(db, 7, 50)
    db.upsert_listing(normalize({"url": "https://www.olx.ro/d/oferta/telefon-ID00001.html", "title": "iPhone 14 nr 1", "price": 700}, "test"), now=old + 100)
    scanner.save_state({"seen": {}, "prices": {}, "custom": [], "settings": {}, "owner": "77"})
    scanner.git_save()
    assert scanner._count() == 7 and archive.pending(db) == 0
    br = next(b for b in branches(git) if b.startswith("arhiva-"))
    git("fetch", "-q", "origin", br)
    name = git("ls-tree", "--name-only", "FETCH_HEAD").stdout.decode().split()[0]
    import zlib
    got = archive.unpack(zlib.decompress(decrypt(git("show", f"FETCH_HEAD:{name}").stdout, T)))
    assert len(got["anunt"]) == 5 and {x["title"] for x in got["anunt"]} == {f"iPhone 14 nr {i}" for i in range(5)}
    assert [x["price"] for x in got["pret"]] == [1001, 700]                                             # doar anunțul care și-a schimbat prețul


def test_arhiva_pastreaza_fisierele_de_dinainte_si_asteapta_daca_git_cade(git, monkeypatch):
    scanner.data_pull()
    assert archive.push(git, "arhiva-2027-01", "a.enc", b"unu", "x") and archive.push(git, "arhiva-2027-01", "b.enc", b"doi", "x")
    git("fetch", "-q", "origin", "arhiva-2027-01")
    assert git("ls-tree", "--name-only", "FETCH_HEAD").stdout.split() == [b"a.enc", b"b.enc"]
    db = scanner.DBX
    fill(db, 3, now=int(time.time()) - 200 * DAY)
    db.prune()
    monkeypatch.setattr(archive, "push", lambda *a: False)
    assert scanner.push_archive() is False and archive.pending(db) == 3                                  # nimic nu se pierde


def test_istoricul_vechi_al_magazinelor_trece_in_arhiva():
    from radar import shopdb
    db, now = DB(), 1_800_000_000
    for i in range(40):
        shopdb.record(db, "m:1", "Magazin", "Produs", "https://m.ro/1", 100 + i, now=now + i * DAY)
    rows = [json.loads(r[0]) for r in db.c.execute("SELECT data FROM arhiva WHERE kind='magazin_pret'")]
    hist = json.loads(db.c.execute("SELECT hist FROM shop_products").fetchone()[0])
    assert len({d for r in rows for d, _ in r[1]} | {d for d, _ in hist}) == 40                          # fiecare zi e undeva
    assert archive.unpack(archive.pack(db)[0])["magazin_pret"][0]["pid"] == "m:1"


def test_fara_proprietar_in_memorie_nu_intra_primul_venit(monkeypatch):
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setattr(scanner, "tg", lambda m, **k: {"result": [{"update_id": 1, "message": {"chat": {"id": 5, "type": "private"}, "from": {"id": 5}, "text": "/status"}}]} if m == "getUpdates" else {"ok": True})
    for n, want in ((1000, None), (0, "5")):
        monkeypatch.setitem(scanner._LOADED, "listings", n)
        st = {"settings": {}, "custom": []}
        scanner._process_updates(st, {"defaults": {}})
        assert st.get("owner") == want


# ---------- același bot pe alt server ----------
def test_two_running_copies_do_not_overwrite_each_other(git, monkeypatch):
    start(monkeypatch, 40)
    scanner.git_save()
    scanner.git_save()                                                        # aceeași copie salvează de câte ori vrea
    mine = scanner.remote_head()
    other = git("commit-tree", f"{mine}^{{tree}}", "-m", "altcineva").stdout.decode().strip()
    git("push", "-q", "-f", "origin", f"{other}:refs/heads/data")
    with pytest.raises(SystemExit):
        scanner.git_save()
    assert scanner.remote_head() == other                                     # ce a scris cealaltă copie a rămas
    scanner.data_pull()                                                       # după repornire ia memoria nouă și merge mai departe
    scanner.git_save()
    assert scanner.remote_head() not in (mine, other)


def test_memory_moves_to_a_server_and_back(git, monkeypatch):
    start(monkeypatch, 40)
    scanner.git_save()
    monkeypatch.delenv("GITHUB_ACTIONS")
    monkeypatch.setenv("RADAR_GIT", "1")                                      # pe server: aceeași ramură, aceeași criptare
    scanner.data_pull()
    assert scanner._count() == 40
    fill(scanner.DBX, 5, start=100)
    scanner.git_save()
    monkeypatch.delenv("RADAR_GIT")
    monkeypatch.setenv("GITHUB_ACTIONS", "1")                                 # înapoi pe GitHub: nimic pierdut
    scanner.data_pull()
    assert scanner._count() == 45


def test_without_git_the_memory_stays_local(git, monkeypatch):
    start(monkeypatch, 10)
    monkeypatch.delenv("GITHUB_ACTIONS")
    scanner.git_save()
    assert "data" not in branches(git)
