"""Radar 2.0, fluxul unei oferte: trimisă imediat, recalculată cu prețul și descrierea de acum, păstrată dacă nu a încăput."""
import json
import time
from collections import Counter

import pytest

import scanner
from radar import catalog, survey
from radar.models import normalize
from tests.test_bot_pipeline import CFG, alerts, bot, market  # noqa: F401

URL = "https://www.olx.ro/d/oferta/ieftin-IDch1.html"
TITLE = "Bormasina Bosch GSR 18V-55 cu 2 acumulatori"


def cheap(price=500, url=URL, title=TITLE, **kw):
    return {"url": url, "title": title, "price": price, "location": "Pitesti", "promoted": False, "year": "", "km": "", "read": True, **kw}


@pytest.fixture
def page(monkeypatch):
    """Pagina anunțului, așa cum o dă OLX în JSON-LD."""
    now = {"status": 200, "price": 500, "desc": "Bormașină folosită puțin, merge perfect, cu 2 acumulatori.", "name": TITLE, "cur": "RON"}

    class R:
        def __init__(self, url):
            self.status_code, self.url = now["status"], url
            self.text = '<script type="application/ld+json">' + json.dumps({"@type": "Product", "name": now["name"], "description": now["desc"], "offers": {"price": now["price"], "priceCurrency": now["cur"]}}) + "</script>"
    monkeypatch.setattr(scanner.requests, "get", lambda url, **k: R(url))
    return now


def scan(st, page_ads, ads, cfg=CFG):
    scanner.scan_once(cfg, st)
    page_ads["ads"] = market(ads)
    scanner.scan_once(cfg, st)


def test_best_deals_leave_before_the_scan_ends(bot, page, monkeypatch):
    st, ads, sent = bot
    order = []
    monkeypatch.setattr(scanner, "tg", lambda m, **d: order.append("trimis") or {"ok": True, "result": []} if m == "sendMessage" and "reply_markup" in d else {"ok": True, "result": []})
    monkeypatch.setattr(scanner, "wide_cars", lambda c, s: order.append("mașini") or [])
    scan(st, ads, [cheap()])
    assert order == ["mașini", "trimis", "mașini"]                        # a doua scanare trimite înainte să treacă la mașini


def test_alert_shows_the_eleven_required_things(bot, page):
    st, ads, sent = bot
    scan(st, ads, [cheap()])
    t = alerts(sent)[0]["text"]
    for part in ("Excelentă", "clasa <b>A</b>", "scor", TITLE, "<b>500 lei</b>", "revinzi cu", "Îți rămân", "ROI", "încredere", "OLX", "✅ De ce", "⚠️ Riscuri", "sub prețul cerut", "ieși în pierdere", "Scor: profit net"):
        assert part in t, part
    assert len(t) < 4096


def test_price_raised_meanwhile_is_recalculated(bot, page):
    st, ads, sent = bot
    page["price"] = 550
    scan(st, ads, [cheap()])
    t = alerts(sent)[0]["text"]
    assert "<b>550 lei</b>" in t and "500 lei" not in t
    row = scanner.DBX.c.execute("SELECT price, grade, score2, fp FROM deal_analyses WHERE alerted=1").fetchone()
    assert row["price"] == 550 and row["grade"] in "AB" and row["score2"] > 55 and row["fp"].startswith("bosch")


def test_deal_that_stops_being_profitable_is_not_sent(bot, page):
    st, ads, sent = bot
    page["price"] = 570
    scan(st, ads, [cheap(price=500)], {**CFG, "scor": {"praguri": {"scor_min": 50, "incredere_min": 0.5, "roi_min": 40}}})
    assert not alerts(sent)


def test_unreadable_ad_is_never_sure(bot, page):
    st, ads, sent = bot
    page["status"] = 503
    scan(st, ads, [cheap()])
    a = alerts(sent)
    assert len(a) == 1 and a[0]["text"].startswith("🟡 De verificat") and "nu am putut citi anunțul" in a[0]["text"]


def test_doubts_in_the_description_lower_the_class(bot, page):
    st, ads, sent = bot
    page["desc"] = "Merge bine, dar are mandrina lovită și necesită curățare. Cu 2 acumulatori."
    scan(st, ads, [cheap()])
    assert alerts(sent)[0]["text"].startswith("🟡 De verificat") and "Din descriere" in alerts(sent)[0]["text"]


