from radar import marketprice as m

TV = "Televizor Mini LED TCL 65C61KS, 164 cm, 4K"
LG = "Monitor LED LG UltraGear 27GR93U-B, 27inch, 3840x2160 Resigilat"


def test_acelasi_produs_dupa_codul_producatorului():
    assert m.same(TV, "Televizor TCL 65C61KS 65 inch Ultra HD 4K Negru") and m.same(LG, "LG 27GR93U-B UltraGear (27GR93U-B.AEU)")
    assert not m.same(TV, "Televizor TCL 55C61KS") and not m.same(TV, "Telecomanda pentru TCL 65C61KS")
    assert not m.same("Bormasina Makita DHP484Z 18V", "Makita DHP484RTJ") and not m.same("Bormasina Makita DHP484Z", "Kit Makita DHP484Z + 2 acumulatori")
    assert not m.same("Panou sigurante Opel Antara 1 (2011 - 2015)", "Usa stanga Opel Antara 1 (2011 - 2015)")


def test_specificatiile_nu_sunt_coduri():
    for t in ("Malaxor 1600W, 950rot/min", "Fierastrau sabie 3000curse/min", "Motor 196cmc 3600rpm", "Monitor 3840x2160 144Hz"):
        assert m.code_of(t) == "", t
    assert m.code_of("Polizor 12.000rot/min, KRAFTNER KF-3058") == "kf3058"


def test_ce_se_poate_verifica():
    assert m.checkable(TV) and m.checkable("Telefon Samsung Galaxy S24 128GB")
    assert not m.checkable("Konica Minolta IUP36K unitate imagine") and not m.checkable("Bicicleta MTB 29 inch") and not m.checkable("Usa Opel Antara 1 (2011 - 2015)")
    assert "27GR93U-B" in m.query(LG) and "128gb" in m.query("Telefon Samsung Galaxy S24 128GB")


def test_pretul_din_rezumat_ignora_ratele():
    r = {"title": "TCL 65C61KS", "description": "3.589,00 Lei 2.728,00 Lei In rate: de la 157,63 Lei / luna", "extra_snippets": ["transport 25 lei"]}
    assert m.result_price(r, 2599) == 2728
    assert m.result_price({"schemas": [{"offers": {"lowPrice": "2378.80", "priceCurrency": "RON"}}], "description": "1.900 lei"}, 1500) == 2378.8
    assert m.result_price({"title": "x", "description": "fara pret"}, 100) is None


def test_ofertele_web_sar_peste_magazinul_propriu_si_strainatate():
    res = lambda u, t, d: {"url": u, "title": t, "description": d}
    d = {"web": {"results": [res("https://www.evomag.ro/a", "TCL 65C61KS", "2.599 lei"), res("https://xstore.md/a", "TCL 65C61KS", "15 399 lei"),
                             res("https://www.emag.ro/a", "TCL 65C61KS", "2.728,00 Lei"), res("https://www.okazii.ro/a", "TCL 65C61KS", "2.500 lei"),
                             res("https://www.vexio.ro/a", "TCL 55C61KS", "2.400 lei")]}}
    assert [(x["shop"], x["price"]) for x in m.web_offers(d, TV, 2599, "evomag.ro ")] == [("emag.ro", 2728)]


def test_verdict_pe_stari():
    new = {"shop": "a", "url": "u", "price": 2235, "state": "nou"}
    used = {**new, "price": 2099, "state": "resigilat"}
    assert m.judge(1099, "resigilat", [new, used])["ref"] == 2099 and m.judge(1099, "resigilat", [new])["v"] == "bun"
    assert m.judge(1900, "resigilat", [new])["v"] == "slab"
    assert m.judge(2599, "nou", [{**new, "price": 2728}])["v"] == "slab" and m.judge(2599, "nou", [used])["v"] == "necunoscut"
