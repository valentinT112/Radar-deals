"""Cât de ușor se revinde un produs: șansa, timpul, concurența și trei scenarii cu câștig net.

Ce măsurăm: la câte zile dispare un anunț obișnuit, după categorie și după cât cere față de prețul pieței (radar/survey.py).
Ce NU știm: dacă a fost vândut sau doar retras. De aceea șansa e mereu un interval:
- sus: toate anunțurile dispărute s-au vândut;
- jos: scădem ritmul în care dispar și anunțurile prea scumpe, care de obicei nu se vând, ci se retrag.

Modelul: H(t) = LEVEL · categoria · prețul · t^SHAPE, iar șansa ca anunțul să fi dispărut până în ziua t e 1 − exp(−H).
Reglat pe 504 anunțuri și verificat pe alte 1.050 (1 ianuarie 2027): prezis 10 · 19 · 29 · 42 · 59 · 81%, real 10 · 15 · 19 · 37 · 53 · 76%."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

from . import profit

DAY = 86400
SHAPE, LEVEL = 0.58, 0.0584
PACE = {"console": 2.68, "telefoane": 1.43, "it": 1.37, "casa": 0.70, "bici": 0.49, "masini": 0.95, "moto": 0.95}      # față de medie; la scule nu avem destule verificări
# La 407 mașini și motociclete verificate (1 ianuarie 2027), prețul nu a schimbat ritmul: 16% dispăruseră după ~8 zile, și la cele ieftine, și la cele scumpe.
# Deci știm cât stau (jumătate, peste două luni), dar nu putem spune cât din dispariții sunt vânzări.
FLAT = {"masini", "moto"}
# de câte ori mai repede dispare un anunț, după cât cere față de mediană (1,0 = puțin peste prețul obișnuit)
PRICE = ((0.6, 4.5), (0.8, 3.5), (0.95, 2.7), (1.05, 1.05), (1.5, 0.95), (2.0, 0.4))
IDLE = 0.95                                      # ritmul anunțurilor cu 5–50% peste piață: socotit tot „retras”, ca limita de jos să fie prudentă
ASKED = 0.9                                      # „la preț normal” = cu 10% sub mediană
QUICK = 0.80                                     # sub 80% din mediană, un preț și mai mic aproape că nu mai grăbește vânzarea
TOPIC_PRIOR, PRODUCT_PRIOR = 20, 30              # câte verificări cântărește ce știam dinainte; produsele din aceeași categorie diferă puțin între ele (±15%)
MIN_TOPIC, MIN_PRODUCT = 25, 8
HAGGLE = 0.95                                    # la prețul de lichidare se mai lasă cam 5%


def price_effect(ratio: float) -> float:
    r = min(max(ratio, PRICE[0][0]), PRICE[-1][0])
    for (a, x), (b, y) in zip(PRICE, PRICE[1:]):
        if r <= b:
            w = (math.log(r) - math.log(a)) / (math.log(b) - math.log(a))
            return math.exp((1 - w) * math.log(x) + w * math.log(y))
    return PRICE[-1][1]


def _unit(days: float, ratio: float, topic="") -> float:
    return LEVEL * (1.0 if topic in FLAT else price_effect(ratio)) * max(days, 0.01) ** SHAPE


def _map(rows, strength: float) -> float:
    """De câte ori mai repede decât ne așteptam, din [(H așteptat, dispărut?)], trasă spre 1 când sunt puține verificări."""
    def slope(x):
        s = strength / x - strength
        for h, gone in rows:
            s += h * math.exp(-x * h) / (1 - math.exp(-x * h)) if gone else -h
        return s
    lo, hi = 0.05, 20.0
    for _ in range(50):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if slope(mid) > 0 else (lo, mid)
    return math.sqrt(lo * hi)


def _rows(db, where, arg, scale, cut):
    return [(scale * _unit((r["checked"] - r["first_seen"]) / DAY, r["price"] / r["med"], r["topic"]), r["gone"])
            for r in db.c.execute(f"SELECT first_seen, checked, gone, price, med, topic FROM survey WHERE {where}=? AND checked>=? AND med>0 AND checked>first_seen", (arg, cut))]


def learn(db, now=None) -> dict:
    """O dată pe zi: ritmul fiecărei categorii, din verificările ultimelor 45 de zile. {categorie: [ritm, câte verificări]}"""
    cut, out = int(now or time.time()) - 45 * DAY, {}
    for (t,) in db.c.execute("SELECT DISTINCT topic FROM survey WHERE checked>=?", (cut,)).fetchall():
        rows = _rows(db, "topic", t, PACE.get(t, 0.7), cut)
        out[t] = [round(PACE.get(t, 0.7) * _map(rows, TOPIC_PRIOR if t in PACE else 5), 3), len(rows)]
    db.keep_put("ritm", out, now)
    return out


def pace(db, topic: str, fp: str = "", now=None) -> dict:
    """{x: ritmul, n: câte verificări stau în spate, level: produs | categorie}. Gol când nu avem destule."""
    if not db or not topic and not fp:
        return {}
    known = db.keep_get("ritm", 4 * DAY, now)
    if known is None:
        known = learn(db, now)
    cut = int(now or time.time()) - 45 * DAY
    if fp and not topic:
        r = db.c.execute("SELECT topic FROM survey WHERE fp=? LIMIT 1", (fp,)).fetchone()
        topic = r[0] if r else ""
    x, n = known.get(topic) or (None, 0)
    if n < MIN_TOPIC:
        x = PACE.get(topic)                                   # prea puține verificări la categorie: rămâne ritmul măsurat la început
    rows = _rows(db, "fp", fp, x, cut) if fp and x else []
    if len(rows) >= MIN_PRODUCT:
        return {"x": x * _map(rows, PRODUCT_PRIOR), "n": len(rows), "level": "produs", "topic": topic}
    return {"x": x, "n": n, "level": "categorie", "topic": topic} if x and n >= MIN_TOPIC else {}


def sold_share(ratio: float) -> float:
    """Cât din dispariții socotim sigur vânzări, după preț: restul e ritmul în care se retrag și anunțurile prea scumpe."""
    return max(0.0, 1 - IDLE / price_effect(ratio))


def chance(days: float, ratio: float, x: float) -> tuple:
    """(jos, sus): șansa de vânzare în atâtea zile, la prețul ăsta."""
    gone = 1 - math.exp(-x * _unit(days, ratio))
    return sold_share(ratio) * gone, gone


def days_until(share: float, ratio: float, x: float, sure=False) -> float:
    """În câte zile se vinde cu șansa dată. sure: numai dispariții care sigur nu sunt retrageri."""
    eff = x * LEVEL * price_effect(ratio) * (sold_share(ratio) if sure else 1)
    return (-math.log(1 - share) / eff) ** (1 / SHAPE) if eff > 0 else math.inf


def half_life(topic: str, x=None) -> float:
    """Vehicule: în câte zile dispar jumătate din anunțuri, la orice preț."""
    return (math.log(2) / (LEVEL * (x or PACE[topic]))) ** (1 / SHAPE)


def typical(topic: str, x: float) -> tuple:
    """(cel mai devreme, cel mai târziu): zilele până la vânzare, cu șansa de jumătate, la un preț cu 10% sub cel obișnuit."""
    return (half_life(topic, x),) * 2 if topic in FLAT else (days_until(0.5, ASKED, x), days_until(0.5, ASKED, x, True))


def when(ratio: float, x: float) -> str:
    """„~5–9 zile”: cât durează până se vinde, cu șansa de jumătate. Capătul mic socotește toate dispărutele vândute, cel mare doar partea sigură."""
    a, b = days_until(0.5, ratio, x), days_until(0.5, ratio, x, True)
    a, b = max(1, round(a)), round(b) if b < 90 else None
    return f"peste {a} zile" if b is None else f"~{a} {'zi' if a == 1 else 'zile'}" if b <= a else f"~{a}–{b} zile"


def quick_price(median: float, conservative: float = 0) -> float:
    """Prețul de lichidare rapidă: cât primești dacă pui anunțul la 80% din prețul obișnuit. Mereu sub revânzarea prudentă."""
    v = median * QUICK * HAGGLE
    return round(min(v, 0.95 * conservative) if conservative else v, 2)


def flow(db, fp: str) -> float | None:
    """Câte anunțuri noi cu același produs apar pe săptămână (notat zilnic de catalog)."""
    r = db.c.execute("SELECT fresh FROM product_flow WHERE fp=?", (fp,)).fetchone() if db and fp else None
    return r[0] if r else None


@dataclass
class Scenario:
    name: str                                    # optimist | realist | pesimist
    price: float
    net: float
    roi: float
    days: tuple | None = None                    # (cel mai devreme, cel mai târziu), None când nu avem viteza categoriei

    def line(self, fmt) -> str:
        d = self.days
        return f"{self.name}: vinzi cu {fmt(self.price)} lei" + (f" în ~{d[0]:.0f}–{d[1]:.0f} zile" if d and round(d[0]) < round(d[1]) else f" în ~{d[1]:.0f} zile" if d else "") + f", câștig {fmt(self.net)} lei ({self.roi:.0f}%)"


@dataclass
class Forecast:
    scenarios: list
    month: tuple | None = None                   # (jos, sus): șansa de vânzare în 30 de zile, la prețul prudent
    cheaper: int = 0                             # anunțuri identice care cer mai puțin decât ai cere tu
    active: int = 0
    fresh: float | None = None                   # anunțuri noi la fel, pe săptămână
    basis: str = ""                              # produs | categorie | ""
    checks: int = 0
    trend: float | None = None
    stay: float | None = None                    # vehicule: după câte zile mai sunt active jumătate din anunțuri
    topic: str = ""

    @property
    def worst(self):
        return self.scenarios[-1]

    @property
    def rivals(self) -> str:
        return "mică" if self.cheaper <= 1 else "medie" if self.cheaper <= 4 else "mare"


def forecast(an, db=None, topic="", trend=None, canal="olx", channels=None, now=None) -> Forecast | None:
    """Cele trei scenarii, cu aceleași costuri ca în alertă. Câștigul realist e chiar cel din alertă; celelalte două arată cât poate varia."""
    pr, est, fp = an.profit, an.estimate, "" if an.vehicle else an.identity.fingerprint
    if not pr or not est or not est.median:
        return None
    topic = topic if topic in FLAT or not an.vehicle else "masini"
    p = {} if an.vehicle else pace(db, topic, fp, now)
    stay = half_life(topic, (pace(db, topic, "", now) or {}).get("x")) if an.vehicle else None
    costs = profit.Costs(**{k: (pr.ipoteze or {}).get(k, 0) for k in ("transport", "livrare_cumparare", "reparatii", "accesorii", "altele")})
    risk = (pr.ipoteze or {}).get("rezerva_risc_pct", 0.05)
    go = lambda price, risk_pct: profit.compute(pr.pret_cumparare, price, costs=costs, canal=canal, channels=channels, risk_pct=risk_pct)
    high = max(est.conservative, min((est.upper or est.median) * 0.9, an.original * 0.9 if an.original else math.inf))      # sfertul de sus al prețurilor cerute, după negociere
    low = quick_price(est.median, est.conservative)
    r_high, r_real = high / est.median, est.conservative / est.median
    d_low = None
    if p:
        d_high = (days_until(0.3, r_high, p["x"]), days_until(0.3, r_high, p["x"], True))
        d_real = (days_until(0.5, r_real, p["x"]), days_until(0.5, r_real, p["x"], True))
        late = min(180.0, days_until(0.8, r_real, p["x"], True))
        d_low = (late, late)
        if trend is not None and trend <= -5:                                                # cât timp stă, piața scade mai departe în același ritm (pe ~3 săptămâni)
            low = round(low * max(0.5, 1 + trend / 100 * late / 21), 2)
    o, w = go(high, 0.0), go(low, 2 * risk)
    cheaper = sum(1 for x in est.asked if x < est.conservative)
    return Forecast([Scenario("optimist", high, o.profit_net, o.roi, d_high if p else None), Scenario("realist", est.conservative, pr.profit_net, pr.roi, d_real if p else None),
                     Scenario("pesimist", low, w.profit_net, w.roi, d_low)], chance(30, r_real, p["x"]) if p else None, cheaper, len(est.asked), flow(db, fp), p.get("level", ""), p.get("n", 0), trend, stay, topic)


def pack(f: Forecast | None, km=None, ships=None) -> dict:
    """Predicția, cât încape într-un rând din bază: câștigul bun și rău, zilele, șansa, concurența, drumul."""
    if not f:
        return {}
    days = f.scenarios[1].days or ((f.stay, f.stay) if f.stay else None)
    return {"bun": round(f.scenarios[0].net), "rau": round(f.worst.net), "zile": [round(d, 1) if d < 400 else None for d in days] if days else None, "sansa": [round(100 * x) for x in f.month] if f.month else None,
            "ieftine": f.cheaper, "km": km, "curier": ships}


def text(f: Forecast, fmt) -> list:
    """Două rânduri pentru alertă: cât de ușor se vinde și cât poți câștiga sau pierde."""
    a, b, c = f.scenarios
    sign = lambda v: ("+" if v > 0 else "−" if v < 0 else "") + fmt(abs(v))
    out = [f"🎲 Câștig: {sign(a.net)} lei dacă merge bine · {sign(b.net)} normal · {sign(c.net)} dacă stă și îl lași la {fmt(c.price)}"]
    parts = []
    if f.month:
        lo, hi = (max(5, 5 * round(20 * x)) for x in f.month)
        parts.append(f"{lo}–{min(95, hi)}% șanse să-l vinzi în 30 de zile" + ("" if f.basis == "produs" else " (după categorie)"))
    if f.stay:
        parts.append(f"banii stau mult: jumătate din {'motociclete' if f.topic == 'moto' else 'mașini'} sunt încă la vânzare după ~{max(1, round(f.stay / 30.4))} luni")
    parts.append(f"concurență {f.rivals}: {f.cheaper or 'niciun'} {'anunț' if f.cheaper <= 1 else 'anunțuri'} la fel mai {'ieftin' if f.cheaper <= 1 else 'ieftine'}" + (f", apar ~{f.fresh:.0f} pe săptămână" if f.fresh and f.fresh >= 1 else ""))
    return ["⏳ " + " · ".join(parts)] + out


def calibration(db, days=7, now=None) -> dict:
    """Cât de bine prezice modelul pe verificările noi: fiecare anunț verificat azi e un test pe care modelul nu l-a văzut când a fost reglat."""
    cut, rows = int(now or time.time()) - days * DAY, []
    for r in db.c.execute("SELECT topic, price, med, first_seen, checked, gone FROM survey WHERE checked>=? AND med>0 AND checked>first_seen", (cut,)):
        x = PACE.get(r["topic"])
        if x:
            rows.append((1 - math.exp(-x * _unit((r["checked"] - r["first_seen"]) / DAY, r["price"] / r["med"], r["topic"])), r["gone"]))
    if not rows:
        return {}
    mean = sum(g for _, g in rows) / len(rows)
    return {"n": len(rows), "prezis": round(100 * sum(p for p, _ in rows) / len(rows)), "real": round(100 * mean),
            "eroare": round(sum((p - g) ** 2 for p, g in rows) / len(rows), 3), "eroare_medie": round(mean * (1 - mean), 3)}