def test_good_deal_over_the_limit_waits_for_the_next_scan(bot, page):
    st, ads, sent = bot
    st["settings"]["max_pe_ora"] = 1
    scanner.scan_once(CFG, st)
    st["alert_times"] = [time.time()]                                    # limita pe oră e deja atinsă
    ads["ads"] = market([cheap()])
    scanner.scan_once(CFG, st)
    assert not alerts(sent) and len(st["backlog"]) == 1
    st["alert_times"] = []
    scanner.scan_once(CFG, st)
    assert len(alerts(sent)) == 1 and st["backlog"] == []


def test_backlog_expires(bot, page):
    st, ads, sent = bot
    scanner.scan_once(CFG, st)
    st["alert_times"] = [time.time()] * 50
    ads["ads"] = market([cheap()])
    scanner.scan_once(CFG, st)
    st["backlog"][0][4] -= 7 * 3600
    st["alert_times"] = []
    scanner.scan_once(CFG, st)
    assert not alerts(sent) and st["backlog"] == []


def test_same_ad_is_never_sent_twice_in_a_scan(bot, page):
    st, ads, sent = bot
    item = (1.0, "x", "🟢 Bună · clasa B · scor 70/100\n" + TITLE, {"n": "x", "l": "olx.ro:ch1", "a": None, "t": TITLE, "p": 500, "u": URL, "v": "", "g": "B", "s": 70})
    ctx = {"per": {}, "sent": 0, "near": {}, "dropped": Counter(), "keys": set()}
    st["near"] = {}
    scanner.dispatch(st, CFG, [item], ctx)
    scanner.dispatch(st, CFG, [item], ctx, final=True)
    assert ctx["sent"] == 1


def test_top_receives_deals_from_every_source(bot, page):
    st, ads, sent = bot
    scan(st, ads, [cheap()])
    assert any(c["url"] == URL and c["profit"] > 0 for c in st.get("top", []))


# ---------- categoriile ----------
def test_dedicated_searches_go_first_to_what_looks_cheap(bot, page, monkeypatch):
    st, ads, sent = bot
    cfg = {**CFG, "defaults": {**CFG["defaults"], "cautare_larga": True}}
    now = int(time.time())
    for i, (t, p) in enumerate([("iPhone 15 Pro 256GB", 2400), ("iPhone 15 Pro 128GB", 2300), ("iPhone 15 Pro Max 256GB", 2700), ("iPhone 15 128GB", 2000)]):      # câte unul din fiecare: nu ajung ca dovezi
        scanner.DBX.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/o-IDo{i}.html", "title": t, "price": p, "location": "", "state": "folosit"}, "t"), now=now)
    new = [cheap(2350, "https://www.olx.ro/d/oferta/n-IDn1.html", "iPhone 15 Pro 512GB"), cheap(1200, "https://www.olx.ro/d/oferta/n-IDn2.html", "iPhone 15 Plus 256GB")]
    monkeypatch.setattr(scanner, "new_pages", lambda st, name, *a, **k: new if name == "Categorie Telefoane" else [])
    asked = []
    monkeypatch.setattr(scanner, "model_comparables", lambda cfg, q, budget: asked.append(q) or budget.update(left=budget["left"] - 1) or [])
    scanner.wide_products(cfg, st, {"left": 1})
    assert asked == ["iphone 15 plus"]


def test_known_empty_query_products_are_judged(bot):
    for title in ("PlayStation 5 1TB", "Dyson Airwrap nou"):
        me = scanner.rident.identify(title)
        assert me.query and catalog.keys(me)


# ---------- catalogul zilnic și viteza de vânzare ----------
def test_catalog_runs_once_a_day_and_survey_every_scan(bot, monkeypatch):
    st, ads, sent = bot
    now = int(time.time())
    for k in range(6):
        scanner.DBX.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/s-IDs{k}.html", "title": "iPhone 14 128GB", "price": 1500, "location": "", "state": "folosit"}, "t"), now=now - 2 * 86400)
    asked = []
    monkeypatch.setattr(scanner, "listing_state", lambda u: asked.append(u) or (0 if u.endswith("s0.html") else None if u.endswith("s1.html") else 1))
    runs = []
    real = catalog.update
    monkeypatch.setattr(catalog, "update", lambda db, *a, **k: runs.append(1) or real(db, *a, **k))
    assert scanner.product_step(st) == 5 and len(asked) == 6              # una nu s-a putut verifica, deci nu se notează
    assert scanner.product_step(st) == 0 and runs == [1]
    assert survey.gone_prices(scanner.DBX, "apple 14 128gb") == [1500]


