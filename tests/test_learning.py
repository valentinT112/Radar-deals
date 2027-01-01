"""Botul propune, tu hotărăști: niciun prag nu se schimbă fără ✅. Plus comenzile pentru bani."""
import time

import pytest

import scanner
from radar import learning
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

NOW = 1_798_761_600


def press(st, data):
    scanner.handle_proposal(st, {"id": "1", "data": data, "message": {"chat": {"id": 42}, "message_id": 7}})


def vote(st, n, name="Scule Bosch", code="f"):
    for i in range(n):
        kb = scanner.deal_buttons(st, {"n": name, "l": f"olx.ro:v{i}", "a": None, "t": "x", "p": 1, "u": f"https://u{i}", "r": 1, "pr": 1})
        fid = kb["inline_keyboard"][0][0]["callback_data"].split("|")[2]
        scanner.handle_feedback(st, {"id": "1", "data": f"fb|{code}|{fid}", "message": {"chat": {"id": 42}, "message_id": 7}})


def test_votes_only_propose(bot):
    st, page, sent = bot
    vote(st, 3)
    assert not st["settings"].get("pct_adj")                              # nimic schimbat
    p = [d for m, d in sent if m == "sendMessage" and "Propunere" in d.get("text", "")]
    assert len(p) == 1 and "3 alerte false" in p[0]["text"]
    pid = learning.pending(scanner.DBX)[0]["id"]
    press(st, f"pr|1|{pid}")
    assert st["settings"]["pct_adj"] == {"Scule Bosch": 5}
    press(st, f"pr|1|{pid}")                                              # a doua apăsare nu mai adaugă nimic
    assert st["settings"]["pct_adj"] == {"Scule Bosch": 5}


def test_refused_proposal_changes_nothing_and_rests_two_weeks(bot):
    st, page, sent = bot
    vote(st, 3)
    press(st, f"pr|0|{learning.pending(scanner.DBX)[0]['id']}")
    assert not st["settings"].get("pct_adj")
    votes = {"up": 0, "down": 5}
    assert learning.from_votes(scanner.DBX, st["settings"], "Scule Bosch", votes) is None
    scanner.DBX.c.execute("UPDATE decizii SET decided=decided-?", (15 * 86400,))
    assert learning.from_votes(scanner.DBX, st["settings"], "Scule Bosch", votes)


def test_approved_change_can_be_undone(bot):
    st, page, sent = bot
    vote(st, 3)
    pid = learning.pending(scanner.DBX)[0]["id"]
    press(st, f"pr|1|{pid}")
    assert "Am revenit" in scanner.handle_command(st, CFG, f"/decizii anuleaza {pid}")
    assert st["settings"]["pct_adj"] == {"Scule Bosch": 0}
    assert "↩️" in scanner.handle_command(st, CFG, "/decizii")


def sale(db, est, got):
    db.add_sale(db.add_purchase(None, "x", 100, est_resale=est, est_profit=10), got)


def test_real_sales_correct_the_discount(bot):
    st, page, sent = bot
    db = scanner.DBX
    for got in (900, 880, 900, 910):
        sale(db, 1000, got)
    assert learning.from_sales(db, {}, 0.10) is None                      # patru vânzări nu ajung
    sale(db, 1000, 900)
    pid = learning.from_sales(db, {}, 0.10)
    r = learning.get(db, pid)
    assert r["new"] == "0.19" and "10% mai puțin" in r["text"]            # 1 − 0,90 × 0,90
    press(st, f"pr|1|{pid}")
    assert scanner.eff_cfg(CFG, st)["profit"]["reducere_preturi_cerute"] == 0.19


def test_good_estimates_need_no_change(bot):
    db = scanner.DBX
    for got in (1000, 1020, 990, 1010, 1000):
        sale(db, 1000, got)
    assert learning.from_sales(db, {}, 0.10) is None


def test_flexible_return_is_off_until_approved(bot):
    from radar import deals
    from tests.test_price_intel import study
    st, page, sent = bot
    an = study("iPhone 17 Pro 256GB", 3400, [("iPhone 17 Pro 256GB", 4900 + 10 * i) for i in range(12)])
    assert 15 <= an.profit.roi < 25 and an.profit.profit_net > 250
    assert deals.grade(an, page=True).grade == "REJECT" and not learning.flexible_roi(an, None)
    rule = learning.FLEX
    assert learning.flexible_roi(an, rule)
    scanner.ranalyze.relax(an, rule)
    d = deals.grade(an, page=True, flex=True)
    assert d.grade == "B" and an.prices["cumparare"] > 3400 and any("câștig mare în lei" in w for w in d.why)


