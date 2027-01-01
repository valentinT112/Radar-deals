"""Scenariile din auditul din 19.12.2026, ca teste permanente."""
import time

import scanner
from radar import geo
from radar.analyze import analyze
from radar.db import DB
from radar.models import normalize

CFG = {"scor": {"praguri": {"profit_net_min": 100, "roi_min": 25, "incredere_min": 0.5, "scor_min": 70}},
       "profit": {"transport": 50, "lei_pe_km": 0.8, "curier": 35}}


def L(t, p, loc="Pitesti"):
    return normalize({"url": "https://www.olx.ro/d/oferta/x-IDtest1.html", "title": t, "price": p, "location": loc}, "s")


def C(items):
    return [{"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": t, "price": p} for i, (t, p) in enumerate(items)]


def test_generation_rejected_by_matching_not_score():          # scenariul 2
    a = analyze(L("DJI Mini 3 Pro", 2000), C([("DJI Mini 4 Pro RC", p) for p in range(3600, 4200, 50)]), cfg=CFG)
    assert not a.passed and a.estimate.used == 0


def test_variant_rejected_by_matching():                      # scenariul 3
    a = analyze(L("iPhone 14 Pro 128GB", 2600), C([("iPhone 14 Pro Max 128GB", p) for p in range(3800, 4400, 50)]), cfg=CFG)
    assert not a.passed and a.estimate.used == 0


def test_body_vs_kit_rejected_by_matching():                  # scenariul 4
    a = analyze(L("Bosch GSR 18V-55 doar corp", 350),
                C([("Bosch GSR 18V-55 cu 2 acumulatori si incarcator", p) for p in range(700, 1000, 25)]), cfg=CFG)
    assert not a.passed and a.estimate.used == 0


def test_abnormal_price_blocked_in_engine():                  # scenariul 6
    a = analyze(L("iPhone 14 Pro 128GB", 1), C([("iPhone 14 Pro 128GB", p) for p in range(3000, 3600, 50)]), cfg=CFG)
    assert not a.passed and any("preț anormal" in b for b in a.blockers)


def test_broken_without_word_defect_blocked():                # scenariul 7 (C2)
    for t in ("iPhone 14 Pro 128GB display spart", "iPhone 14 Pro nu se aprinde", "Laptop Lenovo Legion 5 ecran crapat",
              "Samsung S23 baterie umflata", "PS5 nu citeste discuri"):
        a = analyze(L(t, 1200), C([(t.split()[0] + " " + t.split()[1] + " x", 3000)]), cfg=CFG)
        assert not a.passed and "produs stricat sau pentru piese" in (a.blockers or []), t
    assert scanner.rident.identify("iPhone 14 Pro fara probleme, fara zgarieturi").condition != "defect"


def test_valid_deal_passes_with_evidence_links():            # scenariul 12
    a = analyze(L("iPhone 14 Pro 128GB", 1500), C([("Apple iPhone 14 Pro 128 GB", p) for p in range(3200, 3800, 50)]), cfg=CFG, liquidity="mare")
    assert a.passed, a.score
    txt = scanner.ranalyze.alert_text(L("iPhone 14 Pro 128GB", 1500), a, fmt=scanner.fmt)
    assert txt.count("https://www.olx.ro/d/oferta/c-ID") == 3
    assert txt.index("x-IDtest1") < txt.index("c-ID")            # previzualizarea rămâne a anunțului


def test_condition_groups_and_reconditioning():
    used = [("iPhone 14 Pro 128GB folosit", p) for p in range(3000, 3300, 50)]
    new = [("iPhone 14 Pro 128GB sigilat", p) for p in range(4200, 4500, 50)]
    a = analyze(L("iPhone 14 Pro 128GB folosit", 2300), C(used + new), cfg=CFG)
    assert a.estimate.median < 3400                              # doar cele folosite (H2)
    assert a.profit.ipoteze["reparatii"] > 0                     # recondiționare pentru folosite (H5)


def test_distance_transport():
    assert geo.distance_km("Pitesti, Arges") == 12 and geo.distance_km("Cluj-Napoca") == 330
    assert geo.transport_cost("Cluj-Napoca", {"curier": 35}) == 35
    assert geo.transport_cost("Cluj-Napoca", {"curier": 0, "lei_pe_km": 0.8}) == 528
    assert geo.transport_cost("Sat necunoscut", {"transport": 50}) == 50
    assert scanner.needs_pickup({}, "OLX VW Golf") and scanner.needs_pickup({}, "atv")
    assert not scanner.needs_pickup({}, "iphone 14") and scanner.needs_pickup({"ridicare": True}, "x")