# ---------- vârsta anunțului ----------
def test_alert_says_how_old_the_ad_is(bot, page):
    import datetime
    st, ads, sent = bot
    born = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=25)).isoformat()
    scan(st, ads, [cheap(born=born, acc_days=900)])
    assert "⏱ acum 25 de minute" in alerts(sent)[0]["text"] and st["lat"][-1][1] in (25, 26)


@pytest.mark.parametrize("minutes,text", [(0, "chiar acum"), (1, "acum un minut"), (5, "acum 5 minute"), (25, "acum 25 de minute"), (60, "acum o oră"), (180, "acum 3 ore"), (1440, "acum o zi"), (2880, "acum 2 zile"), (None, "")])
def test_age_in_plain_romanian(minutes, text):
    from radar.models import ago
    assert ago(minutes) == text


def test_age_reads_time_zones():
    from radar.models import minutes_since
    assert minutes_since("2027-01-01T02:30:00+02:00", now=1798765200 + 600) == 40     # 00:30 UTC față de 01:10 UTC
    assert minutes_since("") is None and minutes_since("ieri") is None


# ---------- trecerea rapidă dintre scanări ----------
def item(g, lid, v=""):
    return (1, "Categorie X", "text", {"l": lid, "t": "iPhone " + lid, "p": 1000, "u": f"https://x/{lid}", "g": g, "v": v, "a": None, "n": "Categorie X"})


def test_quick_pass_sends_the_best_now_and_keeps_the_rest(bot, monkeypatch):
    st, page, sent = bot
    seen = {}

    def wide(cfg, st_, dedicated, flush):
        seen.update(pages=cfg["defaults"]["pagini_categorie"], left=dedicated["left"])
        return flush([item("A", "1"), item("C", "2", "verificat")])
    out = []
    monkeypatch.setattr(scanner, "wide_products", wide)
    monkeypatch.setattr(scanner, "check_before_send", lambda m: (True, ""))
    monkeypatch.setattr(scanner, "final_deal", lambda st_, c, m, t, e: (True, e, t, m))
    monkeypatch.setattr(scanner, "send_deal", lambda st_, t, m: out.append(m["l"]))
    cfg = {**CFG, "defaults": {**CFG["defaults"], "pagini_categorie": 3}}
    assert scanner.quick_pass(cfg, st) == 1 and out == ["1"] and seen == {"pages": 1, "left": 3}
    assert [x[3]["l"] for x in st["unsent"]] == ["2"] and len(st["unsent"][0]) == 5          # forma pe care o citește scanarea întreagă
    st["settings"]["pauza"] = True
    assert scanner.quick_pass(cfg, st) == 0
    st["settings"]["pauza"] = False
    assert scanner.quick_pass({**cfg, "defaults": {**cfg["defaults"], "trecere_rapida": False}}, st) == 0


@pytest.mark.parametrize("on", [True, False])
def test_big_gain_at_small_return_goes_all_the_way(bot, page, on):
    """Regula de randament flexibil, de la pagina OLX până la mesaj: câștig peste 250 lei, randament sub 25%."""
    st, ads, sent = bot
    cfg = {**CFG, "reguli": {"roi_flexibil": {"roi": 15, "profit": 250, "sigure": 8, "incredere": 0.6}} if on else {}}
    rows = [{**x, "price": x["price"] * 3} for x in market()]
    ads["ads"] = rows
    scanner.scan_once(cfg, st)
    page["price"] = 1980
    ads["ads"] = rows + [cheap(price=1980)]
    scanner.scan_once(cfg, st)
    got = alerts(sent)
    assert len(got) == (1 if on else 0)
    if on:
        t, r = got[0]["text"], scanner.DBX.c.execute("SELECT grade, roi, profit_net FROM deal_analyses WHERE alerted=1").fetchone()
        assert "clasa <b>B</b>" in t and "câștig mare în lei, la randament de" in t and r["grade"] == "B" and 15 <= r["roi"] < 25 and r["profit_net"] >= 250


