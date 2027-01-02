"""Cercetătorul de piață: pune cap la cap ce a măsurat botul și scrie concluzii, fiecare cu dovezi, surse și cât de sigură e.

Nu caută nimic nou în rețea: paginile noi le verifică `discover`, iar prețurile din alte țări le citește botul. Aici nu se inventează nimic:
o concluzie fără cifre măsurate nu apare, iar ce e doar o presupunere e numit „ipoteză”. Câștigurile sunt estimate din prețuri cerute, nu din vânzări."""
from __future__ import annotations

import time

from . import discover, identify, lab, opportunity
from .details import full

DAY = 86400
GROUPS = {"sub piață des": "produse", "rotație rapidă": "produse", "diferență între zone": "piețe", "preț în creștere": "tendințe", "preț în scădere": "tendințe", "categorie": "categorii", "licitații": "produse", "sezon": "tendințe", "reparații": "produse",
          "altă țară": "piețe", "sursă nouă": "surse", "strategie": "strategii"}


def confidence(kind: str, n: int) -> tuple:
    """(0–1, cuvântul). Crește cu numărul de observații și nu trece de 0,8: nicio cifră de aici nu e o vânzare dovedită."""
    if kind == "sezon":
        return 0.2, "ipoteză"
    x = 0.3 if n < 5 else 0.45 if n < 10 else 0.6 if n < 30 else 0.75 if n < 100 else 0.8
    return x, "mică" if x < 0.45 else "medie" if x < 0.7 else "bună"


def ads_for(db, title: str, now, most=3) -> list:
    """Anunțuri active ale aceluiași produs, ca omul să poată verifica singur."""
    idt = identify.identify(title)
    words = sorted({w for w in (idt.query or "").split() if len(w) >= 2}, key=len, reverse=True)[:3]
    if not idt.fingerprint or not words:
        return []
    out = []
    for r in db.c.execute("SELECT title, facts, url, last_price FROM listings WHERE last_seen>=? AND active=1 AND " + " AND ".join("lower(title) LIKE ?" for _ in words) + " ORDER BY last_seen DESC LIMIT 60", (now - 3 * DAY, *(f"%{w}%" for w in words))):
        if identify.identify(full(r["title"] or "", r["facts"])).fingerprint == idt.fingerprint and str(r["url"]).startswith("https://"):
            out.append({"name": f"{r['title'][:60]} · {round(r['last_price'])} lei", "url": r["url"]})
            if len(out) >= most:
                break
    return out


def _from(x: dict, db, now, span: str) -> dict:
    c, word = confidence(x["kind"], x.get("n") or 0)
    links = [{"name": "anunț", "url": u} for u in x.get("links") or [] if str(u).startswith("https://")][:3] or (ads_for(db, x["title"], now) if x["kind"] not in ("categorie", "sezon") else [])
    return {"group": GROUPS.get(x["kind"], "produse"), "kind": x["kind"], "title": x["title"], "evidence": x["evidence"], "n": x.get("n") or 0, "confidence": c, "confidence_word": word, "profit_est": round(x["profit"]) if x.get("profit") else None,
            "capital": round(x["capital"]) if x.get("capital") else None, "risk": x.get("risk") or "", "advice": x.get("advice") or "", "rivals": x.get("rivals") or "",
            "sources": ([] if x["kind"] == "sezon" else [{"name": f"anunțuri OLX și Autovit citite de bot, {span}", "url": ""}]) + links}