def test_channel_quota_only_on_success_and_logged(monkeypatch):
    sent = []
    monkeypatch.setattr(scanner, "TOKEN", "t")
    monkeypatch.setattr(scanner, "DBX", DB())
    monkeypatch.setattr(scanner.time, "gmtime", lambda *a: time.struct_time((2026, 12, 19, 10, 0, 0, 5, 353, 0)))
    st = {"channel": {"id": -1}, "settings": {}}
    monkeypatch.setattr(scanner, "tg", lambda m, **d: sent.append(d) or {"ok": False, "description": "Forbidden"})
    assert not scanner.post_channel(st, "x", daily_limit=1, kind="magazine", ref="u1")
    assert st["ch_counts"].get("magazine", 0) == 0               # eșecul nu consumă limita (M1)
    assert scanner.DBX.channel_stats()[0]["erori"] == 1
    monkeypatch.setattr(scanner, "tg", lambda m, **d: {"ok": True})
    assert scanner.post_channel(st, "x", daily_limit=1, kind="magazine", ref="u2")
    assert not scanner.post_channel(st, "y", daily_limit=5, kind="magazine")   # pauza între postări (M2)
    monkeypatch.setattr(scanner.time, "gmtime", lambda *a: time.struct_time((2026, 12, 19, 1, 0, 0, 5, 353, 0)))
    assert not scanner.post_channel(st, "z", daily_limit=5, kind="licitatii")  # noaptea nu se postează (M2)


def test_dedicated_search_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(scanner, "DBX", DB())
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    monkeypatch.setattr(scanner, "olx_comparables", lambda cfg, q: (calls.append(q) or [{"url": "u", "title": "t", "price": 1}], ""))
    b = {"left": 5}
    scanner.model_comparables({}, "dji mini 3 pro", b)
    scanner.model_comparables({}, "dji mini 3 pro", b)
    assert calls == ["dji mini 3 pro"] and b["left"] == 4


def test_rejections_visible_in_dashboard():
    from radar import dashboard, pricing
    d = DB()
    d.save_analysis("olx.ro:x", "iphone", "iphone", 100, pricing.MarketEstimate(), None, None, 1,
                    reasons=["produs stricat sau pentru piese"])
    assert d.rejection_reasons()[0] == ("produs stricat sau pentru piese", 1)
    h = dashboard.render(d, {})
    assert "Respinse" in h and "produs stricat" in h


def test_bnr_rate(monkeypatch):
    class R:
        text = '<Rate currency="EUR">4.9765</Rate>'
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R())
    st = {}
    scanner.update_eur_rate(st)
    assert st["eur_rate"]["value"] == 4.9765
    assert scanner.eff_cfg({"defaults": {"eur_to_lei": 5}}, st)["defaults"]["eur_to_lei"] == 4.9765


def test_publish_auctions_runs(monkeypatch):
    """Regresie 19.12.2026: auction_priority fusese șters din greșeală și daemonul cădea la prima scanare."""
    posted = []
    monkeypatch.setattr(scanner, "post_channel", lambda st, **k: posted.append(k) or True)
    st = {"channel": {"id": -1}}
    scanner.publish_auctions(st, {"defaults": {}}, [{"url": "u1", "title": "Autoturism Dacia redus 30%", "price": 100},
                                                    {"url": "u2", "title": "Birou", "price": 50}])
    assert posted and posted[0]["ref"] == "u1"


def test_no_undefined_names():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-m", "pyflakes", "scanner.py", "radar"], capture_output=True, text=True)
    # „referenced before assignment”: un nume de funcție refolosit ca variabilă; „repeated with different values”: o cheie de dicționar pierdută în tăcere
    bad = [l for l in r.stdout.splitlines() if any(x in l for x in ("undefined name", "referenced before assignment", "repeated with different values", "redefinition of"))]
    assert not bad, bad


