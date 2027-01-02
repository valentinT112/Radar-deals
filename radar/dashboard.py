"""Tabloul de bord: un singur fișier HTML, trimis privat pe Telegram. Fără server, fără adrese publice, fără cereri în rețea.

`collect` adună datele (fiecare secțiune separat, ca o eroare să nu le strice pe celelalte), iar `dashboard_template.html` le afișează."""
from __future__ import annotations

import json
import os
import statistics
import time
from pathlib import Path

from . import ai, capital, catalog, discover, lab, learning, opportunity, reports, resale, survey, topics
from .scoring import merge
from .sources import ICON, REGISTRY, TEMPORARILY_UNAVAILABLE

TEMPLATE = Path(__file__).with_name("dashboard_template.html")
DAY = 86400
LAND = {"mydealz.de": "Germania", "dealabs.com": "Franța", "preisjaeger.at": "Austria", "pepper.pl": "Polonia", "chollometro.com": "Spania", "nl.pepper.com": "Olanda", "vavato.com": "UE", "troostwijkauctions.com": "UE", "surplex.com": "UE"}
SITE = {"olx.ro": "OLX", "autovit.ro": "Autovit"}
STATUS = {"ACTIVE": "merge", "DISABLED": "oprită", "FEED_AVAILABLE": "pe feed", "API_AVAILABLE": "pe API", "AUTHORIZATION_REQUIRED": "cere acord", "MANUAL_IMPORT": "doar manual", "APPROVAL_REQUIRED": "cere aprobare", "TEMPORARILY_UNAVAILABLE": "pauză"}
topic = lambda search, title: topics.TOPICS.get(topics.of(search or "", title or ""), ("Altele",))[0].split(" ", 1)[-1]


def _deals(db, now, days=14, limit=400) -> list:
    out = []
    for r in db.c.execute("""SELECT a.listing_id, a.ts, a.search, a.price, a.median, a.conservative, a.profit_net, a.roi, a.confidence, a.n_comparables, a.grade, a.score2, a.alerted, a.reasons, a.evidence, a.extra, l.title, l.url, l.source, l.location,
            (SELECT c.active FROM alert_checks c WHERE c.listing_id=a.listing_id ORDER BY c.ts DESC LIMIT 1) alive, MAX(a.id)
            FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.ts>? AND a.grade IN ('A','B','C','D') GROUP BY a.listing_id ORDER BY a.ts DESC LIMIT ?""", (now - days * DAY, limit)):
        out.append({"i": r["listing_id"], "ts": r["ts"], "t": r["title"] or "", "u": r["url"], "s": SITE.get(r["source"], r["source"] or "—"), "y": LAND.get(r["source"], "România"), "c": topic(r["search"], r["title"]), "l": (r["location"] or "").split(",")[0], "p": r["price"], "m": r["median"], "r": r["conservative"], "n": r["profit_net"],
                    "o": r["roi"], "f": r["confidence"], "q": r["n_comparables"], "g": r["grade"], "k": r["score2"], "a": r["alerted"], "v": r["alive"], "x": json.loads(r["reasons"] or "[]")[:6], "e": [[round(e["price"]), e.get("url", "")] for e in json.loads(r["evidence"] or "[]")[:5]], **_outlook(r["extra"])})
    return out


def _outlook(extra) -> dict:
    """Predicția și riscurile unei oferte: {w: câștig dacă merge rău, b: dacă merge bine, d: [zile], h: [șansă în 30 de zile], k2: risc maxim, z: riscurile}."""
    x = json.loads(extra or "{}")
    f, s = x.get("f") or {}, x.get("s") or {}
    return {"w": f.get("rau"), "b": f.get("bun"), "d": f.get("zile"), "h": f.get("sansa"), "ch": f.get("ieftine"), "km": f.get("km"), "rl": max([v[0] or 0 for v in s.values()], default=None) if s else None,
            "z": [[k, v[0], "; ".join(v[1])] for k, v in s.items()]}


