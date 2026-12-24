import hashlib
import hmac

import pytest

import scanner
from radar import profitshare as p
from tests.test_bot_pipeline import CFG, bot  # noqa: F401


class R:
    def __init__(self, d, code=200): self.d, self.status_code = d, code
    def json(self): return self.d


def test_semnatura_ca_in_documentatie():
    h = p.headers("GET", "affiliate-products", "filters[advertiser]=35&page=1", "ion", "cheie", now=0)
    s = "GETaffiliate-products/?filters[advertiser]=35&page=1/ionThu, 01 Jan 1970 00:00:00 GMT"
    assert h["X-PS-Auth"] == hmac.new(b"cheie", s.encode(), hashlib.sha1).hexdigest() and "cheie" not in str(h)


def test_doar_citire_si_erori_fara_date():
    assert p.call("u", "k", "affiliate-advertisers", get=lambda u, **k: R({"result": [1]})) == [1]
    with pytest.raises(ValueError):
        p.call("u", "k", "affiliate-links")
    with pytest.raises(RuntimeError) as e:
        p.call("u", "k", "affiliate-feeds", get=lambda u, **k: R({"error": {"code": "AuthInvalid", "message": "user ion"}}, 401))
    assert str(e.value) == "HTTP 401 AuthInvalid"


def test_adresa_are_mereu_un_parametru():
    seen = []
    p.call("u", "k", "affiliate-feeds", get=lambda u, **k: seen.append(u) or R({"result": {}}))
    assert seen == ["https://api.profitshare.ro/affiliate-feeds/?page=1"]


def raw(**k):
    return {"name": "Drujba Stihl MS 261", "link": "https://a.ro/p/1?utm_source=x", "price": 1000, "price_vat": 1210, "price_discounted": "", **k}


def test_pretul_redus_are_tva():
    x = p.product(raw(price_discounted="800.00"))
    assert (x["price"], x["old"], x["link"]) == (968.0, 1210.0, "https://a.ro/p/1")
    assert p.product(raw(price=1210, price_discounted="999.99"))["price"] == 999.99       # magazin fără TVA separat
    assert p.product(raw())["old"] is None and p.product(raw(price_vat=0)) is None
    assert p.product(raw(name="Calculator Nou Open Box HP 840"))["state"] == "resigilat" and p.product(raw())["state"] == "nou"


def test_continua_de_unde_a_ramas(monkeypatch):
    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    seen = []

    def get(u, **k):
        seen.append(u.split("?")[1])
        return R({"error": {"code": "X"}}, 400) if "=9&" in u else R({"result": {"total_pages": 2, "products": [raw()]}})
    st, shops = {}, {"A": 1, "B": 9, "C": 3}
    rows, bad = p.step("u", "k", st, shops, 5, get=get)
    assert len(rows) == 2 and "B (HTTP 400 X)" in bad and st["shop"] == 1 and st["page"] == 1       # se oprește la refuz și reia aceeași pagină
    p.step("u", "k", st, shops, 5, get=get), p.step("u", "k", st, shops, 5, get=get)
    assert st["shop"] == 2                                                                          # după 3 refuzuri trece mai departe
    p.step("u", "k", st, shops, 1, get=get)
    assert seen[-1] == "filters[advertiser]=3&page=1" and st["page"] == 2


def test_intra_la_comparatie_doar_privat(bot, monkeypatch):  # noqa: F811
    st = bot[0]
    monkeypatch.setenv("PROFITSHARE_USER", "u"), monkeypatch.setenv("PROFITSHARE_KEY", "k")
    monkeypatch.setattr(p, "step", lambda *a, **k: ([("Dwyn.ro", p.product(raw(price_discounted="600"))), ("Dwyn.ro", p.product(raw(name="Dulap metalic", link="https://a.ro/p/2")))], []))
    c = {**CFG, "defaults": {**CFG["defaults"], "profitshare": {"magazine": {"Dwyn.ro": 87557}}}}
    assert scanner.scan_profitshare(c, st) == 1
    assert [r["shop"] for r in scanner.DBX.c.execute("SELECT shop FROM shop_products")] == ["dwyn.ro"]
    assert st["decl_pool"][0]["p"] == 726 and st["decl_pool"][0]["pub"] is False
