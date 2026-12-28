"""Altă variantă decât cea vândută: dacă majoritatea comparațiilor au un cuvânt de model care lipsește din anunț
(„Lux”, „Nural”, „A22”, „modat”), prețul lor nu e al produsului nostru. Cuvintele obișnuite se învață din titlurile adunate."""
from __future__ import annotations

import re
from collections import defaultdict

from .identify import BRANDS
from .models import norm_text

SHARE, MIN_COMPS, GENERIC_BRANDS = 0.6, 3, 8
COLORS = set("negru neagra alb alba alba argintiu gri rosu rosie albastru albastra verde auriu roz mov black white silver gold blue green red pink purple graphite titanium titan natural desert midnight starlight orange burgundy sierra pacific cosmic lavender space gray grey".split())


ALSO = set("uscator uscatorul uscat par parul feon ondulator aparat disk disc cititor nuron polizor flex consola telefon laptop leptop playstation ps5 vand vind".split())


def tokens(title: str) -> set:
    return {w for w in norm_text(title).split() if len(w) >= 3 and re.search(r"[a-z]", w) and not re.fullmatch(r"\d+(?:mm|gb|tb|cm|km|cp|w|v|ah)", w)}


def common_words(rows) -> set:
    """Cuvinte folosite la multe mărci diferite: „garantie”, „sigilat”, „256gb”. rows: (marcă, titlu)."""
    seen = defaultdict(set)
    for brand, title in rows:
        for w in tokens(title or ""):
            if len(seen[w]) < GENERIC_BRANDS:
                seen[w].add(brand or "")
    return {w for w, b in seen.items() if len(b) >= GENERIC_BRANDS}


def missing(title: str, desc: str, comps: list, common: set) -> str:
    """Cuvântul de model pe care îl au comparațiile și anunțul nu; gol dacă nu e niciunul. comps: [titlu]."""
    if len(comps) < MIN_COMPS:
        return ""
    mine, squeezed = tokens(f"{title} {desc}"), norm_text(f"{title} {desc}").replace(" ", "")
    count = defaultdict(int)
    for t in comps:
        for w in tokens(t):
            count[w] += 1
    bad = [(n, w) for w, n in count.items() if n / len(comps) >= SHARE and w not in mine and w not in common and w not in COLORS and w not in ALSO and w not in BRANDS and w not in squeezed]
    return max(bad)[1] if bad else ""
