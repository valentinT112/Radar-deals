"""Imobiliare din Argeș (OLX): apartamente și terenuri intravilane, comparate pe metru pătrat cu altele la fel din același oraș."""
from __future__ import annotations

import json
import re
import statistics
import time

from .models import norm_text
from .vehicle import num

PATHS = {"ap": "imobiliare/apartamente-garsoniere-de-vanzare/arges-judet", "teren": "imobiliare/terenuri/arges-judet"}
ROOMS = {1163: 1, 1165: 2, 1167: 3, 1169: 4}
ZONES = [(n, re.compile(rf"\b(?:{rx})\b")) for n, rx in [
    ("Trivale", "trivale"), ("Găvana", r"gavana(?: ?[123])?"), ("Prundu", "prundu"), ("Craiovei", "craiovei"), ("Exercițiu", "exercitiu"), ("Banat", "banat"), ("Tudor Vladimirescu", "tudor vladimirescu"),
    ("Războieni", "razboieni"), ("Frații Golești", "fratii golesti"), ("Negru Vodă", "negru voda"), ("Popa Șapcă", "popa sapca"), ("Nord", "nord"), ("Calea București", "calea bucuresti"), ("Ultracentral", "ultracentral"),
    ("Robea", "robea"), ("Visoi", "visoi"), ("Grui", "grui")]]
# mulți pun „Pitești” la un teren din Smeura sau la un apartament din Ștefănești: localitatea din titlu bate câmpul
PLACES = [(n, re.compile(rf"\b(?:{rx})\b")) for n, rx in [
    ("Smeura", "smeura"), ("Budeasa", "budeasa"), ("Bradu", "bradu"), ("Geamăna", "geamana"), ("Albota", "albota"), ("Mărăcineni", "maracineni"), ("Ștefănești", "stefanesti|valea mare"), ("Bascov", "bascov"), ("Micești", "micesti|purcareni"),
    ("Moșoaia", "mosoaia|hintesti"), ("Băiculești", "baiculesti|manicesti"), ("Merișani", "merisani"), ("Oarja", "oarja"), ("Clucereasa", "clucereasa"), ("Țițești", "titesti|bucsenesti"), ("Colibași", "colibasi"), ("Călinești", "calinesti"),
    ("Topoloveni", "topoloveni"), ("Turcești", "turcesti"), ("Costești", "costesti"), ("Cotmeana", "cotmeana"), ("Rucăr", "rucar"), ("Dâmbovicioara", "dambovicioara"), ("Schitu Golești", "schitu golesti"), ("Bughea", "bughea"), ("Mioveni", "mioveni"),
    ("Câmpulung", "campulung"), ("Curtea de Argeș", "curtea de arges")]]
BAD = re.compile(r"\b(cota ?(?:parte|indiviza)|uzufruct|nuda proprietate|licitati\w*|executare silita|cumpar|caut|inchiri\w*|schimb (?:doar|numai)|cesiune|apartamente disponibile|pret(?:uri)? (?:de la|incepand)|incepand (?:de la|cu)|"
                 r"demisol|subsol|mansard\w*|garaj|fara acte|neintabulat|camin(?:ul)? de nefamilisti|fost camin)\b")
MANY = re.compile(r"\b(apartamente|garsoniere|terenuri|loturi|parcele)\b")     # anunț pentru mai multe: prețul e „de la”
FREE_LAND = re.compile(r"\b(extravilan|padure|arabil|lot(?:uri)? (?:de la|intre)|parcele|cota|licitati\w*|concesiun\w*|inchiri\w*|schimb (?:doar|numai))\b")
SCHEMA = """CREATE TABLE IF NOT EXISTS imob(url TEXT PRIMARY KEY, kind TEXT, city TEXT, zone TEXT, rooms INTEGER, m REAL, eur REAL, ppm REAL, era TEXT, floor TEXT, plan TEXT, biz INTEGER, title TEXT,
  warn TEXT, was REAL, ts INTEGER, first INTEGER, ev INTEGER DEFAULT 0, sent REAL);
CREATE INDEX IF NOT EXISTS ix_imob ON imob(kind, city, rooms);"""
COLS = ("url", "kind", "city", "zone", "rooms", "m", "eur", "ppm", "era", "floor", "plan", "biz", "title", "warn")
WARN = [("confort 2 sau 3", r"\b(confort|conf|cf)\.? ?(2|3|ii|iii)\b"), ("ultimul etaj", r"\bultimul etaj\b|\betaj(?:ul)? 4 ?(?:din|/) ?4\b|\bacoperis\b"), ("nerenovat", r"\b(nerenovat|necesita renovare|de renovat|necesita (?:imbunatatiri|reparatii))\b"),
        ("fără centrală", r"\bfara centrala\b"), ("ocupat de chiriași", r"\bchiriasi?\b")]
