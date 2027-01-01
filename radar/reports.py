"""Texte pentru Telegram: raportul săptămânii, evoluția prețului, produsele subevaluate și produsele salvate care se ieftinesc."""
from __future__ import annotations

import statistics
import time

from . import ai, capital, catalog, learning, opportunity, survey

DAY = 86400
BARS = "▁▂▃▄▅▆▇█"


def spark(values: list) -> str:
    """Un grafic mic dintr-un singur rând."""
    lo, hi = min(values), max(values)
    return "".join(BARS[round((v - lo) / (hi - lo) * 7)] if hi > lo else BARS[3] for v in values)


def evolution(db, idt, fmt, now=None) -> str:
    """/evolutie iphone 13 128gb: prețul cerut, zi cu zi."""
    now = now or time.time()
    fp = idt.fingerprint
    if not fp:
        return "Scrie produsul întreg, cu tot cu memorie sau mărime. Exemplu: /evolutie iphone 13 128gb"
    out = []
    for state, name in (("folosit", "folosit"), ("resigilat", "resigilat"), ("nou", "nou")):
        h = catalog.history(db, fp, state, days=60, now=now)
        if h:
            med = [x[2] for x in h][-30:]
            t = catalog.trend(db, fp, state, now=now)
            out.append(f"{name}: {spark(med)} {fmt(med[0])} → {fmt(med[-1])} lei · {h[-1][1]} anunțuri" + (f" · {'+' if t > 0 else ''}{t:.0f}% în ultimele săptămâni" if t is not None else f" · {len(h)} {'zi notată' if len(h) == 1 else 'zile notate'}, prea puține pentru o tendință"))
    sp = survey.speed(db, fp, now=now)
    if sp and sp["level"] == "produs":
        out.append(f"⏱ jumătate din anunțuri dispar în ~{sp['days']:.0f} zile (vândut sau retras, din {sp['n']} urmărite)")
    return f"📈 {opportunity.label(db, fp)}\n" + "\n".join(out) + "\n\nSunt prețuri cerute în anunțuri, nu vânzări." if out else "Nu am notat încă prețul acestui produs. Îl notez zilnic când văd cel puțin 3 anunțuri identice."


def under(db, fmt, now=None) -> str:
    """/subevaluate: produsele care apar des sub piață și cele care se vând repede."""
    a, b = opportunity.frequent(db, now=now)[:6], opportunity.fast(db, now=now)[:6]
    if not a and not b:
        return "Încă nu am destule date. Lista se umple după câteva zile de măsurători."
    line = lambda x: f"• {x['title']}: {x['evidence']}; câștig posibil ~{fmt(x['profit'])} lei, cu ~{fmt(x['capital'])} lei"
    return "\n\n".join((["🎯 Apar des sub piață\n" + "\n".join(map(line, a))] if a else []) + (["⚡ Se vând repede\n" + "\n".join(map(line, b))] if b else []))


def by_class(db, days=7, now=None) -> dict:
    """Pe clase: câte alerte, voturi bune și false, câte au dispărut din cele verificate."""
    cut, out = int(now or time.time()) - days * DAY, {}
    for r in db.c.execute("""SELECT a.grade, a.listing_id, (SELECT MIN(c.active) FROM alert_checks c WHERE c.listing_id=a.listing_id AND c.active IS NOT NULL) alive,
            (SELECT f.action FROM deal_feedback f WHERE f.listing_id=a.listing_id AND f.action IN ('good','false') ORDER BY f.ts DESC LIMIT 1) vote
            FROM deal_analyses a WHERE a.alerted=1 AND a.ts>? AND a.grade IS NOT NULL GROUP BY a.listing_id""", (cut,)):
        g = out.setdefault(r["grade"], {"n": 0, "up": 0, "down": 0, "seen": 0, "gone": 0})
        g["n"] += 1
        g["up"] += r["vote"] == "good"
        g["down"] += r["vote"] == "false"
        g["seen"] += r["alive"] is not None
        g["gone"] += r["alive"] == 0
    return out


def delay(lat: list, now=None, days=7):
    """Minute de la publicare până la alertă: (mijlocul, câte)."""
    v = [m for t, m in lat or [] if t > (now or time.time()) - days * DAY]
    return (round(statistics.median(v)), len(v)) if v else None


