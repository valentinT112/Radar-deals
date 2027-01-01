"""Oportunități noi, nu doar produse: ce se vinde repede, ce apare des sub piață, unde e mai ieftin, ce se scumpește, ce e de sezon.

Totul iese din datele botului, cu dovezile scrise lângă. Nimic nu se cumpără singur; recomandarea e pentru tine.
Câștigul „posibil” e calculat la fel ca la alerte (preț cerut −10%, 5% rezervă); nu e profit realizat."""
from __future__ import annotations

import statistics
import time
from collections import defaultdict

from . import catalog, identify as ident, survey, topics
from .details import full
from .models import norm_text
from .names import pretty

DAY = 86400
# sezonul e o ipoteză din experiența generală, până strângem un an de date proprii: (luni în care cererea crește, cuvinte, ce înseamnă)
SEASON = [((3, 4, 5, 6), r"bicicl|trotinet|atv|motocicl|scuter|motocoas|tuns iarba", "bicicletele, trotinetele, motoarele și uneltele de grădină"), ((9, 10, 11), r"drujb|motoferastrau|despicator|soba|centrala|aerotermi|generator", "drujbele, generatoarele și încălzirea"),
          ((6, 7, 8), r"aer conditionat|ventilator|piscin|gratar|cort|lada frigorific", "aerul condiționat, grătarele și ce ține de vacanță"), ((11, 12), r"playstation|xbox|nintendo|lego|ps5|ps4|trenulet", "consolele și jucăriile"), ((8, 9), r"laptop|tablet|ghiozdan|birou", "laptopurile și tabletele de școală")]


def money(buy: float, resale_median: float) -> float:
    """Câștigul estimat la o cumpărare cu `buy` și un preț cerut median: la fel de prudent ca la alerte."""
    resale = resale_median * 0.9
    return resale - buy - 0.05 * resale - 0.03 * resale - 35


def item(kind, title, evidence, *, profit=None, capital=None, risk="", effort="mic", advice="", score=0.0, n=0) -> dict:
    return {"kind": kind, "title": title, "evidence": evidence, "profit": profit, "capital": capital, "risk": risk, "effort": effort, "advice": advice, "score": round(score, 2), "n": n}


def frequent(db, days=21, now=None) -> list:
    """Produse care au apărut de cel puțin 3 ori clar sub piață."""
    now = int(now or time.time())
    rows = db.c.execute("""SELECT a.fp, a.listing_id, MIN(a.price) price, AVG(a.conservative) resale, AVG(a.profit_net) net, MAX(a.ts) ts, l.title,
        (SELECT MIN(c.active) FROM alert_checks c WHERE c.listing_id=a.listing_id AND c.active IS NOT NULL) alive
        FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id WHERE a.ts>? AND a.grade IN ('A','B','C') AND a.fp IS NOT NULL GROUP BY a.fp, a.listing_id""", (now - days * DAY,)).fetchall()
    g = defaultdict(list)
    for r in rows:
        g[r["fp"]].append(r)
    out = []
    for fp, v in g.items():
        if len(v) < 3:
            continue
        net, buy = statistics.median(r["net"] for r in v), statistics.median(r["price"] for r in v)
        seen = [r["alive"] for r in v if r["alive"] is not None]
        gone = f", {sum(a == 0 for a in seen)} din {len(seen)} verificate au dispărut repede" if seen else ""
        sp = survey.speed(db, fp, now=now)
        out.append(item("sub piață des", label(db, fp, v[0]["title"]), f"{len(v)} oferte bune în {days} zile{gone}" + (f"; jumătate din anunțuri dispar în ~{sp['days']:.0f} zile" if sp else ""), profit=net, capital=buy, risk="merg repede: contează cine sună primul", advice="ține banii pregătiți și sună imediat ce vine alerta", score=net * len(v) / 100, n=len(v)))
    return sorted(out, key=lambda x: -x["score"])


def label(db, fp: str, fallback="") -> str:
    """Numele produsului, cu tot cu memorie sau mărime: amprenta le are pe toate."""
    return pretty(fp) or (fallback or fp)[:60]


