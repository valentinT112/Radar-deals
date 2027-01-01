"""Estimarea prețului de piață cu dovezi trasabile și încredere.

Pe OLX/Autovit avem doar prețuri cerute (anunțuri active), nu vânzări încheiate. De aceea estimarea
conservatoare aplică o reducere și e etichetată ca atare. Nu inventăm vânzări încheiate.
"""
from __future__ import annotations

import statistics
import time
from dataclasses import dataclass, field

ACTIVE, SOLD = "active_listing", "completed_sale"


@dataclass
class Observation:
    price: float
    url: str = ""
    source: str = ""
    currency: str = "RON"
    condition: str = ""
    observed_at: float = 0.0
    evidence: str = ACTIVE
    match_conf: float = 0.7
    idt: object = None                               # identitatea anunțului comparat, ca să știm ce variantă e
    asked: float = 0.0                               # prețul cerut, când `price` e adus la condițiile anunțului judecat
    why: str = ""                                    # de ce a fost adus; gol = altă memorie


@dataclass
class MarketEstimate:
    n: int = 0
    used: int = 0
    median: float | None = None
    low: float | None = None                         # cel mai mic preț cerut, fără valorile aberante
    mean: float | None = None
    conservative: float | None = None
    upper: float | None = None
    confidence: float = 0.0
    low_confidence: bool = True
    dispersion: float | None = None
    evidence_type: str = ACTIVE
    match: float = 0.0                               # cât de bine se potrivesc, în medie, anunțurile comparate
    sure: int = 0                                    # câte dintre ele au sigur aceeași configurație
    trade: float | None = None                       # prețul la care se vinde, estimat din anunțurile dispărute
    basis: str = ""                                  # starea cu care s-a comparat: nou | resigilat | folosit | mixt
    brought: int = 0                                 # câte prețuri au fost aduse de la altă memorie
    asked: list = field(default_factory=list)        # toate prețurile cerute, fără cele aberante: câți vând mai ieftin decât ai vinde tu
    evidence: list = field(default_factory=list)  # max 10 observații, pentru trasabilitate

    def as_dict(self):
        return {k: getattr(self, k) for k in ("n", "used", "low", "median", "mean", "conservative", "upper", "confidence",
                                              "low_confidence", "dispersion", "evidence_type")}


def _quantile(sorted_vals, q):
    if not sorted_vals:
        return None
    pos = (len(sorted_vals) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def plausible(vals) -> list:
    """Fără valorile aberante (regula IQR, 1.5×): un preț de 1 leu sau de zece ori mai mare nu e o ofertă la produsul acela."""
    v = sorted(x for x in vals if x and x > 0)
    if len(v) < 4:
        return v
    q1, q3 = _quantile(v, 0.25), _quantile(v, 0.75)
    iqr = q3 - q1
    return [x for x in v if q1 - 1.5 * iqr <= x <= q3 + 1.5 * iqr]


def remove_outliers(vals):
    """Fără valorile aberante, apoi tăiem 10% de la capete dacă sunt multe."""
    v = plausible(vals)
    if len(v) >= 10:
        k = len(v) // 10
        v = v[k:len(v) - k]
    return v


def estimate(obs: list[Observation], *, active_discount=0.10, min_n=5, now=None,
             max_age_days=60, min_confidence=0.70) -> MarketEstimate:
    now = now or time.time()
    good = [o for o in obs if o.price > 0 and o.match_conf >= 0.3
            and (not o.observed_at or now - o.observed_at <= max_age_days * 86400)]
    est = MarketEstimate(n=len(good))
    if not good:
        return est
    sold = [o for o in good if o.evidence == SOLD]
    base = sold if len(sold) >= min_n else good  # preferăm vânzările încheiate, când există destule
    est.evidence_type = SOLD if base is sold else ACTIVE
    vals = remove_outliers([o.price for o in base])
    est.used = len(vals)
    est.sure = min(est.used, sum(o.match_conf >= 0.75 for o in base))
    est.brought = min(est.used, sum(bool(o.asked) and not o.why for o in base))
    if len(vals) < 3:
        return est
    est.median, est.mean = round(statistics.median(vals), 2), round(statistics.fmean(vals), 2)
    est.asked = plausible([o.price for o in base])
    est.low = round(est.asked[0], 2)
    p25, p75 = _quantile(vals, 0.25), _quantile(vals, 0.75)
    est.dispersion = round((p75 - p25) / est.median, 3) if est.median else None
    disc = 0.0 if est.evidence_type == SOLD else active_discount
    # conservator: între p25 și mediană, minus reducerea pentru prețuri cerute (nu vândute)
    est.conservative = round(((p25 + est.median) / 2) * (1 - disc), 2)
    est.upper = round(p75, 2)
    # încredere: număr de comparabile, dispersie, potrivirea produsului, tipul dovezii
    c_n = min(1.0, len(vals) / 12)
    c_disp = max(0.0, 1 - (est.dispersion or 1) / 0.8)
    c_match = est.match = sum(o.match_conf for o in base) / len(base)
    c_type = 1.0 if est.evidence_type == SOLD else 0.85
    est.confidence = round(max(0.0, min(1.0, (0.4 * c_n + 0.35 * c_disp + 0.25 * c_match) * c_type)), 2)
    est.low_confidence = len(vals) < min_n or est.confidence < min_confidence
    est.evidence = [{"url": o.url, "price": o.price, "source": o.source, "evidence": o.evidence,
                     "observed_at": int(o.observed_at), "match": o.match_conf, **({"asked": o.asked, "why": o.why} if o.why else {"asked": o.asked, "gb": " ".join(sorted(o.idt.storage)).upper()} if o.asked else {})}
                    for o in sorted(base, key=lambda o: abs(o.price - est.median))[:10]]
    return est
