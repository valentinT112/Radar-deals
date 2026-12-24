"""Citirea newsletterelor. HTML-ul e inventat pentru teste: integrarea reală se verifică abia după conectarea căsuței."""
from email.message import EmailMessage

import scanner
from radar import newsletter as n
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

HTML = """<style>.a{x:1}</style><h1>Reducerile saptamanii</h1><p>Foloseste codul <b>IARNA20</b> la comenzi peste 200 lei</p>
<table><tr><td><a>Masina de gaurit Makita DHP486</a></td><td><s>1.299,00 lei</s></td><td>899,00 lei</td><td>Vezi oferta</td></tr>
<tr><td><a>Set surubelnite 12 piese</a></td><td>99 lei</td></tr>
<tr><td><a>Aspirator Karcher WD6 Premium</a></td><td>1.000 Lei 950 Lei</td></tr></table><p>Livrare gratuita peste 300 lei</p>"""


def mail(html=HTML, bulk=True):
    m = EmailMessage()
    m["From"], m["Subject"] = "Magazin Scule <news@magazin.ro>", "Reduceri"
    if bulk:
        m["List-Unsubscribe"] = "<https://magazin.ro/u>"
    m.set_content("text")
    m.add_alternative(html, subtype="html")
    return m.as_bytes()


def test_reduceri_si_coduri():
    x = n.parse(mail())
    assert [(p["name"], p["old"], p["new"], p["pct"]) for p in x["products"]] == [("Masina de gaurit Makita DHP486", 1299.0, 899.0, 31)]
    assert x["codes"] == ["IARNA20"] and x["shop"] == "Magazin Scule"


def test_corespondenta_personala_nu_se_citeste():
    assert n.parse(mail(bulk=False)) is None


class Box:
    ro = None

    def __init__(self, *a, **k): pass
    def login(self, u, p): pass
    def select(self, b, readonly=False): Box.ro = readonly
    def uid(self, cmd, *a): return ("OK", [b"5 6"]) if cmd == "search" else ("OK", [(b"x", mail())])
    def logout(self): pass


def test_casuta_doar_pentru_citire():
    out, top = n.fetch("a", "b", 4, imap=Box)
    assert len(out) == 2 and top == 6 and Box.ro is True
    assert n.fetch("a", "b", 6, imap=Box) == ([], 6)


def test_mesajul_din_bot(bot, monkeypatch):  # noqa: F811
    st, sent = bot[0], []
    monkeypatch.setattr(scanner, "send", lambda s, t, *a, **k: sent.append(t))
    monkeypatch.setenv("MAIL_USER", "x@y"), monkeypatch.setenv("MAIL_PASS", "abcd efgh")
    monkeypatch.setattr(n, "fetch", lambda u, p, uid: ([n.parse(mail())], uid + 1))
    scanner.scan_newsletters(CFG, st)
    assert "Makita DHP486: 899 lei (era 1.299, −31%)" in sent[1] and "IARNA20" in sent[1]
    assert scanner.scan_newsletters(CFG, st) == 0 and len(sent) == 2


def test_fara_secrete_nu_face_nimic(bot, monkeypatch):  # noqa: F811
    monkeypatch.delenv("MAIL_USER", raising=False)
    assert scanner.scan_newsletters(CFG, bot[0]) == 0
