"""Calcul financiar determinist. Fără LLM, fără estimări ascunse: toate ipotezele sunt vizibile."""
from __future__ import annotations

from dataclasses import dataclass, asdict

# Modele de costuri pe canal de revânzare (configurabile din config.yaml → profit.canale)
DEFAULT_CHANNELS = {
    "olx": {"comision_pct": 0.0, "fix": 0.0, "plata_pct": 0.0, "livrare": 0.0, "ambalaj": 0.0,
            "nota": "anunț gratuit, predare personală"},
    "olx_livrare": {"comision_pct": 0.0, "fix": 0.0, "plata_pct": 0.0, "livrare": 0.0, "ambalaj": 10.0,
                    "nota": "taxa de livrare o plătește cumpărătorul"},
    "facebook": {"comision_pct": 0.0, "fix": 0.0, "plata_pct": 0.0, "livrare": 0.0, "ambalaj": 0.0,
                 "nota": "predare personală"},
    "emag_marketplace": {"comision_pct": 0.12, "fix": 0.0, "plata_pct": 0.0, "livrare": 20.0, "ambalaj": 10.0,
                         "nota": "comision mediu estimat, variază pe categorie – verifică în contul tău"},
    "vinted": {"comision_pct": 0.0, "fix": 0.0, "plata_pct": 0.0, "livrare": 0.0, "ambalaj": 5.0,
               "nota": "taxa de protecție o plătește cumpărătorul"},
}


@dataclass
class Costs:
    transport: float = 0.0      # drumul tău până la vânzător
    livrare_cumparare: float = 0.0
    reparatii: float = 0.0
    accesorii: float = 0.0
    altele: float = 0.0


@dataclass
class ProfitResult:
    pret_cumparare: float
    revanzare: float
    cost_achizitie: float
    costuri_vanzare: float
    rezerva_risc: float
    profit_brut: float
    profit_net: float
    roi: float
    marja: float
    prag_rentabilitate: float
    pret_maxim_recomandat: float
    profit_ajustat_risc: float
    canal: str
    ipoteze: dict

    def as_dict(self):
        return asdict(self)


def channel(name: str, channels: dict | None = None) -> dict:
    ch = dict(DEFAULT_CHANNELS.get(name, DEFAULT_CHANNELS["olx"]))
    ch.update((channels or {}).get(name, {}))
    return ch


def sale_costs(resale: float, ch: dict) -> float:
    return resale * (ch["comision_pct"] + ch["plata_pct"]) + ch["fix"] + ch["livrare"] + ch["ambalaj"]


def compute(purchase: float, resale: float, *, costs: Costs | None = None, canal: str = "olx",
            channels: dict | None = None, risk_pct: float = 0.05, confidence: float = 1.0,
            target_roi: float = 25.0, min_profit: float = 100.0) -> ProfitResult:
    if purchase < 0 or resale < 0:
        raise ValueError("prețurile nu pot fi negative")
    costs = costs or Costs()
    ch = channel(canal, channels)
    acq = purchase + costs.transport + costs.livrare_cumparare + costs.reparatii + costs.accesorii + costs.altele
    sell = sale_costs(resale, ch)
    reserve = resale * risk_pct
    gross = resale - purchase
    net = resale - acq - sell - reserve
    roi = net / acq * 100 if acq else 0.0
    # prag: revânzarea minimă la care nu pierzi (rezolvat exact pentru costurile procentuale)
    pct = ch["comision_pct"] + ch["plata_pct"] + risk_pct
    fixed = ch["fix"] + ch["livrare"] + ch["ambalaj"]
    breakeven = (acq + fixed) / (1 - pct) if pct < 1 else float("inf")
    # prețul maxim de cumpărare care păstrează și ROI-ul țintă și profitul minim
    other = acq - purchase
    avail = resale - sell - reserve
    by_roi = avail / (1 + target_roi / 100) - other
    by_profit = avail - min_profit - other
    max_buy = max(0.0, min(by_roi, by_profit))
    r = lambda x: round(x, 2)
    return ProfitResult(
        pret_cumparare=r(purchase), revanzare=r(resale), cost_achizitie=r(acq), costuri_vanzare=r(sell),
        rezerva_risc=r(reserve), profit_brut=r(gross), profit_net=r(net), roi=r(roi),
        marja=r(net / resale * 100 if resale else 0.0), prag_rentabilitate=r(breakeven),
        pret_maxim_recomandat=r(max_buy), profit_ajustat_risc=r(net * max(0.0, min(1.0, confidence))),
        canal=canal, ipoteze={"canal": ch.get("nota", canal), "comision_pct": ch["comision_pct"],
                              "rezerva_risc_pct": risk_pct, **asdict(costs)})
