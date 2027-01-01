"""Banii tăi: capital, stoc, profit net realizat și simulări.

„Realizat” = doar ce ai notat ca vândut, minus tot ce ai cheltuit. „Estimat” și „simulare” sunt socoteli pe prețuri cerute și sunt
etichetate mereu ca atare; nu se amestecă niciodată cu profitul realizat."""
from __future__ import annotations

import itertools
import json
import math
import statistics
import time
import zlib
from dataclasses import dataclass

DAY = 86400
SLOW = 30                                        # după atâtea zile în stoc, produsul ține banii pe loc


def costs(x: dict) -> float:
    return sum(c["suma"] for c in x.get("costuri") or [])


def gain(x: dict) -> float | None:
    """Profitul net al unui produs vândut sau pierdut: ce ai încasat minus ce ai plătit, cu tot cu costuri. None cât e în stoc."""
    if x.get("pierdut"):
        return -(x["cumparat"] + costs(x))
    if x.get("vandut") is None:
        return None
    return x["vandut"] - (x.get("taxe") or 0) - x["cumparat"] - costs(x)


def summary(items: list, capital: float | None = None, now=None) -> dict:
    """Toate cifrele din jurnal. `capital` = banii cu care ai pornit, dacă i-ai spus (/capital 5000)."""
    now = now or time.time()
    sold = [x for x in items if gain(x) is not None and not x.get("pierdut")]
    lost = [x for x in items if x.get("pierdut")]
    stock = [x for x in items if gain(x) is None]
    done = sold + lost
    spent = sum(x["cumparat"] + costs(x) for x in done)
    net = sum(gain(x) for x in done)
    days = [(x["t_vandut"] - x["t_cumparat"]) / DAY for x in sold if x.get("t_vandut")]
    invested = sum(x["cumparat"] + costs(x) for x in stock)
    est = [x for x in sold if x.get("estimat")]
    return {"brut": round(sum(x["vandut"] - x["cumparat"] for x in sold) - sum(x["cumparat"] for x in lost)), "net": round(net), "costuri": round(sum(costs(x) + (x.get("taxe") or 0) for x in done)),
            "roi": round(net / spent * 100, 1) if spent else None, "vandute": len(sold), "pierdute": len(lost), "pierderi": round(sum(-gain(x) for x in done if gain(x) < 0)),
            "zile": round(statistics.mean(days), 1) if days else None, "in_stoc": len(stock), "investit": round(invested), "vechi": [x for x in stock if now - x["t_cumparat"] > SLOW * DAY],
            "liber": round(capital + net - invested) if capital is not None else None,
            "estimat": round(sum(x["estimat"] for x in est)) if est else None, "realizat_din_estimate": round(sum(gain(x) for x in est)) if est else None}


def label(x: dict, key: str) -> str:
    """Categoria, sursa sau țara unui produs din jurnal. Cele notate de mână, fără alertă, sunt „notat de tine”."""
    from . import topics
    if key == "categorie":
        return topics.TOPICS.get(x.get("cat") or topics.of("", x["ce"]), ("altele",))[0]
    return x.get(key) or ("RO" if key == "tara" else "notat de tine")


def breakdown(items: list, key: str) -> list:
    """Câștigul REALIZAT pe categorie, sursă sau țară: [(nume, vândute, net, randament, zile)], cele mai bune întâi. Stocul și estimările nu intră aici."""
    g = {}
    for x in items:
        if gain(x) is not None:
            g.setdefault(label(x, key), []).append(x)
    out = []
    for name, v in g.items():
        spent, days = sum(x["cumparat"] + costs(x) for x in v), [(x["t_vandut"] - x["t_cumparat"]) / DAY for x in v if x.get("t_vandut") and not x.get("pierdut")]
        net = sum(gain(x) for x in v)
        out.append((name, len(v), round(net), round(100 * net / spent) if spent else 0, round(statistics.mean(days)) if days else None))
    return sorted(out, key=lambda r: -r[2])


def accuracy(items: list) -> dict:
    """Cât de bine am estimat, pe produsele vândute din alerte: câștigul și zilele. Sub 10 vânzări nu dovedește nimic."""
    v = [x for x in items if x.get("estimat") and gain(x) is not None and not x.get("pierdut")]
    if not v:
        return {}
    timed = [(x["zile_est"], (x["t_vandut"] - x["t_cumparat"]) / DAY) for x in v if x.get("zile_est") and x.get("t_vandut")]
    return {"n": len(v), "estimat": round(sum(x["estimat"] for x in v)), "realizat": round(sum(gain(x) for x in v)), "abatere": round(statistics.median(gain(x) - x["estimat"] for x in v)),
            "zile": (round(statistics.median(a[1] for a, _ in timed)), round(statistics.median(b for _, b in timed))) if timed else None}


