"""Comparație corectă: nou cu nou, resigilat cu resigilat, folosit cu folosit; și cea mai bună ofertă pentru fiecare stare.

Sursa ofertelor: anunțurile OLX văzute recent și produsele magazinelor 2Performant. Nu inventăm stări: ce nu e declarat e „neprecizat”."""
from __future__ import annotations

import re
import statistics
import time

from . import identify as ident
from .models import listing_id, norm_text

STATES = ("nou", "resigilat", "folosit")
LABEL = {"nou": "Nou", "resigilat": "Resigilat", "folosit": "Folosit"}
FRESH = 3 * 86400          # o ofertă nevăzută de 3 zile poate fi deja vândută: nu o numim „acum”
SEALED = re.compile(r"\b(sigilat\w*|nedesfacut\w*|in tipla|cu eticheta|neactivat\w*)\b")
RENEW_DESC = re.compile(r"\b(?:produs\w*|telefon\w*|laptop\w*|consol\w*|aparat\w*|stare|este|e)\s+(?:este\s+|e\s+)?(?:resigilat\w*|reconditionat\w*|refurbished)\b")
RENEW = re.compile(r"\b(resigilat\w*|reconditionat\w*|refurbished|renewed|open box|desigilat\w*|reambalat\w*)\b")
USED = re.compile(r"\b(folosit\w*|second|utilizat\w*|uzat\w*|(?:ca (?:si )?|aproape )nou[a]?|impecabil\w*|sh)\b")
NEW = re.compile(r"\b(nou|noua|noi|nout)\b")
# „+ husă nouă”, „2 cauciucuri de rezervă noi”: accesoriul e nou, nu produsul
NEW_EXTRA = re.compile(r"\b(?:husa|huse|folie|folii|cauciuc\w*|anvelop\w*|bateri\w*|acumulator\w*|incarcator\w*|curea|curele|casti|manet\w*|controller\w*|display\w*|ecran\w*|cablu\w*|geanta|roti|filtr\w*|perii|placute|frane|lant|lama|lame|disc\w*|tastatura|mouse|cutie)(?: (?:de|din|pt|pentru|rezerva|spate|fata|schimb|original\w*)){0,3} (?:nou|noua|noi)\b")


def state_of(title: str, declared: str = "") -> str:
    """nou | resigilat | folosit | defect | "" (neprecizat). Titlul explicit bate câmpul declarat; „nou” fără „sigilat” nu bate „Utilizat”."""
    t, d = norm_text(title), norm_text(declared)
    if d == "defect":
        return "defect"
    if RENEW.search(t) or RENEW.search(d):
        return "resigilat"
    if SEALED.search(t):
        return "nou"
    if USED.search(t):
        return "folosit"
    if re.search(r"\b(utilizat|folosit|used|conditii|uzat)\b", d):
        return "folosit"
    if d.startswith("nou") or d == "new":
        return "nou"
    return "nou" if NEW.search(NEW_EXTRA.sub(" ", t)) else ""


def market(me, rows, *, now=None, fresh=FRESH) -> dict:
    """{stare: [oferte sortate după preț]} doar pentru produse identice. rows: {url, title, price, state, shop, seen}."""
    now, out, seen = now or time.time(), {s: [] for s in STATES}, set()
    for r in rows:
        rid = listing_id(r["url"]) if "olx.ro" in r["url"] else r["url"]      # același anunț își poate schimba textul din link
        if rid in seen or not r.get("price") or (r.get("seen") and now - r["seen"] > fresh):
            continue
        other = ident.identify(f"{r.get('title', '')} {r['facts']}" if r.get("facts") else r.get("title", ""))
        if other.broken or other.accessory or other.high_risk or ident.match(me, other)[0] != "exact":
            continue
        s = state_of(r["title"], r.get("state", ""))
        if s == "defect":
            continue
        seen.add(rid)
        out[s or "folosit"].append({**r, "known": bool(s)})
    every = [x["price"] for v in out.values() for x in v]
    floor = 0.25 * statistics.median(every) if every else 0
    for s in out:
        v = sorted(out[s], key=lambda x: x["price"])
        med = statistics.median([x["price"] for x in v]) if v else 0
        out[s] = [x for x in v if x["price"] >= max(0.5 * med, floor)]      # sub jumătate din mediană: accesoriu, țeapă sau alt produs
    return out


