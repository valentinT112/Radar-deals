"""PoC „defect, bun de reparat”. Nu presupune costuri de reparație: calculează cât poți cheltui cel mult pe piese și manoperă."""
from __future__ import annotations

import re

from radar.models import norm_text

# defecte cu cauză numită; „nu pornește” și „apă” sunt loterie, deci sunt marcate separat
FAULTS = [("ecran", r"\b(ecran|display|sticla|touch)\b"), ("baterie/acumulator", r"\b(baterie|bateria|acumulator)\b"),
          ("mufă/încărcare", r"\b(mufa|nu incarca|incarcare)\b"), ("motor/mecanic", r"\b(motor|cutie de viteze|ambreiaj|pompa|rulment\w*)\b"),
          ("necunoscut (risc mare)", r"\b(nu porneste|nu se aprinde|apa|inundat\w*|udat\w*|placa de baza)\b")]
NO_GO = re.compile(r"\b(icloud|blocat\w*|cont google|frp|codat|dezmembr\w*|pentru piese|piese|replica|reparatii|reparam|service|cumpar\w*)\b")
IS_FAULT = re.compile(r"\b(defect\w*|nu (?:porneste|functioneaza|merge|incarca|se aprinde)|spart\w*|crapat\w*|fisurat\w*|de reparat|necesita reparatie)\b")
PART = re.compile(r"^(?:vand |vind )?(?:ecran|display|sticla|baterie|acumulator|placa de baza|carcasa|mufa|capac|motor|husa|folie)\b")


def fault(title: str, description: str = "") -> str:
    """Tipul defectului sau "" dacă nu e un produs întreg, defect, care se poate repara."""
    t = norm_text(title)
    full = norm_text(f"{title} {description}")
    if not IS_FAULT.search(full) or NO_GO.search(full) or PART.search(t):
        return ""
    return next((n for n, rx in FAULTS if re.search(rx, full)), "nespecificat")


def strip_fault(title: str) -> str:
    """Titlul fără cuvintele despre defect, ca produsul să fie comparat cu bucăți funcționale."""
    t = IS_FAULT.sub(" ", norm_text(title))
    return " ".join(re.sub(r"\b(ecran|display|sticla|touch|baterie|bateria|cu|la|are)\b", " ", t).split())


def repair_budget(price, conservative, transport=50.0, risk_pct=0.05, min_profit=150.0) -> float:
    """Cât poți plăti cel mult pe piese + manoperă, ca să rămâi cu profitul minim cerut."""
    return round(conservative * (1 - risk_pct) - price - transport - min_profit)
