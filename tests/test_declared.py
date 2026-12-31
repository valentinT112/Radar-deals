import re
import scanner
from radar.db import DB

PROG = {"name": "evomag.ro", "cat": "Electronics", "cur": "RON", "unique": "u"}


def row(i, **k):
    return {"_prog": "1", "prid": i, "unique_code": f"u{i}", "title": f"Laptop{i} Asus model{i}", "url": f"https://e/{i}", **k}


def offer(x, price, old, prog=PROG, cond="nou"):
    return scanner.declared_offer(x, prog, price, old, cond, x["url"])


def test_reducere_afisata_filtre(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    assert offer(row(1), 700, 1000)["d"] == 30
    assert not offer(row(1), 900, 1000) and not offer(row(1), 100, 1000) and not offer(row(1), 700, None) and not offer(row(1), 30, 60)
    assert not offer(row(1, custom_field3="_Epuizat"), 700, 1000)
    assert not offer(row(1), 700, 1000, {**PROG, "cat": "Books"})
    assert scanner.shop_key(row(5)) == "tp:1:p5" and scanner.shop_key({"_prog": "1", "unique_code": "z"}) == "tp:1:z"


def web(*rows):
    return {"web": {"results": [{"url": f"https://www.{h}/p", "title": t, "schemas": [[{"offers": {"price": p, "priceCurrency": "RON"}}]]} for h, t, p in rows]}}


def setup(tmp_path, monkeypatch, answer=None):
    monkeypatch.setattr(scanner, "DBX", DB(tmp_path / "r.db"))
    monkeypatch.setattr(scanner, "ro_hour", lambda: 12)
    sent = []
    monkeypatch.setattr(scanner, "send", lambda st, t, *a, **k: sent.append(t))
    if answer:
        monkeypatch.setenv("BRAVE_KEY", "x")
        monkeypatch.setattr(scanner.mprice, "search", lambda key, title: answer(title))
    else:
        monkeypatch.delenv("BRAVE_KEY", raising=False)
    return sent


def test_fara_termen_de_comparatie_spune_neverificat(tmp_path, monkeypatch):
    sent = setup(tmp_path, monkeypatch)
    st = {"settings": {}, "decl_pool": [offer(row(i), 600, 1000 + i) for i in range(6)]}
    assert scanner.show_declared(st, per_shop=3, top=6, unsure=6) == 2 and "Reduceri anunțate de magazin" in sent[0] and "google.com/search" in sent[0] and "-40%" not in sent[0]
    assert scanner.show_declared(st, per_shop=3, top=6, unsure=6) == 0 and len(sent) == 1
    monkeypatch.setattr(scanner, "ro_hour", lambda: 3)
    assert scanner.show_declared({"settings": {}, "decl_pool": [offer(row(i), 600, 1000) for i in range(6)]}) == 0


def test_reducerea_se_judeca_dupa_alte_magazine(tmp_path, monkeypatch):
    def answer(t):
        c = scanner.mprice.code_of(t).upper()
        return web(("emag.ro", f"Televizor TCL {c}", {"65C61KS": 2728, "55C61KS": 3000, "75C61KS": 6000}[c]), ("evomag.ro", f"TCL {c}", 1), ("price.ro", f"TCL {c}", 100))
    sent = setup(tmp_path, monkeypatch, answer)
    pool = [offer(row(i, title=f"Televizor TCL {m}, 164 cm"), p, o) for i, (m, p, o) in enumerate([("65C61KS", 2599, 5352), ("55C61KS", 2000, 3400), ("75C61KS", 4200, 7000), ("75C61KS", 4200, 7000)])]
    st = {"settings": {}, "decl_pool": pool}
    assert scanner.show_declared(st, per_shop=3, top=6, unsure=6) == 2
    assert "65C61KS" not in sent[0] and "33% sub" in sent[0] and "emag.ro" in sent[0] and "anunțate de magazin" not in sent[0]
    assert st["web_q"]["n"] == 3


def test_canalul_doar_confirmate_si_prin_rotatie(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch, lambda t: web(("emag.ro", t, 1000)))
    out = []
    monkeypatch.setattr(scanner, "post_channel", lambda st, t, **k: out.append((t, k)) or True)
    pub = {**PROG, "public": True}
    T = "Aparat ABC{}00X"
    pool = [offer(row(i, title=T.format(i), structured_image_urls=["https://cdn/x.jpg"]), 500, 1000, pub) for i in range(3)] + [
        offer(row(9, title="Aparat ABC900X"), 700, 1000, {**pub, "name": "scule365.ro"}), offer(row(8, title="Aparat ABC800X"), 100, 390),
        offer(row(7, title="Aparat ABC700X"), 950, 1900, {**pub, "name": "alt.ro"})]
    st = {"decl_pool": pool}
    n = sum(scanner.post_declared({}, st) for _ in range(8))
    text = " ".join(t for t, _ in out)
    assert n == 4 and "scule365" in out[1][0] and "ABC800X" not in text and "ABC700X" not in text     # fără acord social; doar 5% sub piață
    assert out[0][1]["image"] == "https://cdn/x.jpg" and "#publicitate" in out[0][0] and "50% sub" in out[0][0]
    monkeypatch.delenv("BRAVE_KEY")
    assert scanner.post_declared({}, {"decl_pool": [offer(row(1, title="Aparat ABC100X"), 500, 1000, pub)]}) == 0


def test_verificarea_web_are_limita_si_suporta_erori(tmp_path, monkeypatch):
    def boom(t):
        raise OSError
    setup(tmp_path, monkeypatch, boom)
    st = {}
    for i in range(6):
        assert scanner.market_check(st, "Televizor TCL 65C61KS", 2000, "x.ro")["v"] == "necunoscut"
    assert st["web_q"]["n"] == 3
    monkeypatch.setattr(scanner.mprice, "search", lambda k, t: {})
    st = {"web_q": {"d": scanner.today(), "n": scanner.WEB_CHECKS}}
    scanner.market_check(st, "Televizor TCL 65C61KS", 2000, "x.ro")
    assert st["web_q"]["n"] == scanner.WEB_CHECKS


def test_titlul_cartii_vine_din_a_doua_ancora_sau_din_poza():
    html = """<div><a href="/p/1/carte"><img alt="O vara italiana"></a><div><a href="/p/1/carte">O vara italiana</a><span>52.80 lei</span><span>15.00 lei</span></div></div>"""
    assert scanner.parse_shop(html, "https://www.librarie.net/", r"/p/\d+/")[0]["title"] == "O vara italiana"


def test_mesajul_e_variat_si_pune_intai_ce_te_intereseaza(tmp_path, monkeypatch):
    sent = setup(tmp_path, monkeypatch)
    T = ["Navigatie Android Duster 10 inch", "Navigatie Android Logan 9 inch", "Procesor server AMD EPYC 9654", "Bormasina 20V Ingco", "Drujba benzina 58cc",
         "Polizor unghiular 125mm", "Monitor Gaming LG 27GR93U-B", "Laptop Dell PV15250"]
    st = {"settings": {}, "decl_pool": [offer(row(i, title=t), 500, 1000, {**PROG, "name": f"m{i % 4}.ro"}) for i, t in enumerate(T)]}
    assert scanner.show_declared(st, per_shop=3, top=6, unsure=6) == 6
    m = re.sub(r"<[^>]+>", "", sent[0])
    assert m.count("Navigatie") == 1 and "Monitor" in m and "Laptop" in m and "EPYC" in m
    assert sum(w in m for w in ("Bormasina", "Drujba", "Polizor")) == 2 and m.index("Monitor") < m.index("Navigatie") < m.index("EPYC")


def test_revine_doar_daca_s_a_ieftinit_si_nu_se_pierde_la_eroare(tmp_path, monkeypatch):
    sent = setup(tmp_path, monkeypatch)
    names = ["Monitor LG A", "Laptop Dell B", "Bormasina C", "Televizor TCL D"]
    mk = lambda p: [offer(row(i, title=t), p, 2000) for i, t in enumerate(names)]
    st = {"settings": {}, "decl_pool": mk(1100)}
    monkeypatch.setattr(scanner, "send", lambda *a, **k: False)
    assert scanner.show_declared(st, per_shop=3, top=6, unsure=6) == 0 and not st["decl_seen"] and not st.get("decl_at")
    monkeypatch.setattr(scanner, "send", lambda s, t, *a, **k: sent.append(t) or True)
    assert scanner.show_declared(st, per_shop=9, top=6, unsure=6) == 4
    st["decl_at"], st["decl_pool"] = 0, mk(1090)
    assert scanner.show_declared(st, per_shop=9, top=6, unsure=6) == 0
    st["decl_pool"] = mk(999)
    assert scanner.show_declared(st, per_shop=9, top=6, unsure=6) == 4


def test_piesele_nu_trec_drept_produs_si_nu_umplu_lista(tmp_path, monkeypatch):
    setup(tmp_path, monkeypatch)
    assert scanner.kind_of("Etrier semihidraulic pentru trotinete electrice")[1] == 1 and scanner.kind_of("Trotineta electrica X")[1] == 2
    st = {"settings": {"pauza": True}, "decl_pool": [offer(row(i, title=f"Camera marsarier dedicata Opel {i}"), 150, 266) for i in range(30)] + [offer(row(99, title="Bormasina Y"), 150, 266)]}
    scanner.show_declared(st, per_shop=3, top=6, unsure=6)
    assert len(st["decl_pool"]) == 11
