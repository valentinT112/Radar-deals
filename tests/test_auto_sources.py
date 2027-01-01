"""Surse automate: 2Performant, crawler universal, RSS. Totul simulat; nu e un test pe site-urile reale."""
import gzip
import json
from urllib.parse import urlparse

import pytest

import scanner
from radar import crawler, public_feeds, shopdb, twoperformant as tp
from radar.sources import Health
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

D = 86400
T0 = 20000 * D


class Resp:
    def __init__(self, code=200, body=b"", headers=None, js=None):
        self.status_code, self.headers = code, headers or {}
        self._b = json.dumps(js).encode() if js is not None else body if isinstance(body, bytes) else body.encode()

    def json(self):
        return json.loads(self._b)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise scanner.requests.HTTPError(str(self.status_code), response=self)

    def iter_content(self, n):
        yield self._b


# ---------- memoria de prețuri ----------
def test_real_drop_needs_history(bot):  # noqa: F811
    db = scanner.DBX
    rec = lambda d, p: shopdb.record(db, "x", "S", "Produs", "L", p, now=T0 + d * D)
    assert rec(0, 100) is None and rec(2, 50) is None                     # doar 2 zile de istoric: nu afirmăm nimic
    for d in range(3, 12):
        assert rec(d, 100) is None
    assert rec(12, 60) is None                                            # -40% față de mediană, dar a fost 50 acum 10 zile
    got = rec(13, 45)
    assert got["drop"] == 55 and got["min30"] == 50 and got["days"] == 13
    assert rec(13, 45) is None                                            # aceeași scădere, o singură dată
    assert rec(40, 10) is None                                            # nevăzut 27 de zile: istoricul se reia


def test_small_drop_ignored_and_prune(bot, monkeypatch):  # noqa: F811
    db = scanner.DBX
    for d in range(10):
        shopdb.record(db, "y", "S", "P", "L", 100, now=T0 + d * D)
    assert shopdb.record(db, "y", "S", "P", "L", 90, now=T0 + 10 * D) is None
    monkeypatch.setattr(shopdb, "MAX_PRODUCTS", 2)
    for i in range(4):
        shopdb.record(db, f"z{i}", "S", "P", "L", 10 + i, now=T0 + 11 * D)
    shopdb.prune(db, now=T0 + 11 * D)
    assert [r[0] for r in db.c.execute("SELECT pid FROM shop_products ORDER BY pid")] == ["z2", "z3"]


# ---------- 2Performant ----------
class FakeTP:
    """Se comportă ca biblioteca oficială: token în antete, schimbat la fiecare răspuns."""

    def __init__(self):
        self.n, self.logins, self.valid, self.programs, self.expire = 0, 0, None, [1], False

    def _h(self):
        self.n += 1
        self.valid = f"t{self.n}"
        return {"access-token": self.valid, "client": "c", "uid": "u"}

    def post(self, url, json=None, timeout=0):
        assert url == "https://api.2performant.com/users/sign_in.json"
        if json["user"]["password"] != "bun":
            return Resp(401, js={"error": "x"})
        self.logins += 1
        return Resp(js={"user": {"unique_code": "AFF"}}, headers=self._h())

    def get(self, url, params=None, headers=None, timeout=0):
        if self.expire or headers["access-token"] != self.valid:
            self.expire = False
            return Resp(401, js={})
        path, pg = urlparse(url).path, params.get("page", 1)
        if path == "/affiliate/programs.json":
            assert params["filter[relation]"] == "accepted"
            rows = [{"id": i, "name": f"Magazin {i}", "unique_code": f"u{i}", "status": "active", "main_url": f"https://www.mag{i}.ro", "currency": "RON",
                     "tos": "Promovarea pe rețele sociale este interzisă." if i == 2 else "ok", "affrequest": {"status": "accepted"}} for i in self.programs]
            return Resp(js={"programs": rows if pg == 1 else []}, headers=self._h())
        if path == "/affiliate/product_feeds.json":
            return Resp(js={"product_feeds": [{"id": 10 + i, "program": {"id": i}, "products_count": 3} for i in self.programs + [99]] if pg == 1 else []}, headers=self._h())
        fid = int(path.split("/")[3])
        rows = [{"id": fid * 100 + pg * 10 + k, "title": f"Produs {fid}-{pg}-{k}", "price": "1.299,50", "url": f"https://mag{fid - 10}.ro/p{pg}{k}?a=1&b=2", "unique_code": f"c{pg}{k}"} for k in range(2)]
        return Resp(js={"products": rows if pg <= 2 else []}, headers=self._h())