WARN = [(n, re.compile(rx)) for n, rx in WARN]


def ads(html: str) -> list:
    """Anunțurile din datele paginii OLX."""
    m = re.search(r'window\.__PRERENDERED_STATE__\s*=\s*("(?:[^"\\]|\\.)*")', html or "")
    try:
        return json.loads(json.loads(m.group(1)))["listing"]["listing"]["ads"] or []
    except (AttributeError, KeyError, TypeError, ValueError):
        return []


def parse(a: dict, kind: str) -> dict | None:
    p = {str(x.get("key")): x.get("normalizedValue") or x.get("value") for x in a.get("params") or [] if isinstance(x, dict)}
    title = " ".join(str(a.get("title") or "").split())
    desc = re.sub(r"<[^>]+>", " ", str(a.get("description") or ""))
    t, d = norm_text(title), norm_text(desc)
    pr = (a.get("price") or {}).get("regularPrice") or {}
    eur, m, city = pr.get("value"), num(p.get("m")), (a.get("location") or {}).get("cityName") or ""
    if pr.get("currencyCode") == "RON" and eur:
        eur = eur / 5.1
    if not eur or not m or not city or not str(a.get("url") or "").startswith("https://www.olx.ro/"):
        return None
    if MANY.search(t):
        return None
    spot = [n for n, rx in PLACES if rx.search(t)]
    if len(spot) > 1:
        spot = [n for n in spot if norm_text(n) != norm_text(city)]
    if spot and norm_text(spot[0]) != norm_text(city):
        city = spot[0]
    both = t + " . " + d
    out = {"url": a["url"].split("?")[0], "kind": kind, "city": city, "title": title[:140], "biz": int(bool(a.get("isBusiness"))), "floor": str(p.get("floor") or ""), "plan": str(p.get("compartimentare") or ""),
           "era": {"inainte-de-1977": "vechi", "1977-1990": "vechi", "1990-2000": "vechi", "dupa-2000": "nou"}.get(p.get("constructie"), ""), "rooms": 0, "zone": "", "warn": ""}
    if kind == "ap":
        rooms = ROOMS.get((a.get("category") or {}).get("id"))
        if not rooms or not 15 <= m <= 250 or eur < 8000 or p.get("floor") in ("mansarda", "demisol") or BAD.search(t) or BAD.search(d[:1200]):
            return None
        if not out["era"] and re.search(r"\b(bloc nou|constructie noua|constructie 20[12]\d|bloc(?:ul)? (?:din )?20[012]\d|ansamblu)\b", both):
            out["era"] = "nou"
        # cartierul din titlu e sigur; din descriere îl luăm doar dacă e unul singur
        hit = [n for n, rx in ZONES if rx.search(t)] or [n for n, rx in ZONES if rx.search(d[:900])]
        out.update(rooms=rooms, zone=hit[0] if len(hit) == 1 else "", warn=", ".join(n for n, rx in WARN if rx.search(both)))
    else:
        if p.get("extravilan_interavilan") != "intravilan" or not 200 <= m <= 6000 or FREE_LAND.search(t) or FREE_LAND.search(d[:600]):
            return None
        if eur <= 250:                                    # „50 €” la un teren înseamnă 50 € pe metru
            eur = eur * m
        if eur < 1500:
            return None
        hit = [n for n, rx in ZONES if rx.search(t)] or [n for n, rx in ZONES if rx.search(d[:500])]
        out["zone"] = hit[0] if len(hit) == 1 else ""
    out.update(m=float(m), eur=round(eur), ppm=round(eur / m, 1))
    return out


def save(db, rows, now=None) -> int:
    now, n = int(now or time.time()), 0
    for a in rows:
        old = db.c.execute("SELECT eur FROM imob WHERE url=?", (a["url"],)).fetchone()
        if old is None:
            db.c.execute(f"INSERT INTO imob({','.join(COLS)},ts,first) VALUES({','.join('?' * (len(COLS) + 2))})", (*[a[c] for c in COLS], now, now))
            n += 1
        else:                                              # la o scădere de cel puțin 5% îl judecăm din nou
            cut = a["eur"] <= 0.95 * old[0]
            db.c.execute("UPDATE imob SET eur=?, ppm=?, m=?, title=?, warn=?, ts=?, was=CASE WHEN ? THEN ? ELSE was END, ev=CASE WHEN ? THEN 0 ELSE ev END WHERE url=?",
                         (a["eur"], a["ppm"], a["m"], a["title"], a["warn"], now, cut, old[0], cut, a["url"]))
    return n


