"""Orchestrare: anunț + comparabile → identificare → preț de piață → profit → scor."""
from __future__ import annotations

import time
from dataclasses import dataclass

from . import identify as ident
from . import compare, pricing, profit, scoring


@dataclass
class Analysis:
    identity: ident.Identity
    estimate: pricing.MarketEstimate
    profit: profit.ProfitResult | None
    score: scoring.Score | None
    below_pct: float = 0.0
    blockers: list = None

    @property
    def passed(self):
        return bool(self.score and self.score.trece)


def analyze(listing, comparables, *, liquidity="medie", category="", cfg: dict | None = None,
            history_prices=(), query: str = "", now=None, max_below: float = 85.0, vehicle: bool = False, offers=()) -> Analysis:
    """comparables: listă de dict {url, title, price, source}.
    La preț intră DOAR produsele identice (potrivire „exact”), separat pe stare (nou / folosit) când sunt destule.
    history_prices e ignorat: prețurile fără titlu nu pot fi verificate ca fiind același produs (audit C1)."""
    # vehicle: comparabilele au fost deja filtrate după an, km, combustibil și putere (titlul nu identifică mașina)
    cfg = cfg or {}
    pcfg = cfg.get("profit", {})
    now = now or time.time()
    me = ident.identify(listing.title)
    blockers = []
    if me.broken:
        blockers.append("produs stricat sau pentru piese")
    if not vehicle and not me.identifiable:
        blockers.append("produs neidentificabil (fără marcă și model)")
    mine = compare.state_of(listing.title, (listing.extra or {}).get("state", "")) or "folosit"   # neprecizat = tratat prudent ca folosit
    if mine == "defect" and not me.broken:
        blockers.append("descrierea spune că e stricat sau blocat")
    exact, seen = [], set()
    for c in comparables:
        if c.get("url") == listing.url or c.get("url") in seen:
            continue
        other = ident.identify(c.get("title", ""))
        if vehicle:
            kind, conf = ("different", 0.0) if other.broken else ("exact", float(c.get("match", 0.6)))
        else:
            kind, conf = ident.match(me, other)
        if kind != "exact":
            continue
        seen.add(c.get("url"))
        exact.append(pricing.Observation(price=float(c["price"]), url=c.get("url", ""), source=c.get("source", ""),
                                         observed_at=now, match_conf=conf,
                                         condition="" if vehicle else compare.state_of(c.get("title", ""), c.get("state", "")) or "folosit"))
    exact = [o for o in exact if o.condition != "defect"]
    # Nou cu nou, resigilat cu resigilat, folosit cu folosit. Când nu sunt destule în aceeași stare, coborâm DOAR spre stări
    # mai slabe (un produs nou valorează cel puțin cât unul folosit); un produs folosit nu se compară niciodată cu unele noi.
    lower = {"nou": ("nou", "resigilat", "folosit"), "resigilat": ("resigilat", "folosit")}.get(mine, ("folosit",))
    same = exact if vehicle else [o for o in exact if o.condition == mine]
    obs = same if len(same) >= 4 or len(lower) == 1 else [o for o in exact if o.condition in lower]
    est = pricing.estimate(obs, active_discount=float(pcfg.get("reducere_preturi_cerute", 0.10)),
                           min_confidence=float(scoring.merge(cfg.get("scor"))["praguri"]["incredere_min"]))
    est.basis = "" if vehicle else mine if obs is same or len(obs) == len(same) else "mixt"
    if est.basis == "mixt" and est.confidence:
        est.confidence = round(est.confidence * 0.8, 2)   # comparabile în altă stare: încredere mai mică
        est.low_confidence = est.low_confidence or est.confidence < scoring.merge(cfg.get("scor"))["praguri"]["incredere_min"]
    ref_new, _ = (None, "") if vehicle else compare.new_reference(offers, [c for c in comparables if c.get("url") in seen])
    if ref_new and est.conservative and ref_new >= 0.4 * est.conservative:
        # nimeni nu dă pe unul folosit cât costă nou în magazin
        cap = ref_new * {"nou": 0.95, "resigilat": 0.88}.get(mine, 0.80)
        if cap < est.conservative:
            est.conservative = round(cap, 2)
    if not est.conservative:
        why = blockers or [f"prea puține produse identice pe piață ({len(obs)})"]
        return Analysis(me, est, None, None, 0.0, why)
    sc_cfg = scoring.merge(cfg.get("scor"))
    th = dict(sc_cfg["praguri"])
    th.update(sc_cfg["categorii"].get(category, {}))
    pr = profit.compute(listing.price, est.conservative, costs=costs_for(listing, me, est, pcfg),
                        canal=pcfg.get("canal", "olx"), channels=pcfg.get("canale"),
                        risk_pct=float(pcfg.get("rezerva_risc_pct", 0.05)), confidence=est.confidence,
                        target_roi=float(th["roi_min"]), min_profit=float(th["profit_net_min"]))
    below = (est.median - listing.price) / est.median * 100 if est.median else 0.0
    if below >= max_below:
        blockers.append(f"preț anormal ({below:.0f}% sub piață: eroare, țeapă sau alt produs)")
    if below >= 50 and len(obs) < 5:
        blockers.append("prea puține produse identice pentru o reducere atât de mare (posibil alt produs)")
    sc = scoring.score(profit_net=pr.profit_net, roi=pr.roi, confidence=est.confidence, liquidity=liquidity,
                       below_pct=below, condition=me.condition, risks=me.risks, high_risk=me.high_risk,
                       category=category, cfg=cfg.get("scor"), low_confidence=est.low_confidence)
    if blockers:
        sc.trece = False
        sc.motive_respins = blockers + sc.motive_respins
    return Analysis(me, est, pr, sc, round(below, 1), blockers)