def new_reference(offers, comps=()):
    """Cât costă produsul NOU: cel mai mic preț din magazine sau, fără magazine, mediana anunțurilor „nou” (minim 3)."""
    shops = [o["price"] for o in offers if o.get("state", "nou") == "nou"]
    if shops:
        return min(shops), "magazin"
    new = [c["price"] for c in comps if state_of(c.get("title", ""), c.get("state", "")) == "nou"]
    return (statistics.median(new), "anunțuri") if len(new) >= 3 else (None, "")


def verdict(state, price, others) -> str:
    """others: prețurile celorlalte oferte din ACEEAȘI stare."""
    o = sorted(others)
    if not o:
        return "singura ofertă găsită în această stare"
    if price < o[0]:
        return f"cel mai mic preț din {len(o) + 1} oferte „{LABEL[state].lower()}”, cu {round((1 - price / o[0]) * 100)}% sub următoarea"
    rank = 1 + sum(p < price for p in o)
    return f"locul {rank} din {len(o) + 1} la preț, între ofertele „{LABEL[state].lower()}”"


def block(state, price, mk, fmt, url="") -> str:
    """Rezumatul din alertă: aceleași produse, pe stări, și unde se plasează oferta."""
    lines = []
    for s in STATES:
        v = [x for x in mk[s] if x["url"] != url]
        if not v:
            continue
        p = [x["price"] for x in v]
        who = f" ({v[0]['shop']})" if v[0].get("shop") else ""
        lines.append(f"• {LABEL[s]}: de la {fmt(p[0])} lei{who}" + (f", obișnuit {fmt(statistics.median(p))} lei ({len(p)} oferte)" if len(p) > 1 else ""))
    if not lines:
        return ""
    s = state if state in STATES else "folosit"
    return "📊 Același produs, acum:\n" + "\n".join(lines) + f"\n🏁 Oferta asta: {verdict(s, price, [x['price'] for x in mk[s] if x['url'] != url])}"


def report(q, mk, fmt, top=3) -> str:
    """/compar: cele mai ieftine oferte pe fiecare stare și recomandarea."""
    if not any(mk.values()):
        return f"🔎 „{q}”: nu am găsit același produs, sigur identificat. Scrie marca și modelul exact, de ex. /compar iphone 15 pro 128gb"
    lines, best = [f"📊 {q}: cele mai bune oferte văzute în ultimele 3 zile"], []
    for s in STATES:
        v = mk[s]
        if not v:
            continue
        p = [x["price"] for x in v]
        med = statistics.median(p)
        lines.append(f"\n{LABEL[s].upper()} – {len(v)} oferte, obișnuit {fmt(med)} lei")
        for x in v[:top]:
            low = len(v) >= 3 and x["price"] < 0.65 * med
            lines.append(f"• {fmt(x['price'])} lei · {x.get('shop') or 'OLX'}" + ("" if x["known"] else " · stare neprecizată") + (" · ⚠️ suspect de ieftin" if low else "") + f"\n  {x['title'][:70]}\n  {x['url']}")
        good = [x for x in v if x["price"] >= 0.65 * med]        # recomandăm doar prețuri credibile
        if len(v) >= 3 and good:
            best.append((1 - good[0]["price"] / med, s, good[0]))
    if best:
        d, s, x = max(best, key=lambda b: b[0])
        lines.append(f"\n🏆 Cea mai bună față de piața ei: {LABEL[s].lower()} la {fmt(x['price'])} lei ({x.get('shop') or 'OLX'}), cu {round(d * 100)}% sub prețul obișnuit."
                     if d >= 0.05 else "\nNicio ofertă nu iese clar în evidență: prețurile sunt apropiate.")
    n, u = mk["nou"], mk["folosit"]
    if n and u and u[0]["price"] >= 0.85 * n[0]["price"]:
        lines.append("ℹ️ Diferența dintre folosit și nou e mică: merită luat nou, cu garanție.")
    lines.append("Verifică starea și actele înainte să plătești.")
    return "\n".join(lines)
