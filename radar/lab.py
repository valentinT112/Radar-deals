"""Laboratorul de strategii (Radar 3.0): încearcă pe hârtie reguli noi de cumpărare, pe anunțuri adevărate, fără bani și fără alerte.

Cum se face o încercare corectă:
- hotărârea de cumpărare vede doar ce se știa în dimineața zilei: prețul anunțului și prețul pieței din zilele DINAINTE (`offer`);
- rezultatul se socotește separat, cu prețul pieței de peste o săptămână (`settle`), pe care regula nu l-a văzut;
- nu știm dacă prindeai anunțul și nici la cât s-ar fi vândut de fapt: câștigul e față de prețul CERUT mai târziu, minus costurile. Un anunț dispărut nu e socotit vânzare.

Zilele dinainte de pornirea unei strategii sunt „istoric”; cele de după, „pe hârtie”. Nicio strategie nu ajunge singură în alerte."""
from __future__ import annotations

import statistics
from dataclasses import dataclass

from . import catalog, compare, identify as ident, resale, topics
from .details import full
from .profit import Costs, compute

SCHEMA = """CREATE TABLE IF NOT EXISTS paper(strategy TEXT, listing_id TEXT, day INTEGER, mode TEXT, fp TEXT, state TEXT, topic TEXT, price REAL, med REAL, est REAL, days REAL, later REAL, net REAL, closed INTEGER DEFAULT 0, PRIMARY KEY(strategy, listing_id));
CREATE INDEX IF NOT EXISTS ix_paper ON paper(closed, day);"""
DAY = 86400
WAIT = 7                                         # peste câte zile citim prețul pieței
ROAD, FIX, RISK = 35.0, 0.03, 0.05               # curier, curățat și mărunțișuri, rezervă: aceleași socoteli ca la alerte
MIN_TRADES = 30                                  # sub atâtea încercări nu tragem nicio concluzie


@dataclass(frozen=True)
class Offer:
    """Ce știe regula în clipa hotărârii. Nimic din viitor nu are loc aici."""
    price: float
    med: float                                   # mediana cerută, din zilele dinainte
    low: float                                   # sfertul ieftin (p25)
    n: int                                       # câte anunțuri la fel erau pe piață
    topic: str
    state: str
    net: float                                   # câștigul estimat, după costuri
    roi: float
    days: float | None                           # cât durează revânzarea, din viteza categoriei
    drop: float = 0.0                            # cu cât și-a scăzut deja prețul vânzătorul (0–1)

    @property
    def ratio(self) -> float:
        return self.price / self.med


@dataclass(frozen=True)
class Strategy:
    key: str
    name: str
    hypothesis: str
    take: object                                 # regula: Offer → bool


STRATEGIES = [Strategy(*x) for x in (
    ("acum", "Regulile de azi", "câștig de cel puțin 100 lei și randament de 25%", lambda o: o.net >= 100 and o.roi >= 25),
    ("sub60", "Sub 60% din piață", "diferența mare acoperă orice surpriză, chiar dacă sunt mai puține", lambda o: o.ratio <= 0.60 and o.net >= 60),
    ("rapide", "Produse rapide, marjă mică", "la ce se vinde în câteva zile ajunge un randament de 12%, pentru că banii se învârt", lambda o: o.days is not None and o.days <= 7 and o.roi >= 12 and o.net >= 60),
    ("roi", "Randament mare", "cele cu randament de peste 50% merită chiar și la câștig mic în lei", lambda o: o.roi >= 50 and o.net >= 40),
    ("scumpe", "Produse scumpe", "peste 2.500 lei, un randament de 12% înseamnă deja sute de lei dintr-o singură vânzare", lambda o: o.price >= 2500 and o.roi >= 12 and o.net >= 300),
    ("ieftinite", "Anunțuri care au scăzut prețul", "cine a tăiat deja 10% din preț se grăbește și mai lasă", lambda o: o.drop >= 0.10 and o.roi >= 15 and o.net >= 80),
    ("sigure", "Piață foarte clară", "cu 20 de anunțuri la fel, prețul e sigur și ajunge randament de 18%", lambda o: o.n >= 20 and o.roi >= 18 and o.net >= 100),
    ("noi", "Noi și resigilate sub piață", "un produs nou se vinde mai ușor, deci ajunge randament de 15%", lambda o: o.state in ("nou", "resigilat") and o.roi >= 15 and o.net >= 80))]
BY_KEY = {s.key: s for s in STRATEGIES}


def money(price: float, low: float, med: float) -> tuple:
    """(revânzare prudentă, câștig net, randament), cu aceeași formulă ca la alerte."""
    resale_ = (low + med) / 2 * 0.9
    r = compute(price, resale_, costs=Costs(transport=ROAD, reparatii=FIX * resale_), risk_pct=RISK)
    return resale_, r.profit_net, r.roi


