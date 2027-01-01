"""Banii tăi: capital, stoc, profit net realizat și simulări.

„Realizat” = doar ce ai notat ca vândut, minus tot ce ai cheltuit. „Estimat” și „simulare” sunt socoteli pe prețuri cerute și sunt
etichetate mereu ca atare; nu se amestecă niciodată cu profitul realizat."""
from __future__ import annotations

import statistics
import time
import zlib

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
    """Ofertele A și B trimise, cu tot ce trebuie pentru simulare: cost, revânzare, câștig și cât durează vânzarea (măsurat, unde avem; numai dispariții care sigur nu sunt retrageri)."""
    from . import resale, topics
    out = []
    for r in db.c.execute("""SELECT a.id, a.ts, a.search, a.price, a.conservative, a.profit_net, a.roi, a.grade, a.passed, a.fp, l.title FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id
            WHERE a.alerted=1 AND a.ts>? AND a.profit_net>0 AND a.roi>0 AND (a.grade IN ('A','B') OR a.grade IS NULL AND a.passed=1)""", (int(now or time.time()) - days * DAY,)):
        t = topics.of(r["search"] or "", r["title"] or "")
        p = resale.pace(db, t, r["fp"] or "", now)
        out.append({"id": r["id"], "ts": r["ts"], "cost": r["profit_net"] / (r["roi"] / 100), "resale": r["conservative"] or 0, "net": r["profit_net"], "topic": t, "sell_days": round(resale.days_until(0.5, resale.ASKED, p["x"], True), 1) if p else None})
    return out


def table(deals: list, sums=(1000, 5000, 10000)) -> dict:
    """Simularea pentru mai multe sume, și cu 10, 15 și 20% sub estimare. Goală când sunt sub 10 oferte."""
    if len(deals) < 10:
        return {"n": len(deals), "days": 0, "rows": []}
    span = max(1, (max(d["ts"] for d in deals) - min(d["ts"] for d in deals)) / DAY)
    days = min(30, max(7, round(span)))
    return {"n": len(deals), "span": round(span), "days": days, "rows": [{**simulate(deals, c, days=days), "low": [simulate(deals, c, days=days, drop=d)["net_total"] for d in (0.10, 0.15, 0.20)]} for c in sums]}


# ---------- simulări ----------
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
