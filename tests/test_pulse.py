"""Botul răspunde la comenzi și în timpul scanării."""
import pytest

import scanner
from tests.test_bot_pipeline import CFG, bot  # noqa: F401


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(scanner, "_PULSE", {"cfg": CFG, "last": 0.0, "busy": False})


def test_command_is_answered_before_scan_ends(bot, on, monkeypatch):  # noqa: F811
    st, page, _ = bot
    cfg = {**CFG, "searches": [{"name": f"C{i}", "q": "bosch gsr 18v"} for i in range(3)]}
    order, inbox = [], [{"update_id": 7, "message": {"chat": {"id": 42}, "text": "/pauza"}}]
    real = scanner.get_listings
    monkeypatch.setattr(scanner, "get_listings", lambda *a: order.append("scan") or real(*a))

    def tg(m, **d):
        if m == "getUpdates":
            return {"result": [inbox.pop()] if inbox and order else []}
        if m == "sendMessage":
            order.append("raspuns")
        return {"ok": True}
    monkeypatch.setattr(scanner, "tg", tg)
    clock = [1e9]
    monkeypatch.setattr(scanner.time, "time", lambda: clock.__setitem__(0, clock[0] + 5) or clock[0])
    scanner.scan_once(cfg, st)
    assert "raspuns" in order and order.index("raspuns") < len(order) - 1 and order.count("scan") == 3
    assert st["settings"]["pauza"] and st["tg_offset"] == 8 and order.count("raspuns") == 1


def test_error_and_nesting_do_not_break_scan(bot, on, monkeypatch):  # noqa: F811
    st, _, _ = bot
    n = []

    def boom(s, c):
        n.append(1)
        scanner.pulse(s, every=0)
        raise RuntimeError("x")
    monkeypatch.setattr(scanner, "process_updates", boom)
    scanner.pulse(st, every=0)
    assert n == [1] and scanner._PULSE["busy"] is False


def test_off_outside_daemon(bot, monkeypatch):  # noqa: F811
    monkeypatch.setattr(scanner, "_PULSE", {"cfg": None, "last": 0.0, "busy": False})
    monkeypatch.setattr(scanner, "process_updates", lambda *a: pytest.fail("nu trebuia"))
    scanner.pulse(bot[0], every=0)