def fast(db, now=None, need=8, max_days=9) -> list:
    """Produse care se vând repede: cumperi din sfertul ieftin, vinzi la mijloc."""
    now, out = int(now or time.time()), []
    for (fp,) in db.c.execute("SELECT fp FROM survey WHERE checked>? GROUP BY fp HAVING COUNT(*)>=?", (now - 60 * DAY, need)).fetchall():
        sp = survey.speed(db, fp, now=now)
        p = db.c.execute("SELECT n, p25, med FROM product_prices WHERE fp=? AND state='folosit' ORDER BY day DESC LIMIT 1", (fp,)).fetchone()
        if not sp or sp["level"] != "produs" or sp["days"] > max_days or not p or p["n"] < 5:
            continue
        net = money(p["p25"] * 0.9, p["med"])
        if net < 60:
            continue
        out.append(item("rotație rapidă", label(db, fp), f"din {sp['n']} anunțuri urmărite, jumătate au dispărut în ~{sp['days']:.0f} zile; se cere {p['med']:.0f} lei, sfertul ieftin sub {p['p25']:.0f} lei", profit=net, capital=p["p25"] * 0.9, risk="câștig mic pe bucată: o singură problemă ascunsă îl poate mânca",
                        advice=f"negociază anunțurile de sub {p['p25']:.0f} lei spre {p['p25'] * 0.9:.0f} lei", score=net / max(2, sp["days"]), n=sp["n"]))
    return sorted(out, key=lambda x: -x["score"])


REGIONS = {"bucuresti": "București și Ilfov", "ilfov": "București și Ilfov", "voluntari": "București și Ilfov", "otopeni": "București și Ilfov", "chiajna": "București și Ilfov", "popesti leordeni": "București și Ilfov", "bragadiru": "București și Ilfov", "cluj napoca": "Cluj", "floresti": "Cluj", "timisoara": "Timiș", "iasi": "Iași", "constanta": "Constanța",
           "brasov": "Brașov", "craiova": "Craiova", "galati": "Galați", "ploiesti": "Ploiești", "oradea": "Oradea", "pitesti": "Argeș", "mioveni": "Argeș", "stefanesti": "Argeș", "curtea de arges": "Argeș", "campulung": "Argeș", "sibiu": "Sibiu", "arad": "Arad", "bacau": "Bacău", "targu mures": "Târgu Mureș", "buzau": "Buzău", "suceava": "Suceava", "ramnicu valcea": "Râmnicu Vâlcea"}


def region(location: str) -> str:
    t = f" {norm_text(location or '')} "
    return next((name for city, name in REGIONS.items() if f" {city} " in t), "")


def regional(db, now=None, days=30, here=5, rest=10, gap=12) -> list:
    """Același produs, cerut mai ieftin într-o zonă decât în restul țării."""
    now, g = int(now or time.time()), defaultdict(lambda: defaultdict(list))
    for r in db.c.execute("SELECT title, last_price, location, condition, facts FROM listings WHERE source='olx.ro' AND last_seen>=? AND last_price>=200 AND location<>''", (now - days * DAY,)):
        if zone := region(r["location"]):
            idt = ident.identify(full(r["title"] or "", r["facts"]))
            fp = "" if idt.broken or idt.high_risk or ident.vehicle(r["title"] or "", idt) else idt.fingerprint
            if fp and (r["condition"] or "folosit") == "folosit":
                g[fp][zone].append(r["last_price"])
    out = []
    for fp, zones in g.items():
        for z, p in zones.items():
            other = [x for k, v in zones.items() if k != z for x in v]
            p, other = catalog.clean(p), catalog.clean(other)
            if len(p) < here or len(other) < rest:
                continue
            a, b = statistics.median(p), statistics.median(other)
            net = money(a, b)
            if (1 - a / b) * 100 >= gap and net >= 80:
                out.append(item("diferență între zone", f"{label(db, fp)} din {z}", f"acolo se cere {a:.0f} lei (din {len(p)} anunțuri), în restul orașelor {b:.0f} lei (din {len(other)})", profit=net, capital=a, risk="trebuie curier cu verificare la livrare; puține anunțuri comparate", effort="mediu", advice="cumpără doar cu livrare cu verificarea coletului", score=net * min(1, len(p) / 10) / 50, n=len(p) + len(other)))
    return sorted(out, key=lambda x: -x["score"])