def test_daily_step_proposes_at_most_once(bot, monkeypatch):
    st, page, sent = bot
    calls = []
    monkeypatch.setattr(learning, "from_sales", lambda *a: calls.append(1) or None)
    monkeypatch.setattr(learning, "from_rejections", lambda *a, **k: None)
    scanner.learn_step(st, CFG)
    scanner.learn_step(st, CFG)
    assert calls == [1]


def test_unknown_or_repeated_button_is_harmless(bot):
    st, page, sent = bot
    press(st, "pr|1|999")
    press(st, "pr|1|abc")
    assert any(m == "answerCallbackQuery" and "hotărâtă" in d["text"] for m, d in sent)


# ---------- comenzile pentru bani ----------
def test_money_commands_end_to_end(bot):
    st, page, sent = bot
    cmd = lambda t: scanner.handle_command(st, CFG, t)
    assert "#1" in cmd("/cumparat 1000 iPhone 13 128GB")
    assert "50 lei pentru drum" in cmd("/cost 1 50 drum") and "Costuri în total: 80" in cmd("/cost 1 30 husă")
    assert "120 lei" in cmd("/vandut 1 1200 0")                            # 1200 − 1000 − 80
    assert "profit net +120 lei" in cmd("/vandut 1 1200") and "120 lei" in cmd("/profit")
    cmd("/cumparat 500 PS4")
    cap = cmd("/capital 5000")
    assert "Liberi acum: 4.620 lei" in cap and "1 produse, 500 lei" in cap and "net realizat 120 lei" in cap
    assert "pierdere, 500 lei" in cmd("/pierdut 2") and "Liberi acum: 4.620 lei" in cmd("/capital")
    assert scanner.DBX.stats()["vandute"] >= 1
    assert "Nu ai nimic în stoc" in cmd("/stoc")
    assert "Scrie așa" in cmd("/cost") and "Scrie așa" in cmd("/pierdut 9") and "Scrie așa" in cmd("/capital abc")


def test_old_journal_still_works(bot):
    st, page, sent = bot
    st["jurnal"] = [{"ce": "vechi", "cumparat": 100, "t_cumparat": time.time() - 86400, "pid": None}, {"ce": "vechi vândut", "cumparat": 100, "t_cumparat": time.time() - 86400, "vandut": 150, "t_vandut": time.time(), "pid": None}]
    assert "50 lei" in scanner.handle_command(st, CFG, "/profit") and "100 lei" in scanner.handle_command(st, CFG, "/stoc")


def test_simulation_needs_history_and_is_labelled(bot):
    st, page, sent = bot
    assert "prea puține oferte" in scanner.handle_command(st, CFG, "/simulare")
    for i in range(30):
        scanner.DBX.c.execute("INSERT INTO deal_analyses(listing_id, ts, search, price, conservative, profit_net, roi, grade, passed, alerted) VALUES(?,?,?,?,?,?,?,?,1,1)", (f"l{i}", int(time.time()) - i * 20000, "Categorie Telefoane", 800, 1100, 250, 30, "B"))
    t = scanner.handle_command(st, CFG, "/simulare 5000")
    assert "nu promisiune" in t and "Cu 5.000 lei" in t and "10 / 15 / 20% mai jos" in t


def test_a_threshold_set_on_the_old_score_is_kept_but_not_applied(bot):
    """Scorul s-a schimbat (versiunea 2): un „scor minim 85” pus pe cel vechi ar fi oprit tot."""
    st, page, sent = bot
    cfg = {**CFG, "scor": {"versiune": 2, "praguri": {"scor_min": 55}}}
    st["settings"]["praguri"] = {"scor_min": 85, "roi_min": 30}
    th = lambda: scanner.eff_cfg(cfg, st)["scor"]["praguri"]
    assert th()["scor_min"] == 55 and th()["roi_min"] == 30 and st["settings"]["praguri"]["scor_min"] == 85
    assert "scorul vechi" in scanner.handle_command(st, cfg, "/setari")
    scanner.handle_command(st, cfg, "/setari scor 65")
    assert th()["scor_min"] == 65 and "scorul vechi" not in scanner.handle_command(st, cfg, "/setari")


