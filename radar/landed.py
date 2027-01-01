"""Cât te costă de fapt un lucru adus din altă țară, până la tine: preț, TVA, vamă, transport, comision, curs, acte.

Regulile fiscale sunt cele verificate la 1 ianuarie 2027 (linkurile sunt în docs/ARBITRAGE.md). Sumele care nu se pot afla dinainte
(transport, curierul, acte) sunt estimări și apar ca atare în calcul. Nu e consultanță fiscală."""
from __future__ import annotations

from dataclasses import dataclass, field

CHECKED = "1 ianuarie 2027"
VAT = {"RO": 21, "DE": 19, "AT": 20, "FR": 20, "IT": 22, "ES": 21, "NL": 21, "BE": 21, "PL": 23, "HU": 27, "BG": 20, "CZ": 21, "SK": 23, "GR": 24, "PT": 23, "HR": 25, "SI": 22, "SE": 25, "DK": 25, "FI": 25.5, "IE": 23, "LT": 21, "LV": 21, "EE": 24, "LU": 17}
NAMES = {"germania": "DE", "austria": "AT", "franta": "FR", "italia": "IT", "spania": "ES", "olanda": "NL", "belgia": "BE", "polonia": "PL", "ungaria": "HU", "bulgaria": "BG", "cehia": "CZ", "slovacia": "SK", "grecia": "GR", "portugalia": "PT", "suedia": "SE", "danemarca": "DK", "finlanda": "FI",
         "irlanda": "IE", "romania": "RO", "anglia": "UK", "china": "CN", "sua": "US", "elvetia": "CH", "turcia": "TR"}
FLAG = {"RO": "🇷🇴", "DE": "🇩🇪", "AT": "🇦🇹", "FR": "🇫🇷", "IT": "🇮🇹", "ES": "🇪🇸", "NL": "🇳🇱", "BE": "🇧🇪", "PL": "🇵🇱", "HU": "🇭🇺", "BG": "🇧🇬", "UK": "🇬🇧", "CN": "🇨🇳", "US": "🇺🇸"}
SHIP = {"mic": 15, "mediu": 25, "mare": 70}      # euro, colet din UE până în România: estimare
CUSTOMS_ITEM, HANDLING_ITEM, SMALL = 3.0, 2.0, 150.0      # euro pe articol, până la 150 € (din 1 iulie 2026, respectiv 1 noiembrie 2026)
DUTY = {"telefon": 0, "laptop": 0, "consola": 0, "scule": 2.7, "bicicleta": 14, "haine": 12, "": 4}      # % peste 150 €, pe familii mari; restul se caută în TARIC
COURIER_CUSTOMS = 60                             # lei, ce cere curierul pentru vămuire: estimare
CAR = (("transport pe platformă", 600, "EUR"), ("RAR (identificare, autenticitate, CIV)", 770, "RON"), ("certificat și plăcuțe", 116, "RON"), ("ITP", 150, "RON"), ("asigurare și traduceri", 500, "RON"))

EXPORT_SHIP = {"mic": 20, "mediu": 30, "mare": 80}      # euro, colet asigurat din România în UE: estimare
EXPORT_FEE = 12.0                                # %, comisionul platformei de acolo: estimare, diferă mult de la un cont la altul
HOLD = 1.0                                       # % pe lună: cât „costă” banii blocați în marfă (ipoteză; câștigul tău de la alte oferte poate fi mai mare)


@dataclass
class Landed:
    country: str
    price: float                                 # lei, la cursul zilei
    lines: list = field(default_factory=list)    # (ce, lei, e estimare?)
    notes: list = field(default_factory=list)

    @property
    def extra(self) -> float:
        return round(sum(x[1] for x in self.lines), 2)

    @property
    def total(self) -> float:
        return round(self.price + self.extra, 2)

    def add(self, what, lei, guess=False):
        if abs(lei) >= 0.5:
            self.lines.append((what, round(lei, 2), guess))


def country(text: str) -> str:
    t = (text or "").strip().lower().translate(str.maketrans("ăâîșşțţ", "aaisstt"))
    return NAMES.get(t) or (t.upper() if t.upper() in VAT or t.upper() in FLAG else "")


