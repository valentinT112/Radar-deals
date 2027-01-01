"""Laptopuri: „Asus i7” sau „Acer Nitro 5” spun prea puțin. Comparăm doar generația procesorului și placa video."""
from __future__ import annotations

import re

from .models import norm_text
from .titles import BARE_GPU

FAMILIES = "victus omen pavilion zbook probook elitebook envy spectre latitude vostro inspiron xps precision alienware thinkpad thinkbook ideapad legion loq yoga nitro predator aspire swift tuf rog vivobook zenbook expertbook".split()
FAMILY = re.compile(r"\b(" + "|".join(FAMILIES) + r")\b")
IS = re.compile(r"\b(laptop\w*|leptop\w*|notebook\w*|ultrabook|" + "|".join(FAMILIES) + r")\b")
MAKERS = {"dell", "hp", "lenovo", "asus", "acer", "msi", "toshiba", "fujitsu", "huawei", "samsung"}
INTEL = re.compile(r"\b(?:i[3579]|n\d) ?(\d{4,5})([a-z]{0,2})\d?\b")
GEN = re.compile(r"\b(?:gen(?:eratia|eration)?(?: a)? ?(\d{1,2})|(\d{1,2})(?:th|rd|nd)? gen(?:eration)?)\b")
RYZEN = re.compile(r"\bryzen(?: ?[3579])?(?: pro)? ?(\d)\d{3}[a-z]{0,2}\b")
GPU = re.compile(r"\b(rtx|gtx|mx|rx) ?(\d{3,4}) ?(ti)?\b")
TIER = re.compile(r"\bi([3579])\b|\bryzen ([3579])\b|\bultra ([579])\b")
STRONG = re.compile(r"\b(?=[a-z0-9]*\d{3})[a-z]{0,3}\d{3,4}[a-z]{0,3}\b")


def specs(text: str) -> dict:
    """{cpu: ("intel", 12), gpu: "rtx3050"}; lipsește ce nu scrie."""
    t, out = norm_text(text), {}
    if m := INTEL.search(t):
        d = m[1]
        out["cpu"] = ("intel", int(d[:2]) if len(d) == 5 or d[0] == "1" else int(d[0]))
    elif m := RYZEN.search(t):
        out["cpu"] = ("ryzen", int(m[1]))
    elif (m := GEN.search(t)) and 1 <= int(m[1] or m[2]) <= 15 and re.search(r"\bi[3579]\b", t):
        out["cpu"] = ("intel", int(m[1] or m[2]))
    if m := GPU.search(re.sub(BARE_GPU, r"\1rtx \2", t)):
        out["gpu"] = m[1] + m[2] + (m[3] or "")
    return out


def tier(text: str) -> int:
    """Clasa procesorului: i3 ≠ i5 ≠ i7, Ryzen 3 ≠ Ryzen 5; 0 dacă nu scrie."""
    m = TIER.search(norm_text(text))
    return int(m[1] or m[2] or m[3]) if m else 0


def exact(title: str) -> bool:
    """Titlul are un cod de model (Latitude 7490, FX707ZC), nu doar familia."""
    t = GPU.sub(" ", RYZEN.sub(" ", INTEL.sub(" ", norm_text(title))))
    return any(not re.fullmatch(r"20[012]\d|1080p?|720p?|\d+(?:gb|tb|hz|ssd|mb|w|wh)|120|128|144|165|240|256|480|500|512|1000|1024|1920", w) for w in STRONG.findall(t))


def same(a: dict, b: dict):
    """True = la fel, False = altă generație sau altă placă, None = nu știm."""
    known = []
    if a.get("cpu") and b.get("cpu"):
        known.append(a["cpu"][0] == b["cpu"][0] and abs(a["cpu"][1] - b["cpu"][1]) <= 1)
    if a.get("gpu") and b.get("gpu"):
        known.append(a["gpu"] == b["gpu"])
    return None if not known else all(known)


INCH = re.compile(r"\b(1[1-8])(?:[.,]\d)?\s?(?:\"|”|“|''|’’|-?\s?inch|-?\s?inci)", re.I)


def other_size(title: str, desc: str, comps: list) -> bool:
    """MacBook Pro 2019 fără mărime în titlu, dar „13 inch” în descriere, comparat cu modelele de 16 inch."""
    if not re.search(r"\bmacbook\b", title, re.I) or INCH.search(title) or not (m := INCH.search(desc or "")):
        return False
    seen = [x[1] for t, _ in comps if (x := INCH.search(t))]
    return bool(seen) and sum(abs(int(s) - int(m[1])) > 1 for s in seen) >= len(seen) / 2


PC = re.compile(r"\b(pc|desktop|calculator|sistem|unitate)\b")
PC_PART = re.compile(r"\b(monitor|tastatura|mouse|carcasa|sursa|casti|scaun|birou|placa|procesor|memorie|cooler|laptop|all in one|mini)\b")


def other_gpu(title: str, desc: str, comps: list) -> bool:
    """PC de gaming: prețul îl face placa video. „Ryzen 7 7800X3D” cu RTX 4060 nu se compară cu unul cu RTX 5080."""
    t = norm_text(title)
    if not PC.search(t) or "gaming" not in t or PC_PART.search(t):
        return False
    me = specs(title + " . " + desc).get("gpu")
    return not me or sum(specs(x).get("gpu") == me for x, _ in comps) < 3


def problem(title: str, desc: str, price: float, comps: list) -> str:
    """Motivul pentru care comparația nu ține; gol dacă e bună. comps: [(titlu, preț)]."""
    if other_size(title, desc, comps):
        return "MacBook de altă mărime"
    if other_gpu(title, desc, comps):
        return "PC cu altă placă video"
    if not IS.search(norm_text(title)):
        return ""
    me, strong = specs(title + " . " + desc), exact(title)
    if not me:
        return "" if strong else "laptop fără procesor exact"
    seen = [(same(me, specs(t)), p) for t, p in comps]
    good = sorted(p for ok, p in seen if ok)
    if strong and sum(ok is False for ok, _ in seen) <= len(seen) / 2:
        return ""
    if len(good) < 3:
        return "laptop fără altele la fel"
    return "" if price <= good[len(good) // 2] * 0.75 else "laptop la prețul pieței"
