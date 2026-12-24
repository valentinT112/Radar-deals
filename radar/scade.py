"""Resigilate cu garanție de la eMAG, Altex și evoMAG, din listele publice scade.ro.

Citim puțin (câteva pagini pe oră), nu păstrăm baza lor de date, ci doar ce am trimis deja, și trimitem linkul paginii lor."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

CATS = [(c, s) for s in ("newest", "saving_pct", "saving_ron") for c in ("telefoane-mobile", "laptopuri", "monitoare", "console", "tablete-ereadere", "mirrorless", "drone", "televizoare", "placi-video")]
LEI = re.compile(r"(\d{1,3}(?:[.\s]\d{3})+|\d+)\s*Lei", re.I)


def url(cat: str, sort="newest") -> str:
    return f"https://scade.ro/resigilate?categorie={cat}&sort={sort}"


GB = re.compile(r"\b(\d+)\s*(GB|TB)\b(?:\s*(?:de\s+)?RAM\b)?", re.I)
DROP = re.compile(r"\b(telefon(?:ul)?(?: mobil)?|smartphone|tablet[aă]|laptop|consol[aă]|monitor|gaming|dual[- ]?sim|[45]g|wi-?fi|cu procesor|apple(?= m\d|\s+macbook|\s+ipad|\s+iphone)|standard glass|resigilat\w*)\b", re.I)


def short(title: str) -> str:
    """Titlul de magazin, scris ca pe OLX: „Telefon OPPO A6 Pro 5G, 256GB, 8GB RAM, Dual SIM, Titanium” → „OPPO A6 Pro 256GB”."""
    t = title.replace("\u2122", " ").replace("®", " ")
    sizes = sorted({(int(m[1]) * (1024 if m[2].upper() == "TB" else 1), m[1] + m[2].upper()) for m in GB.finditer(t)})
    disk = sizes[-1][1] if sizes and sizes[-1][0] >= 64 else ""       # cea mai mare e spațiul; RAM-ul rar apare pe OLX
    low = t.lower()
    if "macbook" in low:
        kind = re.search(r"macbook\s+(air|pro|neo)", low)
        size, chip = re.search(r"\b(1[3-6])(?:[.,]\d)?\s*(?:''|\"|”|-?inch|\b)", low[low.index("macbook"):]), re.search(r"\bm([1-9])\b(?:\s+(pro|max|ultra)\b)?", low)
        if not kind or not chip:
            return ""
        return " ".join(x for x in ("Apple MacBook", kind[1].capitalize(), size and size[1], "M" + chip[1], (chip[2] or "").capitalize(), disk) if x)
    if "monitor" in low:
        code = next((w for w in re.split(r"[\s,]+", t) if len(w) >= 6 and re.search(r"\d", w) and re.search(r"[A-Za-z]{2}", w) and not re.search(r"^(hdr|displayhdr|\d+(hz|ms|x))", w, re.I)), "")
        brand = re.search(r"\b(samsung|lg|dell|asus|acer|aoc|philips|benq|msi|gigabyte|lenovo|hp|sony|iiyama|viewsonic|xiaomi)\b", low)
        return f"Monitor {brand[1]} {code}" if brand and code else ""
    parts = t.split(",")
    head = parts[0] if len(parts[0].split()) >= 2 else ",".join(parts[:2])
    chip = re.search(r"\bM[1-9]\b", t) if "ipad" in low else None
    cell = " Cellular" if re.search(r"cellular", low) else ""
    head = " ".join(DROP.sub(" ", GB.sub(" ", head)).replace("(", " ").replace(")", " ").split())
    return " ".join(x for x in (head, chip[0] if chip and chip[0] not in head else "", disk) if x) + cell


def no_ram(title: str) -> str:
    """„8GB 256GB” → „256GB”, ca RAM-ul scris doar în unele titluri să nu despartă același telefon."""
    ms = list(GB.finditer(title))
    if len(ms) < 2:
        return title
    top = max(ms, key=lambda m: int(m[1]) * (1024 if m[2].upper() == "TB" else 1))
    if int(top[1]) < 64 and top[2].upper() == "GB":
        return title
    return re.sub(r"\s{2,}", " ", "".join(ch for i, ch in enumerate(title) if not any(m is not top and m.start() <= i < m.end() for m in ms)))


def age_h(text: str):
    """„3 z.” → 72; „5 h” / „5 ore” → 5; „22 min” → 0; None când nu scrie."""
    t = (text or "").lower().strip()
    m = re.search(r"(\d+)\s*(sec|s\b|min|m\b|h|or|z|săpt|sapt|lun)", t)
    if not m:
        return 0 if re.search(r"acum|chiar", t) else None
    return int(m[1]) * {"s": 0, "m": 0, "h": 1, "o": 1, "z": 24, "l": 720}.get("l" if m[2] == "lun" else "z" if m[2] in ("săpt", "sapt") else m[2][0], 720) * (7 if m[2] in ("săpt", "sapt") else 1)


def items(html: str, max_age=24) -> list:
    out = []
    for a in BeautifulSoup(html or "", "html.parser").find_all("article"):
        t = a.find("h3")
        link = t and t.find("a", href=re.compile(r"^https://scade\.ro/produs/"))
        if not link:
            continue
        txt = a.get_text(" ", strip=True)
        m = re.search(r"Resigilat (\S+)", txt)
        head = txt[m.end():] if m else ""
        head = re.sub(r"-\s*[\d.\s]+Lei", " ", head, count=1)            # economia afișată, nu prețul
        p = LEI.search(head.split("Nou de la")[0])
        when = a.find(title=re.compile("Ultima verificare"))
        h = age_h(when.get_text(" ", strip=True)) if when else None
        if m and p and h is not None and h <= max_age:
            out.append({"id": link["href"].rsplit("-", 1)[-1], "url": link["href"], "title": " ".join(link.get_text(" ", strip=True).split())[:200], "price": float(re.sub(r"\D", "", p[1])), "shop": m[1] if m[1].lower() in ("emag", "altex", "evomag", "evomag.ro") else "", "age": h})
    return out


def verdict(price: float, o: dict) -> str:
    """„revanzare”: destul de jos ca să rămână câștig; „pentru tine”: cât unul folosit sau mai puțin, dar cu garanție."""
    new, used = o["nou"], o["folosit"]
    if new and price >= 0.9 * new:
        return ""                                         # pe OLX se găsește nou cam la același preț
    if used and price <= 0.85 * used or not used and new and price <= 0.75 * new:
        return "revanzare"
    return "pentru tine" if used and price <= used or not used and new and price <= 0.82 * new else ""
