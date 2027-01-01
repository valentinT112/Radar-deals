"""Copii: la unele produse (AirPods, Galaxy Buds, Apple Watch, Dyson pentru păr, boxe și căști de firmă, ceasuri scumpe)
OLX e plin de contrafaceri. Un preț mult sub al originalului nu e o ofertă, ci semnul copiei.

Judecăm după prețul originalului și după cum e scris anunțul. Nu putem dovedi că un anunț anume e o copie, de aceea
textul spune „probabil copie”, iar oferta nu se trimite."""
from __future__ import annotations

import re

from .models import norm_text

HAIR = {"supersonic", "airwrap", "airstrait", "corrale"}
AUDIO = {"jbl", "marshall", "bose", "sony", "beats", "sennheiser", "harman", "bang", "sonos"}
LUXURY = {"rolex", "omega", "tudor", "breitling", "longines"}
# sub ce parte din prețul originalului: (nou → copie, nou → de verificat, folosit → copie, folosit → de verificat)
# Tissot PRX: pe 1 ianuarie 2027 erau pe OLX bucăți „noi”, „full box”, la 400–500 de lei, când cel original cu quartz costă nou 1.700–1.900, iar cel automat peste 3.000
LIMITS = {"elvețian": (0.50, 0.75, 0.30, 0.62), "căști": (0.50, 0.75, 0.42, 0.60), "ceas": (0.50, 0.70, 0.30, 0.45), "păr": (0.45, 0.70, 0.30, 0.45), "audio": (0.40, 0.60, 0.22, 0.35), "lux": (0.60, 2.00, 0.50, 2.00)}
HINTS = re.compile(r"\baaa\b|\bpremium\b|\btip (?:airpods|apple|dyson|samsung|original)|\bbluetooth 5 ?\d?\b|\bios (?:si|cat si|plus)? ?android\b|\b(?:iphone|ios) (?:si |cat si |plus |sau )?(?:la |cu |pe )?android\b|\bandroid (?:si|cat si|plus|sau) (?:la |cu |pe )?(?:iphone|ios)\b|"
                   r"\bmai multe bucati\b|\bstoc disponibil\b|\btoate culorile\b|\bculori(?:le)? disponibil\w*\b|\bcompatibil\b|\bpentru comenzi\b|\bcomenzi (?:in|pe) (?:privat|whatsapp)\b|\bbucati disponibile\b|\bstoc limitat\b|\ben ?gros\b|\bplata (?:la )?(?:ramburs|livrare)\b|\bcadou (?:perfect|ideal)\b|\braport (?:pret|calitate)\b|\banimatie\b|\bpop ?up\b|\bin folie\b|\bgama variata\b|\btoate functiile (?:active|functioneaza)\b|\bsunet (?:clar|excelent)\b")


def family(idt) -> str:
    """Din ce grupă cu multe copii face parte produsul; gol dacă nu face."""
    if idt.accessory or not idt.brand:
        return ""
    if "casti" in idt.kinds | idt.nouns and idt.brand in ("apple", "samsung", "google"):
        return "căști"
    if "ceas" in idt.kinds and idt.brand in ("apple", "samsung"):
        return "ceas"
    if idt.brand == "dyson" and (HAIR & (idt.codes | set(idt.tokens)) or any(re.fullmatch(r"h[dst]\d\d", c) for c in idt.codes)):
        return "păr"
    if idt.brand in AUDIO and (idt.nouns & {"casti", "boxa"} or idt.brand in ("jbl", "marshall", "beats")):
        return "audio"
    if idt.brand == "tissot" and "prx" in set(idt.tokens) | set(idt.fingerprint.split()):
        return "elvețian"
    return "lux" if idt.brand in LUXURY else ""


def hints(title: str, desc: str) -> int:
    """Câte semne de anunț cu copii are textul."""
    return len({m[0] for m in HINTS.finditer(norm_text(f"{title} . {desc}"))})


def check(idt, price: float, state: str, original: float | None, signs: int = 0) -> tuple[int, str]:
    """(0 = nimic, 1 = de verificat, 2 = probabil copie; motivul). `original` = cât costă originalul, nou sau la prețul de sus de pe OLX."""
    fam = family(idt)
    if not fam or not original or not price:
        return 0, ""
    new, r = state in ("nou", "resigilat"), price / original
    bad, soft = LIMITS[fam][:2] if new else LIMITS[fam][2:]
    why = f"{round(r * 100)}% din prețul originalului"
    if r < bad or signs >= 2 and r < soft or signs and fam == "căști" and r < soft:
        return 2, "probabil copie: " + why
    return (1, "se vând multe copii: cere factura și verifică seria") if r < soft else (0, "")