def compute(price: float, cur: str, land: str, rates: dict, *, kind="magazin", ship=None, size="mic", items=1, fee_pct=0.0, fee_vat=None, family="", fx_pct=1.5, return_pct=3.0) -> Landed:
    """kind: „magazin” (firmă, produs cu garanție), „particular”, „licitatie” (comision + TVA), „masina”. rates: câți lei face o unitate din fiecare monedă."""
    rate, eur = rates[cur], rates["EUR"]
    out = Landed(land, round(price * rate, 2))
    eu = land in VAT
    if cur != "RON" and fx_pct:
        out.add(f"schimb valutar la bancă ({fx_pct:g}%)", out.price * fx_pct / 100, True)
    if kind == "masina":
        for what, v, c in CAR:
            out.add(what, v * (eur if c == "EUR" else 1), True)
        out.notes.append("o mașină rulată din UE nu plătește vamă sau TVA în România; verifică istoricul și actele înainte să dai avans")
        return out
    if kind == "licitatie":
        fee = out.price * fee_pct / 100
        out.add(f"comisionul casei ({fee_pct:g}%)", fee)
        out.add(f"TVA {VAT.get(land, 21):g}% la preț și comision", (out.price + fee) * (fee_vat if fee_vat is not None else VAT.get(land, 21)) / 100)
        out.notes.append("vândut fără garanție și fără drept de retur")
    if kind == "magazin" and eu and land != "RO" and VAT["RO"] > VAT[land]:
        out.add(f"diferența de TVA ({VAT[land]:g}% → {VAT['RO']}%)", out.price * ((100 + VAT["RO"]) / (100 + VAT[land]) - 1))
    shipping = ship * eur if ship is not None else 0 if land == "RO" else SHIP[size] * eur
    out.add("transport", shipping, ship is None)
    if not eu:
        value = price * rate / eur
        if value <= SMALL:
            out.add(f"taxă vamală și de procesare ({CUSTOMS_ITEM + HANDLING_ITEM:g} € pe articol)", items * (CUSTOMS_ITEM + HANDLING_ITEM) * eur)
            duty = items * (CUSTOMS_ITEM + HANDLING_ITEM) * eur
        else:
            duty = (out.price + shipping) * DUTY.get(family, DUTY[""]) / 100
            out.add(f"taxă vamală {DUTY.get(family, DUTY['']):g}%", duty, True)
            out.add("vămuirea făcută de curier", COURIER_CUSTOMS, True)
        out.add(f"TVA la import {VAT['RO']}%", (out.price + shipping + duty) * VAT["RO"] / 100)
        out.notes.append("vine din afara UE: garanția și returul sunt greu de folosit")
    if kind in ("magazin", "particular") and land != "RO" and return_pct:
        out.add(f"rezervă pentru retur și garanție ({return_pct:g}%)", out.price * return_pct / 100, True)
    if kind == "particular" and land != "RO":
        out.notes.append("particular din altă țară: plătește doar cu o metodă care protejează cumpărătorul")
    return out


def hold(x: Landed, days, pct=HOLD, store=0.0):
    """Costul timpului: banii care stau în marfă și, dacă plătești undeva, depozitarea. Zilele vin din viteza măsurată a categoriei."""
    if days and days < 400:
        x.add(f"bani blocați ~{days:.0f} zile ({pct:g}% pe lună)", x.total * pct / 100 * days / 30, True)
        x.add("depozitare", store * days / 30, True)
    return x


def export(price_ro: float, sell: float, cur: str, land: str, rates: dict, *, size="mic", fee_pct=EXPORT_FEE, ship=None, fx_pct=1.5, return_pct=5.0, days=None) -> tuple:
    """Cumperi aici, vinzi acolo: (costurile, câștigul net în lei). `sell` e prețul cu care vinzi în țara aceea, în moneda ei."""
    eur, got = rates["EUR"], sell * rates[cur]
    x = Landed(land, round(price_ro, 2))
    x.add(f"transport până în {land}", (ship if ship is not None else EXPORT_SHIP[size]) * eur, ship is None)
    x.add(f"comisionul platformei ({fee_pct:g}%)", got * fee_pct / 100, True)
    x.add(f"schimb valutar ({fx_pct:g}%)", got * fx_pct / 100, True)
    x.add(f"rezervă pentru retur și pierderi ({return_pct:g}%)", got * return_pct / 100, True)
    hold(x, days)
    x.notes.append("peste 30 de vânzări sau 2.000 € pe an, platformele te raportează la ANAF; dacă vinzi des îți trebuie PFA sau firmă")
    if land not in VAT:
        x.notes.append("în afara UE cumpărătorul plătește TVA și taxe la primire: spune-i înainte")
    return x, round(got - x.total, 2)


def explain(x: Landed, fmt, first="", last="ajunge la tine cu") -> str:
    return "\n".join([f"{first or FLAG.get(x.country, '🌍') + ' Preț acolo'}: {fmt(x.price)} lei"] + [f"+ {what}: {fmt(lei)} lei" + (" (estimare)" if guess else "") for what, lei, guess in x.lines] + [f"= {last} {fmt(x.total)} lei"] + [f"ℹ️ {n}" for n in x.notes])
