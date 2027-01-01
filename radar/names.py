"""Numele de citit ale produselor, făcute din amprenta lor."""
from __future__ import annotations

import re

WORDS = {"hp": "HP", "lg": "LG", "jbl": "JBL", "dji": "DJI", "ktm": "KTM", "amd": "AMD", "nvidia": "NVIDIA", "ram": "RAM", "tcl": "TCL", "dewalt": "DeWalt", "gopro": "GoPro", "oneplus": "OnePlus", "macbook": "MacBook", "ipad": "iPad", "ipadpro": "iPad Pro", "ipadair": "iPad Air", "ipadmini": "iPad mini", "imac": "iMac", "wii": "Wii", "wiiu": "Wii U", "ds": "DS", "gamecube": "GameCube", "xl": "XL", "redmibuds": "Redmi Buds", "redmipad": "Redmi Pad", "redmiwatch": "Redmi Watch", "micmini": "Mic Mini", "anc": "ANC", "automatic": "automatic", "copii": "de copii", "airpods": "AirPods", "iphone": "iPhone",
         "playstation": "PlayStation", "oled": "OLED", "se": "SE", "fe": "FE", "mini": "mini", "disc": "cu disc", "modat": "modat", "seriess": "Series S", "seriesx": "Series X", "ones": "One S", "onex": "One X", "cod": ""}
NOUNS = {"ceas", "casti", "tableta", "laptop", "telefon", "consola"}       # felul produsului, pus în amprentă doar ca să nu se amestece (Watch Ultra 2 cu AirPods 2)
# „max pro” → „Pro Max”; ce nu e aici rămâne în ordinea din amprentă
ORDER = {k: i for i, k in enumerate(("se", "fe", "air", "mini", "lite", "plus", "pro", "max", "ultra", "slim", "digital", "oled", "disc", "modat"))}
SPLIT = {"iphone", "ipad", "ipadpro", "ipadair", "ipadmini", "pixel", "series", "note", "tab", "playstation", "airpods", "watch", "fold", "flip", "fenix", "boombox", "charge", "era", "mini", "air", "mavic", "instinct", "forerunner", "magic", "hero", "redmi", "redmibuds", "redmipad", "redmiwatch", "reno", "mic", "micmini", "edge"}


def pretty(fp: str) -> str:
    """Numele de citit al unui produs, din amprenta lui: „apple 16 max pro 256gb” → „iPhone 16 Pro Max 256 GB”; codurile rămân cu litere mari (DHP484)."""
    w = (fp or "").split()
    if not w:
        return ""
    brand, kind = w[0], next((x for x in w if x in NOUNS), "")
    size = [f"{x[:-2]} {x[-2:].upper()}" for x in w[1:] if re.fullmatch(r"\d+(?:gb|tb)", x)]
    rest = [x for x in w[1:] if x not in NOUNS and not re.fullmatch(r"\d+(?:gb|tb)", x)]
    head, lead = WORDS.get(brand, brand.replace("-", " ").title()), []
    if brand == "apple":
        num = [re.sub(r"^(?:watch|airpods|iphone)", "", x) for x in rest if re.fullmatch(r"(?:watch|airpods|iphone)?(?:\d+|x[rs]?)", x)]
        other = [x for x in rest if not re.fullmatch(r"(?:watch|airpods|iphone)?(?:\d+|x[rs]?)", x)]
        if kind in ("ceas", "casti"):
            head, rest = "Apple Watch" if kind == "ceas" else "AirPods", other + num
        elif num and not any(x.startswith(("ipad", "macbook", "imac")) for x in other):
            head, lead, rest = "iPhone", [x.upper() for x in num], other
        elif any(x.startswith(("ipad", "macbook", "imac", "iphone", "airpods")) for x in rest):
            head = ""
    elif brand == "nintendo" and not any(x.startswith("switch") for x in rest):
        head = "Nintendo" if any(re.match(r"wii|\d?ds|gamecube|gameboy|n64|s?nes", x) for x in rest) else "Nintendo Switch"
    words = [x for _, x in sorted(enumerate(rest), key=lambda e: (ORDER.get(e[1], -1), e[0]))] if kind != "casti" and kind != "ceas" else rest
    out = [head, *lead]
    for x in words:
        m = re.fullmatch(r"([a-z]{2,})(\d.*)", x)
        out.append(WORDS[x] if x in WORDS else f"{WORDS.get(m[1], m[1].title())} {m[2]}" if m and m[1] in SPLIT else x.upper() if any(c.isdigit() for c in x) else x.replace("-", " ").title())
    return re.sub(r"\b([A-Za-z]{3,}) \1\b", r"\1", " ".join(x for x in out + size if x))          # „delonghi magnifica magnifica-s”
