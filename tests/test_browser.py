"""Interfața și extensia, într-un browser adevărat. Fără Playwright se sar; pe GitHub rulează în „Teste”, partea web."""
import functools
import http.server
import json
import re
import shutil
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"
API = {"activeTab", "scripting", "storage"}


# ---------- fără browser ----------
def test_extension_asks_for_the_least():
    m = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    assert m["manifest_version"] == 3 and set(m["permissions"]) == API
    assert not {"host_permissions", "content_scripts", "background", "externally_connectable"} & set(m)      # nu rulează singură nicăieri
    assert "unsafe" not in m["content_security_policy"]["extension_pages"]
    for f in [m["action"]["default_popup"], m["options_ui"]["page"], *m["icons"].values()]:
        assert (EXT / f).exists()


def test_extension_reads_no_secrets():
    code = (EXT / "read.js").read_text(encoding="utf-8")
    assert not re.search(r"document\.cookie|localStorage|sessionStorage|indexedDB|fetch\(|XMLHttp|chrome\.", code)
    assert 'closest("input,textarea,form' in code
    every = "".join(p.read_text(encoding="utf-8") for p in EXT.glob("*.js"))
    assert not re.search(r"chrome\.(cookies|history|webRequest|tabs\.sendMessage)|innerHTML|eval\(", every) and "storage.sync" not in every


def test_page_never_builds_html_from_text():
    for p in (ROOT / "radar/web/static").glob("*.js"):
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function", p.read_text(encoding="utf-8")), p.name
    html = (ROOT / "radar/web/static/index.html").read_text(encoding="utf-8")
    assert not re.search(r"<script(?![^>]*src=)|\son\w+=|style=", html)


def test_phone_app_can_be_installed():
    static = ROOT / "radar/web/static"
    m = json.loads((static / "manifest.webmanifest").read_text(encoding="utf-8"))
    sizes = {i["sizes"] for i in m["icons"]}
    assert {"192x192", "512x512"} <= sizes and any("maskable" in i.get("purpose", "") for i in m["icons"]) and m["display"] == "standalone" and m["share_target"]["method"] == "GET"
    for i in m["icons"]:
        assert (static / i["src"].lstrip("/")).exists()
    sw = (static / "sw.js").read_text(encoding="utf-8")
    for f in re.findall(r'"(/[\w.-]+\.\w+)"', sw):
        assert (static / f.lstrip("/")).exists(), f
    assert "/api/" in sw                                                          # datele tale nu se țin în memoria browserului


