"""Deal Score pe 100 de puncte, cu ponderi și praguri configurabile și versionate."""
from __future__ import annotations

from dataclasses import dataclass, field

DEFAULT = {
    "versiune": 1,
    "ponderi": {"profit": 30, "roi": 20, "incredere": 15, "lichiditate": 15, "avantaj": 10, "stare": 10},
    "saturatie": {"profit_lei": 1500, "roi_pct": 100, "avantaj_pct": 50},
    "praguri": {"profit_net_min": 100, "roi_min": 25, "incredere_min": 0.70, "scor_min": 80},
    "categorii": {},   # ex: {"Auto": {"profit_net_min": 1500}}
}
LIQ = {"mare": 1.0, "medie": 0.65, "mica": 0.35}
COND = {"nou": 1.0, "resigilat": 0.9, "ca_nou": 0.9, "folosit": 0.7, "necunoscut": 0.6, "defect": 0.1}


@dataclass
class Score:
    total: int
    clasa: str
    componente: dict
    trece: bool
    motive_respins: list = field(default_factory=list)


def merge(cfg: dict | None) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULT.items()}
    for k, v in (cfg or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


def classify(total: int) -> str:
    if total >= 90:
        return "🔥🔥 Excepțional"
    if total >= 80:
        return "🔥 Foarte bun"
    if total >= 70:
        return "👀 De verificat"
    return "Slab"


def score(*, profit_net: float, roi: float, confidence: float, liquidity: str, below_pct: float,
          condition: str, risks: list, high_risk: bool, category: str = "", cfg: dict | None = None,
          low_confidence: bool = False) -> Score:
    c = merge(cfg)
    w, sat = c["ponderi"], c["saturatie"]
    th = dict(c["praguri"])
    th.update(c["categorii"].get(category, {}))
    clamp = lambda x: max(0.0, min(1.0, x))
    risk_pen = 0.15 * len([r for r in risks if r not in ("schimb",)])
    comp = {
        "profit": w["profit"] * clamp(profit_net / sat["profit_lei"]),
        "roi": w["roi"] * clamp(roi / sat["roi_pct"]),
        "incredere": w["incredere"] * clamp(confidence),
        "lichiditate": w["lichiditate"] * LIQ.get(liquidity, 0.5),
        "avantaj": w["avantaj"] * clamp(below_pct / sat["avantaj_pct"]),
        "stare": w["stare"] * clamp(COND.get(condition, 0.6) - risk_pen),
    }
    total = round(sum(comp.values()))
    why = []
    if high_risk:
        why.append("risc ridicat")
    if profit_net < th["profit_net_min"]:
        why.append(f"profit net sub {th['profit_net_min']:.0f} lei")
    if roi < th["roi_min"]:
        why.append(f"ROI sub {th['roi_min']:.0f}%")
    if confidence < th["incredere_min"] or low_confidence:
        why.append("încredere scăzută")
    if total < th["scor_min"]:
        why.append(f"scor sub {th['scor_min']}")
    return Score(total, classify(total), {k: round(v, 1) for k, v in comp.items()}, not why, why)