def test_2performant_discovers_new_shops_alone():
    api = FakeTP()
    cli, st = tp.Client("e", "bun", api, pause=0), {}
    rows, new, gone = tp.sync(cli, st, budget=20, now=T0)
    assert [p["name"] for p in new] == ["Magazin 1"] and not gone and len(rows) >= 4 and {r["_prog"] for r in rows} == {"1"}
    assert [f["id"] for f in st["feeds"]] == ["11"] and st["aff"] == "AFF" and api.logins == 1
    api.programs, api.expire = [1, 2], True                                # aprobare nouă + sesiune expirată
    rows, new, _ = tp.sync(cli, st, budget=20, now=T0 + 60)
    assert not new                                                         # sincronizarea e la 6 ore
    rows, new, _ = tp.sync(cli, st, budget=20, now=T0 + 7 * 3600)
    assert [p["name"] for p in new] == ["Magazin 2"] and new[0]["public"] is False and st["programs"]["1"]["public"]
    assert api.logins == 2 and "tos" not in st["programs"]["2"]
    api.programs = [2]
    assert tp.sync(cli, st, budget=1, now=T0 + 14 * 3600)[2] == ["Magazin 1"]
    json.dumps(st)


def test_2performant_budget_continues_and_bad_password():
    cli, st = tp.Client("e", "bun", FakeTP(), pause=0), {}
    a = tp.sync(cli, st, budget=1, now=T0)[0]
    b = tp.sync(cli, st, budget=1, now=T0 + 1)[0]
    assert {x["id"] for x in a}.isdisjoint({x["id"] for x in b}) and b
    with pytest.raises(tp.AuthError) as e:
        tp.Client("om@x.ro", "gresit", FakeTP(), pause=0).login()
    assert "gresit" not in str(e.value) and "om@x.ro" not in str(e.value)


def test_quicklink_and_social_terms():
    q = tp.quicklink("https://mag.ro/p?a=1&b=2", "AF", "UN")
    assert q.endswith("&aff_code=AF&unique=UN&redirect_to=https%3A%2F%2Fmag.ro%2Fp%3Fa%3D1%26b%3D2")
    assert tp.quicklink("https://event.2performant.com/x", "A", "B") == "https://event.2performant.com/x"
    assert tp.social_doubt("Nu este permis traficul din social media.") and not tp.social_doubt("Social media acceptat. Interzis PPC pe brand.")


