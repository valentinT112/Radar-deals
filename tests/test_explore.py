"""Cererile rămase după partea zilnică merg mai departe în listele mari."""
from radar import twoperformant as tp

DAY = 86400


class Cli:
    unique = ""

    def __init__(self, n, old=True):
        self.n, self.old, self.calls = n, old, []

    def products(self, fid, page):
        self.calls.append((fid, page))
        s = (page - 1) * 20
        return [{"id": f"{fid}-{i}", "old_price": "9" if self.old else None} for i in range(s, min(s + 20, self.n))]


def state(n):
    return {"synced": 100 * DAY, "programs": {"p": {"name": "M", "cat": "Electronics"}}, "feeds": [{"id": "f", "prog": "p", "name": "F", "n": n}]}


def run(cli, st, budget, monkeypatch, day=100):
    monkeypatch.setattr(tp, "TOTAL", 400)
    st["synced"] = day * DAY
    return tp.sync(cli, st, budget=budget, now=day * DAY + 5)[0]


def test_continua_dupa_cota_si_nu_recitește(monkeypatch):
    cli, st = Cli(1000), state(1000)
    a = run(cli, st, 20, monkeypatch)
    assert len(a) == 400 and not any(x.get("_explore") for x in a)
    b = run(cli, st, 10, monkeypatch) + run(cli, st, 10, monkeypatch)
    assert len({x["id"] for x in b}) == 400 and all(x["_explore"] for x in b) and b[0]["id"] == "f-400"
    run(cli, st, 40, monkeypatch)                        # ajunge la capăt și se oprește
    n = len(cli.calls)
    assert run(cli, st, 5, monkeypatch) == [] and len(cli.calls) == n
    c = run(cli, st, 21, monkeypatch, day=101)             # a doua zi: întâi partea zilnică, apoi din nou restul
    assert sum(1 for x in c if not x.get("_explore")) == 400 and c[-1]["id"] == "f-419"


def test_lista_fara_preturi_vechi_se_sare_trei_zile(monkeypatch):
    cli, st = Cli(5000, old=False), state(5000)
    run(cli, st, 20, monkeypatch)
    assert len(run(cli, st, 45, monkeypatch)) == 160 and run(cli, st, 45, monkeypatch) == []


def test_lista_mica_nu_se_exploreaza(monkeypatch):
    cli, st = Cli(100), state(100)
    run(cli, st, 20, monkeypatch)
    assert run(cli, st, 20, monkeypatch) == []
