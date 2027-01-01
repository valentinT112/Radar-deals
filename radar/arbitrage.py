"""Cumperi într-o țară, vinzi în România: aceeași evaluare ca la OLX, dar cu prețul ajuns la tine (radar/landed.py).

Sursa ofertelor: fluxurile RSS publice ale comunităților Pepper (mydealz, Dealabs și surorile lor). Produsele sunt noi, deci se compară
întâi cu anunțuri „nou” de pe OLX. Fără anunțuri identice destule nu există calcul, deci nici ofertă."""
from __future__ import annotations

import re

from . import analyze, deals, identify as ident, landed, names
from .models import normalize

SHIPS = re.compile(r"^amazon", re.I)             # magazine care livrează sigur în România
CUR = {"€": "EUR", "eur": "EUR", "zł": "PLN", "zl": "PLN", "pln": "PLN", "£": "GBP", "gbp": "GBP", "$": "USD"}
WORN = re.compile(r"refurb|renewed|generalüberholt|reconditionn|b-ware|warehouse|retourenkauf|seconde main|gebraucht|odnowion|reacondicionad|tweedehands", re.I)
NOT_ITEM = re.compile(r"\b(abo|vertrag|tarif|leasing|gutschein|cashback|forfait|abonnement|coupon|voucher|kupon|abonament|contrato|abonnementen|sim only|mtl|monat\w*|/mois|par mois|trade-?in|prämie|bundle|lot de|\d+er[- ]?(?:pack|set))\b", re.I)

# accesorii, în limbile fluxurilor: o husă de 25 € nu e un telefon de 25 €
PART = re.compile(r"h[üu]lle|schutzglas|panzerglas|displayschutz|\bcase\b|cover|coque|[ée]tui|verre tremp|protection d.[ée]cran|funda|protector|correa|carcasa|hoesje|screenprotector|bandje|pokrowiec|szk[łl]o|pasek|folia|armband|bracelet|ladeger[äa]t|ladekabel|netzteil|chargeur|c[âa]ble|cargador|cable|oplader|kabel|[łl]adowark|ersatz|halterung|support pour|soporte|houder|uchwyt", re.I)


def money(text: str, default="EUR"):
    """(sumă, monedă) din „1.299,90€”, „£249.99”, „3 499 zł”."""
    t = (text or "").replace("\xa0", " ").strip().lower()
    cur = next((c for k, c in CUR.items() if k in t), default)
    m = re.search(r"\d[\d .,']*", t)
    if not m:
        return None, cur
    s = re.sub(r"[ ']", "", m[0]).rstrip(".,")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):                        # doar separatori de mii
        s = re.sub(r"[.,]", "", s)
    elif "," in s and s.rfind(",") > s.rfind("."):
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return float(s), cur
    except ValueError:
        return None, cur


def clean(title: str) -> str:
    """Fără „594° - ” (temperatura votului) și fără etichete în paranteze la început."""
    return re.sub(r"^\s*(?:-?\d+°\s*-\s*)?(?:[\[(][^\])]{1,30}[\])]\s*)*", "", title or "").strip()


def evaluate(it: dict, land: str, similar, cfg: dict, rates: dict, *, offers=(), kind="magazin", now=None):
    """(listing, analiză, costuri) sau None când produsul nu se poate judeca. it: {title, link, price, merchant}."""
    value, cur = money(it.get("price", ""), {"UK": "GBP", "PL": "PLN"}.get(land, "EUR"))
    title = clean(it.get("title"))
    if not value or value < 20 or cur not in rates or NOT_ITEM.search(title) or PART.search(title):
        return None
    idt = ident.identify(title)
    if not idt.identifiable or idt.accessory or idt.broken or not idt.query:
        return None
    free = bool(SHIPS.search(it.get("merchant", ""))) and value * rates[cur] / rates["EUR"] >= 49      # Amazon livrează gratuit în România de la 49 €
    cost = landed.compute(value, cur, land, rates, kind=kind, ship=0 if free else None)
    lst = normalize({"url": it["link"], "title": title, "price": cost.total, "location": "", "state": "resigilat" if WORN.search(title) else "nou"}, "Europa")
    if not lst:
        return None
    home = {**cfg, "profit": {**(cfg.get("profit") or {}), "transport": 0, "curier": 0, "lei_pe_km": 0}}      # transportul e deja în cost
    an = analyze.analyze(lst, similar(idt), cfg=home, identity=idt, offers=offers, now=now)
    return lst, an, cost


def judge(it, an, cost, cfg) -> deals.Deal:
    """Clasa ofertei. Un magazin despre care nu știm dacă livrează în România rămâne „de verificat”."""
    d = deals.grade(an, page=None, cfg=(cfg.get("defaults") or {}).get("clase"))
    if d.grade in ("A", "B") and not SHIPS.search(it.get("merchant", "")):
        d.grade, d.need = "C", [f"verifică dacă {it.get('merchant') or 'magazinul'} livrează în România și cu cât"]
    d.risks = list(dict.fromkeys(d.risks + ["oferta se poate termina sau scumpi oricând", *cost.notes]))
    return d


def text(it, an, d, cost, fmt) -> str:
    """Alerta completă: ce e, de unde, cât te costă până la tine, cu cât se vinde aici, de ce și ce poate merge prost."""
    flag = landed.FLAG.get(cost.country, "🌍")
    pr, est = an.profit, an.estimate
    return "\n".join([f"{d.label} · scor {d.score}/100", f"{flag} Cumperi de la {it.get('merchant') or 'magazin'}, vinzi în România", clean(it["title"])[:150],
                      f"💰 Preț: {it['price']} → ajunge la tine cu {fmt(cost.total)} lei",
                      f"🎯 Revânzare prudentă: {fmt(est.conservative)} lei (mediană {fmt(est.median)} · sus {fmt(est.upper)})",
                      f"📈 Profit net ~{fmt(pr.profit_net)} lei · ROI {pr.roi:.0f}% · max. de plătit {fmt(pr.pret_maxim_recomandat)} lei, cu tot cu transport",
                      f"🧮 Încredere {round(est.confidence * 100)}% · {est.used} anunțuri identice pe OLX", f"🔎 Produs: {names.pretty(an.identity.fingerprint) or an.identity.label()}",
                      "🧾 " + landed.explain(cost, fmt).replace("\n", "\n    "), "✅ De ce: " + "; ".join(d.why), "⚠️ Riscuri: " + "; ".join(d.risks)]
                     + (["📋 De lămurit: " + "; ".join(d.need)] if d.grade == "C" and d.need else []) + ["🧩 " + deals.explain(d), it["link"]]
                     + [f"• {fmt(e['price'])} lei – {e['url']}" for e in sorted(est.evidence, key=lambda e: abs(e["price"] - (est.median or 0)))[:3] if e.get("url")])
