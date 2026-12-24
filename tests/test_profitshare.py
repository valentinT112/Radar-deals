import hashlib
import hmac

import pytest

from radar import profitshare as p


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