def moving(db, now=None, days=21, step=8) -> list:
    """Produse al căror preț se mișcă: cele care cresc sunt căutate, cele care scad sunt de evitat în stoc."""
    out = []
    for (fp,) in db.c.execute("SELECT fp FROM product_prices WHERE state='folosit' AND n>=5 GROUP BY fp HAVING COUNT(*)>=5").fetchall():
        t = catalog.trend(db, fp, days=days, now=now)
        if t is None or abs(t) < step:
            continue
        h = catalog.history(db, fp, days=days, now=now)
        up = t > 0
        out.append(item("preț în creștere" if up else "preț în scădere", label(db, fp), f"prețul cerut {'a crescut' if up else 'a scăzut'} cu {abs(t):.0f}% în {h[-1][0] - h[0][0]} zile ({h[0][2]:.0f} → {h[-1][2]:.0f} lei, {h[-1][1]} anunțuri)", capital=h[-1][2], risk="o parte din mișcare poate veni din alte anunțuri, nu din piață", advice="merită căutat activ" if up else "nu ține pe stoc; cumpără doar mult sub piață", score=abs(t) / 10 * min(1, h[-1][1] / 15), n=h[-1][1]))
    return sorted(out, key=lambda x: -x["score"])


def categories(db, days=14, now=None) -> list:
    """Categoriile unde apar cele mai multe oferte bune la numărul de anunțuri citite."""
    now, g = int(now or time.time()), defaultdict(lambda: [0, []])
    for r in db.c.execute("SELECT l.title, a.search, MAX(a.grade IN ('A','B')) good, AVG(a.profit_net) net, AVG(a.price) price FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.ts>? AND a.grade IS NOT NULL GROUP BY a.listing_id", (now - days * DAY,)):
        t = topics.of(r["search"] or "", r["title"] or "")
        g[t][0] += 1
        if r["good"]:
            g[t][1].append((r["net"], r["price"]))
    out = []
    for t, (n, good) in g.items():
        if len(good) >= 3 and n >= 30:
            net, buy = statistics.median(x[0] for x in good), statistics.median(x[1] for x in good)
            out.append(item("categorie", topics.TOPICS[t][0] if t in getattr(topics, "TOPICS", {}) else str(t), f"{len(good)} oferte bune din {n} judecate în {days} zile", profit=net, capital=buy, risk="e o medie: fiecare produs trebuie verificat separat", advice="aici merită să te uiți întâi", score=net * len(good) / 100, n=n))
    return sorted(out, key=lambda x: -x["score"])


def season(now=None) -> list:
    """Cumperi înainte de sezon. Ipoteză generală, nu o măsurătoare de-a noastră."""
    month = time.gmtime(now or time.time()).tm_mon
    return [item("sezon", what[0].upper() + what[1:], f"cererea crește de obicei de prin luna {min(months)} (ipoteză: nu avem încă un an de date)", risk="banii stau blocați până la sezon", effort="mediu", advice="cumpără acum ce e mult sub piață, vinde la începutul sezonului", score=0.5) for months, _, what in SEASON if (min(months) - month) % 12 in (1, 2)]


def regions(db, now=None, hours=14) -> list:
    """Comparația pe zone recitește toate anunțurile (~25 s), deci o păstrăm: comenzile și tabloul răspund imediat."""
    got = db.cache_get("regiuni", hours * 3600, now)
    if got is None:
        db.cache_put("regiuni", got := regional(db, now=now)[:30], now)
    return got


def report(db, now=None, limit=6, auctions=()) -> list:
    """Cele mai bune oportunități din fiecare fel, ca raportul să nu fie despre un singur lucru."""
    groups = [f(db, now=now) for f in (frequent, fast, regions, moving, categories)] + [list(auctions), season(now)]
    out, k = [], 0
    while len(out) < limit and any(len(g) > k for g in groups):
        out += [g[k] for g in groups if len(g) > k]
        k += 1
    return out[:limit]


def text(items: list, fmt) -> str:
    """Raportul pentru Telegram."""
    if not items:
        return "Încă nu am destule date ca să văd tipare. Raportul se umple după câteva zile de măsurători."
    icon = {"sub piață des": "🎯", "rotație rapidă": "⚡", "diferență între zone": "🗺", "preț în creștere": "📈", "preț în scădere": "📉", "categorie": "📦", "licitații": "🏛", "sezon": "📅"}
    out = []
    for i, x in enumerate(items, 1):
        nums = " · ".join(([f"câștig posibil ~{fmt(x['profit'])} lei"] if x["profit"] else []) + ([f"capital ~{fmt(x['capital'])} lei"] if x["capital"] else []) + [f"efort {x['effort']}"])
        out.append(f"{i}. {icon.get(x['kind'], '💡')} {x['title']} ({x['kind']})\n   Dovezi: {x['evidence']}\n   {nums}\n   ⚠️ {x['risk']}\n   👉 {x['advice']}")
    return "\n\n".join(out)
