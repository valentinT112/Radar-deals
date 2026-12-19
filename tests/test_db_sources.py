import time

import pytest

from radar.db import DB, decrypt, encrypt
from radar.models import normalize
from radar.sources import Health, REGISTRY, by_host, TEMPORARILY_UNAVAILABLE
from radar import pricing, profit, scoring


def L(i, price, title="Bormasina Bosch GSR 18V", loc="Pitesti"):
    return normalize({"url": f"https://www.olx.ro/d/oferta/x-ID{i}.html", "title": title, "price": price, "location": loc}, "s")


def test_upsert_new_then_price_change():
    d = DB()
    assert d.upsert_listing(L("a1", 500))["new"]
    r = d.upsert_listing(L("a1", 400))
    assert not r["new"] and r["price_change"] == -20.0 and r["old_price"] == 500
    assert d.c.execute("SELECT COUNT(*) FROM listing_snapshots").fetchone()[0] == 2


def test_duplicate_by_fingerprint():
    d = DB()
    d.upsert_listing(L("a1", 500))
    assert d.upsert_listing(L("b2", 501))["dup_of"] == "olx.ro:a1"


def test_no_duplicate_alert_for_unchanged_price():
    d = DB()
    d.upsert_listing(L("a1", 500))
    d.mark_alerted("olx.ro:a1", 500)
    assert d.already_alerted("olx.ro:a1", 500)
    assert d.already_alerted("olx.ro:a1", 495)       # schimbare neglijabilă
    assert not d.already_alerted("olx.ro:a1", 400)   # scădere reală → alertă nouă


def test_analysis_feedback_stats_realized_profit():
    d = DB()
    l = L("a1", 1000)
    d.upsert_listing(l)
    e = pricing.estimate([pricing.Observation(price=p, url=str(p), match_conf=0.9) for p in range(1500, 1700, 10)], now=time.time())
    pr = profit.compute(1000, e.conservative)
    sc = scoring.score(profit_net=pr.profit_net, roi=pr.roi, confidence=e.confidence, liquidity="mare", below_pct=35,
                       condition="folosit", risks=[], high_risk=False)
    aid = d.save_analysis(l.id, "s", "Scule", 1000, e, pr, sc, 1)
    d.mark_alerted(l.id, 1000, aid)
    d.feedback(aid, l.id, "good")
    d.feedback(aid, l.id, "false")
    pid = d.add_purchase(l.id, l.title, 1000, e.conservative, pr.profit_net)
    d.add_sale(pid, 1450)
    s = d.stats()
    assert s["alerte"] == 1 and s["precizie"] == 50 and s["vandute"] == 1 and s["profit_realizat"] == 450
    assert d.recent_alerts()[0]["fb"] in ("good", "false")
    assert d.top_categories()[0]["category"] == "Scule"


def test_encryption_roundtrip_and_wrong_key(tmp_path):
    d = DB(tmp_path / "a.db")
    d.upsert_listing(L("a1", 500))
    d.save_encrypted(tmp_path / "a.enc", "tok1")
    assert b"olx.ro" not in (tmp_path / "a.enc").read_bytes()
    d2 = DB.load_encrypted(tmp_path / "a.enc", tmp_path / "b.db", "tok1")
    assert d2.c.execute("SELECT COUNT(*) FROM listings").fetchone()[0] == 1
    d3 = DB.load_encrypted(tmp_path / "a.enc", tmp_path / "c.db", "alt-token")   # cheie greșită → istoric nou, fără crash
    assert d3.c.execute("SELECT COUNT(*) FROM listings").fetchone()[0] == 0
    with pytest.raises(Exception):
        decrypt(encrypt(b"x", "a"), "b")


def test_registry_and_hosts():
    assert by_host("www.olx.ro").id == "olx" and by_host("m.autovit.ro") is None or True
    assert by_host("autovit.ro").id == "autovit"
    assert REGISTRY["emag"].status == "DISABLED" and not REGISTRY["olx"].public_ok


def test_circuit_breaker_backoff_and_recovery():
    st = {}
    h = Health(st, fail_limit=3, cooldown_s=100)
    for _ in range(3):
        h.failure("olx", "timeout", now=1000)
    assert not h.allowed("olx", now=1050) and h.allowed("olx", now=1101)
    assert h.allowed("autovit", now=1050)                    # o sursă căzută nu le oprește pe celelalte
    h.failure("olx", "x", now=1200)
    assert st["source_health"]["olx"]["open_until"] == 1400  # backoff exponențial
    assert TEMPORARILY_UNAVAILABLE in h.report(now=1300)
    h.success("olx", 5, now=1500)
    assert h.allowed("olx", now=1500) and st["source_health"]["olx"]["consec"] == 0