def weekly(db, st, fmt, now=None, auctions=()) -> str:
    """Duminică seara: ce s-a trimis, cât de bine, câți bani, ce a învățat botul și ce oportunități noi vede."""
    now = now or time.time()
    c, out = by_class(db, now=now), ["🗓 Raportul săptămânii"]
    total = sum(x["n"] for x in c.values())
    if total:
        up, down = sum(x["up"] for x in c.values()), sum(x["down"] for x in c.values())
        out.append(f"📨 {total} alerte: " + ", ".join(f"{c[g]['n']} clasa {g}" for g in "ABC" if g in c) + (f"\n👍 {up} · 👎 {down}: precizie {up * 100 // (up + down)}% după voturile tale" if up + down else "\nFără voturi: 👍 și 👎 sub alerte mă ajută să învăț."))
        seen = [f"{g}: {c[g]['gone']} din {c[g]['seen']}" for g in "ABC" if g in c and c[g]["seen"] >= 3]
        if seen:
            out[-1] += "\nAu dispărut în 1–3 zile (vândute sau retrase): " + ", ".join(seen)
    else:
        out.append("📨 Nicio alertă săptămâna asta.")
    if d := delay(st.get("lat"), now):
        out.append(f"⏱ De la publicare până la alertă: {d[0]} minute la jumătate dintre ele ({d[1]} măsurate)")
    items = st.get("jurnal") or []
    if items:
        s, flow = capital.summary(items, now=now), capital.cash_flow(items, 2)
        out.append(f"💰 Câștig net realizat până acum: {fmt(s['net'])} lei. În stoc: {s['in_stoc']} produse, {fmt(s['investit'])} lei" + (f"\nLuna asta: cheltuit {fmt(flow[-1][1])}, încasat {fmt(flow[-1][2])} lei" if flow else ""))
    wait = learning.pending(db)
    bad = [r for r in db.c.execute("SELECT a.search s, COUNT(DISTINCT f.listing_id) n FROM deal_feedback f JOIN deal_analyses a ON a.id=f.analysis_id WHERE f.action='false' AND f.ts>? GROUP BY a.search ORDER BY n DESC LIMIT 2", (int(now) - 7 * DAY,)) if r["n"] >= 2]
    learned = [f"cele mai multe 👎: {', '.join(f'{r['s']} ({r['n']})' for r in bad)}"] * bool(bad) + [f"{len(wait)} propuneri te așteaptă: /propuneri"] * bool(wait)
    a = ai.summary(db, 7, now=now)
    learned += [f"AI: a citit {a['citite']} anunțuri, a coborât {a['coborate']}, {a['citate_inventate']} citate inventate aruncate, cost {a['cost_usd']:.2f} $"] * bool(a["citite"])
    if learned:
        out.append("🧠 Ce am învățat: " + "; ".join(learned))
    out.append("💡 Oportunități\n\n" + opportunity.text(opportunity.report(db, now=now, limit=5, auctions=auctions), fmt))
    return "\n\n".join(out)


MONTHS = ("ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie")


def monthly(db, st, fmt, month: str) -> str:
    """Pe 1 ale lunii: luna încheiată, în bani adevărați, apoi ce a făcut botul și ce strategii merg pe hârtie."""
    from . import lab
    y, m = int(month[:4]), int(month[5:7])
    t0 = time.mktime((y, m, 1, 0, 0, 0, 0, 0, 0)) - 7200
    t1 = time.mktime((y + (m == 12), m % 12 + 1, 1, 0, 0, 0, 0, 0, 0)) - 7200
    r, out = capital.month_report(st.get("jurnal") or [], month), [f"🗓 Luna {MONTHS[m - 1]} {y}"]
    if r["cumparate"] or r["vandute"]:
        out.append(f"💰 Cumpărate: {r['cumparate']} ({fmt(r['cheltuit'])} lei) · vândute: {r['vandute']} · câștig net realizat: {fmt(r['net'])} lei" + (f" ({r['roi']}%)" if r["roi"] is not None else "")
                   + "".join(f"\n• {n}: {fmt(net)} lei din {k}" for n, k, net, _, _ in r["categorii"][:5]))
    else:
        out.append("💰 Nu ai notat nicio cumpărare sau vânzare. Fără ele văd doar estimări: apasă 🛒 sub alerta din care cumperi, apoi /vandut 1 PREȚ.")
    g = {x[0]: x[1] for x in db.c.execute("SELECT grade, COUNT(DISTINCT listing_id) FROM deal_analyses WHERE alerted=1 AND ts>=? AND ts<? AND grade IS NOT NULL GROUP BY grade", (t0, t1))}
    v = {x[0]: x[1] for x in db.c.execute("SELECT action, COUNT(DISTINCT listing_id) FROM deal_feedback WHERE ts>=? AND ts<? AND action IN ('good','false') GROUP BY action", (t0, t1))}
    sent = db.c.execute("SELECT COUNT(DISTINCT listing_id) FROM deal_analyses WHERE alerted=1 AND ts>=? AND ts<?", (t0, t1)).fetchone()[0]
    if sent and not g:
        out.append(f"📨 Ți-am trimis {fmt(sent)} alerte. Clasele A, B și C există abia din ianuarie, deci pentru luna asta nu pot spune câte erau sigure.")
    if g:
        out.append("📨 Alerte: " + ", ".join(f"{g[k]} clasa {k}" for k in "ABC" if k in g) + (f" · voturi 👍 {v.get('good', 0)}, 👎 {v.get('false', 0)}" if v else " · niciun vot"))
    rows = [x for x in lab.results(db, "hartie") if x.get("done", 0) >= lab.MIN_TRADES]
    base = next((x for x in rows if x["key"] == "acum"), {})
    if better := [x["name"] for x in rows if "merită urmărită" in lab.verdict(x, base)]:
        out.append(f"🧪 Pe hârtie merg mai bine decât regulile de azi: {', '.join(better)}. Detalii: /laborator. Nu le pornesc fără acordul tău.")
    return "\n\n".join(out)
