"""Categorii în chatul privat și alerte scurte."""
import pytest

import scanner
from radar import topics as t
from tests.test_bot_pipeline import bot  # noqa: F401

FULL = """🟡 DE VERIFICAT – estimare nesigură (6 mașini comparabile, încredere 0.46). Verifică prețurile înainte să suni.

👀 De verificat · scor 73/100
Opel Astra 1.4 <Turbo> & co
🏪 Autovit · Mașini Opel Astra
💰 Preț: 24.500 lei
🎯 Revânzare prudentă: 32.000 lei (mediană 37.995 · sus 39.000)
📈 Profit net ~5.126 lei · ROI 20% · max. de plătit 26.100 lei
🚗 Mașina: 2017 · benzină · 150 CP
📍 Pitesti
⚠️ Din descriere: „zgariata pe bara”
https://www.autovit.ro/a-ID1.html
🔗 Mașini la fel:
• 37.000 lei – https://www.autovit.ro/b.html"""
META = {"n": "Mașini Opel Astra", "t": "Opel Astra 1.4 <Turbo> & co", "u": "https://www.autovit.ro/a-ID1.html", "v": "verificat", "p": 24500, "l": "x", "a": 1}


@pytest.mark.parametrize("s,ti,k", [("Mașini Opel Astra", "Opel", "masini"), ("OLX VW Golf", "Golf", "masini"), ("Moto Linhai", "Atv Linhai", "moto"), ("De reparat", "iPhone 13 spart", "reparat"),
                                    ("Țintă iPhone 13", "Iphone 13 !", "telefoane"), ("macbook", "Macbook M1 Pro", "it"), ("playstation 5", "PS5 Miles Morales 1TB SSD", "console"), ("stihl ms", "Stihl ms 361", "scule"),
                                    ("Categorie Trotinete electrice", "Vand kukirin g2 max", "bici"), ("Categorie Electrocasnice", "Delonghi magnifica s", "casa"), ("Magazine", "Laptop", "magazine"), ("bicicleta cube", "Cube Reaction Pro", "bici")])
def test_categoria(s, ti, k):
    assert t.of(s, ti) == k


def test_alerta_scurta():
    c = t.card(FULL, META)
    top, rest = c.split("<blockquote expandable>")
    assert "<b>Opel Astra 1.4 &lt;Turbo&gt; &amp; co</b>" in top and "24.500 lei" in top and "~37.995" in top and "~5.126" in top and "26.100" in top and "zgariata" in top and "Pitesti" in top
    assert top.count("\n") <= 8 and "Revânzare prudentă" in rest and "b.html" in rest and c.endswith("</blockquote>")
    assert t.card("altceva", META) == "" and len(t.card(FULL + "\n• x" * 3000, META)) < 4096


@pytest.fixture
def api(bot, monkeypatch):  # noqa: F811
    st, calls = bot[0], []
    st["owner"] = "7"
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.setitem(scanner._TOPICS, "on", None)
    st_ = {"on": True, "n": 0, "dead": set()}

    def tg(m, **d):
        calls.append((m, d))
        if m == "getMe":
            return {"ok": True, "result": {"has_topics_enabled": st_["on"]}}
        if m == "createForumTopic":
            st_["n"] += 1
            return {"ok": True, "result": {"message_thread_id": st_["n"]}}
        if d.get("message_thread_id") in st_["dead"]:
            return {"ok": False, "description": "Bad Request: message thread not found"}
        return {"ok": True, "result": {}}
    monkeypatch.setattr(scanner, "tg", tg)
    return st, calls, st_


def test_alerta_merge_in_subiectul_ei(api):
    st, calls, s = api
    assert scanner.send_deal(st, FULL, META)
    m = calls[-1][1]
    assert m["message_thread_id"] == st["topics"]["masini"] and m["parse_mode"] == "HTML" and m["link_preview_options"]["url"] == META["u"] and "inline_keyboard" in m["reply_markup"]
    s["dead"].add(m["message_thread_id"])                       # subiect șters din telefon: îl refacem
    assert scanner.send_deal(st, FULL, META) and calls[-1][1]["message_thread_id"] == 2 == st["topics"]["masini"]


def test_fara_subiecte_merge_ca_inainte(api):
    st, calls, s = api
    s["on"] = False
    assert scanner.send(st, "salut") and "message_thread_id" not in calls[-1][1] and not st.get("topics")
    scanner.welcome_topics(st)
    assert not st.get("topics_intro")


def test_bun_venit_o_singura_data(api):
    st, calls, _ = api
    scanner.welcome_topics(st), scanner.welcome_topics(st)
    assert len(st["topics"]) == len(t.TOPICS) and sum(m == "sendMessage" for m, _ in calls) == 1


def test_noaptea_fara_sunet(api, monkeypatch):
    st, calls, _ = api
    monkeypatch.setattr(scanner, "ro_hour", lambda: 3)
    scanner.send(st, "x")
    assert calls[-1][1]["disable_notification"] is True
