"""Generațiile mașinilor, citite din filtrele Autovit („F30/F31/F34 [2011 - 2019]”). În anii în care două generații s-au vândut împreună,
cea veche costă mai puțin, iar anunțurile OLX nu spun care e: un Audi Q5 din 2017 poate fi și 8R, și FY."""
from __future__ import annotations

import json
import re

from .models import norm_text

NEXT = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
YEARS = re.compile(r"(\d{4})\s*-\s*(\d{4})?")
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12}


def _walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v)


def parse(html: str) -> dict:
    """{„bmw/seria-3”: [[id, nume, din anul, până în anul], …]}: orice pagină de căutare Autovit are lista pentru toate modelele."""
    m = NEXT.search(html or "")
    try:
        states = json.loads(m[1])["props"]["pageProps"]["urqlState"].values()
    except (TypeError, KeyError, ValueError, AttributeError):
        return {}
    out = {}
    for s in states:
        try:
            data = json.loads(s["data"]) if isinstance(s.get("data"), str) else s.get("data")
        except (ValueError, AttributeError):
            continue
        for d in _walk(data):
            if d.get("filterId") != "filter_enum_generation" or not d.get("conditions"):
                continue
            c = {x.get("filterId"): x.get("value") for x in d["conditions"]}
            gens = []
            for v in (v for g in d.get("values") or [] for v in g.get("values") or []):
                if y := YEARS.search(str(v.get("name") or "")):
                    gens.append([str(v.get("id")), str(v["name"]), int(y[1]), int(y[2] or 9999)])
            if gens and c.get("filter_enum_make") and c.get("filter_enum_model"):
                out[f"{c['filter_enum_make']}/{c['filter_enum_model']}"] = gens
    return out


def at(table: dict, mk: str, year: int) -> list:
    """Generațiile din care poate fi o mașină din anul dat, cea mai veche întâi. Când cea nouă începe chiar în anul în care se termină cea veche,
    ultimele vechi se înmatriculează și în anul următor (Q5 8R în 2017); când s-au suprapus mai mult, anii din listă ajung."""
    gens = sorted((table or {}).get(mk) or [], key=lambda g: (g[2], g[3]))
    return [g for i, g in enumerate(gens) if g[2] <= year <= g[3] + (i + 1 < len(gens) and gens[i + 1][2] >= g[3])]


def name(gen: list) -> str:
    """„FY [2016 - Prezent]” → „FY”."""
    return re.split(r"\s*[\[(]", gen[1])[0].strip()


def _rx(mk: str, gen: list):
    word, out = norm_text(mk.split("/", 1)[1].replace("-", " ")).split()[-1], []
    for t in norm_text(name(gen)).split():
        if t in ROMAN:
            n = ROMAN[t]
            size = "" if n > 3 else r"(?:(?! \d\b)|(?= \d \d\b))"          # „Tiguan 2.0 TDI” nu e Tiguan 2, dar „Octavia 3 1.6 TDI” e Octavia 3
            out.append(rf"\b(?:{word}|mk|generatia(?: a)?) ?(?:{t}|{n}{size})\b")
        elif m := re.fullmatch(r"mk ?(\d)", t):
            out.append(rf"\bmk ?{m[1]}\b")
        elif re.search(r"[a-z]", t) and re.search(r"\d", t) or t == "fy":
            out.append(rf"\b{t}\b")
        elif len(t) == 1:
            out.append(rf"\b{word} {t}\b")
    return re.compile("|".join(out)) if out else None


def said(mk: str, gens: list, text: str) -> str:
    """Id-ul generației scrise în titlu sau în descriere; "" dacă nu scrie sau apar mai multe."""
    t = norm_text(text)
    hits = [g[0] for g in gens if (rx := _rx(mk, g)) and rx.search(t)]
    return hits[0] if len(hits) == 1 else ""