def month_report(items: list, month: str) -> dict:
    """O lună (AAAA-LL): ce ai cumpărat, ce ai vândut și cu ce câștig."""
    key = lambda t: time.strftime("%Y-%m", time.gmtime(t + 7200))
    sold = [x for x in items if gain(x) is not None and key(x.get("t_vandut") or x["t_cumparat"]) == month]
    bought = [x for x in items if key(x["t_cumparat"]) == month]
    net, spent = sum(gain(x) for x in sold), sum(x["cumparat"] + costs(x) for x in sold)
    return {"cumparate": len(bought), "cheltuit": round(sum(x["cumparat"] for x in bought)), "vandute": len(sold), "net": round(net), "roi": round(100 * net / spent) if spent else None, "categorii": breakdown(sold, "categorie")}


# ---------- care ofertă folosește mai bine banii ----------
IDLE_DAYS = 3                                    # drumul, curățatul și anunțul: niciun ban nu se întoarce mai repede
BEST, REAL, WORST = 0.25, 0.5, 0.25              # cât cântărește fiecare scenariu în câștigul așteptat (ipoteză)


@dataclass
class Option:
    """O ofertă de comparat: cât pui, cât rămâne dacă merge normal, în câte zile, plus scenariile bun și rău, dacă le știm."""
    name: str
    cost: float
    net: float
    days: float
    worst: float | None = None
    best: float | None = None
    topic: str = ""
    url: str = ""
    grade: str = ""
    sure: bool = True                            # clasa A sau B, ori scrisă de tine
    ask: str = ""                                # ce e de lămurit la una „de verificat”

    @property
    def low(self) -> float:
        """Câștigul dacă merge prost. Fără scenariu propriu: vinzi cu 20% mai ieftin."""
        return self.worst if self.worst is not None else self.net - 0.2 * (self.cost + self.net)

    @property
    def expected(self) -> float:
        return BEST * (self.best if self.best is not None else self.net) + REAL * self.net + WORST * self.low

    @property
    def month(self) -> float:
        """Câștigul așteptat pe lună, cât timp banii lucrează în ea. Aici se vede diferența dintre 250 de lei în 10 zile și 600 în 60."""
        return self.expected / max(IDLE_DAYS, self.days) * 30

    @property
    def rate(self) -> float:
        """La fiecare 100 de lei puși, cât aduce pe lună."""
        return 100 * self.month / self.cost if self.cost else 0.0


def _best(options: list, cash: float, floor: float) -> tuple:
    """Combinația cu cel mai mare câștig așteptat pe lună care încape în `cash`."""
    good = sorted((o for o in options if o.expected > 0 and o.rate >= floor and o.cost > 0), key=lambda o: -o.rate)
    best, top = (), 0.0
    if len(good) <= 14:
        for k in range(1, len(good) + 1):
            for c in itertools.combinations(good, k):
                if sum(o.cost for o in c) <= cash and (v := sum(o.month for o in c)) > top:
                    best, top = c, v
    else:
        left = cash
        for o in good:
            if o.cost <= left:
                best, left = (*best, o), left - o.cost
    return best


def choose(options: list, cash: float, *, held=None, floor=3.0) -> dict:
    """Combinația care pune banii cel mai bine la treabă, întâi din ofertele sigure. Nu se uită doar la randament.
    „De verificat” nu primesc bani: vin separat (`maybe`), în banii rămași, doar dacă se confirmă. Altfel un preț de piață greșit ar ieși mereu primul, fiindcă pare cel mai bun.
    Rămân pe dinafară cele pe minus și cele sub `floor` % pe lună (țin banii blocați degeaba). held: banii blocați deja, pe categorii."""
    best = _best([o for o in options if o.sure], cash, floor)
    spent, by = sum(o.cost for o in best), dict(held or {})
    maybe = _best([o for o in options if not o.sure], cash - spent, floor)
    for o in best:
        by[o.topic] = by.get(o.topic, 0) + o.cost
    total = sum(by.values())
    heavy = [(t, v / total) for t, v in by.items() if t and len(best) + len(held or {}) > 1 and v / total > 0.6]
    return {"pick": sorted(best, key=lambda o: -o.rate), "maybe": sorted(maybe, key=lambda o: -o.rate),
            "skip": [(o, "pe minus în medie" if o.expected <= 0 else f"sub {floor:g}% pe lună" if o.rate < floor else "nu mai încape") for o in options if o not in best and o not in maybe],
            "spent": round(spent), "free": round(cash - spent), "net": round(sum(o.net for o in best)), "worst": round(sum(o.low for o in best)), "month": round(sum(o.month for o in best)), "heavy": heavy}


