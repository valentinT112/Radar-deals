"""Orchestrare: anunț + comparabile → identificare → preț de piață → profit → scor."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, replace

from . import identify as ident, names
from . import compare, deals, details, pricing, profit, resale, scoring


@dataclass
class Analysis:
    identity: ident.Identity
    estimate: pricing.MarketEstimate
    profit: profit.ProfitResult | None
    score: scoring.Score | None
    below_pct: float = 0.0
    blockers: list = None
    prices: dict = None                     # cele șapte prețuri, separate (vezi market_prices)
    vehicle: bool = False
    deal: object = None                     # clasa A/B/C/D/REJECT, după ce a fost dată (radar/deals.py)
    assumed: dict = None                    # ce nu scrie în anunț și am socotit la varianta cea mai ieftină: {lipsa: varianta}
    original: float = None                  # cât costă produsul nou în magazin, dacă știm
    battery: int = 0                        # sănătatea bateriei, din titlu sau descriere
    forecast: object = None                 # cât de ușor se revinde și cele trei scenarii (radar/resale.py)

    @property
    def passed(self):
        return bool(self.score and self.score.trece)

    @property
    def gaps(self) -> list:
        """Ce lipsește din anunț și poate muta prețul în jos. Ce am socotit deja la varianta cea mai ieftină nu mai e un risc."""
        return [] if self.vehicle else [g for g in self.identity.gaps if g not in (self.assumed or {})]

    @property
    def certainty(self) -> float:
        """Cât de sigur știm ce produs e: din titlu și din cât de bine se potrivesc anunțurile comparate."""
        known = min(0.9, self.identity.certainty + 0.15 * len(self.assumed)) if self.assumed else self.identity.certainty
        return 1.0 if self.vehicle else round(min(known, 1.0) * (0.85 + 0.15 * min(1.0, self.estimate.match / 0.95)), 2)


def one_per_seller(obs: list) -> list:
    """Același magazin pune telefonul pe trei culori, la același preț: e un singur preț, nu trei dovezi."""
    out, seen = [], {}
    for o in obs:
        words = set(o.idt.tokens)
        if any(len(words & w) >= 0.6 * len(words | w) for w in seen.get(o.price, ())) and len(words) >= 5:
            continue
        seen.setdefault(o.price, []).append(words)
        out.append(o)
    return out


def _gb(s: str) -> float:
    return float(s[:-2]) * (1024 if s.endswith("tb") else 1)


# Cât se schimbă prețul la o dublare a memoriei, pe același telefon. Măsurat la 1.01.2027 pe 7.300 de anunțuri: +6,8% la iPhone, +7,2% la Samsung.
# În jos luăm mai mult decât am măsurat, ca un telefon cu memorie mică să nu fie prețuit prea sus.
MORE, LESS = 0.07, 0.10


def at_capacity(price: float, step: float) -> float:
    """Prețul unui telefon identic, adus la altă memorie. step: câte dublări (negativ = mai puțină)."""
    return round(price * math.exp(step * (MORE if step > 0 else LESS)))


def cheapest_version(me, obs, need=5) -> tuple[list, dict]:
    """Anunțul nu spune capacitatea (sau „disc/digital”, sau mărimea ecranului): socotim prețul celei mai ieftine variante, scrisă
    clar în cel puțin 5 anunțuri. Dacă telefonul are mai mult, cu atât mai bine. Întoarce (anunțurile rămase, ce am presupus)."""
    got = {}
    for gap in me.gaps:
        if gap == "anul" and len(obs) >= need:               # bicicletă fără an: poate fi din 2012 sau din 2025, deci o comparăm cu jumătatea mai ieftină
            obs = sorted(obs, key=lambda o: o.price)[:max(need, (len(obs) + 1) // 2)]
            continue
        if gap == "dacă are și obiectiv":                    # unde nu scrie, comparăm doar cu cele fără obiectiv: dacă are, cu atât mai bine
            got[gap] = "doar corpul"
            continue
        groups = {}
        for o in obs:
            i = o.idt
            if gap == "capacitatea" and len(i.storage) == 1:
                groups.setdefault(next(iter(i.storage)), []).append(o)
            elif gap.endswith("cititor de discuri") and i.variants & {"digital", "disc"}:
                groups.setdefault("digital" if "digital" in i.variants else "cu disc", []).append(o)
            elif gap == "mărimea ecranului" and i.mac and i.mac[0]:
                groups.setdefault(i.mac[0] + " inch", []).append(o)
        known, groups = groups, {k: v for k, v in groups.items() if len(v) >= need}
        if not groups and gap == "capacitatea" and me.handset and sum(map(len, known.values())) >= need:
            base = min(known, key=_gb)                       # nicio memorie nu are destule anunțuri: le aducem pe toate la cea mai mică. Lipsa rămâne scrisă, deci oferta nu poate fi sigură
            obs = known[base] + [replace(o, price=at_capacity(o.price, math.log2(_gb(base) / _gb(k))), asked=o.price) for k, v in known.items() if k != base for o in v]
            for o in obs:
                o.match_conf = max(o.match_conf, 0.8)
            continue
        if not groups:
            continue
        if gap == "capacitatea":
            best = min(groups, key=_gb)
            label = best.upper()
        else:
            best = label = min(groups, key=lambda k: pricing.statistics.median(o.price for o in groups[k]))
        if gap.endswith("cititor de discuri") and best != "digital":
            continue                                         # fără destule „digital”, nu știm cât costă varianta ieftină
        obs, got[gap] = groups[best], label
        for o in obs:
            o.match_conf = max(o.match_conf, 0.85)
    return obs, got


WARRANTY = 1.09                                  # cu cât cere mai mult cine dă garanție la un telefon folosit: amaneturi și magazine


def without_warranty(o, me):
    """Un telefon folosit „cu garanție 12 luni” vine de la un magazin și se cere mai scump. Tu vinzi fără garanție, deci prețul lui se aduce la unul fără.
    Măsurat pe 1.658 de anunțuri din 292 de modele: +10% la telefoane (1,07 și 1,10 pe două jumătăți separate de modele). La alte categorii diferența e sub 4%, deci nu o atingem. Corectura doar coboară."""
    if o.condition == "folosit" and o.idt.brand in ident.PHONES and "garanție" in o.idt.accessories and "garanție" not in me.accessories:
        return replace(o, price=round(o.price / WARRANTY, 2), asked=o.price, why="cu garanție")
    return o


def analyze(listing, comparables, *, liquidity="medie", category="", cfg: dict | None = None,
            history_prices=(), query: str = "", now=None, max_below: float = 85.0, vehicle: bool = False, offers=(), identity=None, gone=()) -> Analysis:
    """comparables: listă de dict {url, title, price, source}.
    La preț intră DOAR produsele identice (potrivire „exact”), separat pe stare (nou / folosit) când sunt destule.
    history_prices e ignorat: prețurile fără titlu nu pot fi verificate ca fiind același produs (audit C1)."""
    # vehicle: comparabilele au fost deja filtrate după an, km, combustibil și putere (titlul nu identifică mașina)
    cfg = cfg or {}
    pcfg = cfg.get("profit", {})
    now = now or time.time()
    me = identity or ident.identify(listing.full)            # identity: completată din descriere, după ce anunțul a fost citit
    blockers = []
    if me.broken:
        blockers.append("produs stricat sau pentru piese")
    if not vehicle and not me.identifiable:
        blockers.append("produs neidentificabil (fără marcă și model)")
    mine = compare.state_of(listing.title, (listing.extra or {}).get("state", "")) or "folosit"   # neprecizat = tratat prudent ca folosit
    if mine == "defect" and not me.broken:
        blockers.append("descrierea spune că e stricat sau blocat")
    exact, near, seen = [], [], set()
    for c in comparables:
        if c.get("url") == listing.url or c.get("url") in seen:
            continue
        other = ident.identify(details.full(c.get("title", ""), c.get("facts")))
        if vehicle:
            kind, conf = ("different", 0.0) if other.broken else ("exact", float(c.get("match", 0.6)))
        else:
            kind, conf = ident.match(me, other)
        if kind != "exact":
            if not vehicle and (step := ident.capacity_step(me, other)):
                near.append(pricing.Observation(price=at_capacity(float(c["price"]), step), url=c.get("url", ""), source=c.get("source", ""), observed_at=now, match_conf=0.8, idt=other,
                                                condition=compare.state_of(c.get("title", ""), c.get("state", "")) or "folosit", asked=float(c["price"])))
            continue
        seen.add(c.get("url"))
        o = pricing.Observation(price=float(c["price"]), url=c.get("url", ""), source=c.get("source", ""), observed_at=now, match_conf=conf, idt=other,
                                condition="" if vehicle else compare.state_of(c.get("title", ""), c.get("state", "")) or "folosit")
        exact.append(o if vehicle else without_warranty(o, me))
    exact = [o for o in exact if o.condition != "defect"]
    if not vehicle:
        exact = one_per_seller(exact)
        if near and sum(o.condition == mine and o.match_conf >= 0.75 for o in exact) < 5:      # puține cu aceeași memorie: același telefon cu altă memorie, la prețul adus
            exact += one_per_seller([o for o in near if o.condition != "defect"])
    # aceeași configurație întâi: anunțurile care nu spun capacitatea intră doar când nu sunt destule cu ea scrisă
    sure = [o for o in exact if o.match_conf >= 0.75]
    if len(sure) >= 5 and not (not vehicle and me.gaps):
        exact = sure
    # Nou cu nou, resigilat cu resigilat, folosit cu folosit. Când nu sunt destule în aceeași stare, coborâm DOAR spre stări
    # mai slabe (un produs nou valorează cel puțin cât unul folosit); un produs folosit nu se compară niciodată cu unele noi.
    lower = {"nou": ("nou", "resigilat", "folosit"), "resigilat": ("resigilat", "folosit")}.get(mine, ("folosit",))
    same = exact if vehicle else [o for o in exact if o.condition == mine]
    obs = same if len(same) >= 4 or len(lower) == 1 else [o for o in exact if o.condition in lower]
    low, assumed = (obs, {}) if vehicle else cheapest_version(me, obs)
    if not vehicle and not assumed and me.gaps and len(sure := [o for o in low if o.match_conf >= 0.75]) >= 5:
        low = sure
    same = low if obs is same else [o for o in same if o in low]
    obs = low
    est = pricing.estimate(obs, active_discount=float(pcfg.get("reducere_preturi_cerute", 0.10)),
                           min_confidence=float(scoring.merge(cfg.get("scor"))["praguri"]["incredere_min"]))
    est.basis = "" if vehicle else mine if obs is same or len(obs) == len(same) else "mixt"
    if est.basis == "mixt" and est.confidence:
        est.confidence = round(est.confidence * 0.8, 2)   # comparabile în altă stare: încredere mai mică
        est.low_confidence = est.low_confidence or est.confidence < scoring.merge(cfg.get("scor"))["praguri"]["incredere_min"]
    ref_new, _ = (None, "") if vehicle else compare.new_reference(offers, [c for c in comparables if c.get("url") in seen])
    if ref_new and est.conservative and ref_new >= 0.4 * est.conservative:
        # nimeni nu dă pe unul folosit cât costă nou în magazin
        cap = ref_new * {"nou": 0.95, "resigilat": 0.88}.get(mine, 0.80)
        if cap < est.conservative:
            est.conservative = round(cap, 2)
    if len(gone) >= 5 and est.conservative:
        # anunțuri identice deja dispărute: nu ne așteptăm la mai mult decât cereau ele, minus 5% negociere
        est.trade = round(pricing.statistics.median(pricing.remove_outliers(gone)) * 0.95, 2)
        est.conservative = min(est.conservative, est.trade)
    if not est.conservative:
        why = blockers + [f"prea puține produse identice pe piață ({len(obs)})"]
        return Analysis(me, est, None, None, 0.0, why, vehicle=vehicle, assumed=assumed)
    sc_cfg = scoring.merge(cfg.get("scor"))
    th = dict(sc_cfg["praguri"])
    th.update(sc_cfg["categorii"].get(category, {}))
    pr = profit.compute(listing.price, est.conservative, costs=costs_for(listing, me, est, pcfg),
                        canal=pcfg.get("canal", "olx"), channels=pcfg.get("canale"),
                        risk_pct=float(pcfg.get("rezerva_risc_pct", 0.05)), confidence=est.confidence,
                        target_roi=float(th["roi_min"]), min_profit=float(th["profit_net_min"]))
    below = (est.median - listing.price) / est.median * 100 if est.median else 0.0
    if below >= max_below:
        blockers.append(f"preț anormal ({below:.0f}% sub piață: eroare, țeapă sau alt produs)")
    if below >= 50 and len(obs) < 5:
        blockers.append("prea puține produse identice pentru o reducere atât de mare (posibil alt produs)")
    sc = scoring.score(profit_net=pr.profit_net, roi=pr.roi, confidence=est.confidence, liquidity=liquidity,
                       below_pct=below, condition=me.condition, risks=me.risks, high_risk=me.high_risk,
                       category=category, cfg=cfg.get("scor"), low_confidence=est.low_confidence)
    if blockers:
        sc.trece = False
        sc.motive_respins = blockers + sc.motive_respins
    return Analysis(me, est, pr, sc, round(below, 1), blockers, market_prices(est, pr), vehicle, assumed=assumed, original=ref_new, battery=0 if vehicle else (listing.extra or {}).get("bat") or me.battery)


def relax(an, rule: dict):
    """Regula de randament flexibil (aprobată de tine): prețul maxim de cumpărare se socotește cu pragurile ei."""
    pr = an.profit
    other, avail = pr.cost_achizitie - pr.pret_cumparare, pr.revanzare - pr.costuri_vanzare - pr.rezerva_risc
    pr.pret_maxim_recomandat = round(max(pr.pret_maxim_recomandat, min(avail / (1 + rule["roi"] / 100), avail - rule["profit"]) - other), 2)
    an.prices = {**(an.prices or {}), "cumparare": pr.pret_maxim_recomandat}


def market_prices(est, pr) -> dict:
    """Șapte prețuri diferite, ca să nu fie confundate, plus pragul de pierdere. Primele trei sunt citite din anunțuri; restul sunt estimări sau calcule."""
    return {"observat_min": est.low,                              # cel mai mic preț CERUT, fără valorile aberante
            "cerut": est.median,                                  # mediana prețurilor CERUTE la produse identice, active acum
            "mediu": est.mean,
            "lichidare": resale.quick_price(est.median, est.conservative),   # cât primești dacă vrei să scapi repede de el: din viteza măsurată
            "tranzactionare": est.trade or round(est.median * 0.9, 2),   # la cât se înțeleg de obicei oamenii: estimare
            "revanzare": est.conservative,                       # la cât socotim că vinzi tu, prudent
            "minim": pr.prag_rentabilitate,                      # sub el ieși în pierdere
            "cumparare": pr.pret_maxim_recomandat}               # cel mult atât merită plătit


def battery_cost(listing, me, pcfg) -> float:
    """Sub 80%, bateria unui telefon trebuie schimbată înainte de revânzare."""
    health = (listing.extra or {}).get("bat") or me.battery
    if not health or health >= 80 or me.brand not in ident.PHONES or me.kinds or me.system or any(me.mac):
        return 0.0
    return float(pcfg.get("baterie_iphone", 250) if me.brand == "apple" else pcfg.get("baterie_android", 180))


def costs_for(listing, me, est, pcfg) -> profit.Costs:
    """Costuri realiste (audit H5): transport după distanță, recondiționare după stare."""
    from . import geo
    x = listing.extra or {}
    transport = geo.transport_cost(listing.location, pcfg, x.get("km_to"), x.get("ships"))
    recond_pct = {"nou": 0.0, "ca_nou": 0.0, "folosit": 0.03, "necunoscut": 0.05}.get(me.condition, 0.05)
    recond = float(pcfg.get("reparatii", 0)) + recond_pct * (est.conservative or 0) + battery_cost(listing, me, pcfg)
    return profit.Costs(transport=transport, reparatii=round(recond, 2))


STOP_Q = {"de", "si", "cu", "la", "in", "pt", "pentru", "standard", "original", "nou", "noua", "folosit"}


def query_coverage(me: ident.Identity, query: str) -> float:
    """Cât din interogarea căutării se regăsește în titlul anunțului (0..1). Fără interogare: 1."""
    from .models import norm_text
    q = [t for t in ident.UNIT_RE.sub(r"\1\2", norm_text(query)).split() if t not in STOP_Q]
    if not q:
        return 1.0
    toks = set(me.tokens)
    hit = sum(1 for t in q if t in toks or (t.isdigit() and any(x.endswith(t) and x[:-len(t)].isalpha() for x in toks)))
    return hit / len(q)


def road(listing) -> str:
    """„ · la ~351 km · predă doar personal”: cât ai de mers și dacă vânzătorul trimite."""
    from . import geo
    x = listing.extra or {}
    km = x.get("km_to") if x.get("km_to") is not None else geo.distance_km(listing.location)
    return (f" · la ~{km} km" if km is not None and km >= 5 else " · lângă tine" if km is not None else "") + (" · predă doar personal" if x.get("ships") is False else "")


def alert_text(listing, a: Analysis, *, search_name="", marketplace="", price_drop=None, car="", cars=None, fmt=lambda n: f"{n:,.0f}".replace(",", ".")):
    pr, est, sc, me, d = a.profit, a.estimate, a.score, a.identity, a.deal
    head = (f"{'📉 PREȚ SCĂZUT · ' if price_drop else ''}{d.label} · scor {d.score}/100" if d else ("📉 PREȚ SCĂZUT" if price_drop else sc.clasa) + f" · scor {sc.total}/100")
    lines = [head, listing.title[:150],
             f"🏪 {marketplace or listing.source}" + (f" · {search_name}" if search_name else ""),
             f"💰 Preț: {fmt(listing.price)} lei" + (f" (era {fmt(price_drop)} lei)" if price_drop else ""),
             f"🎯 Revânzare prudentă: {fmt(est.conservative)} lei (mediană {fmt(est.median)} · sus {fmt(est.upper)})",
             f"📈 Profit net ~{fmt(pr.profit_net)} lei · ROI {pr.roi:.0f}% · max. de plătit {fmt(pr.pret_maxim_recomandat)} lei",
             f"🧮 Încredere {round(est.confidence * 100)}% · {est.used} anunțuri comparabile"
             + (f" în aceeași stare ({est.basis})" if est.basis in compare.STATES else " (nou/resigilat comparat și cu folosite, deci prudent)" if est.basis == "mixt" else "")
             + (" · ⚠️ ESTIMARE NESIGURĂ" if est.low_confidence else ""),
             f"🚗 Mașina: {car}" if car else
             f"🔎 Produs: {names.pretty(me.fingerprint) or me.label()} · stare: {(compare.state_of(listing.title, (listing.extra or {}).get('state', '')) or 'neprecizată') if not me.broken else 'defect'}"
             + (f" · are: {', '.join(me.accessories)}" if me.accessories else "")
             + (f" · lipsă: {', '.join(me.missing)}" if me.missing else "")]
    if listing.location:
        lines.append(f"📍 {listing.location}" + road(listing))
    ip = pr.ipoteze
    lines.append(f"🧾 Costuri incluse: transport {fmt(ip['transport'])} lei, recondiționare {fmt(ip['reparatii'])} lei, "
                 f"rezervă risc {round(ip['rezerva_risc_pct'] * 100)}%, {ip['canal']}. Prețuri cerute, nu vânzări încheiate (−10%).")
    if d:
        v = a.prices or {}
        lines.append(f"💶 Se cere de la {fmt(v['observat_min'])}, de obicei {fmt(v['cerut'])}, în medie {fmt(v['mediu'])} · se vinde cu ~{fmt(v['tranzactionare'])} (estimare) · repede, cu ~{fmt(v['lichidare'])} · "
                     f"sub {fmt(v['minim'])} ieși în pierdere · cumpără cu cel mult {fmt(v['cumparare'])}")
        lines.append("✅ De ce: " + "; ".join(d.why))
        if a.forecast:
            lines += resale.text(a.forecast, fmt)
        lines.append("⚠️ Riscuri: " + (deals.risk_line(d.sides) if d.sides else "; ".join(d.risks) or "niciunul găsit în anunț"))
        if d.grade == "C" and d.need:
            lines.append("📋 De lămurit: " + "; ".join(d.need))
        lines.append("🧩 " + deals.explain(d))
    elif risks := me.risks + (["prea ieftin – verifică să nu fie țeapă"] if a.below_pct >= 50 else []):
        lines.append("⚠️ Riscuri: " + ", ".join(risks))
    lines.append(listing.url)
    ev = sorted([e for e in est.evidence if e.get("url")], key=lambda e: (bool(e.get("gb")), abs(e["price"] - (est.median or 0))))[:3]
    if ev:   # după linkul anunțului, ca previzualizarea Telegram să rămână a anunțului
        lines.append("🔗 Mașini la fel (versiune, motor, putere, cutie), folosite la preț:" if car else "🔗 Produse identice folosite la preț:")
        lines += [f"• {fmt(e['price'])} lei – " + (f"cerut {fmt(e['asked'])} la {e['gb']} – " if e.get("gb") else f"cerut {fmt(e['asked'])} {e['why']} – " if e.get("why") else "") + (f"{cars[e['url']]}\n" if (cars or {}).get(e["url"]) else "") + e["url"] for e in ev]
    return "\n".join(lines)