def test_age_of_an_ad_taken_again_from_memory(bot):
    """La un anunț reluat din memorie nu mai știm data publicării; vechimea se ia de când l-am văzut prima dată sau de la ultima schimbare de preț."""
    db, now = scanner.DBX, int(time.time())
    ad = cheap(url="https://www.olx.ro/d/oferta/vechi-IDvv1.html")
    lst = normalize(ad, "t")
    assert scanner.price_age(lst, ad)["age"] is None                       # nevăzut: nu inventăm o vechime
    db.upsert_listing(lst)
    db.c.execute("UPDATE listings SET first_seen=? WHERE id=?", (now - 6 * 86400, lst.id))
    assert 5.9 < scanner.price_age(lst, ad)["age"] < 6.1 and scanner.price_age(lst, ad)["held"]
    db.c.execute("DELETE FROM listing_snapshots WHERE listing_id=?", (lst.id,))
    for ts, p in ((now - 6 * 86400, 900), (now - 86400, 500)):
        db.c.execute("INSERT INTO listing_snapshots(listing_id, ts, price) VALUES(?,?,?)", (lst.id, ts, p))
    assert 0.9 < scanner.price_age(lst, ad)["age"] < 1.1                   # preț scăzut ieri: e o ofertă proaspătă


def test_the_exchange_rate_is_not_a_price_change(bot):
    """Motocicletă de 1.700 €, pusă acum 124 de zile: cursul a mutat prețul de la 9.095 la 9.097 lei, iar anunțul trecea drept proaspăt."""
    db, now = scanner.DBX, int(time.time())
    lst = normalize(cheap(url="https://www.olx.ro/d/oferta/curs-IDvv3.html", price=9097), "t")
    db.upsert_listing(lst)
    db.c.execute("DELETE FROM listing_snapshots WHERE listing_id=?", (lst.id,))
    for days, p in ((9, 10900), (6, 9080), (2, 9095), (0, 9097)):
        db.c.execute("INSERT INTO listing_snapshots(listing_id, ts, price) VALUES(?,?,?)", (lst.id, now - days * 86400, p))
    born = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(now - 124 * 86400))
    assert 5.9 < scanner.price_age(lst, {"born": born})["age"] < 6.1 and scanner.price_age(lst, {"born": born})["held"]      # ultima ieftinire adevărată, acum șase zile
    db.c.execute("INSERT INTO listing_snapshots(listing_id, ts, price) VALUES(?,?,?)", (lst.id, now, 9900))
    up = scanner.price_age(lst, {"born": born})
    assert 5.9 < up["age"] < 6.1 and not up["held"]                                        # s-a scumpit acum: tot de șase zile nu se vinde, nici mai ieftin


def test_an_old_ad_seen_today_does_not_claim_an_old_price(bot):
    """Anunț pus acum 246 de zile, văzut de noi prima dată azi: știm cât de vechi e anunțul, nu de când are prețul ăsta."""
    db, now = scanner.DBX, int(time.time())
    iso = lambda days: time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(now - days * 86400))
    lst = normalize(cheap(url="https://www.olx.ro/d/oferta/vechi-IDvv2.html"), "t")
    db.upsert_listing(lst)
    old, fresh = scanner.price_age(lst, {"born": iso(246)}), scanner.price_age(lst, {"born": iso(1)})
    assert 245.9 < old["age"] < 246.1 and not old["held"] and fresh["held"]
    from tests.test_deals import graded
    say = lambda **k: " | ".join(graded(1000, page=True, **k).need)
    assert "încă nevândut: întreabă de ce și de când are prețul ăsta" in say(**old) and "la prețul ăsta: vezi" not in say(**old)
    assert "stă nevândut de 6 zile la prețul ăsta" in say(age=6, held=True)


# ---------- aproape de prag: urmărite până scade prețul ----------
def almost(db, k, price, now, title="iPhone 14 128GB", n=12, conf=0.7, reasons=("profit net sub 100 lei",), grade="REJECT", days=1):
    from types import SimpleNamespace as N
    lst = normalize({"url": f"https://www.olx.ro/d/oferta/f-IDf{k}.html", "title": title, "price": price, "location": "", "state": "folosit"}, "Telefoane")
    db.upsert_listing(lst, now=now - days * 86400)
    back = 1500.0
    net = 0.95 * back - price - 95
    est = N(median=1700, conservative=back, upper=1800, used=n, confidence=conf, evidence_type="x", evidence=[])
    pr = N(profit_net=net, roi=net / (price + 95) * 100, ipoteze={})
    db.save_analysis(lst.id, "Telefoane", "Telefoane", price, est, pr, None, 1, now=now - days * 86400, reasons=list(reasons), deal=N(grade=grade, score=50, extra={}))
    return lst


