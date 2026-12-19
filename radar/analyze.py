"""Orchestrare: anunț + comparabile → identificare → preț de piață → profit → scor."""
from __future__ import annotations

import time
from dataclasses import dataclass

from . import identify as ident
from . import pricing, profit, scoring


@dataclass
class Analysis:
    identity: ident.Identity
    estimate: pricing.MarketEstimate
    profit: profit.ProfitResult | None
    score: scoring.Score | None
    below_pct: float = 0.0

    @property
    def passed(self):
        return bool(self.score and self.score.trece)


def analyze(listing, comparables, *, liquidity="medie", category="", cfg: dict | None = None,
            history_prices=(), now=None) -> Analysis:
    """comparables: listă de dict {url, title, price, source}. history_prices: prețuri anterioare fără URL."""
    cfg = cfg or {}
    pcfg = cfg.get("profit", {})
    now = now or time.time()
    me = ident.identify(listing.title)
    obs = []
    for c in comparables:
        if c.get("url") == listing.url:
            continue
        kind, conf = ident.match(me, ident.identify(c.get("title", "")))
        if kind == "different":
            continue
        obs.append(pricing.Observation(price=float(c["price"]), url=c.get("url", ""), source=c.get("source", ""),
                                       observed_at=now, match_conf=conf if kind == "similar" else max(conf, 0.8)))
    # istoricul aceleiași căutări: aceeași interogare, fără URL → potrivire medie
    obs += [pricing.Observation(price=float(p), observed_at=now, match_conf=0.5) for p in history_prices]
    est = pricing.estimate(obs, active_discount=float(pcfg.get("reducere_preturi_cerute", 0.10)),
                           min_confidence=float(scoring.merge(cfg.get("scor"))["praguri"]["incredere_min"]))
    if not est.conservative:
        return Analysis(me, est, None, None)
    sc_cfg = scoring.merge(cfg.get("scor"))
    th = dict(sc_cfg["praguri"])
    th.update(sc_cfg["categorii"].get(category, {}))
    costs = profit.Costs(transport=float(pcfg.get("transport", 50)), reparatii=float(pcfg.get("reparatii", 0)))
    pr = profit.compute(listing.price, est.conservative, costs=costs, canal=pcfg.get("canal", "olx"),
                        channels=pcfg.get("canale"), risk_pct=float(pcfg.get("rezerva_risc_pct", 0.05)),
                        confidence=est.confidence, target_roi=float(th["roi_min"]),
                        min_profit=float(th["profit_net_min"]))
    below = (est.median - listing.price) / est.median * 100 if est.median else 0.0
    sc = scoring.score(profit_net=pr.profit_net, roi=pr.roi, confidence=est.confidence, liquidity=liquidity,
                       below_pct=below, condition=me.condition, risks=me.risks, high_risk=me.high_risk,
                       category=category, cfg=cfg.get("scor"), low_confidence=est.low_confidence)
    return Analysis(me, est, pr, sc, round(below, 1))


def alert_text(listing, a: Analysis, *, search_name="", marketplace="", price_drop=None, fmt=lambda n: f"{n:,.0f}".replace(",", ".")):
    pr, est, sc, me = a.profit, a.estimate, a.score, a.identity
    head = ("📉 PREȚ SCĂZUT" if price_drop else sc.clasa) + f" · scor {sc.total}/100"
    lines = [head, listing.title[:150],
             f"🏪 {marketplace or listing.source}" + (f" · {search_name}" if search_name else ""),
             f"💰 Preț: {fmt(listing.price)} lei" + (f" (era {fmt(price_drop)} lei)" if price_drop else ""),
             f"🎯 Revânzare prudentă: {fmt(est.conservative)} lei (mediană {fmt(est.median)} · sus {fmt(est.upper)})",
             f"📈 Profit net ~{fmt(pr.profit_net)} lei · ROI {pr.roi:.0f}% · max. de plătit {fmt(pr.pret_maxim_recomandat)} lei",
             f"🧮 Încredere {round(est.confidence * 100)}% · {est.used} anunțuri comparabile"
             + (" · ⚠️ ESTIMARE NESIGURĂ" if est.low_confidence else ""),
             f"🔎 Produs: {me.label()} · stare: {me.condition.replace('_', ' ')}"
             + (f" · are: {', '.join(me.accessories)}" if me.accessories else "")
             + (f" · lipsă: {', '.join(me.missing)}" if me.missing else "")]
    if listing.location:
        lines.append(f"📍 {listing.location}")
    ip = pr.ipoteze
    lines.append(f"🧾 Costuri incluse: transport {fmt(ip['transport'])} lei, rezervă risc {round(ip['rezerva_risc_pct'] * 100)}%, "
                 f"{ip['canal']}. Prețuri cerute, nu vânzări încheiate (−10%).")
    risks = me.risks + (["prea ieftin – verifică să nu fie țeapă"] if a.below_pct >= 60 else [])
    if risks:
        lines.append("⚠️ Riscuri: " + ", ".join(risks))
    lines.append(listing.url)
    return "\n".join(lines)
