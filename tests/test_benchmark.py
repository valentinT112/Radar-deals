"""Benchmarkul: notele se calculează corect, iar titlurile reale nu se pot citi fără token. Titlurile de aici sunt inventate."""
import pytest

from radar import benchmark as B


def test_box_opens_only_with_the_token():
    data = {"titluri": {"a": [["iPhone 13", ["apple 13"]]]}, "perechi": []}
    blob = B.seal(data, B.public_key("token-bun"))
    assert B.unseal(blob, "token-bun") == data and b"iPhone" not in blob
    with pytest.raises(Exception):
        B.unseal(blob, "alt-token")
    assert B.seal(data, B.public_key("token-bun")) != blob                   # altă cheie de unică folosință de fiecare dată


def test_identification_marks():
    rows = [["iPhone 13 128GB", ["apple iphone13 128gb"]], ["Husa iPhone 13", ["acc"]], ["Masa veche de lemn", ["-"]], ["iPhone 14 Pro 256GB", ["apple iphone14 256gb"]], ["Canapea extensibila", ["ikea kivik"]], ["BMW 320d", ["veh"]], ["Samsung Galaxy S24", ["-"]]]
    r = B.identification(rows)
    assert (r["titluri"], r["corecte"], r["produse"], r["spuse"], r["alt_produs"], r["inventate"], r["ratate"]) == (6, 3, 3, 3, 1, 1, 1)
    assert r["precizie"] == 33.3 and r["recall"] == 33.3


def test_strict_and_loose():
    rows = [["Garmin Forerunner 955", ["garmin 955"]]]
    assert B.identification(rows)["corecte"] == 1 and B.identification(rows, strict=True)["corecte"] == 0


def test_pairs_marks():
    r = B.pairs([["iPhone 13 128GB", "Apple iPhone 13, 128 GB, negru", "S"], ["iPhone 13 128GB", "iPhone 13 Pro 128GB", "D"], ["iPhone 13 128GB", "iPhone 13 256GB", "D"], ["iPhone 13 128GB", "Husa iPhone 13", "A"], ["iPhone 13 128GB", "telefon bun", "S"]])
    assert (r["precizie"], r["recall"], r["gresite"], r["ratate"]) == (100.0, 50.0, 0, 1)


def test_report_has_no_titles():
    t = B.report({"titluri": {"setul 1": [["iPhone 13 secret", ["apple iphone13"]]]}, "perechi": [["iPhone 13 secret", "iPhone 13", "S"]]})
    assert "secret" not in t and "setul 1" in t and "perechi: 1" in t


def test_missing_file_gives_only_the_public_key(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "FILE", tmp_path / "benchmark.bin")
    t = B.main("token-secret")
    assert B.public_key("token-secret") in t and "token-secret" not in t
    B.FILE.write_bytes(B.seal({"titluri": {"setul 1": [["iPhone 13", ["apple iphone13"]]]}, "perechi": []}, B.public_key("token-secret")))
    assert B.main("token-secret").startswith("setul 1: 1 titluri")
