import scanner
from radar.db import DB

PROG = {"name": "evomag.ro", "cat": "Electronics", "cur": "RON", "unique": "u"}


def row(i, **k):
    return {"_prog": "1", "prid": i, "unique_code": f"u{i}", "title": f"Laptop{i} Asus model{i}", "url": f"https://e/{i}", **k}


def offer(x, price, old, prog=PROG, cond="nou"):
    return scanner.declared_offer(x, prog, price, old, cond, x["url"])


def test_reducere_afisata_filtre(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    assert offer(row(1), 700, 1000)["d"] == 30
    assert not offer(row(1), 900, 1000) and not offer(row(1), 100, 1000) and not offer(row(1), 700, None) and not offer(row(1), 30, 60)
    assert not offer(row(1, custom_field3="_Epuizat"), 700, 1000)
    assert not offer(row(1), 700, 1000, {**PROG, "cat": "Books"})
    assert scanner.shop_key(row(5)) == "tp:1:p5" and scanner.shop_key({"_prog": "1", "unique_code": "z"}) == "tp:1:z"


def test_mesajul_se_trimite_rar_si_fara_repetari(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    sent = []
    monkeypatch.setattr(scanner, "send", lambda st, t, *a, **k: sent.append(t))
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    st = {"settings": {}, "decl_pool": [offer(row(i), 600, 1000 + i) for i in range(6)]}
    assert scanner.show_declared(st) == 3 and "neconfirmat" in sent[0]          # maximum 3 din același magazin
    assert scanner.show_declared(st) == 0 and len(sent) == 1
    st["decl_at"] = 0
    scanner.show_declared(st)
    assert not any(x["pid"] in st["decl_seen"] for x in st["decl_pool"])
    monkeypatch.setattr(scanner, "ro_hour", lambda: 3)
    assert scanner.show_declared({"settings": {}, "decl_pool": [offer(row(i), 600, 1000) for i in range(6)]}) == 0
