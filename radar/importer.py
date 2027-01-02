"""Importul universal: un produs venit din link, text copiat, formular, extensie sau poză ajunge la aceeași judecată ca anunțurile găsite de bot.

Aici e doar drumul până la motor. Recunoașterea, comparabilele, costurile și clasa sunt cele din `identify`, `analyze` și `deals`, prin `scanner`."""
from __future__ import annotations

import re
import time
from urllib.parse import urlparse

from . import adcheck, catalog, compare, details, identify, resale, survey, topics
from .models import normalize, norm_text
from .sources import by_host

MAX_TEXT = 6000
STATES = {"nou", "resigilat", "folosit", "defect"}
SUM = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ .\u00a0\u202f]\d{3})+|\d{2,7})(?:[.,]\d{1,2})?\s*(lei|ron|€|eur(?:o)?)\b|(€)\s*(\d{1,3}(?:[ .]\d{3})+|\d{2,7})|(?<![\d.,])(\d{1,3}(?:[ .\u00a0\u202f]\d{3})+|\d{2,7})\s*(€)", re.I)
NOT_PRICE = re.compile(r"\b(?:transport|livrare|curier|avans|rata|rate|garantie|pe luna|luna|nou costa|pret nou|magazin|amenda|comision)\b")
LABEL = re.compile(r"\b(?:pret|vand cu|vand la|cer|las la|la pretul de)\b")
JUNK = re.compile(r"^(?:acasa|inapoi|favorit\w*|distribuie|mesaj\w*|raporteaz\w*|postat\b.*|actualizat\b.*|descriere|contacteaza.*|suna.*|trimite mesaj|persoana fizica|firma|promovat|livrare.*|pret\w*:?|negociabil|id:? ?\d+|vizualizari.*|marketplace|facebook|olx|vinted|detalii|stare:? ?\w*)$")
URL = re.compile(r"https?://[^\s<>\"']+")


class Bad(ValueError):
    """Nu se poate importa; mesajul e pentru om."""


def sums(line: str, eur: float) -> list:
    """[(lei, moneda, poziția)] din rând, fără transport, avans sau rate."""
    out, t = [], line.replace("\u00a0", " ").replace("\u202f", " ")
    for m in SUM.finditer(t):
        num, cur = (m[1], m[2]) if m[1] else (m[4], "€") if m[3] else (m[5], "€")
        v = float(re.sub(r"\D", "", num))
        if NOT_PRICE.search(" ".join(norm_text(t[:m.start()]).split()[-3:])) or not 10 <= v <= 5_000_000:
            continue
        euro = cur.lower()[0] in "€e"
        out.append((round(v * eur) if euro else v, "EUR" if euro else "RON", m.start()))
    return out


def parse_text(text: str, eur: float = 5.2) -> dict:
    """Titlul, prețul și descrierea dintr-un text copiat. `unsure` spune omului ce să verifice înainte de analiză."""
    text = (text or "").strip()[:MAX_TEXT]
    if len(text) < 4:
        raise Bad("Textul e prea scurt")
    link = URL.search(text)
    lines = [" ".join(x.split()) for x in URL.sub(" ", text).splitlines()]
    lines = [x for x in lines if x]
    found = [(LABEL.search(norm_text(x[:at])) is not None, i, lei, cur) for i, x in enumerate(lines) for lei, cur, at in sums(x, eur)]
    found.sort(key=lambda r: (not r[0], r[1]))
    price, cur = (found[0][2], found[0][3]) if found else (None, None)
    title = ""
    for x in lines:
        t = SUM.sub(" ", x).strip(" -–·|,:")
        n = norm_text(t)
        if len(n) >= 4 and re.search(r"[a-z]{2}", n) and not JUNK.match(n):
            title = re.sub(r"\s*\b(?:pre[tț]|vând cu|cer)\b:?\s*$", "", t, flags=re.I).strip(" -–·|,:")[:120]
            break
    unsure = []
    if not title:
        unsure.append("nu am găsit numele produsului")
    if price is None:
        unsure.append("nu am găsit prețul")
    elif len({r[2] for r in found}) > 1 and not found[0][0]:
        unsure.append("sunt mai multe prețuri în text: verifică-l")
    return {"title": title, "price": price, "currency": cur, "prices": sorted({r[2] for r in found})[:8], "url": link[0].rstrip(".,)") if link else "", "description": "\n".join(lines)[:MAX_TEXT], "unsure": unsure}


