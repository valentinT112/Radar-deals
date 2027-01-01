"""Licitațiile online ANABI (anabi.just.ro/licitatiionline): bunuri confiscate sau sechestrate, vândute de stat.

Verificat la 1 ianuarie 2027: robots.txt permite, paginile se văd fără cont, regulile nu interzic citirea. Lista dă prețul de pornire și data;
pagina fiecărei licitații spune anul, kilometrii, actele, garanția, TVA-ul și problemele găsite la inspecție."""
from __future__ import annotations

import re
import statistics
import time
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from . import unpir
from .models import norm_text

BASE = "https://anabi.just.ro/licitatiionline/"
CATS = [("autovehicule", "🚗"), ("electronice", "💻"), ("stocuri-de-marfa", "📦"), ("diverse", "📦"), ("materiale-constructie", "🧱")]
BROKEN = re.compile(r"\b(nefunctional\w*|nesatisfacator\w*|nestisfacator\w*|defect\w*|avariat\w*|dezmembr\w*|nu porneste|fara motor|motor gripat|epava)\b")
FLAGS = [(n, re.compile(rx)) for n, rx in [("kilometrii au fost dați înapoi, după inspecție", r"kilometraj\w*(?: \w+){0,4} dat inapoi|dat inapoi kilometraj|km dati inapoi"), ("a mers la taxi sau ride-sharing", r"\b(uber|bolt|ride sharing|taxi)\b"), ("fără chei", r"\bnumar chei 0\b|\bfara chei|\bnu (?:are|exista|detine) chei"),
                                                     ("nu a putut fi pornită", r"\bnu (?:a putut fi|poate fi|se) porn\w+|\bacumulator descarcat"), ("are daune în istoric", r"\b(?:a suferit|istoric de|raport\w* de) (?:daun|avari)\w*")]]
TZ = ZoneInfo("Europe/Bucharest")
CAR = re.compile(r"\b(audi|bmw|mercedes|vw|wv|volkswagen|skoda|dacia|ford|opel|renault|porsche|porche|toyota|volvo|peugeot|citroen|fiat|hyundai|kia|nissan|mazda|honda|seat|land rover|range rover|jeep|lexus|iveco|autoturism|autoutilitar\w*|motocicl\w*)\b")
PAGES = [("", "")] + [(f"category/{c}", c) for c, _ in CATS]      # prima pagină are și licitații pe care nu le-au pus în nicio categorie


def name(title: str) -> str:
    """„LICITATIE WV GOLF REDUS CU 50%” → „VW GOLF”."""
    t = re.sub(r"\s*-?\s*\bredus[ăa]? cu \d+ ?%", "", title, flags=re.I)
    return re.sub(r"\bWV\b", "VW", re.sub(r"^\s*licita[țt]ie\s+", "", t, flags=re.I)).strip(" -") or title


def url(path: str) -> str:
    return BASE + path


def _when(text: str) -> int:
    try:
        return int(datetime.strptime(text.strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ).timestamp())
    except ValueError:
        return 0


def items(html: str, cat: str = "", now=None) -> list:
    """Licitațiile neîncheiate de pe o pagină de categorie."""
    out, now = [], now or time.time()
    for c in BeautifulSoup(html or "", "html.parser").select("div.licitatie-box"):
        a, clock = c.select_one("a.licitatie-box-title"), c.select_one("[data-expire-date]")
        prices = [p.get_text(" ", strip=True) for p in c.select(".licitatie-box-price")]
        price = next((unpir.money(p.split(":")[-1]) for p in prices if "pornire" in p.lower()), None)
        when = _when(str(clock["data-expire-date"])) if clock else 0
        if not a or not price or when <= now:
            continue
        bid = next((unpir.money(p.split(":")[-1]) for p in prices if "curent" in p.lower()), None)
        m, full = re.search(r"/auction/(\d+)/", a["href"]), " ".join(str(a.get("title") or a.get_text(" ", strip=True)).split())
        link = c.select_one(".licitatie-box-category a")
        kind = str(link["href"]).rstrip("/").split("/")[-1] if link and "/category/" in str(link["href"]) else cat
        out.append({"id": m[1] if m else a["href"], "url": a["href"], "title": name(full)[:140], "cat": kind or ("autovehicule" if CAR.search(norm_text(full)) else "diverse"), "price": price, "bid": bid, "when": when, "live": str(clock.get("inceputa")) == "1"})
    return out


