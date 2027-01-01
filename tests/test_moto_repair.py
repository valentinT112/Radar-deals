"""Motociclete/ATV pe categorii întregi și alerta „🔧 De reparat”."""
import pytest

import scanner
from radar import moto as m, repair as r
from tests.test_bot_pipeline import CFG, bot  # noqa: F401
from tests.test_wide import web  # noqa: F401

C = {**CFG, "defaults": {**CFG["defaults"], "cautare_larga": True, "pagini_moto": 2, "piata_moto_pe_scanare": 2, "pagini_categorie": 1,
                         "de_reparat": {"activ": True, "loc_min": 250, "pret_max_din_functional": 0.5, "cautari": ["makita defect"], "cautari_pe_scanare": 1}}}


def olx(title, cat=2845, year="2021", cc="650", **p):
    return {"title": title, "category": {"id": cat}, "params": [{"key": k, "normalizedValue": v} for k, v in {"year": year, "enginesize": cc, "petrol": "petrol", "state": "used", **p}.items()]}


def bike(i, price, title="Yamaha MT-07", model="mt-07", cat=2842, year="2019", cc="689", km="20000", **p):
    a = {"url": f"https://www.olx.ro/d/oferta/m-ID{i}.html", "title": title, "price": price, "location": "Pitesti", "promoted": False}
    a.update(m.olx_params(olx(title, cat, year, cc, rulaj_pana=km, engine_power="74", **({"model": model} if model else {}), **p)))
    return a


def test_marca_si_linia_din_titlu():
    f = lambda t, **k: m.olx_params(olx(t, **k))["mk"]
    assert f("An Am Outlander Max 700cm", make="polaris") == "can-am/~outlander"
    assert f("CFMOTO 625 touring", make="cf-moto") == "cf-moto/~cforce" and f("Cfmoto Zforce Buggy 1000", make="cf-moto") == "cf-moto/~zforce"
    assert f("Atv can-am 570 an 2016", make="can-am") == ""                    # Outlander sau Renegade? nu ghicim
    assert f("Kymco Xtown 300i Abs 2024", cat=2844, make="kymco") == "kymco/~xtown" and f("Honda X-ADV Honda X-ADV 750", cat=2844, make="honda") == "honda/~xadv"
    assert f("Yamaha yzf r1 rn22", cat=2842, model="yzf-1000-r1") == "yamaha/yzf-1000-r1"
    assert m.olx_params({"title": "Skoda", "category": {"id": 203}, "params": []}) == {}


def test_vehicule_care_nu_intra():
    for t in ("Snowmobil Polaris 9 R", "Can Am Spyder RS-S", "Can-Am Sea-Doo GTX", "Can-am renegade 110 atv pentru copii", "Jante ATV Can-am Outlander", "Can-am Outlander fara acte", "Can-am Renegade de pista"):
        assert not m.usable({**m.olx_params(olx(t, make="can-am")), "title": t})
    assert not m.usable({**m.olx_params(olx("Can-am Outlander", state="new")), "title": "Can-am Outlander"})


def test_comparatia_moto():
    a = bike("a", 20000)
    assert m.comparable(a, bike("b", 1, year="2017")) and not m.comparable(a, bike("b", 1, year="2020")) and not m.comparable(a, bike("b", 1, year="2016"))
    assert not m.comparable(a, bike("b", 1, km="5000")) and not m.comparable(a, bike("b", 1, cc="900")) and not m.comparable(a, bike("b", 1, model="mt-09"))
    x, y = ({**m.olx_params(olx(t, make="can-am")), "title": t} for t in ("Can-am Outlander 650", "Can-am Outlander MAX 650 XT-P"))
    assert not m.comparable(x, y) and m.comparable(y, x)
    assert bike("k", 1, year="2006", km="58")["km"] is None        # „58” = 58.000, nu 58 km


def test_motocicleta_ieftina_da_alerta(web):  # noqa: F811
    st, pages, urls, _ = web
    pages["motociclete/?"] = [bike("bun", 17000)] + [bike(f"c{i}", 26000 + i * 200) for i in range(8)]
    q = scanner.wide_motos(C, st)
    assert len(q) == 1 and "Moto Yamaha MT 07" in q[0][2] and "🏍 Vehicul:" in q[0][2] and "17.000" in q[0][2] and q[0][3]["l"] == "olx.ro:bun"


