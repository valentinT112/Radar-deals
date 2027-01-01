"""Scorul și clasa unei oportunități (Radar 2.0). Totul e explicabil: fiecare punct și fiecare clasă au un motiv scris.

A – excelentă: produs sigur, dovezi multe, preț credibil, pagina citită, fără avertismente.
B – bună: trece toate pragurile, cu dovezi suficiente.
C – de verificat: merită, dar lipsește ceva important.
D – risc prea mare: nu se trimite, se vede doar în tabloul de bord.
REJECT – nu trece pragurile sau are un motiv sigur de respingere.

Pragurile de bani (profit, ROI, încredere) rămân cele din configurare; aici nu se schimbă nimic din ele."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .adcheck import MONEY_FIRST
from .identify import CONSOLES, PHONES

WEIGHTS = {"profit": 20, "roi": 15, "identitate": 15, "pret": 15, "cerere": 10, "viteza": 5, "produs": 5, "vanzator": 5, "logistica": 5, "comparabile": 5}
NAMES = {"profit": "profit net", "roi": "randament", "identitate": "produs identificat", "pret": "încredere în preț", "cerere": "cerere", "viteza": "viteza de vânzare", "produs": "starea produsului",
         "vanzator": "vânzător", "logistica": "costuri de drum", "comparabile": "anunțuri comparate"}
GRADES = {"A": ("🟢", "Excelentă"), "B": ("🟢", "Bună"), "C": ("🟡", "De verificat"), "D": ("🔴", "Risc prea mare"), "REJECT": ("⛔", "Respinsă")}
DEMAND = {"mare": 1.0, "medie": 0.6, "mica": 0.25}
STALE, DEAD = 5, 21                              # zile: peste STALE întrebăm de ce; peste DEAD, la un preț foarte mic, aproape sigur e ceva în neregulă
COND = {"nou": 1.0, "resigilat": 0.9, "ca_nou": 0.9, "folosit": 0.75, "necunoscut": 0.6, "defect": 0.0}
DEFAULT = {"a": {"comparabile": 8, "incredere": 0.6, "identitate": 0.85, "profit": 200, "roi": 30, "sub_piata_max": 50}, "b": {"comparabile": 5, "identitate": 0.7, "sub_piata_max": 60}}


@dataclass
class Deal:
    grade: str
    score: int
    parts: dict = field(default_factory=dict)        # componentă → (puncte, din câte)
    why: list = field(default_factory=list)          # motivele pentru care e o oportunitate
    risks: list = field(default_factory=list)        # ce poate merge prost
    need: list = field(default_factory=list)         # de ce nu e în clasa de mai sus
    sides: dict = field(default_factory=dict)        # riscul pe cinci părți: {parte: (0–2 sau None când nu știm, [motive])}
    outlook: dict = field(default_factory=dict)      # predicția de revânzare, pe scurt (resale.pack)

    @property
    def label(self) -> str:
        return f"{GRADES[self.grade][0]} {GRADES[self.grade][1]} · clasa {self.grade}"

    @property
    def extra(self) -> dict:
        """Ce se păstrează în bază pentru tabloul de bord: riscurile și predicția. La cele respinse, nimic."""
        return {} if self.grade == "REJECT" else {"s": {k: [lvl, why[:3]] for k, (lvl, why) in self.sides.items()}, "f": self.outlook}

    @property
    def sendable(self) -> bool:
        return self.grade in ("A", "B", "C")


def _clamp(x):
    return max(0.0, min(1.0, x))


def points(an, *, demand="medie", speed=None, seller_risk=0.0, logistics=None) -> dict:
    """Componentele scorului, 0–100 în total."""
    pr, est, idt = an.profit, an.estimate, an.identity
    days = (speed or {}).get("days")
    drum = logistics if logistics is not None else (pr.ipoteze or {}).get("transport", 0)
    f = {"profit": _clamp(pr.profit_net / 800) ** 0.6, "roi": _clamp(pr.roi / 60), "identitate": _clamp(an.certainty), "pret": _clamp(est.confidence / 0.85),
         "cerere": _clamp(1.15 - days / 30) if days else DEMAND.get(demand, 0.6), "viteza": _clamp(1 - days / 30) if days else 0.5,
         "produs": _clamp(COND.get(idt.condition, 0.6) - 0.15 * len([r for r in idt.risks if r != "schimb"])), "vanzator": _clamp(1 - seller_risk),
         "logistica": _clamp(1 - drum / max(1.0, 0.25 * max(pr.profit_net, 1))), "comparabile": _clamp(est.used / 15)}
    return {k: (round(WEIGHTS[k] * _clamp(v), 1), WEIGHTS[k]) for k, v in f.items()}


def grade(an, *, page=None, warn=(), clash=(), demand="medie", speed=None, seller=None, trend=None, cfg=None, vehicle=False, score_min=0, fake=(0, ""), age=None, held=False, flex=False, road=(None, None)) -> Deal:
    """page: True = anunțul a fost citit, False = nu s-a putut citi, None = încă nu l-am deschis. warn: avertismente din descriere. fake: vezi radar/fakes.py.
    age: de câte zile e pus anunțul (held: știm că tot la prețul ăsta); o ofertă bună la un produs căutat nu stă o săptămână. road: (km până la vânzător, trimite prin curier?)."""
    t = {k: {**DEFAULT[k], **((cfg or {}).get(k) or {})} for k in DEFAULT}
    seller = seller or {}
    if not an.profit or not an.score:
        return Deal("REJECT", 0, need=list(an.blockers or ["preț de piață necunoscut"]))
    est, pr, idt, below = an.estimate, an.profit, an.identity, an.below_pct
    parts = points(an, demand=demand, speed=speed, seller_risk=seller.get("risk", 0.0))
    d = Deal("B", round(sum(p for p, _ in parts.values())), parts)
    gaps, assumed = list(an.gaps), dict(an.assumed or {})
    # un telefon sigilat se vinde într-o zi la 85% din preț; la 40% sub piață e aproape mereu țeapă
    cheap = min(t["b"]["sub_piata_max"], 35 if idt.brand in PHONES | CONSOLES else 50) if est.basis == "nou" and idt.condition == "nou" and not vehicle else t["b"]["sub_piata_max"]
    d.why, d.risks = reasons(an, speed, trend, vehicle), risks(an, page, clash, gaps, seller, trend)
    d.sides = sides(an, page=page, warn=warn, clash=clash, seller=seller, trend=trend, speed=speed, fake=fake, age=age, vehicle=vehicle, road=road, cheap=cheap)
    money = [m for m in an.score.motive_respins if m.startswith("profit net sub" if flex else ("profit net sub", "ROI sub"))]
    if flex and pr.roi < 25:
        d.why.append(f"câștig mare în lei, la randament de {pr.roi:.0f}%")
    d.risks += [f"nu scrie {g}; am socotit {v}, varianta cea mai ieftină" for g, v in assumed.items()] + ([fake[1]] if fake[0] == 1 else [])
    hard = list(an.blockers or []) + money + ([fake[1]] if fake[0] >= 2 else []) + (["risc ridicat: " + ", ".join(r for r in idt.risks)] if idt.high_risk else [])
    if hard:
        d.grade, d.need = "REJECT", hard
        return d
    low = "încredere scăzută" in an.score.motive_respins
    # ce o coboară la C
    c = [f"nu știm {g}" for g in gaps] + [w for w, on in [
        (f"doar {est.used} {'vehicule comparabile' if vehicle else 'produse identice'}", est.used < t["b"]["comparabile"]), ("prețul de piață e nesigur", low), ("nu am putut citi anunțul", page is False),
        ("numele produsului nu e complet", not vehicle and an.certainty < t["b"]["identitate"]), (f"cu {below:.0f}% sub piață, neobișnuit de ieftin" + (" pentru unul nou" if cheap < t["b"]["sub_piata_max"] else ""), below > cheap),
        ("comparat și cu produse în altă stare", est.basis == "mixt"), ("se vinde fără manetă sau telecomandă", any(re.match("manet|controller|telecomand", m) for m in idt.missing)), ("anunțurile comparate nu spun toate ce configurație au", not vehicle and est.sure < t["b"]["comparabile"] <= est.used), (fake[1], fake[0] == 1), ("în descriere sunt lucruri de lămurit", bool(warn)), (f"stă nevândut de {round(age or 0)} zile la prețul ăsta: vezi de ce" if held else f"anunț pus acum {round(age or 0)} zile, încă nevândut: întreabă de ce și de când are prețul ăsta", age is not None and age >= STALE and below >= 30), ("vânzător cu semne de risc", seller.get("risk", 0) >= 0.5), (f"scor sub {score_min:.0f}", d.score < score_min)] if on] + list(clash)
    # mai multe semne grele deodată: nu merită drumul
    bad = [x for x, on in [("neobișnuit de ieftin", below > cheap), ("dovezi puține", est.used < t["b"]["comparabile"] or est.confidence < 0.4), ("vânzător cu semne de risc", seller.get("risk", 0) >= 0.5),
                           ("produs nesigur", not vehicle and an.certainty < 0.6), (f"pus de peste {DEAD} de zile și încă nevândut, la un preț atât de mic", age is not None and age >= DEAD and below >= 30), ("se vând multe copii", fake[0] == 1), ("anunț necitit", page is False), ("titlul și descrierea se contrazic", bool(clash))] if on]
    # avansul cerut de un om pe care îl poți vizita e una; de la sute de kilometri, pentru ceva la jumătate de preț, e rețeta țepei
    trap = ["cere bani înainte, e departe și e foarte ieftin: rețeta clasică de țeapă"] if any(w.startswith(MONEY_FIRST) for w in warn) and below >= 40 and (road[0] is None or road[0] > 80) else []
    if len(bad) >= 2 or seller.get("risk", 0) >= 1 or trap:
        d.grade, d.need = "D", trap + (list(seller.get("why", [])) + bad if seller.get("risk", 0) >= 1 else bad)
    elif c:
        d.grade, d.need = "C", c
    else:
        a = [w for w, on in [(f"sub {t['a']['comparabile']} anunțuri la fel", est.used < t["a"]["comparabile"]), ("încrederea în preț nu e foarte mare", est.confidence < t["a"]["incredere"]), ("numele nu are toate detaliile", not vehicle and (bool(assumed) or an.certainty < t["a"]["identitate"])),
                             (f"profit sub {t['a']['profit']} lei", pr.profit_net < t["a"]["profit"]), (f"randament sub {t['a']['roi']}%", pr.roi < t["a"]["roi"]), ("reducere neobișnuit de mare", below > t["a"]["sub_piata_max"]),
                             ("anunțul nu a fost citit încă", page is not True), ("se vinde greu", bool(speed) and speed["days"] > 21), ("prețul pieței scade", trend is not None and trend <= -10)] if on]
        d.grade, d.need = ("B", a) if a else ("A", [])
    return d


def reasons(an, speed=None, trend=None, vehicle=False) -> list:
    """De ce e o oportunitate, doar din ce am măsurat."""
    est, out = an.estimate, [f"cu {an.below_pct:.0f}% sub prețul cerut de obicei"]
    same = "în aceeași stare" if est.basis in ("nou", "resigilat", "folosit") else ""
    out.append(f"{est.used} {'vehicule la fel' if vehicle else 'produse identice'}{' ' + same if same else ''}" if not est.brought else
               f"{est.used} anunțuri cu același telefon{' ' + same if same else ''}, din care {est.brought} cu altă memorie, cu prețul adus la a acestuia (±7–10% la o dublare)")
    if speed:
        out.append(f"jumătate din anunțuri dispar în ~{speed['days']:.0f} zile" + ("" if speed["level"] == "produs" else f" (pe {speed['level']})"))
    if trend is not None and trend >= 5:
        out.append(f"prețul a crescut cu {trend:.0f}% în ultimele săptămâni")
    if an.identity.condition in ("nou", "resigilat") and not vehicle:
        out.append("produs " + an.identity.condition)
    return out


def risks(an, page, clash, gaps, seller, trend) -> list:
    idt, out = an.identity, [f"nu scrie {g}" for g in gaps]
    out += [r for r in idt.risks]
    if an.below_pct >= 50:
        out.append("preț foarte mic: poate fi țeapă sau alt produs")
    if page is False:
        out.append("anunțul nu s-a putut citi")
    out += list(seller.get("why", []))
    if an.battery and an.battery < 80:
        out.append(f"baterie {an.battery}%: am scăzut schimbarea ei din câștig")
    if trend is not None and trend <= -5:
        out.append(f"prețul pieței a scăzut cu {-trend:.0f}%")
    if idt.missing:
        out.append("lipsă: " + ", ".join(idt.missing))
    return list(dict.fromkeys(out))


LEVELS = ("mic", "mediu", "mare")


def sides(an, *, page=None, warn=(), clash=(), seller=None, trend=None, speed=None, fake=(0, ""), age=None, vehicle=False, road=(None, None), cheap=60) -> dict:
    """Riscul pe cinci părți, fiecare cu motivul lui. O ofertă ieftină nu e o tranzacție sigură, iar un vânzător serios nu face produsul bun.
    None = nu avem de unde ști (de exemplu, nu se vede vechimea contului), ceea ce nu e același lucru cu „risc mic”."""
    est, pr, idt, below, seller, (km, ships) = an.estimate, an.profit, an.identity, an.below_pct, seller or {}, road
    drum, net = (pr.ipoteze or {}).get("transport", 0), max(1.0, pr.profit_net)
    on = lambda *rows: [(lvl, why) for lvl, why, yes in rows if yes]
    out = {
        "produs": on((2, "titlul și descrierea se contrazic", bool(clash)), (2, ", ".join(idt.risks), idt.high_risk), (1, ", ".join(r for r in idt.risks if r != "schimb"), not idt.high_risk and any(r != "schimb" for r in idt.risks)),
                     *((1, f"nu scrie {g}", True) for g in an.gaps), *((1, f"nu scrie {g}, am socotit {v}", True) for g, v in (an.assumed or {}).items()), (1, fake[1], fake[0] == 1),
                     (1, "numele nu e complet", not vehicle and not an.gaps and an.certainty < 0.7), (1, f"baterie {an.battery}%", 0 < (an.battery or 0) < 80), (1, "lipsă: " + ", ".join(idt.missing), bool(idt.missing)),
                     (1, "descrierea are semne de uzură", bool(warn)), (1, "anunțul nu s-a putut citi", page is False)),
        "vânzător": on((2, "; ".join(seller.get("why", [])), seller.get("risk", 0) >= 0.5), (1, "; ".join(seller.get("why", [])), 0 < seller.get("risk", 0) < 0.5)),
        "tranzacție": on((2, f"cu {below:.0f}% sub piață: poate fi țeapă", below >= 50), (1, "neobișnuit de ieftin", cheap < below < 50), (1, f"pus acum {age or 0:.0f} zile, încă nevândut", age is not None and age >= STALE and below >= 30), (2, MONEY_FIRST, any(w.startswith(MONEY_FIRST) for w in warn))),
        "drum": on((2, f"predă doar personal, la ~{km} km", ships is False and (km or 0) >= 150), (1, "predă doar personal" + (f", la ~{km} km" if km else ""), ships is False and (km or 0) < 150),
                   (2 if drum > 0.5 * net else 1, f"drumul costă cât {drum / net:.0%} din câștig", ships is not False and drum > 0.25 * net)),
        "piață": on((2, f"doar {est.used} la fel", est.used < 5), (1, f"{est.used} la fel", 5 <= est.used < 8), (2, "prețul pieței e nesigur", est.confidence < 0.4), (1, "prețurile sunt împrăștiate", 0.4 <= est.confidence < 0.6 and est.used >= 8),
                    (1, "comparat și cu alte stări", est.basis == "mixt"), (2 if (trend or 0) <= -10 else 1, f"prețul scade ({trend or 0:.0f}%)", trend is not None and trend <= -5),
                    (2 if (speed or {}).get("days", 0) > 45 else 1, f"se vinde încet (~{(speed or {}).get('days', 0):.0f} zile)", bool(speed) and speed["days"] > 21))}
    return {k: (None if k == "vânzător" and not v and not seller.get("known", True) else max([lvl for lvl, _ in v], default=0), list(dict.fromkeys(w for _, w in v))) for k, v in out.items()}


def risk_line(x: dict) -> str:
    """„mare la drum (predă doar personal, la ~351 km) · mediu la piață (6 la fel) · mic la produs, tranzacție”: întâi ce e mai grav."""
    bad = sorted(((lvl, k, why) for k, (lvl, why) in x.items() if lvl), key=lambda r: -r[0])
    out = [f"{LEVELS[lvl]} la {k}" + (f" ({'; '.join(why[:3])})" if why else "") for lvl, k, why in bad]
    low, dark = [k for k, (lvl, _) in x.items() if lvl == 0], [k for k, (lvl, _) in x.items() if lvl is None]
    return " · ".join(out + (["mic la " + ", ".join(low)] if low else []) + (["necunoscut la " + ", ".join(dark)] if dark else []))


def note(d: Deal, found, part="produs", lvl=1):
    """Un risc aflat mai târziu (din pagina anunțului sau de la AI): intră și în listă, și la partea lui."""
    d.risks = list(dict.fromkeys(d.risks + list(found)))
    if found and d.sides:
        old, why = d.sides.get(part) or (0, [])
        d.sides[part] = (max(old or 0, lvl), list(dict.fromkeys(why + list(found))))


def explain(d: Deal) -> str:
    """Scorul pe componente, pentru partea pliată a alertei."""
    return "Scor: " + " · ".join(f"{NAMES[k]} {p:g}/{m}" for k, (p, m) in d.parts.items())