def report(db, period="zi", now=None) -> dict:
    """Raportul pe o zi (ce e nou) sau pe o săptămână (toate tiparele)."""
    now = int(now or time.time())
    days = 2 if period == "zi" else 14
    lo, hi = db.c.execute("SELECT MIN(first_seen), MAX(last_seen) FROM listings").fetchone()
    day = lambda t: time.strftime("%d.%m.%Y", time.gmtime((t or now) + 7200))
    span, items, missing = f"{day(lo)}–{day(hi)}", [], []
    parts = [("oferte repetate", lambda: opportunity.frequent(db, days=max(days, 7), now=now)), ("rotație", lambda: opportunity.fast(db, now=now)), ("zone", lambda: opportunity.regions(db, now)), ("prețuri în mișcare", lambda: opportunity.moving(db, now=now)),
             ("reparații", lambda: opportunity.repairs(db, now)), ("categorii", lambda: opportunity.categories(db, days=max(days, 3), now=now))] + ([("sezon", lambda: opportunity.season(now))] if period != "zi" else [])
    for name, fn in parts:
        try:
            got = fn()[:4 if period == "zi" else 8]
        except Exception as e:  # noqa: BLE001 – o parte stricată nu oprește raportul, dar se spune
            missing.append(f"{name}: eroare ({type(e).__name__})")
            continue
        items += [_from(x, db, now, span) for x in got]
        if not got:
            missing.append(f"{name}: nimic peste prag")
    eu = db.c.execute("SELECT COUNT(DISTINCT listing_id) FROM deal_analyses WHERE search='Europa' AND ts>?", (now - 30 * DAY,)).fetchone()[0]
    good = db.c.execute("SELECT l.title, l.url, a.price, a.median, a.profit_net, a.n_comparables n FROM deal_analyses a JOIN listings l ON l.id=a.listing_id WHERE a.search='Europa' AND a.ts>? AND a.grade IN ('A','B','C') AND a.profit_net>0 GROUP BY a.listing_id ORDER BY a.profit_net DESC LIMIT 5", (now - days * DAY,)).fetchall()
    for r in good:
        c, word = confidence("altă țară", r["n"] or 0)
        items.append({"group": "piețe", "kind": "altă țară", "title": r["title"][:100], "evidence": f"ajunge la tine cu {round(r['price'])} lei, cu transport și taxe; aici se cere {round(r['median'])} lei ({r['n']} anunțuri la fel)", "n": r["n"] or 0, "confidence": c, "confidence_word": word,
                      "profit_est": round(r["profit_net"]), "capital": round(r["price"]), "risk": "stocul și prețul se schimbă repede; verifică livrarea în România", "advice": "deschide oferta înainte să te bazezi pe ea", "rivals": "", "sources": [{"name": "oferta", "url": r["url"]}]})
    if not good:
        missing.append(f"alte țări: {eu} oferte verificate în 30 de zile, niciuna cu câștig după transport și taxe")
    for r in discover.proposals(db, 5, fresh=False):
        items.append({"group": "surse", "kind": "sursă nouă", "title": r["domain"], "evidence": f"verificată automat: robots.txt și termenii citiți, scor {r['score']} din 100; aflată din: {r['origin']}", "n": 1, "confidence": 0.5, "confidence_word": "medie", "profit_est": None, "capital": None,
                      "risk": "poate avea prețuri obișnuite", "advice": "o pornești din Telegram, cu /surse_noi", "rivals": "", "sources": [{"name": r["domain"], "url": "https://" + r["domain"]}]})
    if period != "zi":
        rows = lab.results(db, "hartie", now=now)
        base = next((x for x in rows if x["key"] == "acum"), {})
        for x in rows:
            if x["n"] and x["key"] != "acum":
                c, word = confidence("strategie", x["done"])
                items.append({"group": "strategii", "kind": "strategie", "title": x["name"], "evidence": f"{x['n']} cumpărări pe hârtie, {x['done']} încheiate. {lab.verdict(x, base)}", "n": x["done"], "confidence": c, "confidence_word": word, "profit_est": None, "capital": None, "risk": "încercare pe hârtie, nu cu bani", "advice": x["why"], "rivals": "",
                              "sources": [{"name": "laboratorul de strategii, pe anunțuri reale", "url": ""}]})
    items.sort(key=lambda x: (-x["confidence"], -(x["profit_est"] or 0)))
    return {"ts": now, "period": period, "span": span, "items": items, "missing": missing, "note": "Câștigurile sunt estimate din prețuri cerute. Un anunț dispărut nu e o vânzare dovedită."}