def readable(url: str) -> str:
    """Gol dacă linkul se poate citi automat; altfel, de ce nu. Citim doar site-urile verificate deja, niciodată o adresă oarecare: serverul nu trebuie să poată fi trimis în rețeaua lui internă."""
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname or p.port not in (None, 443) or p.username:
        return "Linkul nu e bun: trebuie să înceapă cu https://"
    src = by_host(p.hostname)
    if p.hostname.removeprefix("www.").removeprefix("m.") not in ("olx.ro", "autovit.ro"):
        return f"{src.name if src else p.hostname} nu se citește automat ({src.access if src else 'nu avem acordul site-ului'}). Copiază textul anunțului sau folosește extensia."
    return ""


def read_link(motor, url: str, eur: float) -> dict:
    """Anunțul de la link, cu pagina lui. motor: modulul `scanner`."""
    if why := readable(url):
        raise Bad(why)
    if not motor.allowed_by_robots(url):
        raise Bad("Site-ul nu permite citirea automată. Copiază textul anunțului.")
    r = motor.requests.get(url, headers={"User-Agent": motor.UA, "Accept-Language": "ro-RO,ro;q=0.9"}, timeout=25)
    if r.status_code in (404, 410) or (site := motor.site_of(r.url)) is None or not motor.AD_LINK[site].search(r.url):
        raise Bad("Anunțul nu mai există")
    if r.status_code != 200:
        raise Bad(f"Site-ul nu a răspuns (cod {r.status_code}). Copiază textul anunțului.")
    from . import carcheck
    d = adcheck.parse_detail(r.text) or carcheck.parse_autovit(r.text)
    if not d or not d.get("price"):
        raise Bad("Nu am găsit prețul în pagină. Copiază textul anunțului.")
    price = round(d["price"] * eur) if d["cur"] == "EUR" else d["price"]
    who = details.on_page(r.text) if site == "olx.ro" else {}
    return {"title": d.get("name") or "", "price": price, "currency": d["cur"], "url": url, "description": d.get("desc") or "", "born": who.get("born"), "acc_days": who.get("acc"), "read": True}


def _prices(an) -> dict:
    return {k: (round(v) if v is not None else None) for k, v in (an.prices or {}).items()}


def _examples(an, title_of, most=8) -> list:
    out = []
    for e in an.estimate.evidence or []:
        u = str(e.get("url") or "")
        out.append({"url": u if u.startswith("https://") else "", "price": e.get("price"), "title": title_of(u), "source": e.get("source")})
    return out[:most]


def analyze(motor, cfg: dict, st: dict, item: dict, *, live=True) -> dict:
    """Judecata completă a unui produs. item: {title, price (lei), url, description, state, location}. live: caută și acum pe OLX, nu doar în memorie."""
    title, desc = " ".join(str(item.get("title") or "").split())[:160], str(item.get("description") or "")[:MAX_TEXT]
    try:
        price = float(item.get("price"))
    except (TypeError, ValueError):
        raise Bad("Scrie prețul, în lei") from None
    if len(title) < 3:
        raise Bad("Scrie numele produsului")
    if not 1 <= price <= 5_000_000:
        raise Bad("Prețul trebuie să fie între 1 și 5.000.000 lei")
    state = item.get("state") if item.get("state") in STATES else ""
    url, db = item.get("url") or "", motor.DBX
    found, clash = details.facts(title, desc, {})
    base = {"title": title, "price": round(price), "url": url, "state": state or "folosit", "ts": int(time.time())}
    idt = identify.identify(details.full(title, found))
    base["product"] = {"name": motor.names_pretty(idt), "brand": idt.brand, "certain": round(idt.certainty, 2), "gaps": list(idt.gaps), "accessory": idt.accessory}
    if identify.vehicle(title, idt):
        return {**base, "verdict": "vehicul", "message": "Mașinile și motocicletele se compară după an, kilometri, motor și cutie. Trimite linkul de pe OLX sau Autovit și așteaptă judecata botului; din nume și preț nu pot spune corect."}
    hard, warn = adcheck.judge(desc, title, price) if desc else ("", [])
    lst = normalize({"url": url or "https://www.olx.ro/import", "title": title, "price": price, "location": item.get("location") or "", "state": state or "folosit", "facts": found}, "import manual")
    if not lst:
        raise Bad("Numele sau prețul nu se pot folosi")
    comps, note = [], ""
    if live and idt.query:
        try:
            got = motor.olx_comparables(cfg, idt.query)[0]
            comps = motor.same_age({"title": title}, got)
            note = "" if got else "OLX nu a răspuns acum; am folosit doar anunțurile din memorie."
        except Exception as e:  # noqa: BLE001 – fără OLX rămâne memoria
            note = f"OLX nu a răspuns acum ({type(e).__name__}); am folosit doar anunțurile din memorie."
    ad = {"title": title, "price": price, "url": lst.url, "promoted": False, "location": item.get("location") or "", "state": state, "facts": found, "clash": clash, "born": item.get("born"), "acc_days": item.get("acc_days"), "read": bool(desc)}
    an = motor.with_history(lst, idt, [c for c in comps if c["url"] != url], ad, cfg, category="import manual")
    if hard:
        base["stopped"] = hard
    if not an.profit:
        why = (an.blockers or ["prea puține anunțuri la fel"])[0]
        return {**base, "verdict": "fără preț", "message": f"Nu pot pune un preț corect: {why}.", "n": an.estimate.used, "note": note, "warnings": list(warn)}
    d = motor.grade_deal(an, lst, ad, cfg, page=True if desc else None, warn=warn, desc=desc)
    est, pr, t = an.estimate, an.profit, topics.of("", title)
    titles = {}
    if db:
        for e in (est.evidence or [])[:8]:
            r = db.c.execute("SELECT title FROM listings WHERE url=?", (e.get("url"),)).fetchone()
            titles[e.get("url")] = r[0] if r else ""
    f = an.forecast
    grade = "REJECT" if hard else d.grade
    return {**base, "verdict": "analizat", "grade": grade, "score": d.score, "grade_label": "Respinsă" if grade == "REJECT" else {"A": "Excelentă", "B": "Bună", "C": "De verificat", "D": "Risc prea mare"}[grade],
            "prices": _prices(an), "n": est.used, "confidence": round(est.confidence, 2), "basis": est.basis, "below": round(an.below_pct), "profit": round(pr.profit_net), "roi": round(pr.roi, 1), "max_buy": round(pr.pret_maxim_recomandat),
            "costs": {k: round(v, 2) for k, v in (pr.ipoteze or {}).items() if isinstance(v, (int, float)) and not isinstance(v, bool)}, "assumed": dict(an.assumed or {}), "why": list(d.why), "need": ([f"oprit: {hard}"] if hard else []) + list(d.need), "risks": list(d.risks),
            "sides": {k: {"level": lvl, "why": why} for k, (lvl, why) in d.sides.items()}, "warnings": list(warn), "note": note,
            "outlook": {"month": f.month, "cheaper": f.cheaper, "scenarios": [{"name": s.name, "price": round(s.price), "net": round(s.net), "days": s.days} for s in f.scenarios]} if f else None,
            "examples": _examples(an, lambda u: titles.get(u, "")), "topic": t}