def test_fara_kilometri_e_doar_de_verificat(web):  # noqa: F811
    st, pages, urls, _ = web
    pages["motociclete/?"] = [bike("bun", 17000, km="")] + [bike(f"c{i}", 26000 + i * 200) for i in range(8)]
    q = scanner.wide_motos(C, st)
    assert q[0][3]["v"] == "verificat" and "întreabă" in q[0][2]


@pytest.mark.parametrize("t,d,ok", [
    ("Trotinetă electrică Segway Ninebot D18 – pentru reparații", "Vând trotinetă. Pană la roata din spate. Nu pornește.", True),
    ("Stihl ms 201 defect", "Vand drujba Stihl MS 201, este defecta", True),
    ("iPhone 13 display spart", "Telefonul merge, are ecranul spart.", True),
    ("Reparații Scutere Si Trotinete Electrice – Orice Marcă", "Vindem trotinete electrice", False),
    ("Scuter electric harley FULL impecabil fara niciun defect", "Ca nou", False),
    ("iPhone 13 defect", "Blocat iCloud, pentru piese", False),
    ("Baterii biciclete electrice, defecte", "nu am incarcator", False),
    ("Dezmembrez Stihl MS 201 defect", "piese", False),
    ("Makita DHP486", "Funcționează perfect, se poate testa", False),
    ("Televizor Samsung 139cm", "Are ecranul spart", False),
    ("Televizor Samsung QE55", "Nu porneste, sursa", True),
    ("Despicatoare crapatoare lemne 30 tone", "Noua", False),
    ("Bormasina Makita", "o bormasina buna", False)])
def test_ce_e_de_reparat(t, d, ok):
    assert bool(r.check(t, d)) is ok


def test_titlul_curatat():
    assert r.clean_title("Stihl ms 201 defect") == "Stihl ms 201"
    assert "Ninebot D18" in r.clean_title("Trotinetă electrică Segway Ninebot D18 – pentru reparații")


def test_merita_doar_cu_loc():
    assert r.worth(300, 1000, 500) and not r.worth(600, 1000, 300) and not r.worth(300, 1000, 200) and not r.worth(10, 1000, 900)


def prod(i, p, t="Drujba Stihl MS 261", **k):
    return {"url": f"https://www.olx.ro/d/oferta/k-ID{i}.html", "title": t, "price": p, "location": "Pitesti", "promoted": False, "state": "folosit", **k}


def test_produs_defect_din_categorie(web):  # noqa: F811
    st, pages, _, _ = web
    bad = prod("rau", 500, "Drujba Stihl MS 261 defecta", bad="nu funcționează", defect=r.check("Drujba Stihl MS 261 defecta", "Nu mai pornește. O vând așa."))
    pages["scule-unelte"] = [prod(i, 1700 + i * 5) for i in range(12)] + [bad]
    scanner.wide_products(C, st, {"left": 0})
    q = scanner.repair_searches(C, st, {"left": 0})
    assert len(q) == 1 and "🔧 DE REPARAT" in q[0][2] and "500 lei" in q[0][2] and "Nu mai pornește." in q[0][2] and q[0][3]["v"] == "reparat"
    assert "_defecte" not in st
    assert all(x["id"] != "olx.ro:rau" for x in scanner.DBX.to_look_again(()))     # nu mai e judecat ca produs funcțional


def test_verificarea_inainte_de_trimitere(monkeypatch):
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    page = lambda d: type("R", (), {"status_code": 200, "url": "https://www.olx.ro/d/oferta/k-IDx1.html", "text": '<script type="application/ld+json">{"@type":"Product","description":"%s","offers":{"price":500,"priceCurrency":"RON"}}</script>' % d})()
    meta = {"u": "https://www.olx.ro/d/oferta/k-IDx1.html", "t": "Drujba Stihl MS 261 defecta", "p": 500, "v": "reparat"}
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: page("Nu porneste"))
    assert scanner.check_before_send(meta) == (True, "")
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: page("O dezmembrez la cerere"))
    assert scanner.check_before_send(meta)[0] is False