# ---------- cu browser ----------
@pytest.fixture(scope="module")
def chromium():
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip("Chromium nu e instalat")
        yield p.chromium


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    pytest.importorskip("fastapi")
    uvicorn = pytest.importorskip("uvicorn")
    from web_kit import memory

    from radar import opportunity
    from radar.web.app import create
    from radar.web.engine import Engine, motor
    from radar.web.store import Store
    was, d = (motor.DBX, motor.log, opportunity.KEEP), tmp_path_factory.mktemp("web")
    memory(d / "m.db").c.close()
    s = Store(d / "app.db")
    e = Engine(s, d, db_file=str(d / "m.db"))
    e.refresh()
    s.set_password("parola-de-proba")
    srv = uvicorn.Server(uvicorn.Config(create(s, e, background=False), port=8741, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    while not srv.started:
        time.sleep(0.05)
    yield "http://localhost:8741", s
    srv.should_exit = True
    motor.DBX, motor.log, opportunity.KEEP = was


def enter(g, url):
    g.goto(url)
    g.fill("input[type=password]", "parola-de-proba")
    g.click("button[type=submit]")
    g.wait_for_selector("main h2")


@pytest.mark.parametrize("w, h", [(360, 740), (1280, 800)])
def test_every_screen_opens(chromium, site, w, h):
    b = chromium.launch()
    g, bad = b.new_page(viewport={"width": w, "height": h}), []
    g.on("pageerror", lambda e: bad.append(str(e)))
    g.on("console", lambda m: bad.append(m.text) if m.type == "error" and "401" not in m.text else None)
    enter(g, site[0])
    for v in ("overview", "live", "search?q=iphone 13 128gb", "prices", "import", "watch", "portfolio", "resale", "money", "insights", "research", "sources", "settings", "more"):
        g.goto(f"{site[0]}/#{v}")
        g.wait_for_selector("main .boot", state="detached")
        g.wait_for_selector("main h2")
        assert "Încearcă din nou" not in g.inner_text("main"), v
        assert g.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0, v          # nimic nu iese din ecran
    b.close()
    assert not bad


def test_buy_and_sell_by_hand(chromium, site):
    b = chromium.launch()
    g = b.new_page(viewport={"width": 360, "height": 740})
    enter(g, site[0])
    g.goto(site[0] + "/#resale")
    g.click("text=Produs cumpărat")
    g.fill("dialog label:has-text('Produsul') input", "Bormașină Makita")
    g.fill("dialog label:has-text('Cumpărat cu') input", "1.200,50")
    g.fill("dialog label:has-text('Transport') input", "45")
    g.click("dialog button[type=submit]")
    g.click("main >> text=Am vândut")
    g.fill("dialog label:has-text('Vândut cu') input", "1700")
    g.click("dialog button[type=submit]")
    g.wait_for_selector("text=Câștig realizat")
    assert "+455 lei" in g.inner_text("main")
    g.goto(site[0] + "/#live")
    g.click("main article >> text=Salvează")
    g.wait_for_timeout(400)
    g.goto(site[0] + "/#watch")
    assert "iPhone 13" in g.inner_text("main article")
    b.close()


PAGES = {
    "produs": ('<script type="application/ld+json">{"@type":"Product","name":"iPhone 13 128GB Midnight","description":"Sunati 0722 123 456 sau ana@exemplu.ro","offers":{"price":"650","priceCurrency":"RON","itemCondition":"https://schema.org/UsedCondition"}}</script><h1>altul</h1>', ("iPhone 13 128GB Midnight", 650, "RON")),
    "piata": ('<header>99 lei</header><div role="main"><p>Alt produs 50 lei</p><h1>PlayStation 5 Slim</h1><div>1.450 lei</div><del>2.000 lei</del><p>300 lei</p><input value="secret 1 lei"></div>', ("PlayStation 5 Slim", 1450, "RON")),
    "euro": ("<h1>Canon EOS R6</h1><p>€ 1.250,50</p>", ("Canon EOS R6", 1250.5, "EUR")),
    "fara": ("<title>Bicicleta Cube Attain</title><p>vand</p>", ("Bicicleta Cube Attain", None, "")),
}


def serve(html, route):
    route.fulfill(body="<meta charset=utf-8>" + html, content_type="text/html")


def test_extension_reads_only_the_ad(chromium, tmp_path):
    b, code = chromium.launch(), (EXT / "read.js").read_text(encoding="utf-8")
    code = code[code.index("(() =>"):].rstrip().rstrip(";")
    g = b.new_page()
    for name, (html, want) in PAGES.items():
        g.route("https://exemplu.ro/**", functools.partial(serve, html))
        g.goto(f"https://exemplu.ro/{name}?id=5&token=abc&utm_source=x#z")
        x = g.evaluate(code)
        assert (x["title"], x["price"], x["currency"]) == want, name
        assert x["url"] == f"https://exemplu.ro/{name}?id=5" and "secret" not in json.dumps(x) and "0722" not in json.dumps(x) and "ana@" not in json.dumps(x)
        g.unroute("https://exemplu.ro/**")
    b.close()


def test_extension_end_to_end(chromium, site, tmp_path):
    """Extensia adevărată, pe serverul adevărat. Doar accesul la pagina de probă e dat din manifest, fiindcă aici nu apasă un om pe buton."""
    url, store = site
    ext, pages = tmp_path / "ext", tmp_path / "pages"
    shutil.copytree(EXT, ext)
    pages.mkdir()
    (pages / "a.html").write_text("<meta charset=utf-8>" + PAGES["produs"][0], encoding="utf-8")
    m = json.loads((ext / "manifest.json").read_text(encoding="utf-8")) | {"host_permissions": ["http://localhost/*"]}
    (ext / "manifest.json").write_text(json.dumps(m))
    quiet = type("H", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
    srv = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(quiet, directory=str(pages)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    c = chromium.launch_persistent_context("", headless=True, channel="chromium", args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}"])
    g = c.new_page()
    g.goto("chrome://extensions")
    eid = g.evaluate("new Promise(r => chrome.developerPrivate.getExtensionsInfo({}, x => r(x[0].id)))")
    g.goto(f"chrome-extension://{eid}/options.html")
    for bad, say in (("http://exemplu.ro", "https://"), (url, "rd_")):
        g.fill("#url", bad)
        g.fill("#key", "x")
        g.click("button")
        assert say in g.inner_text("#err")
    g.fill("#key", store.new_token("proba")["key"])
    g.click("button")
    g.wait_for_selector("#err.ok")
    c.new_page().goto(f"http://localhost:{srv.server_port}/a.html")
    p = c.new_page()
    p.add_init_script("const o = chrome.tabs.query.bind(chrome.tabs); chrome.tabs.query = async () => (await o({})).filter(t => /a.html/.test(t.url))")
    p.goto(f"chrome-extension://{eid}/popup.html")
    p.click("text=Analizează")
    p.wait_for_selector("text=Câștig estimat")
    p.click("text=Salvează la Urmărite")
    p.wait_for_selector("text=Salvată")
    assert any(d["title"].startswith("iPhone 13 128GB Midnight") and d["status"] == "saved" for d in store.deals().values())
    c.close()
    srv.shutdown()