def test_no_call_to_a_module_function_that_does_not_exist():
    """„/magazine idei” chema o funcție care nu exista și răspundea mereu „nu am putut citi”. Verificăm toate numele de forma modul.funcție."""
    import ast
    import importlib
    import pathlib
    root, bad = pathlib.Path(__file__).resolve().parents[1], []
    for f in [root / "scanner.py", *(root / "radar").glob("*.py"), *(root / "tools").glob("*.py")]:
        tree, mods, other = ast.parse(f.read_text(encoding="utf-8")), {}, set()
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and (n.module == "radar" or n.level == 1 and not n.module):
                for a in n.names:
                    mods[a.asname or a.name] = importlib.import_module("radar." + a.name)
            elif isinstance(n, ast.ImportFrom):
                other |= {a.asname or a.name for a in n.names}
            elif isinstance(n, (ast.FunctionDef, ast.Lambda)):
                other |= {a.arg for a in n.args.args + n.args.kwonlyargs}
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                other.add(n.id)
        bad += [f"{f.name}:{n.lineno} {n.value.id}.{n.attr}" for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)
                and n.value.id in mods and n.value.id not in other and not hasattr(mods[n.value.id], n.attr)]
    assert not bad, bad


def test_long_replies_are_split_not_cut():
    """/laborator și /oportunitati treceau de 4.000 de semne, iar sfârșitul se pierdea fără niciun semn."""
    text = "\n\n".join(f"{i}. " + "rând " * 60 for i in range(30))
    parts = scanner.pieces(text)
    assert len(parts) > 1 and all(len(p) <= 3900 for p in parts) and "".join("".join(p.split()) for p in parts) == "".join(text.split())
    assert all(p[0].isdigit() for p in parts) and scanner.pieces("scurt") == ["scurt"] and scanner.pieces("") == [] and len(scanner.pieces("x" * 9000)) == 3


def test_a_long_plain_message_keeps_its_buttons_on_the_last_piece(monkeypatch):
    sent = []
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.setattr(scanner, "_send_topic", lambda st, topic, data, friend=None: sent.append(data) or {"ok": True, "result": {"message_id": 1}})
    scanner.send({"owner": "1"}, "a " * 3000, {"inline_keyboard": [[{"text": "ok", "callback_data": "noop"}]]})
    assert len(sent) == 2 and "reply_markup" not in sent[0] and "reply_markup" in sent[1]


# ---------- prețul adevărat scris în titlu (Land Cruiser „17.500 euro”, pus cu 7.000) ----------
import pytest  # noqa: E402


@pytest.mark.parametrize("title, price, where", [
    ("Toyota Land Cruiser 120 PRET: 17.500 euro, 265.000km automat", 37424, "în titlu"), ("Audi A4 2015 Quattro 15.000 euro", 35000, "în titlu"), ("BMW 120d 10.000€ negociabil", 10000, "în titlu"), ("Carotă completă 7500 ron", 5000, "în titlu"),
    ("Opel Astra 2005 euro 4", 6000, ""), ("Dacia Sandero an 2019 Euro 6", 16581, ""), ("BMW X4 2022 | Pret 23.099€ + TVA (27.990€)", 115495, ""), ("Roborock Qrevo, preț magazin 7.500 lei", 4900, ""), ("Redus de la 1098 RON, termostat", 560, ""),
    ("Generator Hilti, preț nou peste 4000€", 8500, ""), ("Apple Watch SE, preț achiziție 1200 lei", 900, ""), ("Ford Focus, rate fixe ~500 lei/lună", 26690, ""), ("iPhone 13 128GB", 900, ""), ("Drujbă 650 lei, ambele la 2100 lei", 650, "")])
def test_the_real_price_written_in_the_title_stops_the_offer(title, price, where):
    from radar import adcheck, carcheck
    assert adcheck.other_price(title, "", price) == where
    if where and "BMW" not in title:
        assert carcheck.judge("", title, price, "", 0, 5.2)[0] == adcheck.judge("", title, price)[0] == "în titlu scrie alt preț"


def test_euro_prices_in_the_description_count_too():
    from radar import adcheck
    assert adcheck.other_price("", "Pret 17.500 euro negociabil", 37424) == "în descriere" and adcheck.other_price("", "Preț 7.000€ fix", 36400) == ""
    assert adcheck.other_price("", "Am plătit prețul de 17.500 euro", 37424) == "" and adcheck.other_price("", "", 100) == ""