def market(db, day: int, fresh=4) -> dict:
    """Prețul pieței cunoscut în dimineața zilei `day`: cea mai nouă notare de DINAINTE, de cel mult `fresh` zile. {(fp, stare): (n, p25, mediană)}"""
    out = {}
    for r in db.c.execute("SELECT fp, state, n, p25, med FROM product_prices WHERE day<? AND day>=? ORDER BY day", (day, day - fresh)):
        out[r["fp"], r["state"]] = (r["n"], r["p25"], r["med"])
    return out


def offers(db, day: int, paces=None) -> list:
    """Anunțurile apărute sau ieftinite în ziua `day`, cu ce se știa atunci: [(listing_id, fp, Offer)]. Prețul e cel din ziua aceea, nu cel de acum."""
    known, t0, out = market(db, day), day * DAY, []
    if not known:
        return []
    fps, paces = {fp for fp, _ in known}, paces if paces is not None else {}
    cuts = {}
    for r in db.c.execute("SELECT listing_id, price, ts FROM listing_snapshots WHERE ts<? AND ts>=? ORDER BY ts", (t0 + DAY, t0 - 30 * DAY)):
        cuts.setdefault(r["listing_id"], []).append(r["price"])
    for r in db.c.execute("""SELECT id, title, facts, first_price, condition, search, first_seen FROM listings WHERE source='olx.ro' AND first_price>=150 AND first_seen<?
            AND (first_seen>=? OR id IN (SELECT listing_id FROM listing_snapshots WHERE ts>=? AND ts<?))""", (t0 + DAY, t0, t0, t0 + DAY)):
        idt = ident.identify(full(r["title"] or "", r["facts"]))
        fp, state = idt.fingerprint, compare.state_of(r["title"], r["condition"] or "") or "folosit"
        if fp not in fps or idt.broken or idt.high_risk or idt.gaps or state == "defect" or ident.vehicle(r["title"] or "", idt) or (fp, state) not in known:
            continue
        n, low, med = known[fp, state]
        seen = cuts.get(r["id"]) or [r["first_price"]]
        price, t = seen[-1], topics.of("", r["title"])
        if r["first_seen"] < t0 and price > 0.98 * max(seen):                 # mai vechi: se întoarce doar în ziua în care s-a ieftinit, nu când s-a mișcat cursul
            continue
        if n < 5 or not 0.25 * med <= price <= med:                          # sub un sfert din preț e aproape mereu altceva
            continue
        if t not in paces:
            paces[t] = resale.pace(db, t).get("x")
        res, net, roi = money(price, low, med)
        out.append((r["id"], fp, Offer(price, med, low, n, t, state, net, roi, resale.days_until(0.5, res / med, paces[t], True) if paces[t] else None, 1 - price / max(seen))))
    return out


