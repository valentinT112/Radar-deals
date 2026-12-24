"""Resigilate cu garanție de la eMAG, Altex și evoMAG, din listele publice scade.ro.

Citim puțin (câteva pagini pe oră), nu păstrăm baza lor de date, ci doar ce am trimis deja, și trimitem linkul paginii lor."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

CATS = ["telefoane-mobile", "laptopuri", "monitoare", "gaming-console", "tablete-ereadere", "placi-video", "desktop-pc", "smartwatch-bratari", "mouse-uri"]
LEI = re.compile(r"(\d{1,3}(?:[.\s]\d{3})+|\d+)\s*Lei", re.I)


def url(cat: str) -> str:
    return f"https://scade.ro/resigilate?categorie={cat}&sort=newest"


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
            out.append({"id": link["href"].rsplit("-", 1)[-1], "url": link["href"], "title": " ".join(link.get_text(" ", strip=True).split())[:200], "price": float(re.sub(r"\D", "", p[1])), "shop": m[1], "age": h})
    return out