def costs_for(listing, me, est, pcfg) -> profit.Costs:
    """Costuri realiste (audit H5): transport după distanță, recondiționare după stare."""
    from . import geo
    transport = geo.transport_cost(listing.location, pcfg)
    recond_pct = {"nou": 0.0, "ca_nou": 0.0, "folosit": 0.03, "necunoscut": 0.05}.get(me.condition, 0.05)
    recond = float(pcfg.get("reparatii", 0)) + recond_pct * (est.conservative or 0)
    return profit.Costs(transport=transport, reparatii=round(recond, 2))


STOP_Q = {"de", "si", "cu", "la", "in", "pt", "pentru", "standard", "original", "nou", "noua", "folosit"}


def query_coverage(me: ident.Identity, query: str) -> float:
    """Cât din interogarea căutării se regăsește în titlul anunțului (0..1). Fără interogare: 1."""
    from .models import norm_text
    q = [t for t in ident.UNIT_RE.sub(r"\1\2", norm_text(query)).split() if t not in STOP_Q]
    if not q:
        return 1.0
    toks = set(me.tokens)
    joined = "".join(me.tokens)
    hit = sum(1 for t in q if t in toks or (t.isdigit() and any(x.endswith(t) and x[:-len(t)].isalpha() for x in toks)))
    return hit / len(q)


def alert_text(listing, a: Analysis, *, search_name="", marketplace="", price_drop=None, car="", cars=None, fmt=lambda n: f"{n:,.0f}".replace(",", ".")):
    pr, est, sc, me = a.profit, a.estimate, a.score, a.identity
    head = ("📉 PREȚ SCĂZUT" if price_drop else sc.clasa) + f" · scor {sc.total}/100"
    lines = [head, listing.title[:150],
             f"🏪 {marketplace or listing.source}" + (f" · {search_name}" if search_name else ""),
             f"💰 Preț: {fmt(listing.price)} lei" + (f" (era {fmt(price_drop)} lei)" if price_drop else ""),
             f"🎯 Revânzare prudentă: {fmt(est.conservative)} lei (mediană {fmt(est.median)} · sus {fmt(est.upper)})",
             f"📈 Profit net ~{fmt(pr.profit_net)} lei · ROI {pr.roi:.0f}% · max. de plătit {fmt(pr.pret_maxim_recomandat)} lei",
             f"🧮 Încredere {round(est.confidence * 100)}% · {est.used} anunțuri comparabile"
             + (f" în aceeași stare ({est.basis})" if est.basis in compare.STATES else " (nou/resigilat comparat și cu folosite, deci prudent)" if est.basis == "mixt" else "")
             + (" · ⚠️ ESTIMARE NESIGURĂ" if est.low_confidence else ""),
             f"🚗 Mașina: {car}" if car else
             f"🔎 Produs: {me.label()} · stare: {(compare.state_of(listing.title, (listing.extra or {}).get('state', '')) or 'neprecizată') if not me.broken else 'defect'}"
             + (f" · are: {', '.join(me.accessories)}" if me.accessories else "")
             + (f" · lipsă: {', '.join(me.missing)}" if me.missing else "")]
    if listing.location:
        lines.append(f"📍 {listing.location}")
    ip = pr.ipoteze
    lines.append(f"🧾 Costuri incluse: transport {fmt(ip['transport'])} lei, recondiționare {fmt(ip['reparatii'])} lei, "
                 f"rezervă risc {round(ip['rezerva_risc_pct'] * 100)}%, {ip['canal']}. Prețuri cerute, nu vânzări încheiate (−10%).")
    risks = me.risks + (["prea ieftin – verifică să nu fie țeapă"] if a.below_pct >= 60 else [])
    if risks:
        lines.append("⚠️ Riscuri: " + ", ".join(risks))
    lines.append(listing.url)
    ev = sorted([e for e in est.evidence if e.get("url")], key=lambda e: abs(e["price"] - (est.median or 0)))[:3]
    if ev:   # după linkul anunțului, ca previzualizarea Telegram să rămână a anunțului
        lines.append("🔗 Mașini la fel (versiune, motor, putere, cutie), folosite la preț:" if car else "🔗 Produse identice folosite la preț:")
        lines += [f"• {fmt(e['price'])} lei – " + (f"{cars[e['url']]}\n" if (cars or {}).get(e["url"]) else "") + e["url"] for e in ev]
    return "\n".join(lines)
