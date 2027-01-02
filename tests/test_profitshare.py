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


def test_pretul_din_lista():
    assert p.product(raw(price_discounted="800.00")) is None                  # nu corespunde cu pagina: nu ghicim
    x = p.product(raw(price=396.69, price_vat=397), 0.21)                     # PCMadd: 397 în listă, 480 pe pagină
    assert (x["price"], x["old"], x["link"]) == (479.99, None, "https://a.ro/p/1")
    assert p.product(raw())["old"] is None and p.product(raw(price_vat=0)) is None
    assert p.product(raw(name="Calculator Nou Open Box HP 840"))["state"] == "resigilat" and p.product(raw())["state"] == "nou"


@pytest.mark.parametrize("k, price", [({"price_discounted": "800.00"}, 968.0), ({"price": 480, "price_vat": 580.8, "price_discounted": "400"}, 484.0), ({"price_discounted": "1500"}, None), ({"price": 0, "price_discounted": "800"}, None), ({}, 1210)])
def test_pretul_redus_se_ia_cu_tva(k, price):
    x = p.product(raw(**k), reduced=True)
    assert (x and x["price"]) == price and (x is None or x["old"] is None)          # nu credem „redus de la”


def test_pretul_redus_ramane_sarit_unde_tva_e_neclar():
    assert p.product(raw(price_discounted="800"), 0.21, reduced=True) is None


def test_ia_pe_rand_din_toate_magazinele(monkeypatch):
    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)
    seen, down = [], set()

    def get(u, **k):
        q = u.split("?")[1]
        seen.append(q)
        if any(f"={i}&" in q for i in down):
            return R({"error": {"code": "X"}}, 400)
        return R({"result": {"total_pages": 1, "products": []}}) if "=9&" in q else R({"result": {"total_pages": 2, "products": [raw()]}})
    st, shops = {"page": 121}, {"A": 1, "B": 9, "C": 3}
    rows, bad = p.step("u", "k", st, shops, 5, get=get)
    assert not bad and {n for n, _ in rows} == {"A", "C"} and sum("=9&" in q for q in seen) == 1       # magazinul gol nu e reîntrebat azi
    assert "filters[advertiser]=1&page=2" in seen and "filters[advertiser]=3&page=1" in seen and "page" not in st
    down.add(1), down.add(3)
    assert p.step("u", "k", st, shops, 5, get=get)[1][0].endswith("(HTTP 400 X)")


def test_intra_la_comparatie_doar_privat(bot, monkeypatch):  # noqa: F811
    st = bot[0]
    monkeypatch.setenv("PROFITSHARE_USER", "u"), monkeypatch.setenv("PROFITSHARE_KEY", "k")
    monkeypatch.setattr(p, "step", lambda *a, **k: ([("Dwyn.ro", {**p.product(raw(price_vat=1500)), "upd": "2026-12-30"}), ("Dwyn.ro", {**p.product(raw()), "upd": "2026-12-31"}), ("Dwyn.ro", p.product(raw(name="Dulap metalic", link="https://a.ro/p/2")))], []))
    c = {**CFG, "defaults": {**CFG["defaults"], "profitshare": {"magazine": {"Dwyn.ro": 87557}}}}
    assert scanner.scan_profitshare(c, st) == 1
    assert [r["shop"] for r in scanner.DBX.c.execute("SELECT shop FROM shop_products")] == ["dwyn.ro"]
    assert [r["price"] for r in scanner.DBX.c.execute("SELECT price FROM shop_products")] == [1210] and not st.get("decl_pool")      # rămâne rândul cel mai nou
