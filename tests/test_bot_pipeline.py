"""Test end-to-end cu date simulate (fixture). NU e un test de integrare reală cu OLX – acela e în docs/TEST_REPORT.md."""
import pytest

import scanner
from radar.db import DB

CFG = {"defaults": {"deal_pct": 15, "min_profit": 100, "eur_to_lei": 5, "exclude": ["piese"], "skip_promoted": True,
                    "max_cautari_pe_rulare": 5},
       "autopilot": [], "searches": [{"name": "Scule Bosch", "q": "bormasina bosch gsr 18v", "cerere": "mare"}],
       "scor": {"praguri": {"scor_min": 50, "incredere_min": 0.5}}, "profit": {"transport": 30}}


def market(extra=()):
    base = [{"url": f"https://www.olx.ro/d/oferta/b-ID{i}.html", "title": "Bormasina Bosch GSR 18V-55 2 acumulatori",
             "price": p, "location": "Bucuresti", "promoted": False, "year": "", "km": ""}
            for i, p in enumerate([900, 950, 1000, 1000, 1050, 980, 1020, 990, 1010, 970, 1030, 960, 1040, 1000])]
    return base + list(extra)


@pytest.fixture
def bot(monkeypatch, tmp_path):
    sent = []
    page = {"ads": market()}
    monkeypatch.setattr(scanner, "TOKEN", "t")
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "t.db"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner, "fetch", lambda u: "")
    monkeypatch.setattr(scanner, "get_listings", lambda html, url, eur: [dict(a) for a in page["ads"]])
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "publish_auctions", lambda *a, **k: None)
    monkeypatch.setattr(scanner, "tg", lambda m, **d: sent.append((m, d)) or {"ok": True, "result": []})
    st = scanner.load_state.__wrapped__() if hasattr(scanner.load_state, "__wrapped__") else \
        {"seen": {}, "prices": {}, "custom": [], "settings": {"zona": ""}, "cursor": 0, "owner": "42"}
    return st, page, sent


def alerts(sent):
    return [d for m, d in sent if m == "sendMessage" and "reply_markup" in d]


def test_learns_then_alerts_once_then_price_drop(bot):
    st, page, sent = bot
    scanner.scan_once(CFG, st)                      # prima scanare: doar învață piața
    assert not alerts(sent)
    cheap = {"url": "https://www.olx.ro/d/oferta/ieftin-IDcheap1.html", "title": "Bormasina Bosch GSR 18V-55 cu 2 acumulatori",
             "price": 600, "location": "Pitesti", "promoted": False, "year": "", "km": ""}
    page["ads"] = market([cheap])
    scanner.scan_once(CFG, st)
    a = alerts(sent)
    assert len(a) == 1 and "scor" in a[0]["text"] and "ROI" in a[0]["text"] and "Pitesti" in a[0]["text"]
    kb = a[0]["reply_markup"]["inline_keyboard"]
    assert [b["text"] for b in kb[0]] == ["👍 Bun", "👎 Fals", "⭐ Salvez"]
    scanner.scan_once(CFG, st)                      # neschimbat → fără alertă dublă
    assert len(alerts(sent)) == 1
    page["ads"] = market([{**cheap, "price": 450}])  # scădere de preț → alertă nouă
    scanner.scan_once(CFG, st)
    assert len(alerts(sent)) == 2 and "PREȚ SCĂZUT" in alerts(sent)[-1]["text"]
    s = scanner.DBX.stats()
    assert s["alerte"] == 2 and s["listings"] >= 15


def test_risky_and_junk_are_not_alerted(bot):
    st, page, sent = bot
    scanner.scan_once(CFG, st)
    page["ads"] = market([{"url": "https://www.olx.ro/d/oferta/r-IDr1.html", "title": "Bormasina Bosch GSR 18V replica",
                           "price": 500, "location": "X", "promoted": False, "year": "", "km": ""},
                          {"url": "https://www.olx.ro/d/oferta/p-IDp1.html", "title": "Bormasina Bosch GSR 18V piese",
                           "price": 300, "location": "X", "promoted": False, "year": "", "km": ""}])
    scanner.scan_once(CFG, st)
    assert not alerts(sent)


