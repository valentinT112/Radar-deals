"""Nou cu nou, resigilat cu resigilat, folosit cu folosit; cea mai bună ofertă pe fiecare stare."""
import json
import time

import scanner
from radar import compare, shopdb
from radar.analyze import analyze
from radar.db import DB
from radar.identify import identify
from radar.models import normalize

T = "Casti Sony WH-1000XM5"


def rows(prices, state, src="olx", title=T):
    return [{"url": f"https://www.olx.ro/d/oferta/{src}-{state}-{i}-ID{src}{state}{i}.html", "title": title, "price": p, "state": state, "source": "olx.ro"}
            for i, p in enumerate(prices)]


def lst(price, state, title=T):
    return normalize({"url": "https://www.olx.ro/d/oferta/x-IDme1.html", "title": title, "price": price, "state": state})


NEW, USED, RES = [1400, 1450, 1500, 1480, 1420, 1460], [800, 850, 780, 820, 900, 830], [1100, 1150, 1080, 1120, 1130]


def test_starea_din_titlu_si_din_campul_olx():
    s = compare.state_of
    assert s("iPhone 15", "Nou") == "nou" and s("iPhone 15", "Utilizat") == "folosit" and s("iPhone 15") == ""
    assert s("iPhone 15 sigilat", "Utilizat") == "nou" and s("iPhone 15 ca nou", "Nou") == "folosit"
    assert s("iPhone 15 nou", "Utilizat") == "folosit" and s("Laptop resigilat", "Nou") == "resigilat"
    assert s("Laptop recondiționat") == "resigilat" and s("Consola", "In conditii bune") == "folosit"


def test_compara_doar_in_aceeasi_stare():
    pool = rows(NEW, "nou") + rows(USED, "folosit") + rows(RES, "resigilat")
    n, u, r = (analyze(lst(700, st), pool).estimate for st in ("nou", "folosit", "resigilat"))
    assert (n.basis, u.basis, r.basis) == ("nou", "folosit", "resigilat")
    assert 1400 <= n.median <= 1500 and 780 <= u.median <= 900 and 1080 <= r.median <= 1150


def test_folositul_nu_se_compara_cu_noul_nici_cand_lipsesc_date():
    a = analyze(lst(700, "folosit"), rows(NEW, "nou"))
    assert a.profit is None and not a.passed
    b = analyze(lst(500, "nou"), rows(USED, "folosit"))          # invers e prudent: noul valorează cel puțin cât folositul
    assert b.estimate.basis == "mixt" and b.estimate.median < 900


def test_pretul_din_magazin_plafoneaza_revanzarea():
    shop = [{"url": "https://s/1", "title": T, "price": 900.0, "shop": "evomag.ro", "state": "nou"}]
    a = analyze(lst(700, "folosit"), rows(USED, "folosit"), offers=shop)
    assert a.estimate.conservative == 720.0                       # 80% din prețul nou


def test_defect_din_descriere_nu_ajunge_alerta_si_nu_strica_media():
    ads = [{"id": 1, "url": "https://www.olx.ro/d/oferta/a-IDaa1.html", "itemCondition": "Utilizat", "description": "Se vinde ca defect, nu pornește"},
           {"id": 2, "url": "https://www.olx.ro/d/oferta/b-IDbb2.html", "itemCondition": "Nou", "description": "Sigilat, factură"},
           {"id": 3, "url": "https://www.olx.ro/d/oferta/c-IDcc3.html", "itemCondition": "Nou", "description": "Produs resigilat, garanție 1 an"}]
    html = "<script>window.__PRERENDERED_STATE__= " + json.dumps(json.dumps({"listing": {"listing": {"ads": ads}}})) + ";</script>"
    out = scanner.add_state([{"url": a["url"], "title": T, "price": 500, "promoted": False} for a in ads], html)
    assert [a["state"] for a in out] == ["defect", "nou", "resigilat"]
    assert scanner.is_junk(out[0], {}, {}) and not scanner.is_junk(out[1], {}, {})
    assert scanner.olx_state("<html></html>") == {} and scanner.olx_state('window.__PRERENDERED_STATE__= "{}"') == {}


def test_piata_pe_stari_si_verdict():
    old = rows([300], "folosit", "vechi")
    old[0]["seen"] = time.time() - 9 * 86400
    mk = compare.market(identify(T), rows(NEW, "nou") + rows(USED, "folosit") + old + rows([60], "folosit", "ieftin") + rows([500], "nou", "alt", "Casti Sony WH-1000XM4"))
    assert [len(mk[s]) for s in compare.STATES] == [6, 0, 6]      # fără oferta veche, fără 60 lei, fără alt model
    b = compare.block("folosit", 700, mk, scanner.fmt)
    assert "cel mai mic preț din 7 oferte" in b and "Nou: de la 1.400" in b
    r = compare.report("sony wh-1000xm5", mk, scanner.fmt)
    assert "NOU – 6 oferte" in r and "FOLOSIT – 6 oferte" in r