def detail(html: str) -> dict:
    """Anul, kilometrii, garanția, TVA-ul, locul, termenul și ce a găsit inspecția."""
    t = " ".join(BeautifulSoup(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html or "", flags=re.S | re.I), "html.parser").get_text(" ").split())
    one = lambda rx: (m[1] if (m := re.search(rx, t, re.I)) else "")
    num = lambda s: int(re.sub(r"\D", "", s)) if re.sub(r"\D", "", s) else 0
    year = num(one(r"An(?:ul)? (?:(?:de )?fabrica[țt]i\w*|PIF)\s*:?\s*((?:19|20)\d\d)"))
    km = num(one(r"(?:Nr\.? kilometri|Rulaj(?: estimat)?(?: km)?|Kilometraj|Kilometri)\s*:?\s*(?:km)?\s*(\d[\d. ]{2,9})"))
    notes = one(r"Observa[țt]ii\s*:?\s*(.{10,1600}?)(?:\*Regimul|Fotografiile|Bunul mobil|Persoanele care|\[1\]|Oferta actual)")
    return {"year": year or None, "km": km if 500 <= km <= 900000 else 0, "guar": unpir.money(one(r"Garan[țt]ie de participare\s*([\d.,]+)")) or 0, "vat": float(one(r"Cota TVA\s*(\d{1,2}(?:[.,]\d+)?)\s*%").replace(",", ".") or 0),
            "county": one(r"Loc predare:\s*([^:]{3,70}?)\s*Publicata").split(",")[-1].strip(), "round": {"prima": 1, "a doua": 2, "a treia": 3, "a patra": 4}.get(norm_text(one(r"\b(prima|a doua|a treia|a patra) licita[țt]ie")), 0), "end": one(r"Expira la\s*(\d{2}\.\d{2}\.\d{4})"), "papers": "nu are carte de identitate a vehiculului" if re.search(r"Carte de identi\w+(?: a vehiculului)?\s*:?\s*nu\b", t, re.I) else "",
            "notes": re.sub(r"(?:^|(?<=[\s;.]))[-·•]\s*", "", notes).strip()[:220], "broken": bool(BROKEN.search(norm_text(notes))), "flags": [n for n, rx in FLAGS if rx.search(norm_text(t))]}


def cost(x: dict) -> float:
    """Pornirea (sau oferta curentă) cu TVA, unde se adaugă."""
    return round(max(x["price"], x.get("bid") or 0) * (1 + (x.get("vat") or 0) / 100), 2)


def market(db, x: dict):
    """(mediana cerută, câte, cu km apropiați?) pentru același model și an ±1; întâi cu rulaj apropiat."""
    m = unpir.market(db, {**x, "cat": "auto/autoturisme"}) if x["cat"] == "autovehicule" and x.get("year") else None
    if not m or not x.get("km"):
        return (*m, False) if m else None
    t = " " + re.sub(r"\bwolks?wagen\b|\bvolkswag\w+\b|\bvw\b|\bwv\b", "volkswagen", norm_text(x["title"])) + " "
    names = [r[0] for r in db.c.execute("SELECT DISTINCT mk FROM cars") if r[0] and f" {norm_text(r[0].replace('/', ' ').replace('-', ' '))} " in t]
    p = [r[0] for r in db.c.execute("SELECT price FROM cars WHERE mk=? AND year BETWEEN ? AND ? AND km BETWEEN ? AND ? AND ts>?", (max(names, key=len), x["year"] - 1, x["year"] + 1, 0.65 * x["km"], 1.35 * x["km"], int(time.time()) - 45 * 86400))] if names else []
    return (statistics.median(p), len(p), True) if len(p) >= 5 else (*m, False)


def worth(x: dict, m) -> bool:
    return not m or cost(x) <= 0.8 * m[0]


def line(x: dict, fmt, m=None) -> str:
    d = datetime.fromtimestamp(x["when"], TZ)
    icon = next((i for c, i in CATS if c == x["cat"]), "📦")
    facts = [str(x["year"])] * bool(x.get("year")) + [f"{fmt(x['km'])} km"] * bool(x.get("km")) + [x["county"]] * bool(x.get("county"))
    out = [f"{icon} <b>{escape(x['title'])}</b>" + (f" · {escape(' · '.join(facts))}" if facts else ""),
           f"💰 pornește de la <b>{fmt(x['price'])} lei</b>" + (f" + TVA {x['vat']:g}% = {fmt(cost(x))} lei" if x.get("vat") else "") + (f" · garanție {fmt(x['guar'])} lei" if x.get("guar") else "")]
    if x.get("broken"):
        out.append("⚠️ La inspecție nu funcționa: compară cu prețul uneia defecte")
    elif m:
        out.append(f"📊 pe OLX/Autovit se cere ~{fmt(m[0])} lei ({m[1]} mașini, an ±1{', rulaj apropiat' if m[2] else '; alți km'})")
    if x.get("round", 0) >= 2:
        out.append(f"🔁 a {'doua' if x['round'] == 2 else 'treia' if x['round'] == 3 else 'patra'} licitație: la prețurile de dinainte nu a cumpărat nimeni")
    if x.get("papers") or x.get("flags"):
        out.append("⚠️ " + "; ".join([x["papers"]] * bool(x.get("papers")) + list(x.get("flags") or [])))
    if x.get("notes"):
        out.append(f"🔎 „{escape(x['notes'][:140])}{'…' if len(x['notes']) > 140 else ''}”")
    out.append(f"📅 {'se închide' if x['live'] else 'începe'} {d:%d.%m.%Y, ora %H:%M}" + (f" · termen {x['end']}" if x.get("end") and not x["live"] else "") + f" · <a href=\"{escape(x['url'])}\"><b>Vezi licitația</b></a>")
    return "\n".join(out)