def test_feedback_buttons_flow(bot):
    st, page, sent = bot
    meta = {"n": "Scule Bosch", "l": "olx.ro:x", "a": None, "t": "Bormasina", "p": 600, "u": "https://u", "r": 900, "pr": 200}
    kb = scanner.deal_buttons(st, meta)
    fid = kb["inline_keyboard"][0][0]["callback_data"].split("|")[2]
    cq = lambda data: {"id": "1", "data": data, "message": {"chat": {"id": 42}, "message_id": 7}}
    scanner.handle_feedback(st, cq(f"fb|f|{fid}"))           # 👎 → cere motivul
    assert any(m == "editMessageReplyMarkup" and "fr|pret|" in str(d) for m, d in sent)
    scanner.handle_feedback(st, cq(f"fr|pret|{fid}"))
    scanner.handle_feedback(st, cq(f"fb|s|{fid}"))
    scanner.handle_feedback(st, cq(f"fb|b|{fid}"))
    assert st["watchlist"][0]["u"] == "https://u" and st["jurnal"][-1]["cumparat"] == 600
    fb = scanner.DBX.stats()["feedback"]
    assert fb["false"] == 1 and fb["false_reason"] == 1 and fb["save"] == 1 and fb["bought"] == 1
    out = scanner.handle_command(st, CFG, f"/vandut {len(st['jurnal'])} 900")
    assert "+300" in out and scanner.DBX.stats()["profit_realizat"] == 300
    scanner.handle_feedback(st, cq("fb|1|999999"))           # buton vechi necunoscut → fără crash


def test_commands(bot):
    st, page, sent = bot
    assert "Profit net minim" in scanner.handle_command(st, CFG, "/setari")
    assert "✅" in scanner.handle_command(st, CFG, "/setari roi 40")
    assert st["settings"]["praguri"]["roi_min"] == 40
    assert scanner.eff_cfg(CFG, st)["scor"]["praguri"]["roi_min"] == 40
    assert "OLX România" in scanner.handle_command(st, CFG, "/surse")
    assert "STATISTICI" in scanner.handle_command(st, CFG, "/stats")
    assert "Nu ai nimic salvat" in scanner.handle_command(st, CFG, "/salvate")
    assert "Nu citesc automat" in scanner.handle_command(st, CFG, "/import https://www.vinted.ro/items/1")
    out = scanner.handle_command(st, CFG, "/import 600 Bormasina Bosch GSR 18V-55")
    assert "Profit net" in out and st.get("_last_import")
    assert "⏸" in scanner.handle_command(st, CFG, "/pause") and st["settings"]["pauza"]
    assert "▶️" in scanner.handle_command(st, CFG, "/resume") and not st["settings"]["pauza"]
    assert "{" not in scanner.handle_command(st, CFG, "/ajutor")


def test_dashboard_renders_real_data_only(bot):
    st, page, sent = bot
    scanner.scan_once(CFG, st)
    from radar.dashboard import render
    h = render(scanner.DBX, st.get("source_health", {}))
    assert "Radar Deals" in h and "DATE DEMO" not in h and "OLX România" in h


def test_broken_source_does_not_stop_others(bot, monkeypatch):
    st, page, sent = bot
    cfg = {**CFG, "searches": CFG["searches"] + [{"name": "Autovit", "autovit": "autoturisme/dacia"}]}

    def flaky(u):
        if "autovit" in u:
            raise TimeoutError("timeout")
        return ""
    monkeypatch.setattr(scanner, "fetch", flaky)
    scanner.scan_once(cfg, st)
    h = st["source_health"]
    assert h["olx"]["ok"] == 1 and h["autovit"]["err"] == 1


def test_tg_retries_on_connection_error(monkeypatch):
    import requests
    calls = []

    class R:
        def json(self):
            return {"ok": True}

    def post(url, json=None, timeout=None):
        calls.append(1)
        if len(calls) < 3:
            raise requests.ConnectionError("reset")
        return R()
    monkeypatch.setattr(scanner, "TOKEN", "t")
    monkeypatch.setattr(scanner.requests, "post", post)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    assert scanner.tg("sendMessage", chat_id=1, text="x") == {"ok": True} and len(calls) == 3


def test_tg_respects_429(monkeypatch):
    seq = [{"ok": False, "error_code": 429, "parameters": {"retry_after": 3}}, {"ok": True}]
    waits = []

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d
    monkeypatch.setattr(scanner, "TOKEN", "t")
    monkeypatch.setattr(scanner.requests, "post", lambda *a, **k: R(seq.pop(0)))
    monkeypatch.setattr(scanner.time, "sleep", waits.append)
    assert scanner.tg("sendMessage", chat_id=1, text="x")["ok"] and waits == [3]


def test_nice_price():
    assert [scanner.nice_price(x) for x in (2999, 3000, 2950, 1499, 700, 145, 99)] == [2990, 2990, 2950, 1490, 690, 140, 95]