def test_istoric_magazine_si_resigilate(tmp_path, monkeypatch):
    db = DB(tmp_path / "r.db")
    monkeypatch.setattr(scanner, "DBX", db)
    shopdb.record(db, "a", "evomag.ro", "Casti Sony WH-1000XM5 Black", "https://e/1", 1299.0)
    shopdb.record(db, "a:r", "evomag.ro", "Casti Sony WH-1000XM5 Black", "https://e/2", 999.0, state="resigilat")
    shopdb.record(db, "b", "ozone.ro", "Husa pentru casti Sony WH-1000XM5", "https://o/1", 49.0)
    f = shopdb.find(db, identify(T))
    assert [(x["price"], x["state"]) for x in f] == [(999.0, "resigilat"), (1299.0, "nou")]
    d = {"pid": "z", "title": "Casti Sony WH-1000XM5", "price": 1400.0, "state": "nou", "drop": 30, "link": "l", "shop": "altul"}
    assert scanner.cheaper_elsewhere(d)["price"] == 1299.0
    st = {}
    scanner.queue_drop(st, d, True)
    assert st["shop_drops"][0]["public"] is False and "evomag.ro" in st["shop_drops"][0]["better"]
    assert scanner.shop_state({"title": "Laptop HP", "_feed": "Produse resigilate"}) == "resigilat" and scanner.shop_state({"title": "Laptop HP"}) == "nou"
    monkeypatch.setattr(scanner, "olx_comparables", lambda cfg, q: (rows(USED, "folosit"), "u"))
    t = scanner.compar_text({}, "sony wh-1000xm5")
    assert "RESIGILAT" in t and "FOLOSIT" in t and "evomag.ro" in t


def test_starea_se_pastreaza_in_istoric(tmp_path):
    db = DB(tmp_path / "r.db")
    db.upsert_listing(lst(800, ""))
    db.upsert_listing(lst(800, "folosit"))
    db.upsert_listing(lst(810, ""))
    assert db.history_comps(["sony", "1000xm5"])[0]["state"] == "folosit"


def test_greseli_gasite_pe_anunturi_reale():
    from radar.identify import match
    ex = lambda a, b: match(identify(a), identify(b))[0] == "exact"
    assert not ex("iphone 15 pro 128gb", "Iphone 15 Pro Max 256 - Nou") and ex("iphone 14 128gb", "iPhone 14 128")
    assert identify("Iphone 12 Pro Max/14/15").accessory and not identify("iPhone 14 Pro 128GB 15 zile garantie").accessory
    assert identify("Perii Aspirator Dyson seria V10/V11/V12/V15").accessory and not identify("Aspirator Dyson V15 Detect").accessory
    assert not ex("sony wh-1000xm5", "Sony WF-1000XM5") and ex("sony wh-1000xm5", "Casti Sony WH 1000XM5")
    assert not ex("rtx 4070 super", "Placa video RTX 4070") and ex("rtx 4070 super", "Gigabyte RTX 4070 Super Winforce")
    assert identify("Thermomix Friend TM6 pachet complet").accessory and not identify("Thermomix TM6 si Thermomix friend").accessory
    assert identify("Iphone 14 Black 128Gb doar telefonul MDM").high_risk
    two = rows([2000], "nou") + [{**rows([2000], "nou")[0], "url": "https://www.olx.ro/d/oferta/alt-text-IDolxnou0.html"}]
    assert len(compare.market(identify(T), two)["nou"]) == 1


def test_recomandarea_ocoleste_preturile_suspecte():
    mk = compare.market(identify(T), rows([500, 800, 850, 860, 870, 900], "folosit"))
    r = compare.report("x", mk, scanner.fmt)
    assert "suspect de ieftin" in r and "folosit la 800 lei" not in r.split("🏆")[0] and ("la 800 lei" in r or "Nicio ofertă" in r)


def test_text_standard_de_magazin_nu_inseamna_resigilat():
    mkh = lambda d: "window.__PRERENDERED_STATE__= " + json.dumps(json.dumps({"listing": {"listing": {"ads": [
        {"url": "https://www.olx.ro/d/oferta/a-IDaa1.html", "itemCondition": "Nou", "description": d}]}}})) + ";"
    f = lambda t, d: scanner.add_state([{"url": "https://www.olx.ro/d/oferta/a-IDaa1.html", "title": t, "price": 5}], mkh(d))[0]["state"]
    assert f("iPhone 15 Pro / Garantie 2 ani", "Comercializăm telefoane noi, resigilate și second hand") == "nou"
    assert f("Laptop HP", "Produsul este resigilat, garanție 12 luni") == "resigilat"


def test_perechi_gresite_din_a_doua_proba():
    from radar.identify import match
    ex = lambda a, b: match(identify(a), identify(b))[0] == "exact"
    assert not ex("Carucior Bugaboo Butterfly 2 Black", "Carucior dublu Bugaboo Donkey 2") and ex("Carut copii Bugaboo Cameleon 3", "Cărucior Bugaboo Cameleon 3, 3 în 1")
    assert identify("Rotopercutor bosch GBH 18V-26 /GBH 18V-18 Filetanta GSR 18V-11").accessory and not identify("Ciocan rotopercutor Bosch GBH 18V-26").accessory
    assert identify("Elicii originale Dji Mini 5 pro").accessory and identify("Ghimbal Camera completa Dji Mini 4 pro").accessory
