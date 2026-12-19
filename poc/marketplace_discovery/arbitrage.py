"""Arbitraj între marketplace-uri. Prețurile sunt PREȚURI CERUTE, nu tranzacții:
estimarea de revânzare se reduce cu `asking_discount`, iar încrederea are un plafon de 0,85."""
import statistics

COSTS = {  # lei, ipoteze de PoC – se pot ajusta în config
    "domestic_shipping": 35,          # curier în România
    "eu_shipping_eur": 25,            # transport dintr-o țară UE
    "non_eu_shipping_eur": 35,
    "non_eu_vat": 0.21,               # TVA la import din afara UE
    "recondition_used": 0.03,
    "recondition_unknown": 0.05,
    "asking_discount": 0.10,          # cât scade de obicei prețul cerut până la vânzare
}
EU = {"RO", "DE", "ES", "FR", "IT", "PL", "AT", "NL", "BE", "HU", "BG"}


def quantiles(v):
    v = sorted(v)
    if len(v) < 4:
        return v[0], v[-1]
    q = statistics.quantiles(v, n=4)
    return q[0], q[2]


def landed_cost(item, fx):
    """Prețul de cumpărare în lei + transport + TVA de import, după țara anunțului."""
    price = item["price"] * fx.get(item.get("currency") or "RON", 1.0)
    country = item.get("country", "RO")
    if country == "RO":
        return price, COSTS["domestic_shipping"]
    if country in EU:
        return price, COSTS["eu_shipping_eur"] * fx["EUR"]
    ship = COSTS["non_eu_shipping_eur"] * fx["EUR"]
    return price, ship + (price + ship) * COSTS["non_eu_vat"]


def evaluate(items: list[dict], fx: dict, sell_market="olx.ro") -> list[dict]:
    """items = doar MATCH, cu preț. Pentru fiecare anunț-candidat la cumpărare, compară cu anunțurile
    identice de pe CELELALTE marketplace-uri (sau de pe piața de vânzare, dacă e altă sursă)."""
    out = []
    for cand in items:
        comps = [x for x in items if x is not cand and x["source"] != cand["source"]
                 and (x.get("condition_group") == cand.get("condition_group"))]
        scope = "alte marketplace-uri"
        if len(comps) < 3:   # fallback: aceeași piață, aceeași stare (marcat ca atare)
            comps = [x for x in items if x is not cand and x.get("condition_group") == cand.get("condition_group")]
            scope = "aceeași piață"
        if len(comps) < 3:
            continue
        vals = [x["price"] * fx.get(x.get("currency") or "RON", 1.0) for x in comps]
        med = statistics.median(vals)
        lo, hi = quantiles(vals)
        price, transport = landed_cost(cand, fx)
        recond = price * (COSTS["recondition_used"] if cand.get("condition_group") == "folosit"
                          else COSTS["recondition_unknown"] if cand.get("condition_group") != "nou" else 0)
        costs = transport + recond
        resale = med * (1 - COSTS["asking_discount"])
        net = resale - price - costs
        spread = (hi - lo) / med if med else 1
        conf = min(1.0, len(vals) / 8) * max(0.3, 1 - spread) * 0.85
        if not cand.get("verified"):
            conf *= 0.7                     # preț din fragment de căutare, pagină nedeschisă
        if scope == "aceeași piață":
            conf *= 0.8
        out.append({"listing": cand["url"], "source": cand["source"], "buy_ron": round(price),
                    "median_ron": round(med), "range_ron": [round(lo), round(hi)], "n_comps": len(vals),
                    "diff_ron": round(med - price), "costs_ron": round(costs), "net_profit_ron": round(net),
                    "roi_pct": round(100 * net / (price + costs), 1) if price + costs else None,
                    "confidence": round(conf, 2), "comparables_from": scope,
                    "condition": cand.get("condition_group")})
    return sorted(out, key=lambda r: r["net_profit_ron"], reverse=True)
