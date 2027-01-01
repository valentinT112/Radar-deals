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
    ("Nissan Patrol 3.0 diesel PRET: 16.900 euro, 240.000km", 37424, "în titlu"), ("Audi A4 2015 Quattro 15.000 euro", 35000, "în titlu"), ("BMW 120d 10.000€ negociabil", 10000, "în titlu"), ("Carotă completă 7500 ron", 5000, "în titlu"),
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


# ---------- bani înainte: transportul e obișnuit, restul nu ----------
@pytest.mark.parametrize("desc, level", [
    ("Trimit prin curier doar cu plata transportului in avans", 1), ("Predare în Ploiești sau trimit în țară cu avans pentru transport", 1), ("Livrez oriunde, cu verificare, avans 50 de lei", 1),
    ("Trimit cu un avans mic, restul la primirea coletului", 1), ("Prin curier cer un avans care să acopere transportul dus-întors", 1),
    ("Predare personală în Suceava. Prin curier, doar la achitarea unui avans de 150 lei", 2), ("Mai bine personal; în țară trimit doar dacă se achită în avans", 2), ("Livrez cu banii în avans sau ridicare din Sibiu", 2),
    ("Acum stau la Viena, deci coletul pleacă doar prin curier și cer un avans de 250 de lei", 3), ("Trimit prin curier cu plata integrală în avans", 3),
    ("Prin curier doar cu plata integrală în avans, pe bază de factură. Puteți trece și pe la magazin", 1),
    ("Livrăm oriunde fără avans, plata la primire", 0), ("Nu cer avans", 0), ("Posibilitate rate cu 0 avans prin TBI", 0), ("Focalizare motorizată, avans automat", 0), ("Vă mulțumesc anticipat", 0), ("", 0)])
def test_who_asks_for_money_first(desc, level):
    from radar import adcheck
    assert adcheck.advance(desc)[0] == level, adcheck.advance(desc)
    hard, warn = adcheck.judge(desc, "iPhone 13 128GB", 900)
    assert (hard == "cere bani în avans") == (level == 3) and any(w.startswith(adcheck.MONEY_FIRST) for w in warn) == (level == 2)


# ---------- aceeași mașină pusă pe OLX și pe Autovit ----------
def car(k, price, km=153000, site="olx", year="2021", **kw):
    url = f"https://www.olx.ro/d/oferta/m-ID{k}.html" if site == "olx" else f"https://www.autovit.ro/autoturisme/anunt/m-ID{k}.html"
    return {"url": url, "title": f"Mercedes CLA {k}", "price": price, "year": year, "km": km, "fuel": "petrol", "hp": 136, "cc": 1332, "gear": "", "body": "", "sport": "", "sport_desc": "", "var": "", "awd": 0, "rhd": 0, **kw}


def test_a_car_is_not_compared_with_itself_from_the_other_site():
    from radar import vehicle
    me = car("x1", 81799)
    others = [car(f"c{i}", 118000 + 2000 * i, km=140000 + 3000 * i, site="autovit") for i in range(5)]
    got = lambda pool: {c["url"] for c in vehicle.market(me, pool)}
    assert len(got(others)) == 5
    assert got([car("y1", 82916, site="autovit")] + others) == got(others)                         # aceeași mașină, pusă și pe Autovit cu câțiva lei în plus
    assert len(got([car("y2", 82916)] + others)) == 6                                              # alta, pe același site, cu același rulaj rotund: dovadă că prețul e firesc
    assert len(got([car("y3", 99000, site="autovit")] + others)) == 6                              # același rulaj rotund, alt preț: altă mașină
    assert len(got([car("z1", 96300, km=150000), car("z2", 95230, km=150000, site="autovit")] + others)) == 6      # o singură mașină între comparabile, nu două


def test_engine_in_the_description_must_be_the_one_in_the_file():
    from radar import carcheck
    assert carcheck.other_engine("Mașina are motor 2.5 TDI și cutie automată. Culoare gri", 1968) == "2.5 TDI"
    for ok in ("Motor 2.0 TDI, am avut și 1.6 TDI", "Automat 8+1-BENZINA", "Motor 1,9 TDI", "Consum 6.9 l", ""):
        assert carcheck.other_engine(ok, 1968) == "", ok
    assert carcheck.other_engine("motor 2.5 TDI", 0) == ""


def test_cheap_tissot_prx_asks_for_the_papers():
    from radar import fakes, identify
    prx, other = identify.identify("Ceas Tissot PRX Powermatic 80"), identify.identify("Tissot Seastar 1000 Powermatic 80")
    assert fakes.check(prx, 1500, "folosit", 2750)[0] == 1 and fakes.check(prx, 500, "nou", 2750)[0] == 2
    assert fakes.check(prx, 2250, "folosit", 2750)[0] == 0 and fakes.check(other, 1500, "folosit", 2750)[0] == 0