def test_familia_modelului():
    f = m.family
    assert f("suzuki/gsx-r-750") == f("suzuki/gsx-r") == f("suzuki/~gsxr") == "suzuki/gsxr" and f("honda/cbf-600") == f("honda/~cbf") and f("bmw/r1200gs") != f("bmw/r1200rt")
    assert f("can-am/~maverick", "Can-Am Maverick Trail 1000") != f("can-am/~maverick", "Can-Am Maverick X3") and f("cf-moto/~cforce") == "cf-moto/cforce" and f("bmw/1200") == "bmw/1200"


def test_comparatia_larga_moto():
    a = bike("a", 20000)
    old = [bike(f"o{i}", 26000 + i * 100, year="2014", km=str(60000 + i), model="mt-07-abs" if i % 2 else "mt-07") for i in range(6)]
    assert m.comps(a, old) == [] and len(m.comps(a, old, wider=True)) == 6
    assert not m.comps(a, [bike("n", 1, year="2021"), bike("v", 1, year="2013"), bike("k", 1, year="2018", km="5000"), bike("c", 1, year="2018", cc="900"), bike("g", 1, year="2018", model="mt-09-tracer")], wider=True)


def test_moto_adusa_la_acelasi_an_si_rulaj():
    a = bike("a", 20000)                                                    # 2019, 20.000 km
    older = m.market(a, [bike("o", 20100, year="2017", km="40000")])[0]
    newer = m.market(a, [bike("n", 20100, year="2021", km="5000")])[0]
    assert older["price"] > 23000 and older["asked"] == 20100 and newer["price"] < 18500      # una mai veche și mai rulată ar costa mai mult la anul și kilometrii ei
    same = m.market(a, [bike("s", 20300, year="2019", km="20000"), *[bike(f"d{i}", 21000 + i, year="2016", km="45000") for i in range(3)]])
    assert same[0]["url"].endswith("IDs.html") and same[0]["price"] == 20300                   # cele mai apropiate stau primele
    far = [bike("v", 1, year="2013"), bike("nou", 1, year="2022"), bike("k", 1, year="2016", km="90000"), bike("c", 1, cc="900"), {**bike("p", 1), "hp": 48}, bike("g", 1, model="mt-09"), bike("x", 1, title="Yamaha MT-07 Touring")]
    assert m.market(a, far) == [] and m.market(a, [a]) == [] and m.market({**a, "year": ""}, [bike("s", 1)]) == []
    assert len(m.market(a, [bike(f"q{i}", 20000 + i) for i in range(30)])) == 15 and len(m.market({**a, "km": None}, [bike("s", 20300), bike("t", 20500, km="60000")])) == 2


def test_moto_sub_piata_ajunge_la_rand(web):  # noqa: F811
    st, pages, urls, _ = web
    cfg = {**C, "defaults": {**C["defaults"], "masini_sub_piata": {"minim_pct": 20, "pe_scanare": 2, "pe_zi": 15}}}
    pages["motociclete/?"] = [bike("bun", 23300)] + [bike(f"c{i}", 26000 + i * 200, year="2017", km=str(28000 + i * 100)) for i in range(8)]
    assert scanner.wide_motos(cfg, st) == []
    w = st["near"]["wait"]
    assert len(w) == 1 and w[0][3]["v"] == "aproape" and "8 anunțuri comparabile" in w[0][2] and w[0][1].startswith("Moto ")
    from radar import topics
    assert topics.of(w[0][1], w[0][3]["t"]) == "moto" if topics.of.__code__.co_argcount >= 2 else True