def test_new_columns_do_not_break_the_previous_version(tmp_path):
    """Întoarcerea la versiunea dinainte trebuie să meargă: ea scrie în `sales` fără să spună coloanele."""
    from radar.db import DB
    d = DB(tmp_path / "x.db")
    pid = d.add_purchase(None, "x", 100)
    d.c.execute("INSERT INTO sales VALUES(?,?,?)", (pid, 150, 1))
    assert d.stats()["profit_realizat"] == 50
    pid = d.add_purchase(None, "y", 100)
    d.add_cost(pid, 10)
    d.add_sale(pid, 200, fees=20)
    assert d.stats()["profit_realizat"] == 50 + 70


# ---------- randament flexibil, aprobat la 1 ianuarie 2027 ----------
def real_config():
    from pathlib import Path

    import yaml
    return yaml.safe_load((Path(scanner.__file__).parent / "config.yaml").read_text(encoding="utf-8"))


def judged(cfg, st, price, n=12):
    """Clasa și nivelul unui telefon, cu setările adevărate ale botului."""
    from radar.models import normalize
    from tests.test_price_intel import study
    ad = {"url": "https://www.olx.ro/d/oferta/tinta-IDtt1.html", "title": "iPhone 17 Pro 256GB", "price": price, "location": "", "state": "folosit", "read": True}
    an, ec = study(ad["title"], price, [(ad["title"], 4900 + 10 * i) for i in range(n)]), scanner.eff_cfg(cfg, st)
    d = scanner.grade_deal(an, normalize(ad, "t"), ad, ec)
    return d, scanner.tier_of(an, ec), an


def test_flexible_return_is_on_and_stays_within_its_limits(bot):
    st, page, sent = bot
    cfg = real_config()
    assert scanner.eff_cfg(cfg, st)["reguli"]["roi_flexibil"] == learning.FLEX                 # exact ce a fost aprobat
    d, tier, an = judged(cfg, st, 3400)
    assert 15 <= an.profit.roi < 25 and an.profit.profit_net >= 250 and d.grade == "B" and tier == "" and any("câștig mare în lei, la randament de" in w for w in d.why)
    assert an.prices["cumparare"] >= 3400                                                      # „max. de plătit” ține cont de regulă
    d, tier, an = judged(cfg, st, 3750)
    assert an.profit.roi < 15 and d.grade == "REJECT" and tier is None                         # sub 15% nu pleacă nici acum
    assert judged(cfg, st, 3400, n=6)[0].grade == "REJECT"                                     # cu mai puțin de 8 anunțuri la fel, nici atât


def test_flexible_return_is_stopped_with_one_command(bot):
    st, page, sent = bot
    cfg, cmd = real_config(), lambda t: scanner.handle_command(st, real_config(), t)
    assert "Randament flexibil: pornit, de la 15% la un profit de cel puțin 250 lei" in cmd("/setari")
    assert "oprit" in cmd("/setari flexibil nu") and "Randament flexibil: oprit" in cmd("/setari")
    d, tier, _ = judged(cfg, st, 3400)
    assert d.grade == "REJECT" and tier is None
    assert "pornit" in cmd("/setari flexibil da") and judged(cfg, st, 3400)[0].grade == "B"
    assert "Scrie: /setari flexibil da" in cmd("/setari flexibil") and "Scrie: /setari flexibil da" in cmd("/setari flexibil poate")


def test_a_rule_already_decided_is_not_proposed_again(bot):
    st, page, sent = bot
    db, now = scanner.DBX, int(time.time())
    for i in range(12):
        db.c.execute("""INSERT INTO deal_analyses(listing_id, ts, price, n_comparables, confidence, profit_net, roi, passed, reasons, grade) VALUES(?,?,?,?,?,?,?,0,'["ROI sub 25%"]','REJECT')""", (f"o:{i}", now - 3600, 3000, 12, 0.8, 500, 18))
    assert learning.from_rejections(db, {}, on=True) is None and learning.from_rejections(db, {"reguli": {"roi_flexibil": False}}) is None
    assert learning.from_rejections(db, {})                                                    # fără nicio hotărâre, propunerea pleacă


def test_manual_check_follows_the_same_rule(bot, monkeypatch):
    st, page, sent = bot
    comps = [{"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": "iPhone 17 Pro 256GB", "price": 4900 + 10 * i, "location": "", "state": "folosit"} for i in range(12)]
    monkeypatch.setattr(scanner, "olx_comparables", lambda cfg, q, *a, **k: (comps, "https://www.olx.ro/q"))
    assert "✅ Trece: randament de" in scanner.handle_command(st, real_config(), "/import 3400 iPhone 17 Pro 256GB")
    scanner.handle_command(st, real_config(), "/setari flexibil nu")
    assert "❌ Nu trece: ROI sub" in scanner.handle_command(st, real_config(), "/import 3400 iPhone 17 Pro 256GB")