def current(db, hours=48, now=None) -> list:
    """Ofertele trimise de curând care nu au dispărut încă, gata de comparat între ele. Aceleași costuri ca în alertă; zilele, din viteza măsurată, plus drumul și pregătirea.
    O ofertă trimisă înainte de o corectură de recunoaștere (un disc luat drept consolă) nu mai intră."""
    from . import identify as ident, resale, topics
    from .details import full
    from .profit import Costs, compute
    out, seen = [], set()
    for r in db.c.execute("""SELECT a.*, l.title, l.url, l.facts FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.alerted=1 AND a.ts>? AND a.grade IN ('A','B','C') AND a.profit_net>0 AND a.median>0
            AND NOT EXISTS (SELECT 1 FROM alert_checks c WHERE c.listing_id=a.listing_id AND c.active=0) ORDER BY a.ts DESC""", (int(now or time.time()) - hours * 3600,)):
        if r["listing_id"] in seen:
            continue
        seen.add(r["listing_id"])
        idt = ident.identify(full(r["title"] or "", r["facts"])) if r["fp"] else None
        if idt and (idt.broken or idt.accessory or idt.fingerprint != r["fp"]):
            continue
        try:
            ip = json.loads(r["assumptions"] or "{}")
        except ValueError:
            ip = {}
        t, risk = topics.of(r["search"] or "", r["title"] or ""), ip.get("rezerva_risc_pct", 0.05)
        costs_ = Costs(**{k: ip.get(k, 0) for k in ("transport", "livrare_cumparare", "reparatii", "accesorii", "altele")})
        p = resale.pace(db, t, r["fp"] or "", now)
        days = resale.half_life(t, p.get("x")) if t in resale.FLAT else resale.days_until(0.5, r["conservative"] / r["median"], p["x"], True) if p else math.inf
        run = lambda price, k: compute(r["price"], price, costs=costs_, risk_pct=k).profit_net
        out.append(Option(r["title"] or "", compute(r["price"], r["conservative"], costs=costs_).cost_achizitie, r["profit_net"], IDLE_DAYS + (days if days < 400 else SELL_DAYS),
                          run(resale.quick_price(r["median"], r["conservative"]), 2 * risk), run(max(r["conservative"], 0.9 * (r["upper"] or r["median"])), 0.0), t, r["url"], r["grade"], r["grade"] in ("A", "B"), (json.loads(r["reasons"] or "[]") or [""])[0]))
    return out


def cash_flow(items: list, months=6) -> list:
    """Pe luni: (luna, bani ieșiți, bani intrați)."""
    out = {}
    key = lambda t: time.strftime("%Y-%m", time.gmtime(t + 7200))
    for x in items:
        out.setdefault(key(x["t_cumparat"]), [0, 0])[0] += x["cumparat"]
        for c in x.get("costuri") or []:
            out.setdefault(key(c["ts"]), [0, 0])[0] += c["suma"]
        if x.get("vandut") is not None and x.get("t_vandut"):
            out.setdefault(key(x["t_vandut"]), [0, 0])[1] += x["vandut"] - (x.get("taxe") or 0)
    return [(k, round(v[0]), round(v[1])) for k, v in sorted(out.items())][-months:]


def from_db(db, days=30, now=None) -> list:
    """Ofertele A și B trimise, cu tot ce trebuie pentru simulare: cost, revânzare, câștig și cât durează vânzarea (măsurat, unde avem; numai dispariții care sigur nu sunt retrageri).
    Cele fără clasă sunt dinainte de regulile 2.0 și aveau des prețul pieței greșit: simularea cu ele promitea câștiguri de două-trei ori mai mari."""
    from . import resale, topics
    out = []
    for r in db.c.execute("""SELECT a.id, a.ts, a.search, a.price, a.conservative, a.profit_net, a.roi, a.grade, a.passed, a.fp, l.title FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id
            WHERE a.alerted=1 AND a.ts>? AND a.profit_net>0 AND a.roi>0 AND a.grade IN ('A','B')""", (int(now or time.time()) - days * DAY,)):
        t = topics.of(r["search"] or "", r["title"] or "")
        p = resale.pace(db, t, r["fp"] or "", now)
        out.append({"id": r["id"], "ts": r["ts"], "cost": r["profit_net"] / (r["roi"] / 100), "resale": r["conservative"] or 0, "net": r["profit_net"], "topic": t, "sell_days": round(resale.typical(t, p.get("x"))[1], 1) if p or t in resale.FLAT else None})
    return out