def test_anunt_generates_ad_with_price_and_profit(bot):
    st, page, sent = bot
    st["settings"]["zona"] = "pitesti"
    out = scanner.handle_command(st, CFG, "/anunt Bormasina Bosch GSR 18V-55, cu cutie si 2 acumulatori, ca noua")
    assert "Pune-l la:" in out and "TITLU (copiază):" in out and "DESCRIERE (copiază):" in out
    assert "Pitesti" in out and "cutie" in out
    scanner.handle_command(st, CFG, "/cumparat 600 Bormasina Bosch GSR 18V-55")
    out2 = scanner.handle_command(st, CFG, f"/anunt {len(st['jurnal'])}")
    assert "Cumpărat cu 600 lei" in out2 and "profit" in out2
    assert "Nu am produsul" in scanner.handle_command(st, CFG, "/anunt 99")
    assert "ANUNȚ OLX" in scanner.handle_command(st, CFG, "/anunt")


TARGET = {"name": "Țintă Bosch GSR", "q": "bosch gsr 18v-55", "ref": 1000, "min_price": 300, "max_price": 750,
          "cerere": "mare"}


def _cheap(i, p):
    return {"url": f"https://www.olx.ro/d/oferta/t-IDt{i}.html", "title": "Bormasina Bosch GSR 18V-55 2 acumulatori",
            "price": p, "location": "Pitesti", "promoted": False, "year": "", "km": ""}


@pytest.mark.parametrize("with_ref,expected", [(True, 1), (False, 0)])
def test_target_search_uses_market_reference(bot, monkeypatch, with_ref, expected):
    """O căutare plafonată la preț vede doar anunțuri ieftine: fără „ref”, mediana paginii e prea mică și nu
    se găsește nimic; cu „ref”, comparabilele vin din căutarea dedicată (piața întreagă)."""
    st, page, sent = bot
    monkeypatch.setattr(scanner, "olx_comparables", lambda cfg, q: (market(), None))
    t = dict(TARGET) if with_ref else {k: v for k, v in TARGET.items() if k != "ref"}
    cfg = {**CFG, "searches": [t]}
    page["ads"] = [_cheap(i, p) for i, p in enumerate([700, 720, 690, 710, 740, 730])]
    scanner.scan_once(cfg, st)                       # prima trecere: învață
    page["ads"] = page["ads"] + [_cheap(99, 600)]
    scanner.scan_once(cfg, st)
    assert len(alerts(sent)) == expected
    assert "max_price" in t and "filter_float_price:to%5D=750" in scanner.build_url(t, st["settings"])


@pytest.mark.parametrize("active,expected", [(True, 1), (False, 0)])
def test_second_tier_de_verificat(bot, active, expected):
    """Profit bun, dar scorul nu trece pragul: nu e alertă sigură; apare doar ca „🟡 de verificat” dacă e activ."""
    st, page, sent = bot
    cfg = {**CFG, "scor": {"praguri": {"scor_min": 99, "incredere_min": 0.5}},
           "defaults": {**CFG["defaults"], "de_verificat": {"activ": active, "max_pe_ora": 4, "scor_min": 40}}}
    scanner.scan_once(cfg, st)
    page["ads"] = market([{"url": "https://www.olx.ro/d/oferta/ieftin-IDv1.html", "price": 600, "location": "Pitesti",
                           "title": "Bormasina Bosch GSR 18V-55 cu 2 acumulatori", "promoted": False, "year": "", "km": ""}])
    scanner.scan_once(cfg, st)
    a = alerts(sent)
    assert len(a) == expected
    if expected:
        assert a[0]["text"].startswith("🟡 DE VERIFICAT")


def test_second_tier_never_with_blockers_or_bad_profit():
    from types import SimpleNamespace as N
    ok = dict(profit=N(profit_net=300), blockers=[], identity=N(high_risk=False),
              estimate=N(confidence=0.4, n=5), score=N(total=60, motive_respins=["încredere scăzută", "scor sub 70"]))
    cfg = {"defaults": {"de_verificat": {"activ": True}}}
    assert scanner.second_tier_ok(N(**ok), cfg)
    assert not scanner.second_tier_ok(N(**{**ok, "blockers": ["preț anormal"]}), cfg)
    assert not scanner.second_tier_ok(N(**{**ok, "identity": N(high_risk=True)}), cfg)
    assert not scanner.second_tier_ok(N(**{**ok, "score": N(total=60, motive_respins=["ROI sub 25%"])}), cfg)
    assert not scanner.second_tier_ok(N(**{**ok, "estimate": N(confidence=0.2, n=5)}), cfg)
    assert not scanner.second_tier_ok(N(**{**ok, "estimate": N(confidence=0.4, n=2)}), cfg)