def price_report(motor, cfg: dict, query: str, *, live=False) -> dict:
    """Cele șapte prețuri, viteza, tendința și istoricul unui produs: aceleași cifre ca la /pret, dar ca date."""
    db, q = motor.DBX, " ".join(str(query or "").split())[:100]
    if len(q) < 3:
        raise Bad("Scrie produsul, de exemplu: iphone 13 128gb")
    q = (db and catalog.by_ean(db, q)) or q
    idt = identify.identify(q)
    if not db or not idt.identifiable or not catalog.keys(idt):
        return {"query": q, "known": False, "message": "Nu recunosc exact produsul. Adaugă marca, modelul și capacitatea."}
    rows = []
    if live:
        try:
            rows = motor.olx_comparables(cfg, q)[0]
        except Exception:  # noqa: BLE001
            rows = []
    lst = normalize({"url": "https://www.olx.ro/pret", "title": q, "price": 1, "location": "", "state": idt.condition if idt.condition in compare.STATES else "folosit"}, "pret")
    from . import analyze as A
    near = motor.alike(idt, days=21)
    an = A.analyze(lst, rows + near, cfg=cfg, max_below=1000, offers=motor.shopdb.find(db, idt), gone=survey.gone_prices(db, idt.fingerprint))
    out = {"query": q, "known": True, "name": motor.names_pretty(idt), "fp": idt.fingerprint, "gaps": list(idt.gaps), "n": an.estimate.used}
    if not an.prices or an.estimate.used < 4:
        return {**out, "message": f"Prea puține anunțuri la fel ({an.estimate.used}) ca să spun un preț corect."}
    est, v, p = an.estimate, _prices(an), resale.pace(db, topics.of("", q), idt.fingerprint)
    state = est.basis if est.basis in compare.STATES else "folosit"
    used, seen = [], set()
    urls = {e.get("url") for e in est.evidence or []}
    for c in sorted(rows + near, key=lambda c: c["price"]):
        if c["url"] in urls and c["url"] not in seen:
            seen.add(c["url"])
            used.append({"url": c["url"], "title": c["title"], "price": c["price"], "state": c.get("state") or ""})
    return {**out, "prices": v, "basis": est.basis, "confidence": round(est.confidence, 2), "speed": {k: resale.when(v[k] / est.median, p["x"]) for k in ("cerut", "revanzare", "lichidare") if v.get(k)} if p else {},
            "trend": catalog.moved(db, idt.fingerprint), "history": [[d, med, n] for d, n, med in catalog.history(db, idt.fingerprint, state)], "ads": used[:60]}