def similar(a: dict, c: dict) -> bool:
    if c["url"] == a["url"] or c["kind"] != a["kind"] or c["city"] != a["city"] or abs(c["m"] - a["m"]) < 0.5 and abs(c["eur"] - a["eur"]) < 0.03 * a["eur"]:
        return False                                       # același apartament pus de două agenții nu e o dovadă în plus
    if a["kind"] == "teren":
        return 0.5 * a["m"] <= c["m"] <= 2 * a["m"]
    if c["rooms"] != a["rooms"] or not 0.8 * a["m"] <= c["m"] <= 1.25 * a["m"]:
        return False
    return c["era"] == a["era"] or c["era"] != "nou" and a["era"] != "nou"        # un bloc nou nu ridică prețul unuia vechi


def judge(db, a: dict, days=45, now=None) -> dict | None:
    """{med, n, where, below}: mediana prețului pe metru; întâi din același cartier, dacă sunt destule."""
    cut = int(now or time.time()) - days * 86400
    pool = [dict(r) for r in db.c.execute("SELECT * FROM imob WHERE kind=? AND city=? AND ts>=?", (a["kind"], a["city"], cut))]
    comps, seen = [], set()
    for c in sorted(pool, key=lambda c: c["zone"] != a["zone"]):      # întâi cele din același cartier, ca dublurile fără cartier să nu le scoată
        k = (round(c["m"]), round(c["eur"], -3))
        if similar(a, c) and k not in seen:
            seen.add(k)
            comps.append(c)
    near = [c for c in comps if a["zone"] and c["zone"] == a["zone"]]
    use, where = (near, f"{a['city']}, {a['zone']}") if len(near) >= 6 else (comps, a["city"])
    if a["kind"] == "teren" and a["city"] == "Pitesti" and use is not near:
        return None                                        # în Pitești un teren valorează 30 sau 300 €/m² după cartier
    if len(use) < (6 if a["kind"] == "ap" else 5):
        return None
    med = statistics.median(c["ppm"] for c in use)
    best = sorted(use, key=lambda c: abs(c["ppm"] - med))[:3]
    return {"med": med, "n": len(use), "where": where, "below": (1 - a["ppm"] / med) * 100, "best": best}


def good(a: dict, j: dict) -> str:
    """„chilipir”, „ieftinit” sau "". Sub 45% (apartamente) sau 30% (terenuri) din piață e aproape sigur altceva: acte, cotă, țeapă."""
    if j["below"] > (50 if a["kind"] == "ap" else 60):
        return ""
    if j["below"] >= (18 if a["kind"] == "ap" else 35):
        return "chilipir"
    return "ieftinit" if a.get("was") and a["eur"] <= 0.93 * a["was"] and j["below"] >= 8 else ""


FLOOR = lambda f: "" if not f else "parter" if f == "parter" else f"etaj {f[3:]}" if f.startswith("fl_") else f


def card(a: dict, j: dict, why: str, fmt) -> str:
    from html import escape as e
    ap = a["kind"] == "ap"
    what = ({1: "Garsonieră"}.get(a["rooms"], f"{a['rooms']}{'+' if a['rooms'] == 4 else ''} camere") if ap else "Teren intravilan") + f" · {a['m']:.0f} m²"
    out = [("🟢 <b>Sub prețul zonei</b>" if why == "chilipir" else "📉 <b>Preț scăzut</b>") + f" · {round(j['below'])}% mai ieftin pe metru", f"<b>{e(a['title'])}</b>",
           f"💰 <b>{fmt(a['eur'])} €</b>" + (f" (era {fmt(a['was'])} €)" if a.get("was") and a["was"] > a["eur"] else "") + f" · {fmt(a['ppm'])} €/m²",
           f"📊 În zonă se cere ~{fmt(j['med'])} €/m² ({j['n']} anunțuri, {e(j['where'])})",
           "🏠 " + " · ".join(x for x in (what, FLOOR(a["floor"]), a["plan"], {"nou": "bloc nou", "vechi": "bloc vechi"}.get(a["era"], "")) if x),
           ("👤 Proprietar" if not a["biz"] else "🏢 Agenție") + f" · 📍 {e(a['city'])}" + (f", {e(a['zone'])}" if a["zone"] else "")]
    if a.get("warn"):
        out.append("⚠️ Din anunț: " + e(a["warn"]))
    if j["below"] >= 35:
        out.append("⚠️ Mult sub piață: verifică actele înainte de orice avans.")
    out.append(f"<a href=\"{e(a['url'])}\"><b>Deschide anunțul</b></a>")
    out.append("<blockquote expandable>Comparat cu\n" + "\n".join(f"• {fmt(c['eur'])} € · {c['m']:.0f} m² · {fmt(c['ppm'])} €/m² – {e(c['url'])}" for c in j["best"])
               + "\nPrețuri cerute, nu de vânzare. Starea, actele și etajul le verifici tu.</blockquote>")
    return "\n".join(out)


def prune(db, now=None):
    from . import archive
    archive.move(db, "imob", "ts<?", (int(now or time.time()) - 60 * 86400,))