def test_scan_2performant_end_to_end(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    monkeypatch.setenv("TWOP_EMAIL", "e")
    monkeypatch.setenv("TWOP_PASSWORD", "bun")
    monkeypatch.setitem(scanner._TP, "cli", tp.Client("e", "bun", FakeTP(), pause=0))
    assert scanner.scan_2performant(CFG, st) > 0
    r = scanner.DBX.c.execute("SELECT * FROM shop_products LIMIT 1").fetchone()
    assert r["price"] == 1299.5 and "aff_code=AFF&unique=u1" in r["link"] and "Magazin 1" in sent[-1][1]["text"]
    assert "Magazin 1" in scanner.magazine_cmd(st, []) and "oprită" in scanner.magazine_cmd(st, ["1", "off"])


def test_without_secrets_nothing_happens(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    monkeypatch.delenv("TWOP_EMAIL", raising=False)
    assert scanner.scan_2performant(CFG, st) == 0 and not sent and "TWOP_EMAIL" in scanner.magazine_cmd(st, [])


# ---------- crawler ----------
def ld(o):
    return f'<html><script type="application/ld+json">{json.dumps(o)}</script></html>'


class Shop:
    def __init__(self, pages, **over):
        self.pages, self.over, self.asked = pages, over, []

    def get(self, url, **kw):
        self.asked.append(url)
        assert "RadarDealsBot" in kw["headers"]["User-Agent"]
        if url in self.over:
            return self.over[url]
        return Resp(200, self.pages[url]) if url in self.pages else Resp(404, "nu există")


W = "https://www.shop.ro"
PROD = {"@context": "https://schema.org", "@graph": [{"@type": "BreadcrumbList"}, {"@type": "Product", "name": "Bormașină &amp; set", "gtin13": "5941234567890",
        "offers": {"@type": "Offer", "price": "1.299,99", "priceCurrency": "RON", "availability": "https://schema.org/InStock"}}]}


def shop(**over):
    return Shop({W + "/robots.txt": f"User-agent: Rau\nDisallow: /\n\nUser-agent: *\nDisallow: /cos/\nDisallow: /*?sort=\nCrawl-delay: 3\nSitemap: {W}/map.xml",
                 W + "/map.xml": f"<sitemapindex><sitemap><loc>{W}/images-1.xml</loc></sitemap><sitemap><loc>{W}/products-1.xml.gz</loc></sitemap></sitemapindex>",
                 W + "/products-1.xml.gz": gzip.compress((f"<urlset><url><loc>{W}/a</loc><lastmod>2026-01-01</lastmod></url><url><loc><![CDATA[{W}/b]]></loc><lastmod>2026-05-01</lastmod></url>"
                                                          f"<url><loc>{W}/cos/x</loc></url><url><loc>https://alt.ro/z</loc></url></urlset>").encode()),
                 W + "/a": ld(PROD), W + "/b": "<html>pagină de categorie</html>"}, **over)


def test_crawler_full_path(bot):  # noqa: F811
    db, st, s, got = scanner.DBX, {}, shop(), []
    crawler.add_site(st, "shop.ro")
    run = lambda now: crawler.tick(db, st, lambda *a: got.append(a), session=s, sleep=lambda x: None, now=now)
    run(T0)
    assert st["shop.ro"]["status"] == "activ" and st["shop.ro"]["robots"]["delay"] == 3
    assert W + "/images-1.xml" not in s.asked
    st = json.loads(json.dumps(st))                                        # starea trece prin JSON între rulări
    for i in range(1, 5):
        run(T0 + 30 * i)
    assert [g[1] for g in got] == [W + "/a"] and got[0][2]["price"] == 1299.99 and got[0][2]["name"] == "Bormașină & set"
    assert not any("/cos/" in u or "alt.ro" in u for u in s.asked)
    n = len(s.asked)
    run(T0 + 200)
    assert len(s.asked) == n                                               # nimic de recitit azi
    assert "1 produse găsite" in crawler.report(db, st)


@pytest.mark.parametrize("resp", [Resp(403, "x"), Resp(429, "x"), Resp(200, "<html><title>Just a moment...</title></html>")])
def test_crawler_stops_when_blocked(bot, resp):  # noqa: F811
    s, st = shop(**{W + "/b": resp}), {}
    crawler.add_site(st, "shop.ro")
    for i in range(6):
        crawler.tick(scanner.DBX, st, lambda *a: None, session=s, sleep=lambda x: None, now=T0 + 30 * i)
    assert "blochează roboții" in st["shop.ro"]["status"] and st["shop.ro"]["next"] >= T0 + D
    assert s.asked[-1] == W + "/b" and s.asked.count(W + "/b") == 1        # o singură cerere, apoi pauză


def test_robots_rules():
    r, d, m = crawler.parse_robots("User-agent: a\nUser-agent: *\nDisallow: /x/\nAllow: /x/ok\nDisallow: /*.php$\nDisallow:\n")
    ok = lambda p: crawler.allowed(r, "https://s.ro" + p)
    assert ok("/") and not ok("/x/1") and ok("/x/ok/2") and not ok("/a.php") and ok("/a.php?x=1")
    assert crawler.allowed(crawler.parse_robots("User-agent: *\nDisallow: /\nUser-agent: RadarDealsBot\nAllow: /")[0], "https://s.ro/p")


@pytest.mark.parametrize("obj,price", [
    ({"@type": "Product", "name": "A", "offers": {"@type": "AggregateOffer", "lowPrice": 45.5, "priceCurrency": "RON"}}, 45.5),
    ({"@type": ["Product"], "name": "A", "offers": [{"price": "1,299.00"}]}, 1299.0),
    ({"@type": "ProductGroup", "name": "A", "hasVariant": [{"@type": "Product", "name": "A1", "offers": {"price": 10}}]}, 10),
    ({"@type": "Product", "name": "fără preț"}, None), ({"@type": "Article", "name": "x"}, None)])
def test_product_shapes(obj, price):
    p = crawler.product(ld(obj))
    assert (p and p["price"]) == price


def test_product_microdata():
    p = crawler.product('<meta property="og:title" content="Flex"><meta itemprop="price" content="90.30"><meta itemprop="priceCurrency" content="RON">')
    assert p["name"] == "Flex" and p["price"] == 90.3


@pytest.mark.parametrize("bad", ["127.0.0.1", "localhost", "http://169.254.169.254/x", "shop.ro:8080", "a b.ro", "x.internal", ""])
def test_only_public_domains(bad):
    assert crawler.clean_domain(bad) is None


def test_redirect_outside_site_is_refused():
    s = Shop({}, **{W + "/r": Resp(302, "", {"location": "http://169.254.169.254/"})})
    with pytest.raises(crawler.Blocked):
        crawler.get(W + "/r", "shop.ro", s)
    assert len(s.asked) == 1


def test_site_command(bot):  # noqa: F811
    st, _, _ = bot
    assert "Urmăresc altex.ro" in scanner.handle_command(st, CFG, "/site https://www.altex.ro/x") and "altex.ro" in scanner.handle_command(st, CFG, "/site")
    assert "nu îl citesc" in scanner.handle_command(st, CFG, "/site emag.ro") and "emag.ro" not in st["sites"]
    assert "Nu mai urmăresc" in scanner.handle_command(st, CFG, "/site altex.ro off") and st["sites"]["altex.ro"]["off"]


# ---------- RSS ----------
def item(title, link, extra=""):
    return f"<item><title><![CDATA[{title}]]></title><link>{link}</link>{extra}</item>"


RSS = {"gadget": "<rss><channel>" + item("TOP 10: Oferte eMAG din 22.12.26", "https://g/1") + item("Exynos 2700 detalii", "https://g/2") + "</channel><esi:include src='x'/>",
       "fly4free": item("Cheap flights from Bucharest to Rome from €20", "https://f/1") + item("Cheap flights from Prague to Dubai", "https://f/2"),
       "gamerpower": item("Graveyard Keeper (Epic Games) Giveaway", "https://p/1") + item("Let My Family In Playtest (Steam) Key Giveaway", "https://p/2"),
       "mydealz": item("126° - Căști Sony", "https://m/1", '<pepper:merchant name="Amazon" price="49,99€"/>') + item("Sneaker", "https://m/2", '<pepper:merchant name="Müller" price="5€"/>'),
       "dealabs": "<html>eroare</html>", "preisjaeger": "", "pepper_pl": "", "chollometro": "", "pepper_nl": ""}


def test_rss_filters_dedupes_and_survives_errors(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    by = {f["url"]: f["id"] for f in public_feeds.FEEDS}
    assert len(by) == 9 and sum(not f.get("quiet") for f in public_feeds.FEEDS) == 5      # cele 4 noi (1.01.2027) sunt doar comparate, nu apar în rezumat

    def fetch(u):
        if by[u] == "dealabs":
            raise scanner.requests.ConnectionError("x")
        return RSS[by[u]]
    s = {}
    assert public_feeds.collect(s, fetch, lambda u: True, Health(st), log=lambda *a: None, now=T0) == 4
    assert public_feeds.collect(s, fetch, lambda u: True, Health(st), log=lambda *a: None, now=T0 + 10) == 0
    assert public_feeds.collect(s, fetch, lambda u: True, Health(st), log=lambda *a: None, now=T0 + 4000) == 0
    t = public_feeds.digest(s)
    assert all(x in t for x in ("eMAG", "Bucharest", "Graveyard", "49,99€")) and "Prague" not in t and "Playtest" not in t and "Sneaker" not in t
    assert public_feeds.digest(s) == "" and "eMAG" in public_feeds.digest(s, only_new=False)
    calls = []
    public_feeds.collect({}, lambda u: calls.append(u), lambda u: False, Health({}), log=lambda *a: None, now=T0)
    assert not calls                                                       # robots.txt interzice → nicio cerere


# ---------- publicare ----------
def test_drops_private_first_channel_only_affiliate(bot, monkeypatch):  # noqa: F811
    st, _, sent = bot
    posts = []
    monkeypatch.setattr(scanner, "post_channel", lambda st, text, **k: posts.append(text) or True)
    base = {"shop": "S", "title": "P", "link": "https://l", "price": 50.0, "min30": 80.0, "med30": 100.0, "days": 12}
    scanner.queue_drop(st, {**base, "pid": "aff", "drop": 50}, True)
    scanner.queue_drop(st, {**base, "pid": "web", "drop": 40}, False)
    scanner.queue_drop(st, {**base, "pid": "err", "drop": 90}, True)
    for _ in range(3):
        scanner.publish_drops(CFG, st)
    assert len(sent) == 1 and sent[0][1]["text"].count("👉") == 3 and "Posibilă greșeală" in sent[0][1]["text"]
    assert len(posts) == 1 and "#publicitate" in posts[0]                  # eroarea și site-ul neafiliat nu ajung în canal


def test_2performant_reads_all_shops_in_turn(monkeypatch):
    """23.12.2026: 600 de produse, toate de la Ozone, 0 de la celelalte 8 magazine."""
    class Big(FakeTP):
        def get(self, url, params=None, headers=None, timeout=0):
            path = urlparse(url).path
            if "/products.json" not in path:
                return super().get(url, params, headers, timeout)
            fid, pg = int(path.split("/")[3]), params["page"]
            rows = [{"id": fid * 10 ** 6 + pg * 100 + k, "title": "P", "price": "10", "url": "https://x.ro/p"} for k in range(20)]
            return Resp(js={"products": rows if fid == 11 or pg <= 2 else []}, headers=self._h())
    monkeypatch.setattr(tp, "TOTAL", 3 * 400)
    api = Big()
    api.programs = [1, 2, 3]
    cli, st = tp.Client("e", "bun", api, pause=0), {}
    rows = tp.sync(cli, st, budget=9, now=T0)[0]
    n = {p: sum(r["_prog"] == p for r in rows) for p in "123"}
    assert n == {"1": 60, "2": 40, "3": 40}
    total = len(rows) + sum(len(tp.sync(cli, st, budget=30, now=T0 + i)[0]) for i in range(1, 5))
    assert total == 400 + 40 + 40                                          # cota zilnică a magazinului mare
    again = tp.sync(cli, st, budget=3, now=T0 + D)[0]
    assert len(again) == 60 and {r["id"] for r in again} <= {fid * 10 ** 6 + 100 + k for fid in (11, 12, 13) for k in range(20)}


def test_oferte_uses_short_html_links(bot):  # noqa: F811
    st, _, sent = bot
    st["rss"] = {"items": [{"title": "A & B <x>", "link": "https://g/?a=1&b=2", "price": "", "src": "gadget", "ts": 1}]}
    assert scanner.handle_command(st, CFG, "/oferte") == ""
    m = sent[-1][1]
    assert m["parse_mode"] == "HTML" and '<a href="https://g/?a=1&amp;b=2">A &amp; B &lt;x&gt;</a>' in m["text"]


def test_oferte_from_telegram_sends_one_message(bot, monkeypatch):  # noqa: F811
    st, _, _ = bot
    st["rss"] = {"items": [{"title": "T", "link": "https://g/1", "price": "", "src": "gadget", "ts": 1}]}
    out = []

    def tg(m, **d):
        if m == "getUpdates":
            return {"result": [{"update_id": 1, "message": {"chat": {"id": 42}, "text": "/oferte"}}]}
        out.append((m, d))
        return {"ok": True}
    monkeypatch.setattr(scanner, "tg", tg)
    scanner.process_updates(st, CFG)
    msgs = [d for m, d in out if m == "sendMessage"]
    assert len(msgs) == 1 and msgs[0]["text"]


def test_robots_falls_back_and_explains(bot):  # noqa: F811
    """23.12.2026: altex.ro a dat doar „eroare: ValueError”."""
    class Net(Shop):
        bad = {}

        def get(self, url, **kw):
            e = self.bad.get(urlparse(url).netloc)
            if e == "bucla":
                return Resp(302, "", {"location": url})
            if e:
                raise e
            return super().get(url, **kw)
    s = Net({"https://shop.ro/robots.txt": "User-agent: *\nDisallow: /x"})
    s.bad = {"www.shop.ro": "bucla"}
    assert crawler.load_robots("shop.ro", s)["base"] == "https://shop.ro"
    s.bad = {"www.shop.ro": "bucla", "shop.ro": scanner.requests.Timeout()}
    st = {}
    crawler.add_site(st, "shop.ro")
    crawler.tick(scanner.DBX, st, lambda *a: None, session=s, sleep=lambda x: None, now=T0)
    assert st["shop.ro"]["status"] == "eroare: robots.txt: nu răspunde la timp / prea multe redirecționări"


def test_2performant_one_broken_feed_does_not_stop_the_rest():
    """23.12.2026: HTTPError la o pagină a anulat toată citirea."""
    class Broken(FakeTP):
        def get(self, url, params=None, headers=None, timeout=0):
            assert "perpage" not in params
            return Resp(422, js={}) if "/12/products" in url else super().get(url, params, headers, timeout)
    api = Broken()
    api.programs = [1, 2, 3]
    cli, st = tp.Client("e", "bun", api, pause=0), {}
    rows = tp.sync(cli, st, budget=20, now=T0)[0]
    assert {r["_prog"] for r in rows} == {"1", "3"} and st["errors"] == {"422": 1}
    assert not tp.sync(cli, st, budget=20, now=T0 + 60)[0] and st["errors"] == {}   # nu insistă azi pe feedul stricat


def test_2performant_stops_when_api_is_down():
    class Down(FakeTP):
        asked = 0

        def get(self, url, params=None, headers=None, timeout=0):
            if "/products.json" in url:
                self.asked += 1
                return Resp(500, js={})
            return super().get(url, params, headers, timeout)
    api = Down()
    api.programs = list(range(1, 20))
    st = {}
    assert tp.sync(tp.Client("e", "bun", api, pause=0), st, budget=30, now=T0)[0] == [] and api.asked == 5


def test_robots_mentioning_incapsula_is_not_a_block(bot):  # noqa: F811
    """23.12.2026: decathlon.ro a fost declarat blocat fiindcă robots.txt conține „/_Incapsula_Resource*”."""
    s = shop()
    s.pages[W + "/robots.txt"] += "\nDisallow: /_Incapsula_Resource*\nDisallow: /cdn-cgi/challenge-platform/"
    s.pages[W + "/a"] = ld(PROD) + "<script src='/cdn-cgi/challenge-platform/scripts/jsd/main.js'></script>" + " " * 9000
    st, got = {}, []
    crawler.add_site(st, "shop.ro")
    for i in range(4):
        crawler.tick(scanner.DBX, st, lambda *a: got.append(a), session=s, sleep=lambda x: None, now=T0 + 30 * i)
    assert st["shop.ro"]["status"] == "activ" and len(got) == 1


def test_small_incapsula_page_is_a_block():
    assert crawler.is_challenge('<html><head></head><body><iframe src="/_Incapsula_Resource?x"></iframe></body></html>')


def test_site_again_retries_now(bot):  # noqa: F811
    st, _, _ = bot
    st["sites"] = {"shop.ro": {"status": "blochează roboții (x)", "next": 9e12, "ok": 0, "alt": 0, "err": 3, "map_at": 5}}
    scanner.handle_command(st, CFG, "/site shop.ro")
    assert st["sites"]["shop.ro"]["next"] == 0 and st["sites"]["shop.ro"]["status"] == "nou"