def test_moto_sub_piata_pe_pierdere_nu_se_trimite(web):  # noqa: F811
    """„Sub piață cu 20%” nu ajută dacă, după costuri, ieși pe minus."""
    st, pages, _, _ = web
    cfg = {**C, "defaults": {**C["defaults"], "masini_sub_piata": {"minim_pct": 20, "pe_scanare": 2, "pe_zi": 15}}}
    others = [bike(f"c{i}", x, year="2019", km=str(20000 + i * 100)) for i, x in enumerate((6000, 6050, 6100, 6200, 9000, 9300, 9500, 9800))]
    pages["motociclete/?"] = [bike("bun", 5750)] + others
    an = []
    real = scanner.ranalyze.analyze
    scanner.ranalyze.analyze = lambda *a, **k: an.append(real(*a, **k)) or an[-1]
    try:
        assert scanner.wide_motos(cfg, st) == []
    finally:
        scanner.ranalyze.analyze = real
    assert an and an[-1].profit.profit_net < 0 and not (st.get("near") or {}).get("wait")


def test_moto_comparata_doar_cu_mai_noi_nu_e_sigura(web):  # noqa: F811
    """Modelul se poate schimba de la un an la altul: fără câteva la fel de vechi, oferta rămâne „de verificat”."""
    st, pages, _, _ = web
    pages["motociclete/?"] = [bike("bun", 18000)] + [bike(f"n{i}", 30000 + i * 200, year="2020", km=str(18000 + i * 100)) for i in range(8)]
    q = scanner.wide_motos(C, st)
    assert len(q) == 1 and q[0][3]["g"] == "C" and q[0][3]["v"] == "verificat"
    scanner.DBX.c.execute("DELETE FROM motos")
    pages["motociclete/?"] = [bike("bun2", 18000)] + [bike(f"o{i}", 30000 + i * 200, year="2019", km=str(20000 + i * 100)) for i in range(8)]
    q = scanner.wide_motos(C, st)
    assert len(q) == 1 and q[0][3]["g"] in ("A", "B")


def test_descrierea_moto(monkeypatch):
    import json

    class R:
        status_code, url = 200, "https://www.olx.ro/d/oferta/m-IDa.html"
        text = '<script type="application/ld+json">' + json.dumps({"description": "Motorul consuma ulei, in rest ok", "offers": {"price": 9000, "priceCurrency": "RON"}}) + "</script>"
    monkeypatch.setattr(scanner, "DBX", None)
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.requests, "get", lambda *a, **k: R())
    assert scanner.check_before_send({"u": R.url, "t": "Yamaha MT-07", "p": 9000, "n": "Moto Yamaha MT 07"}) == (False, "consumă ulei")


def test_moto_are_limita_ei(monkeypatch):
    monkeypatch.setattr(scanner, "ro_hour", lambda: 22)
    import time
    cfg = {"defaults": {"masini_sub_piata": {"minim_pct": 20, "pe_scanare": 1, "pe_zi": 2, "moto_pe_zi": 1}}}
    w = [[40 - i, "Mașini BMW", "t", {"u": f"c{i}"}, time.time()] for i in range(6)] + [[21, "Moto Honda", "t", {"u": "m"}, time.time()]]
    st = {"near": {"day": scanner.today(), "n": 0, "paced": 1, "wait": [list(x) for x in w]}}
    assert [x[1] for x in scanner.near_queue(cfg, st)] == ["Mașini BMW"] * 4 + ["Moto Honda"] and len(st["near"]["wait"]) == 2
    st = {"near": {"day": scanner.today(), "n": 2, "moto": 0, "paced": 1, "wait": [list(x) for x in w]}}
    assert [x[1] for x in scanner.near_queue(cfg, st)] == ["Moto Honda"]


def test_sub_piata_se_imparte_pe_zi(monkeypatch):
    import time
    cfg = {"defaults": {"masini_sub_piata": {"pe_scanare": 2, "pe_zi": 15, "moto_pe_zi": 8}}}
    def go(h, n):
        monkeypatch.setattr(scanner, "ro_hour", lambda: h)
        return len(scanner.near_queue(cfg, {"near": {"day": scanner.today(), "n": n, "paced": 1, "wait": [[30, "Mașini BMW", "t", {"u": "x"}, time.time()]]}}))
    assert go(3, 0) == 0 and go(23, 0) == 0 and go(8, 0) == 1 and go(8, 1) == 0 and go(15, 7) == 1 and go(15, 8) == 0 and go(22, 14) == 1 and go(22, 15) == 0


