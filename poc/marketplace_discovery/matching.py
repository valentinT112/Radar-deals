"""Potrivire exactă în 4 niveluri, pe regulile deterministe din radar/identify.py (aceleași ca botul).
Un model AI poate doar SUGERA (câmpul `ai_hint`); verdictul îl dau regulile de mai jos."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from radar.identify import identify, match  # noqa: E402

MATCH, PROBABLE, NO_MATCH, INSUFFICIENT = "MATCH", "PROBABLE MATCH", "NO MATCH", "INSUFFICIENT DATA"


def _code(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def classify(product: dict, item: dict, ai_hint: str | None = None) -> tuple[str, list[str]]:
    target = identify(product["title"])
    text = f"{item.get('title', '')} {item.get('description', '') or item.get('snippet', '')}"
    lid = identify(item.get("title", ""), item.get("description", "") or item.get("snippet", ""))
    why = []

    # 1. identificatori unici: EAN/GTIN, apoi MPN
    gtin = _code(item.get("gtin"))
    if product.get("ean") and gtin:
        return (MATCH, ["EAN identic"]) if gtin == _code(product["ean"]) else (NO_MATCH, ["EAN diferit"])
    if lid.broken:
        return NO_MATCH, ["defect / pentru piese"]
    if lid.accessory and not target.accessory:
        return NO_MATCH, [f"accesoriu ({lid.accessory})"]
    if product.get("mpn") and _code(product["mpn"]) in _code(text) and not lid.accessory:
        why.append("MPN găsit în text")

    # 2. date insuficiente: fără marcă și fără model recunoscut
    if not lid.identifiable and not why:
        return INSUFFICIENT, ["marca sau modelul nu se pot citi din titlu"]

    # 3. semnătura produsului (variantă, capacitate, generație, coduri)
    level, conf = match(target, lid)
    if level == "different":
        diffs = []
        if target.variants != lid.variants:
            diffs.append(f"variantă {sorted(lid.variants) or '-'} ≠ {sorted(target.variants) or '-'}")
        if target.storage and lid.storage and target.storage != lid.storage:
            diffs.append(f"capacitate {sorted(lid.storage)}")
        if target.gen != lid.gen:
            diffs.append("generație diferită")
        if target.codes and lid.codes and not (target.codes <= lid.codes or lid.codes <= target.codes):
            diffs.append(f"model {sorted(lid.codes)}")
        return NO_MATCH, diffs or ["semnătură diferită"]
    if level == "similar":
        return (PROBABLE if why else INSUFFICIENT), why + ["doar cuvinte comune, fără cod de model"]

    # 4. „exact”: verificăm criteriile esențiale cerute de produsul țintă
    missing = []
    if target.storage and not lid.storage:
        missing.append("capacitatea lipsește")
    if target.codes and not lid.codes and not why:
        missing.append("codul de model lipsește")
    if lid.bundle == "corp" and target.bundle != "corp":
        missing.append("doar corp (fără acumulatori)")
    if missing or conf < 0.85:
        return PROBABLE, why + missing + ([f"încredere {conf}"] if conf < 0.85 else [])
    if ai_hint == NO_MATCH:
        why.append("AI a sugerat NO MATCH – de verificat manual")
    return MATCH, why + [f"semnătură identică ({conf})"]
