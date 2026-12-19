"""Identificarea produsului din titlu: marcă, model, stare, accesorii, riscuri.

Determinist (reguli + dicționare). Un LLM poate completa clasificarea, dar nu stabilește prețuri.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .models import norm_text

BRANDS = """apple iphone ipad macbook samsung galaxy xiaomi redmi huawei honor google pixel oneplus oppo motorola nokia sony
playstation ps5 ps4 xbox nintendo switch steam deck lenovo dell hp asus acer msi razer lg philips panasonic canon nikon
fujifilm gopro dji garmin bose jbl marshall sennheiser bosch makita dewalt milwaukee hilti metabo festool einhell ryobi
stihl husqvarna karcher worx black decker parkside knipex wera dyson roborock irobot delonghi nespresso krups tefal
thermomix lego trek specialized cube giant scott cannondale merida canyon santa cruz orbea ktm husqvarna yamaha honda
suzuki kawasaki polaris can am cfmoto segway linhai tgb bmw audi mercedes volkswagen vw skoda dacia renault ford opel
toyota hyundai kia peugeot citroen volvo mazda nissan seat porsche tesla rolex omega tissot seiko casio cybex stokke
bugaboo maxi cosi britax chicco ikea weber traeger nvidia rtx amd ryzen intel""".split()
MULTI = {"black decker": "black+decker", "can am": "can-am", "maxi cosi": "maxi-cosi", "santa cruz": "santa cruz",
         "steam deck": "steam deck"}

CONDITION = [  # ordinea contează: prima potrivire câștigă
    ("defect", r"\b(defect\w*|nu (porneste|functioneaza)|pentru piese|piese|dezmembr\w*|blocat\w*|icloud|spart\w*|ars\w*)\b"),
    ("ca_nou", r"\b(ca nou(a)?|impecabil\w*|stare perfecta|fara urme)\b"),
    ("nou", r"\b(nou(a|t)?|sigilat\w*|nedesfacut\w*|in tipla|cu eticheta)\b"),
    ("folosit", r"\b(folosit\w*|second|utilizat\w*|uzat\w*)\b"),
]
RISKS = {
    "piese/defect": r"\b(defect\w*|pentru piese|piese|nu porneste|nu functioneaza|dezmembr\w*)\b",
    "blocat/cont": r"\b(blocat\w*|icloud|cont google|frp|codat)\b",
    "posibil fals": r"\b(replica|copie|aaa|fake|imitatie|first copy|1:1)\b",
    "schimb": r"\b(schimb|variante|sau schimb)\b",
    "fără acte": r"\b(fara acte|fara factura si cutie|neinmatriculabil|fara cvi)\b",
    "închiriere/serviciu": r"\b(inchiriez|inchiriere|reparatii|service|cumpar)\b",
}
HIGH_RISK = {"posibil fals", "blocat/cont", "închiriere/serviciu"}
ACCESSORIES = {"cutie": r"\b(cutie|ambalaj)\b", "factură": r"\bfactur\w*\b", "garanție": r"\bgarant\w*\b",
               "încărcător": r"\b(incarcator|incarcatoare)\b", "acumulator": r"\b(acumulator\w*|baterii?)\b"}
MISSING = r"\bfara (incarcator|acumulator\w*|baterie|cutie|telecomanda|cablu)\b"
MODEL_RE = re.compile(r"\b(?=[a-z0-9-]*\d)(?=[a-z0-9-]*[a-z])[a-z0-9]+(?:-[a-z0-9]+)*\b|\b\d{2,5}\b")
VARIANTS = {"pro", "max", "plus", "mini", "ultra", "lite", "se", "air", "fe", "neo", "turbo", "sport", "xl"}
STOP_MODEL = {"2023", "2024", "2025", "2026", "1", "2", "3", "4"}


@dataclass
class Identity:
    brand: str = ""
    model: str = ""
    tokens: list = field(default_factory=list)
    condition: str = "necunoscut"
    accessories: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    risks: list = field(default_factory=list)
    ean: str = ""

    @property
    def high_risk(self) -> bool:
        return bool(HIGH_RISK & set(self.risks))

    def label(self) -> str:
        return " ".join(x for x in (self.brand, self.model) if x) or "neidentificat"


ALIAS = {"iphone": "apple", "ipad": "apple", "macbook": "apple", "galaxy": "samsung", "redmi": "xiaomi",
         "playstation": "sony", "ps5": "sony", "ps4": "sony", "vw": "volkswagen", "rtx": "nvidia", "ryzen": "amd",
         "pixel": "google", "switch": "nintendo"}
UNIT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s+(gb|tb|cc|cp|hp|w|v|mah|mm|inch|kg|l)\b")


def identify(title: str, description: str = "") -> Identity:
    t = UNIT_RE.sub(r"\1\2", norm_text(f"{title} {description}"))
    idt = Identity()
    for k, v in MULTI.items():
        if re.search(rf"\b{k}\b", t):
            idt.brand = v
            break
    if not idt.brand:
        idt.brand = next((w for w in t.split() if w in BRANDS), "")
    idt.brand = ALIAS.get(idt.brand, idt.brand)
    models = [m for m in MODEL_RE.findall(t) if m not in STOP_MODEL and not re.fullmatch(r"\d{6,}", m)]
    words = t.split()
    var = [w for w in words if w in VARIANTS]
    idt.model = " ".join(models[:2] + [v for v in var if v not in models][:2])
    ean = re.search(r"\b\d{8}(\d{4,5})?\b", t)
    idt.ean = ean.group(0) if ean else ""
    idt.tokens = sorted(set(t.split()) - {"de", "si", "cu", "la", "in", "pt", "pentru", "vand", "vanzare"})
    for name, rx in CONDITION:
        if re.search(rx, t):
            idt.condition = name
            break
    idt.risks = [k for k, rx in RISKS.items() if re.search(rx, t)]
    idt.accessories = [k for k, rx in ACCESSORIES.items() if re.search(rx, t)]
    idt.missing = [m.group(1) for m in re.finditer(MISSING, t)]
    miss_map = {"incarcator": "încărcător", "cutie": "cutie", "baterie": "acumulator"}
    gone = {miss_map.get(m, "acumulator" if m.startswith("acumulator") else m) for m in idt.missing}
    idt.accessories = [a for a in idt.accessories if a not in gone]
    return idt


def match(a: Identity, b: Identity) -> tuple[str, float]:
    """Compară două produse: exact / similar / different, cu încredere 0..1. Similar ≠ identic."""
    if a.ean and a.ean == b.ean:
        return "exact", 0.98
    if a.brand and b.brand and a.brand != b.brand:
        return "different", 0.05
    ma, mb = set(a.model.split()), set(b.model.split())
    if ma and mb and ma != mb and not (ma & mb):
        return "different", 0.15
    va, vb = ma & VARIANTS, mb & VARIANTS
    if ma and mb and (ma - VARIANTS) == (mb - VARIANTS) and va != vb:
        return "similar", 0.35          # aceeași generație, altă configurație (ex. 14 vs 14 Pro)
    if ma and mb and (ma - VARIANTS) != (mb - VARIANTS) and (ma & mb):
        return "similar", 0.4           # altă memorie/generație parțial diferită
    ta, tb = set(a.tokens), set(b.tokens)
    j = len(ta & tb) / max(1, len(ta | tb))
    if ma and ma == mb and (not a.brand or a.brand == b.brand):
        return "exact", round(min(0.95, 0.75 + j / 2), 2)
    return ("similar" if j >= 0.45 else "different"), round(j, 2)