def _daily(db, now, days=21) -> dict:
    rows = {(r["d"], r["g"]): r["n"] for r in db.c.execute("SELECT CAST((ts+7200)/86400 AS INTEGER) d, CASE WHEN grade IN ('A','B') THEN grade WHEN grade='C' THEN 'C' WHEN passed=1 THEN 'B' ELSE 'C' END g, COUNT(DISTINCT listing_id) n FROM deal_analyses WHERE alerted=1 AND ts>? GROUP BY 1, 2", (now - days * DAY,))}
    if not rows:
        return {"l": [], "A": [], "B": [], "C": []}
    span = range(min(d for d, _ in rows), (now + 7200) // DAY + 1)
    return {"l": [time.strftime("%d.%m", time.gmtime(d * DAY)) for d in span], **{g: [rows.get((d, g), 0) for d in span] for g in "ABC"}}


def _categories(db, now, days=14) -> list:
    g = {}
    for r in db.c.execute("SELECT l.title, a.search, a.grade, a.profit_net net FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.ts>? AND a.grade IS NOT NULL GROUP BY a.listing_id HAVING a.id=MAX(a.id)", (now - days * DAY,)):
        x = g.setdefault((topics.of(r["search"] or "", r["title"] or ""), topic(r["search"], r["title"])), {"n": 0, "ab": [], "cc": 0})
        x["n"] += 1
        x["cc"] += r["grade"] == "C"
        if r["grade"] in ("A", "B"):
            x["ab"].append(r["net"] or 0)
    return sorted(({"c": name, "n": x["n"], "ab": len(x["ab"]), "cc": x["cc"], "net": statistics.median(x["ab"]) if x["ab"] else None, "z": survey.speed(db, "", "", key, now=now).get("days")} for (key, name), x in g.items()), key=lambda c: (-c["ab"], -c["n"]))


def _products(db, now, limit=250) -> list:
    last = db.c.execute("SELECT MAX(day) FROM product_prices").fetchone()[0]
    hist, out = {}, []
    if not last:
        return []
    flow = {r[0]: r[1] for r in db.c.execute("SELECT fp, fresh FROM product_flow")}
    for r in db.c.execute("SELECT fp, state, med FROM product_prices WHERE day>=? ORDER BY day", (last - 30,)):
        hist.setdefault((r["fp"], r["state"]), []).append(r["med"])
    for r in db.c.execute("SELECT p.fp, p.state, p.n, p.p25, p.med, x.base FROM product_prices p LEFT JOIN products x ON x.fp=p.fp WHERE p.day>=? GROUP BY p.fp, p.state HAVING p.day=MAX(p.day) ORDER BY p.n DESC LIMIT ?", (last - 2, limit)):
        sp = survey.speed(db, r["fp"], now=now)
        out.append({"t": opportunity.pretty(r["fp"]), "s": r["state"], "m": r["med"], "q": r["p25"], "n": r["n"], "h": hist.get((r["fp"], r["state"]), [])[-30:], "d": catalog.trend(db, r["fp"], r["state"], now=now),
                    "z": sp.get("days") if sp.get("level") == "produs" else None, "f": resale.quick_price(r["med"]) if r["med"] else None, "w": flow.get(r["fp"])})
    return out


def _lab(db, now) -> list:
    """Strategiile, pe hârtie și pe istoric, cu verdictul scris."""
    out = []
    for mode, name in (("hartie", "Pe hârtie"), ("istoric", "Pe istoric")):
        rows = lab.results(db, mode, now=now)
        base = next((x for x in rows if x["key"] == "acum"), {})
        out += [{"m": name, "t": x["name"], "w": x["why"], "n": x["n"], "d": x["done"], "p": x.get("win"), "g": x.get("net"), "b": x.get("bad"), "r": round(x["month"] / base["month"], 1) if x.get("month") and base.get("month") else None, "v": lab.verdict(x, base)} for x in rows if x["n"]]
    return out


def _europe(db, now, days=30) -> list:
    return [{"t": r["title"], "u": r["url"], "p": r["price"], "m": r["median"], "n": r["profit_net"], "g": r["grade"]} for r in db.c.execute(
        "SELECT l.title, l.url, a.price, a.median, a.profit_net, a.grade, MAX(a.id) FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.search='Europa' AND a.ts>? GROUP BY a.listing_id ORDER BY a.profit_net DESC LIMIT 20", (now - days * DAY,))]


def _finds(db) -> dict:
    return {"sum": discover.summary(db), "rows": [{"t": r["domain"], "k": r["kind"], "y": discover.COUNTRY.get(r["country"], r["country"]), "s": r["status"], "p": r["score"], "o": r["origin"], "d": r["decision"]} for r in db.c.execute(
        "SELECT * FROM source_finds WHERE checked>0 ORDER BY score DESC, domain LIMIT 40")]}


def _sources(health, now) -> list:
    out = []
    for s in REGISTRY.values():
        g = health.get(s.id, {})
        st = TEMPORARILY_UNAVAILABLE if g.get("open_until", 0) > now else s.status
        out.append({"n": s.name, "st": f"{ICON.get(st, '')} {STATUS.get(st, st)}".strip(), "ok": g.get("last_ok"), "c": g.get("consec", 0), "a": s.access, "bad": g.get("consec", 0) >= 3 or st == TEMPORARILY_UNAVAILABLE})
    return out


def _system(db, now) -> dict:
    runs = [dict(r) for r in db.c.execute("SELECT started, finished, listings, new_listings, analyses, alerts, errors FROM scan_runs WHERE finished IS NOT NULL ORDER BY id DESC LIMIT 40")][::-1]
    day = [dict(r) for r in db.c.execute("SELECT started, finished, errors FROM scan_runs WHERE started>?", (now - DAY,))]
    dur = [(r["finished"] - r["started"]) / 60 for r in day if r["finished"]]
    c = db.c.execute("SELECT v FROM meta WHERE k='copie'").fetchone()
    c = json.loads(c[0]) if c else {}
    return {"last": runs[-1]["started"] if runs else None, "n24": len(day), "err24": sum(r["errors"] or 0 for r in day), "med": round(statistics.median(dur), 1) if dur else None, "rows": db.c.execute("SELECT COUNT(*) FROM listings").fetchone()[0], "ver": os.environ.get("GITHUB_SHA", "")[:7],
            "copie": ("verificată " + time.strftime("%d.%m", time.gmtime(c["ts"] + 7200)) if c.get("ok") else "⚠️ cu probleme") if c else "", "runs": [[time.strftime("%H:%M", time.gmtime(r["started"] + 7200)), round((r["finished"] - r["started"]) / 60, 1), r["listings"], r["new_listings"], r["analyses"], r["alerts"], r["errors"] or 0] for r in runs]}


def _settings(cfg, st) -> list:
    if not cfg:
        return []
    th, pr, d, s = merge(cfg.get("scor"))["praguri"], cfg.get("profit") or {}, cfg.get("defaults") or {}, st.get("settings") or {}
    return [["Profit net minim", f"{th['profit_net_min']:g} lei", "/setari profit 150"], ["Randament minim", f"{th['roi_min']:g}%", "/setari roi 30"], ["Scor minim", f"{th['scor_min']:g}", "/setari scor 65"], ["Încredere minimă", f"{th['incredere_min'] * 100:.0f}%", "/setari incredere 60"],
            ["Transport când nu știu orașul", f"{pr.get('transport', 50):g} lei", "/setari transport 80"], ["Rezervă de risc", f"{float(pr.get('rezerva_risc_pct', 0.05)) * 100:.0f}%", "/setari risc 5"], ["Scădere din prețurile cerute", f"{float(pr.get('reducere_preturi_cerute', 0.1)) * 100:.0f}%", "se schimbă din /propuneri"],
            ["Alerte pe oră, cel mult", str(s.get("max_pe_ora", d.get("max_alerte_pe_ora", 20))), "/setari ora 10"], ["Randament flexibil la profit mare", "pornit" if (cfg.get("reguli") or {}).get("roi_flexibil") else "oprit", "/setari flexibil nu" if (cfg.get("reguli") or {}).get("roi_flexibil") else "/setari flexibil da"], ["Verificarea AI", "pornită" if ai.enabled(cfg) else "oprită", "config.yaml"],
            ["Zona", f"{s.get('zona') or 'toată țara'}" + (f", {s['raza_km']} km" if s.get("zona") and s.get("raza_km") else ""), "/zona pitesti 50"], ["Alertele", "pe pauză" if s.get("pauza") else "pornite", "/pauza · /porneste"]]


def collect(db, health: dict, st=None, cfg=None, now=None, demo=False) -> dict:
    now, st, cfg = int(now or time.time()), st or {}, cfg or {}
    err = []

    def safe(name, fn, default):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 – o secțiune stricată nu le ascunde pe celelalte
            err.append(f"{name}: {type(e).__name__} {str(e)[:80]}")
            return default
    s, items = safe("cifre", lambda: db.stats(30), {}), st.get("jurnal") or []
    money = safe("bani", lambda: capital.summary(items, st.get("settings", {}).get("capital"), now), {})
    fb = s.get("feedback") or {}
    return {
        "now": now, "made": time.strftime("%d.%m.%Y, %H:%M", time.gmtime(now + 7200)), "demo": demo,
        "kpi": {"alerte": s.get("alerte"), "analize": s.get("analize"), "listings": s.get("listings"), "noi": s.get("listings_noi"), "precizie": s.get("precizie"), "voturi": fb.get("good", 0) + fb.get("false", 0), "lat": safe("întârziere", lambda: reports.delay(st.get("lat"), now), None), "net": money.get("net"), "vandute": money.get("vandute", 0), "stoc": money.get("investit"), "instoc": money.get("in_stoc", 0)},
        "deals": safe("oferte", lambda: _deals(db, now), []), "daily": safe("zile", lambda: _daily(db, now), {"l": [], "A": [], "B": [], "C": []}), "cats": safe("categorii", lambda: _categories(db, now), []),
        "perf": safe("surse", lambda: [{"s": SITE.get(p["source"], p["source"] or "—"), "n": p["analize"], "a": p["alerte"] or 0, "up": p["bune"], "down": p["false_"]} for p in db.source_performance(14)], []), "rejected": safe("respinse", lambda: db.rejection_reasons(1), []),
        "auctions": safe("licitații", lambda: [{"t": x[2], "s": x[1], "p": x[3], "m": x[4], "u": x[5] if len(x) > 5 else ""} for x in reversed(st.get("lic_log") or []) if x[0] > now - 30 * DAY]
                         + [{"t": r["title"], "s": "Licitații UE", "p": r["price"], "m": r["median"], "u": r["url"]} for r in db.c.execute("SELECT l.title, l.url, a.price, a.median FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.search='Licitații UE' AND a.alerted=1 AND a.median>a.price AND a.ts>? ORDER BY a.ts DESC LIMIT 30", (now - 30 * DAY,))], []),
        "products": safe("prețuri", lambda: _products(db, now), []), "nproducts": safe("produse", lambda: db.c.execute("SELECT COUNT(*) FROM products").fetchone()[0], 0),
        "saved": [{"t": w.get("t", ""), "u": w.get("u", ""), "p": w.get("p"), "n": w.get("now"), "r": w.get("r"), "g": bool(w.get("gone"))} for w in reversed(st.get("watchlist") or [])],
        "money": money, "stock": [{"t": x["ce"], "p": x["cumparat"], "c": capital.costs(x), "z": max(0, round((now - x["t_cumparat"]) / DAY)), "e": x.get("estimat")} for x in items if capital.gain(x) is None], "flow": safe("flux", lambda: capital.cash_flow(items, 12), []),
        "sim": safe("simulare", lambda: capital.table(capital.from_db(db, now=now)), {"n": 0, "days": 0, "rows": []}),
        "ideas": safe("idei", lambda: opportunity.report(db, now=now, limit=12), []), "lab": safe("laborator", lambda: _lab(db, now), []), "finds": safe("surse noi", lambda: _finds(db), {"sum": "", "rows": []}),
        "arb": {"zone": safe("zone", lambda: opportunity.regions(db, now)[:15], []), "rep": safe("reparații", lambda: opportunity.repairs(db, now)[:15], []), "ue": safe("europa", lambda: _europe(db, now), [])},
        "pl": {k: safe("profit pe " + k, lambda k=k: capital.breakdown(items, k), []) for k in ("categorie", "sursa", "tara")}, "acc": safe("estimări", lambda: capital.accuracy(items), {}), "classes": safe("clase", lambda: [{"g": g, **x} for g, x in sorted(reports.by_class(db, 30, now).items()) if g in "ABCD"], []),
        "proposals": safe("propuneri", lambda: [{"t": r["text"], "b": r["basis"]} for r in learning.pending(db)], []), "decisions": safe("hotărâri", lambda: [learning.line(r) for r in learning.history(db, 12)], []),
        "ai": {"on": ai.enabled(cfg), **safe("ai", lambda: ai.summary(db, 30, now), {})}, "sources": safe("sănătate", lambda: _sources(health or {}, now), []), "system": safe("sistem", lambda: _system(db, now), {"last": None, "n24": 0, "err24": 0, "runs": []}), "settings": safe("setări", lambda: _settings(cfg, st), []), "errors": err}


def render(db, health_state: dict, *, st=None, cfg=None, demo=False, now=None) -> str:
    """Datele intră ca JSON cu „<” scris \\u003c: un titlu de anunț nu poate închide scriptul sau adăuga HTML."""
    data = json.dumps(collect(db, health_state, st, cfg, now, demo), ensure_ascii=False, default=str, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", " ").replace("\u2029", " ")
    html = TEMPLATE.read_text(encoding="utf-8")
    return (html.replace("<h1>Radar Deals</h1>", "<h1>Radar Deals · DATE DEMO</h1>") if demo else html).replace("__DATA__", data)