def moto_read(web, desc, lei=None, price=18000):  # noqa: F811
    """O motocicletă sigură la prima vedere, apoi cu anunțul citit: (pleacă?, motiv, text, meta)."""
    st, pages, _, _ = web
    pages["motociclete/?"] = [bike("bun", price)] + [bike(f"o{i}", 30000 + i * 200, year="2019", km=str(20000 + i * 100)) for i in range(8)]
    q = scanner.wide_motos(C, st)
    assert len(q) == 1 and q[0][3]["g"] in ("A", "B")
    scanner._PAGE[q[0][3]["u"]] = {"desc": desc, "name": q[0][3]["t"], "lei": lei, "car": None, "info": {}}
    return scanner.final_deal(st, scanner.eff_cfg(C, st), q[0][3], q[0][2], "")


def test_moto_citita_ramane_sigura(web):  # noqa: F811
    ok, _, text, meta = moto_read(web, "Motocicleta e impecabilă, revizia făcută la zi.")
    assert ok and meta["g"] in ("A", "B") and meta["v"] == "" and "18.000 lei" in text and "nu a fost citit" not in text


def test_moto_cu_defect_recunoscut_nu_e_sigura(web):  # noqa: F811
    ok, _, text, meta = moto_read(web, "Merge bine, dar curge ulei pe la furca din față și trebuie schimbat kitul de lanț.")
    assert ok and meta["g"] == "C" and meta["v"] == "verificat" and "De verificat" in text
    assert scanner.DBX.c.execute("SELECT grade FROM deal_analyses WHERE id=?", (meta["a"],)).fetchone()[0] == "C"


def test_moto_cu_pretul_ridicat_intre_timp_nu_pleaca(web):  # noqa: F811
    ok, why, _, _ = moto_read(web, "Motocicleta e impecabilă.", lei=29000)
    assert not ok and why == "după citire: nu mai e sub piață"


def test_moto_asculta_de_ai(web, monkeypatch):  # noqa: F811
    monkeypatch.setattr(scanner.ai, "notes", lambda *a, **k: ["ceva e stricat: „merge pe un singur cilindru” (observat de AI)"])
    ok, _, text, meta = moto_read(web, "Merge pe un singur cilindru, în rest perfectă.")
    assert ok and meta["g"] == "C" and "observat de AI" in text


# ---------- defecte mărunte (trotineta de 500 de lei, 1 ianuarie 2027) ----------
@pytest.mark.parametrize("text, broken", [("Trotineta merge. Stopul spate nu merge, probabil e ars.", False), ("Farul nu merge, în rest perfectă", False), ("Claxonul e defect", False), ("Stopul spate nu se mai aprinde", False),
                                          ("Trotineta nu merge, farul e ars", True), ("Nu mai pornește, stopul e spart", True), ("Motorul e defect", True)])
def test_a_dead_tail_light_does_not_make_a_scooter_broken(text, broken):
    from radar import adcheck, repair
    assert bool(repair.check("Trotineta Xiaomi 4 Pro", text)) is broken
    hard, warn = adcheck.judge(text, "Trotineta Xiaomi 4 Pro", 500)
    assert (hard != "") is broken and (broken or warn)                     # rămâne scris în alertă, ca să întrebi


def test_the_quoted_sentences_name_the_defect_first():
    from radar import repair
    d = "Cauciucuri pline, deci nu aveti probleme sa faceti pana.\nTrebuie un pic de grija pe noroi.\nE ok ca aspect.\nEcranul e spart in colt.\nNu mai incarca."
    assert repair.say(d) == ["Ecranul e spart in colt.", "Nu mai incarca."] and repair.say("Trebuie un pic de grija.") == ["Trebuie un pic de grija."]


def test_no_trouble_is_not_trouble():
    from radar import adcheck
    assert adcheck.soft("Cauciucuri pline, deci nu aveti probleme sa faceti pana") == [] and adcheck.soft("Nu am avut nicio problemă cu el") == [] and adcheck.soft("Are probleme la baterie")