# ---------- aparate foto: fără obiectiv, cu unul sau cu trei ----------
@pytest.mark.parametrize("title, glass", [
    ("Canon EOS R8 cu 3 obiective (15-30, 85mm, 24-105 L)", ({"15-30": None, "24-105": None, "85": None}, 3)), ("Sony A7 IV cu Tamron 17-28mm f/2.8, 3.000 de cadre", ({"17-28": 2.8}, 1)),
    ("Sony A7 IV + 28-70 F3.5-5.6", ({"28-70": 4}, 1)), ("Canon EOS 2000D + obiectiv", ({}, 1)), ("Canon EOS 2000D cu 2 obiective", ({}, 2)), ("Sony Alpha 7 IV kit 28–70 mm", ({"28-70": None}, 1)),
    ("Canon EOS R7 + cușcă și curea", ()), ("Nikon D750 body 20-30 mii cadre", ()), ("Canon EOS 250D, 24.1 MP, 4K 60fps", ())])
def test_which_lenses_come_with_the_camera(title, glass):
    from radar import identify
    assert identify.identify(title).glass == glass


def test_a_camera_is_compared_only_with_the_same_lenses():
    """Canon R7 la 4.990, „cu 47% sub piață”: cele comparate aveau câte trei obiective. Nou, cu garanție, doar corpul costa 4.500."""
    from radar import identify as I
    m = lambda a, b: I.match(I.identify(a), I.identify(b))
    assert m("Canon EOS R7 + cușcă și curea", "Canon EOS R7 cu 3 obiective (15-30, 85mm, 24-105 L)")[0] == "different"
    assert m("Canon EOS R7", "Canon EOS R7 body")[0] == "exact" and m("Canon EOS R7", "Canon EOS R7 body")[1] >= 0.75      # unde nu scrie, e prețul corpului
    assert m("Canon EOS R7 + 18-150mm", "Canon EOS R7 + 18-150mm + 50mm")[0] == "different"                                # comparabila are ceva în plus
    assert m("Canon EOS R7 + 18-150mm + 50mm", "Canon EOS R7 + 18-150mm")[1] == 0.7                                        # mai puține la ea: un prag de jos, nesigur
    assert m("Sony A7 III + 24-70 f/4", "Sony A7 III + 24-70mm F2.8 GM")[0] == "different"
    assert m("Canon EOS 2000D + obiectiv", "Canon EOS 2000D + 18-55mm")[1] == 0.7 and m("Canon EOS 2000D + obiectiv", "Canon EOS 2000D + 50mm")[0] == "different"
    assert "ce obiectiv are" in I.identify("Canon EOS 2000D + obiectiv").gaps


def test_no_lens_written_is_priced_as_body_only():
    from tests.test_price_intel import study
    an = study("Canon EOS R7", 3000, [("Canon EOS R7 body", 4900 + 50 * i) for i in range(4)] + [("Canon EOS R7", 5000 + 50 * i) for i in range(4)] + [("Canon EOS R7 cu 3 obiective", 10000 + 100 * i) for i in range(9)])
    assert an.estimate.used == 8 and an.estimate.median < 5300 and an.assumed == {"dacă are și obiectiv": "doar corpul"} and not an.gaps


def test_no_sim_written_is_priced_without_sim():
    from radar import identify as I
    m = lambda a, b: I.match(I.identify(a), I.identify(b))[0]
    assert m("Apple Watch Series 10 46mm", "Apple Watch Series 10 46mm LTE") == "different" and m("iPad Air 5 64GB", "iPad Air 5 64GB Cellular") == "different"
    assert m("Apple Watch Series 10 46mm", "Apple Watch Series 10 46mm GPS") == "exact" and m("Apple Watch Series 10 46mm LTE", "Apple Watch Series 10 46mm") == "exact"      # la cel cu SIM, unul obișnuit e un prag de jos


@pytest.mark.parametrize("title, brand", [("Sony A6500 și Sigma 30mm f1.4", "sony"), ("Vând Nikon D7200 body + obiectiv Sigma 17-50mm F2.8", "nikon"), ("Sigma 30mm f1.4 pentru Sony E", "sigma"), ("Tamron 28-75 G2 Nikon Z", "tamron"),
                                          ("Sony Zeiss 35mm F2.8", "zeiss"), ("Obiectiv Sigma 24-70mm F2.8 montura Canon", "sigma")])
def test_camera_with_a_lens_is_not_the_lens(title, brand):
    """„Sony A6500 și Sigma 30mm”, 4.000 de lei, trecea drept obiectiv: apoi orice Sigma 30mm la 1.000 părea ofertă."""
    from radar import identify as I
    assert I.identify(title).brand == brand