def run_day(db, day: int, mode: str) -> int:
    """Trece toate strategiile prin anunțurile unei zile și notează cumpărările pe hârtie."""
    n = 0
    for lid, fp, o in offers(db, day):
        for s in STRATEGIES:
            if s.take(o):
                n += db.c.execute("INSERT OR IGNORE INTO paper(strategy, listing_id, day, mode, fp, state, topic, price, med, est, days) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                  (s.key, lid, day, mode, fp, o.state, o.topic, o.price, o.med, round(o.net, 2), o.days)).rowcount
    return n


def settle(db, today: int) -> int:
    """Închide pozițiile de acum o săptămână, cu prețul pieței de ATUNCI încolo. Fără un preț nou, poziția rămâne fără rezultat."""
    n = 0
    for r in db.c.execute("SELECT strategy, listing_id, day, fp, state, price FROM paper WHERE closed=0 AND day<=?", (today - WAIT,)).fetchall():
        m = db.c.execute("SELECT p25, med FROM product_prices WHERE fp=? AND state=? AND day>=? AND day<=? ORDER BY day LIMIT 1", (r["fp"], r["state"], r["day"] + WAIT - 1, r["day"] + WAIT + 3)).fetchone()
        if not m and today < r["day"] + WAIT + 3:
            continue                                                          # poate apare mâine un preț
        net = money(r["price"], m["p25"], m["med"])[1] if m else None
        db.c.execute("UPDATE paper SET closed=1, later=?, net=? WHERE strategy=? AND listing_id=?", (m["med"] if m else None, round(net, 2) if m else None, r["strategy"], r["listing_id"]))
        n += 1
    return n


def step(db, now=None, back=8) -> dict:
    """O dată pe zi: ziua încheiată intră pe hârtie, iar pozițiile vechi primesc rezultatul. La prima rulare trece și prin istoric."""
    today = catalog.day(now)
    start = db.keep_get("lab_start", 10 ** 9, now)
    made = 0
    if start is None:
        first = db.c.execute("SELECT MIN(day) FROM product_prices").fetchone()[0]
        for d in range(max((first or today) + 1, today - back), today - 1):
            made += run_day(db, d, "istoric")
        db.keep_put("lab_start", today - 1, now)
        start = today - 1
    last = db.keep_get("lab_zi", 10 ** 9, now) or start - 1
    for d in range(max(start, last + 1), today):                              # doar zile încheiate
        made += run_day(db, d, "hartie")
        db.keep_put("lab_zi", d, now)
    done = settle(db, today)
    db.c.execute("DELETE FROM paper WHERE day<?", (today - 180,))
    return {"cumparate": made, "inchise": done}


def results(db, mode=None, days=90, now=None) -> list:
    """Pe strategii: câte încercări, câte pe plus, câștigul la mijloc, cele mai slabe 10%, randamentul și cât aduc 1.000 de lei pe lună."""
    out, lo = [], catalog.day(now) - days
    for s in STRATEGIES:
        q = db.c.execute(f"SELECT * FROM paper WHERE strategy=? AND day>=? {'AND mode=?' if mode else ''}", (s.key, lo, *([mode] if mode else []))).fetchall()
        done = [r for r in q if r["net"] is not None]
        nets, x = sorted(r["net"] for r in done), {"key": s.key, "name": s.name, "why": s.hypothesis, "n": len(q), "done": len(done), "open": sum(not r["closed"] for r in q), "est": round(statistics.median(r["est"] for r in q)) if q else None}
        if done:
            cost = sum(r["price"] + ROAD for r in done)
            timed = [r for r in done if r["days"]]
            wait = sum((r["days"] + WAIT / 2) * r["price"] for r in timed) / sum(r["price"] for r in timed) if timed else None      # zile cât stau blocați banii, plus câteva zile de curier
            x.update(win=round(100 * sum(v > 0 for v in nets) / len(nets)), net=round(statistics.median(nets)), bad=round(nets[len(nets) // 10]), roi=round(100 * sum(nets) / cost, 1), days=round(wait, 1) if wait else None,
                     month=round(1000 * sum(nets) / cost * 30 / wait) if wait else None, capital=round(statistics.median(r["price"] for r in done)))
        out.append(x)
    return out


def verdict(x: dict, base: dict) -> str:
    """Ce se poate spune cinstit despre o strategie, față de regulile de azi."""
    if x.get("done", 0) < MIN_TRADES:
        return f"prea devreme: {x.get('done', 0)} din {MIN_TRADES} încercări cu rezultat"
    if x["key"] == "acum":
        return "termenul de comparație"
    if x["win"] < 75 or x["net"] <= 0:
        return "nu merge: prea multe pe minus"
    a, b = x.get("month"), base.get("month")
    if a is None or b is None or base.get("done", 0) < MIN_TRADES:
        return "pe plus, dar încă nu o pot compara cu regulile de azi"
    return "mai bună decât regulile de azi: merită urmărită pe hârtie" if a > 1.15 * b else "cam la fel ca regulile de azi" if a > 0.85 * b else "pe plus, dar sub regulile de azi"


def text(db, fmt, now=None) -> str:
    """Raportul /laborator. Arată care regulă e mai bună decât cea de azi, nu cât ai câștiga: pe hârtie prinzi fiecare anunț, în realitate nu.
    Cifrele unei reguli apar abia de la MIN_TRADES rezultate; 3 din 3 pe plus nu înseamnă nimic."""
    out = []
    for mode, title in (("hartie", "📄 PE HÂRTIE, de la pornirea laboratorului"), ("istoric", "🗂 PE ISTORIC, cu prețurile știute în fiecare zi")):
        rows = [x for x in results(db, mode, now=now) if x["n"]]
        if not rows:
            continue
        base, known = next((x for x in rows if x["key"] == "acum"), {}), [x for x in rows if x["done"] >= MIN_TRADES]
        out.append(title)
        for x in sorted(known, key=lambda x: -(x.get("month") or 0)):
            out.append(f"• {x['name']} ({x['why']})\n   {x['n']} cumpărate pe hârtie, {x['done']} cu rezultat: {x['win']}% pe plus, {fmt(x['net'])} lei la mijloc, cea mai slabă zecime sub {fmt(x['bad'])}"
                       + (f"; banii lucrează de {x['month'] / base['month']:.1f} ori față de regulile de azi" if x.get("month") and base.get("month") and base["done"] >= MIN_TRADES and x["key"] != "acum" else "") + f"\n   → {verdict(x, base)}")
        if new := sorted((x for x in rows if x not in known), key=lambda x: -x["done"]):
            out.append(f"Prea devreme pentru o concluzie (trebuie {MIN_TRADES} de rezultate; vin după {WAIT} zile):\n" + "\n".join(f"• {x['name']}: {x['n']} {'cumpărat' if x['n'] == 1 else 'cumpărate'}, {x['done']} cu rezultat" for x in new))
    if not out:
        return "🧪 Laboratorul pornește după prima zi cu prețuri notate."
    return ("🧪 LABORATORUL DE STRATEGII\nReguli încercate pe anunțuri reale, fără bani și fără alerte.\n\n" + "\n".join(out)
            + "\n\nRezultatul e prețul cerut pe piață după o săptămână, minus 10% și costuri; nu e o vânzare. Pe hârtie prinzi fiecare anunț, în realitate cam 3 din 10, iar o parte pică la citirea lui. Nicio regulă nu intră în alerte fără acordul tău.")
