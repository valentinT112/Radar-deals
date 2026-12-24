"""Prieteni invitați: cine intră, ce primesc, ce nu pot face."""
import pytest

import scanner
from radar import friends as fr
from tests.test_bot_pipeline import bot  # noqa: F401
from tests.test_topics import FULL, META


@pytest.fixture
def api(bot, monkeypatch):  # noqa: F811
    st, calls, box = bot[0], [], {"up": [], "dead": set(), "mid": 100}
    st["owner"] = "7"
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.setitem(scanner._TOPICS, "on", None)
    monkeypatch.setattr(scanner, "pret_text", lambda st, cfg, q: f"pret {q}")

    def tg(m, **d):
        calls.append((m, d))
        if m == "getUpdates":
            up, box["up"] = box["up"], []
            return {"ok": True, "result": up}
        if m == "getMe":
            return {"ok": True, "result": {"username": "radarbot", "has_topics_enabled": True}}
        box["mid"] += 1
        if m == "createForumTopic":
            return {"ok": True, "result": {"message_thread_id": box["mid"]}}
        if str(d.get("chat_id")) in box["dead"]:
            return {"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}
        return {"ok": True, "result": {"message_id": box["mid"]}}
    monkeypatch.setattr(scanner, "tg", tg)

    def say(who, text="", data="", name="Ion", msg=None, typ="private"):
        box["n"] = box.get("n", 0) + 1
        u = {"update_id": box["n"]}
        f = {"id": who, "first_name": name}
        u |= {"callback_query": {"id": "q", "from": f, "data": data, "message": msg or {"chat": {"id": who}}}} if data else {"message": {"chat": {"id": who, "type": typ}, "from": f, "text": text}}
        box["up"], n = [u], len(calls)
        scanner.process_updates(st, {"defaults": {}})
        return calls[n:]
    return st, calls, box, say


def texts(cs, chat):
    return [d["text"] for m, d in cs if m == "sendMessage" and str(d["chat_id"]) == str(chat)]


def invite(st, say):
    link = texts(say(7, "/invita"), 7)[-1]
    return link.split("?start=")[1].split("\n")[0]


def test_strainii_sunt_ignorati(api):
    st, _, _, say = api
    for t in ("/start", "/pret iphone", "/invita", "salut"):
        assert not texts(say(9, t), 9)
    assert "expirat" in texts(say(9, "/start inv_ghicit"), 9)[0] and not st.get("friends")


def test_linkul_merge_o_singura_data(api):
    st, _, _, say = api
    code = invite(st, say)
    c = say(9, f"/start {code}")
    assert "Bun venit, Ion" in texts(c, 9)[0] and "Ion a intrat" in texts(c, 7)[0] and set(st["friends"]) == {"9"}
    assert "expirat" in texts(say(10, f"/start {code}"), 10)[0] and "10" not in st["friends"]


def test_link_expirat_anulat_grup_si_limita(api):
    st, _, _, say = api
    old = invite(st, say)
    code = invite(st, say)
    assert "expirat" in texts(say(9, f"/start {old}"), 9)[0]
    assert not texts(say(-5, f"/start {code}", typ="group"), -5)
    st["invites"] = {k: v - 49 * 3600 for k, v in st["invites"].items()}
    assert "expirat" in texts(say(9, f"/start {code}"), 9)[0]
    st["friends"] = {str(i): {"name": "x", "since": 0, "topics": {}} for i in range(fr.MAX)}
    assert "limita" in texts(say(7, "/invita"), 7)[-1]


def test_prietenul_nu_schimba_nimic(api):
    st, _, _, say = api
    say(9, f"/start {invite(st, say)}")
    before = dict(st["settings"])
    for t in ("/prag 90", "/pauza", "/invita", "/scoate 1", "/sterge 1", "/dashboard", "/setari"):
        assert texts(say(9, t), 9) == [fr.ONLY_OWNER]
    assert st["settings"] == before
    assert texts(say(9, "/pret iphone 13"), 9)[-1] == "pret iphone 13"
    st["friends"]["9"]["price"]["n"] = fr.PRICE_PER_DAY
    assert "Mai poți mâine" in texts(say(9, "/pret iphone 13"), 9)[-1]
    fid = scanner._remember(st, META)
    assert not say(9, data=f"fb|f|{fid}")[1:]          # nu poate vota în locul tău


def test_alerta_ajunge_la_amandoi_si_o_ia_unul(api):
    st, calls, _, say = api
    say(9, f"/start {invite(st, say)}")
    n = len(calls)
    assert scanner.send_deal(st, FULL, META)
    a, b = [d for m, d in calls[n:] if m == "sendMessage"]
    assert (a["chat_id"], b["chat_id"]) == ("7", "9") and a["text"] == b["text"]
    assert a["message_thread_id"] == st["topics"]["masini"] and b["message_thread_id"] == st["friends"]["9"]["topics"]["masini"]
    ka, kb = a["reply_markup"]["inline_keyboard"], b["reply_markup"]["inline_keyboard"]
    assert len(ka) == 3 and len(kb) == 1 and ka[0] == kb[0] and kb[0][0]["text"] == "🙋 O iau eu"
    tk = kb[0][0]["callback_data"]
    c = say(9, data=tk)
    ed = {d["chat_id"]: d["reply_markup"]["inline_keyboard"] for m, d in c if m == "editMessageReplyMarkup"}
    assert "Se ocupă Ion" in ed["7"][0][0]["text"] and len(ed["7"]) == 3 and "Te ocupi tu" in ed["9"][0][0]["text"]
    assert "Ion se ocupă" in texts(c, 7)[0]
    c = say(7, data=tk, name="Vali")
    assert "deja Ion" in c[1][1]["text"] and not any(m == "editMessageReplyMarkup" for m, _ in c)
    assert "liberă" in texts(say(9, data=tk), 7)[0]
    assert not say(55, data=tk)[1:]                    # un străin nu poate apăsa


def test_nota_ta_pastreaza_butonul(api):
    st, calls, _, say = api
    say(9, f"/start {invite(st, say)}")
    scanner.send_deal(st, FULL, META)
    take = list(st["takes"].values())[-1]
    mid = take["msgs"][0][1]
    kb = [d for m, d in calls if m == "sendMessage" and "reply_markup" in d][-2]["reply_markup"]
    c = say(7, data=kb["inline_keyboard"][1][0]["callback_data"], msg={"chat": {"id": 7}, "message_id": mid, "reply_markup": kb})
    rows = [d for m, d in c if m == "editMessageReplyMarkup"][-1]["reply_markup"]["inline_keyboard"]
    assert rows[0][0]["text"] == "🙋 O iau eu" and "✓" in rows[1][0]["text"] and take["msgs"][0][2] == rows[1:]


def test_rezumatul_ramane_la_tine_si_blocarea_nu_repeta_alerta(api):
    st, calls, box, say = api
    say(9, f"/start {invite(st, say)}")
    n = len(calls)
    scanner.send(st, "⚠️ avertisment tehnic")
    assert not texts(calls[n:], 9)
    box["dead"].add("9")
    n = len(calls)
    assert scanner.send_deal(st, FULL, META) is True
    assert sum("Opel" in t for t in texts(calls[n:], 7)) == 1 and not st["friends"] and "oprit botul" in texts(calls[n:], 7)[-1]


def test_fara_prieteni_nimic_nu_se_schimba(api):
    st, calls, _, _ = api
    scanner.send_deal(st, FULL, META)
    assert len(calls[-1][1]["reply_markup"]["inline_keyboard"]) == 2 and not st.get("takes")


def test_iesire_si_scoatere(api):
    st, _, _, say = api
    say(9, f"/start {invite(st, say)}")
    assert "1. Ion" in texts(say(7, "/prieteni"), 7)[-1]
    assert "nu mai primește" in texts(say(7, "/scoate 1"), 7)[-1] and not st["friends"]
    say(9, f"/start {invite(st, say)}")
    c = say(9, "/iesi")
    assert not st["friends"] and "a ieșit" in texts(c, 7)[0]