def test_only_ads_close_to_the_threshold_are_followed(bot):
    st, ads, sent = bot
    db, now = scanner.DBX, int(time.time())
    # 0,95 × 1500 = 1425; pentru randament de 25% totalul e cel mult 1140, deci prețul cel mult 1045
    almost(db, "a", 1100, now)                                              # mai trebuie 5%
    almost(db, "b", 1200, now)                                              # mai trebuie 12,9%
    almost(db, "c", 1300, now)                                              # prea departe
    almost(db, "d", 1000, now)                                              # deja bun la preț: a fost respins din alt motiv
    almost(db, "e", 1100, now, reasons=("profit net sub 100 lei", "produs stricat"))
    almost(db, "f", 1100, now, n=5)
    almost(db, "g", 1100, now, days=9)
    got = db.almost(5, now=now)
    assert [(x["id"][-2:], x["need"]) for x in got] == [("fa", 0.05), ("fb", round(1 - 1045 / 1200, 3))]


def test_a_followed_ad_that_gets_cheaper_is_judged_again(bot, monkeypatch):
    from types import SimpleNamespace as N
    st, ads, sent = bot
    db, now = scanner.DBX, int(time.time())
    for k, p in enumerate((1650, 1680, 1700, 1700, 1710, 1720, 1730, 1740, 1750, 1760)):
        db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/p-IDp{k}.html", "title": "iPhone 14 128GB" + " alb" * (k % 2), "price": p, "location": "", "state": "folosit"}, "t"), now=now)
    lst = almost(db, "a", 1100, now)
    db.looked([lst.id])
    page = {"price": 1100}
    monkeypatch.setattr(scanner.requests, "get", lambda u, **k: N(status_code=200, url=u, text='<script type="application/ld+json">' + json.dumps(
        {"@type": "Product", "name": "iPhone 14", "description": "Merge perfect.", "offers": {"price": page["price"], "priceCurrency": "RON"}}) + "</script>"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(scanner.time, "sleep", lambda s: None)
    assert scanner.follow_step(CFG, st) == 0 and scanner.second_look(CFG, st) == []          # același preț: nimic nou
    db.c.execute("UPDATE follow SET ts=ts-90000")
    page["price"] = 850
    assert scanner.follow_step(CFG, st) == 1
    out = scanner.second_look(CFG, st)
    assert len(out) == 1 and "📉 Îl urmăream: vânzătorul a lăsat prețul de la 1.100 la 850 lei." in out[0][2] and out[0][3]["p"] == 850
    assert db.almost(5, now=now) == []                                                  # recitit azi, deci nu se mai ia


def test_a_followed_ad_that_disappears_is_forgotten(bot, monkeypatch):
    from types import SimpleNamespace as N
    st, ads, sent = bot
    db, now = scanner.DBX, int(time.time())
    almost(db, "a", 1100, now)
    monkeypatch.setattr(scanner.requests, "get", lambda u, **k: N(status_code=410, url=u, text=""))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    scanner.follow_step(CFG, st)
    db.c.execute("UPDATE follow SET ts=ts-900000")
    assert db.almost(5, now=now) == []


def test_an_alerted_offer_that_gets_cheaper_is_mentioned_once(bot, monkeypatch):
    from types import SimpleNamespace as N
    st, ads, sent = bot
    db, now, said = scanner.DBX, int(time.time()), []
    monkeypatch.setattr(scanner, "send", lambda st, text, *a, **k: said.append((text, k.get("topic"))))
    lst = almost(db, "a", 1100, now)
    db.mark_alerted(lst.id, 1100, 1)
    page = {"price": 1080}
    monkeypatch.setattr(scanner.requests, "get", lambda u, **k: N(status_code=200, url=u, text='<script type="application/ld+json">' + json.dumps(
        {"@type": "Product", "name": "iPhone 14", "offers": {"@type": "Offer", "price": page["price"], "priceCurrency": "RON"}}) + "</script>"))
    monkeypatch.setattr(scanner, "allowed_by_robots", lambda u: True)
    monkeypatch.setattr(db, "due_checks", lambda limit=6: [{"listing_id": lst.id, "hours": 24, "url": lst.url}])
    scanner.check_alerted(st)
    assert said == []                                                                   # 2% nu e o veste
    page["price"] = 900
    scanner.check_alerted(st)
    scanner.check_alerted(st)
    assert len(said) == 1 and "1.100 → 900 lei (−18%)" in said[0][0] and "Revânzare prudentă, la data alertei: 1.500 lei" in said[0][0] and said[0][1] == "telefoane"
    page["price"] = 700
    db.feedback(1, lst.id, "false", "fals")
    scanner.check_alerted(st)
    assert len(said) == 1                                                               # marcată ca falsă: nu mai spunem nimic


def test_older_ads_are_judged_again_once_there_is_something_to_compare(bot, monkeypatch):
    """Un anunț de acum trei zile, respins fiindcă atunci nu aveam cu ce-l compara. Înainte ieșea din memorie după 30 de ore."""
    st, ads, sent = bot
    db, now = scanner.DBX, int(time.time())
    monkeypatch.setattr(scanner, "OLD_PARTS", 1)
    put = lambda k, price, days: db.upsert_listing(normalize({"url": f"https://www.olx.ro/d/oferta/v-IDv{k}.html", "title": "iPhone 14 128GB" + " alb" * (k % 2), "price": price, "location": "", "state": "folosit"}, "Telefoane"), now=now - int(days * 86400))
    put(0, 800, 3)
    assert scanner.second_look(CFG, st) == []
    db.c.execute("UPDATE looks SET ts=ts-90000")
    for k, p in enumerate((1650, 1680, 1700, 1700, 1710, 1720, 1730, 1740, 1750, 1760), 1):
        put(k, p, 1)
    out = scanner.second_look(CFG, st)
    assert [x[3]["p"] for x in out] == [800] and "🔁 Anunț mai vechi (văzut prima dată acum 3 zile)" in out[0][2]
    assert out[0][3]["late"] and out[0][0] == pytest.approx(scanner.RANK.get(out[0][3]["g"], 0) + out[0][3]["s"] * 100 + out[0][3]["pr"] / 100 - scanner.LATE)      # după cele proaspete din aceeași clasă
    lid, url = out[0][3]["l"], out[0][3]["u"]
    db.c.execute("UPDATE looks SET ts=ts-400000")
    assert len(scanner.second_look(CFG, st)) == 1                                       # netrimis încă: se întoarce
    db.set_aside(lid)
    assert scanner.second_look(CFG, st) == []                                           # oprit la citire („ecran ars”): nu-i mai deschidem pagina
    assert scanner.price_fell(url, 700) and len(scanner.second_look(CFG, st)) == 1      # cu un preț mai mic, da
    db.c.execute("DELETE FROM looks")
    db.vanished(url)
    assert scanner.second_look(CFG, st) == []                                           # a dispărut


def test_a_stopped_offer_is_set_aside_and_a_gone_one_forgotten(bot, monkeypatch):
    st, ads, sent = bot
    db, now = scanner.DBX, int(time.time())
    a, b = almost(db, "a", 1100, now), almost(db, "b", 1100, now)
    why = {a.url: "ecran ars", b.url: "scos"}
    monkeypatch.setattr(scanner, "check_before_send", lambda m: (False, why[m["u"]]))
    ctx = {"per": {}, "sent": 0, "near": {}, "dropped": scanner.Counter(), "keys": set()}
    scanner.dispatch(st, CFG, [(900, "Telefoane", "t", {"n": "Telefoane", "l": x.id, "t": x.title + x.id, "p": 1100, "u": x.url, "v": "", "g": "B", "a": 1}) for x in (a, b)], ctx, final=True)
    assert ctx["dropped"] == {"ecran ars": 1, "scos": 1}
    assert db.c.execute("SELECT ts FROM looks WHERE id=?", (a.id,)).fetchone()[0] > now + 20 * 86400 and not db.c.execute("SELECT 1 FROM looks WHERE id=?", (b.id,)).fetchone()