def table(deals: list, sums=(1000, 5000, 10000)) -> dict:
    """Simularea pentru mai multe sume, și cu 10, 15 și 20% sub estimare. Goală când sunt sub 10 oferte sau acoperă sub 5 zile."""
    span = max(1, (max(d["ts"] for d in deals) - min(d["ts"] for d in deals)) / DAY) if deals else 0
    if len(deals) < MIN_DEALS or span < MIN_SPAN:
        return {"n": len(deals), "span": round(span), "days": 0, "rows": []}
    days = min(30, max(7, round(span)))
    return {"n": len(deals), "span": round(span), "days": days, "rows": [{**simulate(deals, c, days=days), "low": [simulate(deals, c, days=days, drop=d)["net_total"] for d in (0.10, 0.15, 0.20)]} for c in sums]}


# ---------- simulări ----------
MIN_DEALS, MIN_SPAN = 10, 5                      # sub atâtea oferte și zile nu simulăm nimic
CATCH = 0.3                                      # ipoteză: prinzi 3 oferte bune din 10 (restul se vând sau nu răspund)
SELL_DAYS = 14                                   # ipoteză folosită unde nu avem viteza de vânzare măsurată


def simulate(deals: list, capital: float, *, catch=CATCH, days=30, drop=0.0, start=None) -> dict:
    """Ce s-ar fi întâmplat cu banii tăi pe ofertele A și B trimise în perioada dată. `deals`: [{id, ts, cost, resale, net, sell_days}], în ordinea timpului.
    Cumperi pe rând ce îți permiți; banii stau blocați până la vânzare, apoi se întorc cu tot cu câștig. drop = cu cât iei mai puțin decât estimarea.
    Alegerea ofertelor „prinse” e fixă (după id), ca aceeași simulare să dea mereu același rezultat."""
    deals = sorted(deals, key=lambda d: d["ts"])
    t0 = start if start is not None else deals[0]["ts"] if deals else 0
    end, free, locked, bought, net, sold, spent = t0 + days * DAY, float(capital), [], 0, 0.0, 0, 0.0
    for d in deals:
        if not t0 <= d["ts"] < end:
            continue
        for s in [s for s in locked if s[0] <= d["ts"]]:
            locked.remove(s)
            free, net, sold = free + s[1] + s[2], net + s[2], sold + 1
        if zlib.crc32(str(d["id"]).encode()) % 1000 >= catch * 1000 or d["cost"] > free:
            continue
        g = d["net"] - drop * d["resale"]
        free, bought, spent = free - d["cost"], bought + 1, spent + d["cost"]
        locked.append((d["ts"] + (d.get("sell_days") or SELL_DAYS) * DAY, d["cost"], g))
    for s in locked:
        if s[0] <= end:
            net, sold = net + s[2], sold + 1
    left = [s for s in locked if s[0] > end]
    total = net + sum(s[2] for s in left)                    # după ce se vinde și ce a rămas în stoc la sfârșitul perioadei
    return {"capital": capital, "cumparate": bought, "vandute": sold, "net": round(net), "net_total": round(total), "rot_luna": round(spent / capital * 30 / days, 1) if capital else 0, "roi": round(net / capital * 100, 1) if capital else 0, "in_stoc": len(left), "blocat": round(sum(s[1] for s in left)), "rotatie": round(spent / capital, 1) if capital else 0}


def by_category(deals: list) -> list:
    """Randamentul pe categorii: (categorie, oferte, câștig mediu, ROI mediu, zile până la vânzare)."""
    g = {}
    for d in deals:
        g.setdefault(d.get("topic") or "altele", []).append(d)
    out = [(k, len(v), round(statistics.mean(d["net"] for d in v)), round(sum(d["net"] for d in v) / max(1, sum(d["cost"] for d in v)) * 100), round(statistics.mean((d.get("sell_days") or SELL_DAYS) for d in v))) for k, v in g.items()]
    return sorted(out, key=lambda x: -x[2] * x[1])
