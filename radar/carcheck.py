"""Mașini: ce scrie în descriere și în câmpurile Autovit și anulează comparația de preț (leasing, avarie, motor, volan pe dreapta)."""
from __future__ import annotations

import json
import re

from . import adcheck
from .models import norm_text

NEXT = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
NO = r"(?<!nu )(?<!nu mai )(?<!nu are )(?<!nu are nicio )(?<!fara )(?<!fara nicio )(?<!nicio )(?<!niciun )(?<!nici un )"
HARD = [(n, re.compile(NO + rx)) for n, rx in [
    ("leasing de preluat", r"\b(?:(?:predare|predau|cesiun\w*|cesion\w*|preluare|preia\w*)(?: (?:de|a|in|unui|contract\w*|auto|masin\w*))* leasing|leasing (?:in derulare|de preluat|activ)|(?:preluare|predare) (?:de )?rate|rate (?:ramase|de preluat))\b"),
    ("motor cu probleme", r"\b(?:motor\w* (?:e |este )?(?:avariat|defect|batut|blocat|gripat|ars|spart|topit)\w*|problem\w* (?:la|cu) (?:motor\w*|cuti[ea]|transmisi\w*|turb\w+)|(?:are|se aude) (?:o )?bataie)\b"),
    ("consumă ulei", r"\b(?:consuma|arde|mananca) (?:(?:aproape|cam|putin|mult|\d+|l|litr\w+|de|din) ){0,4}ulei\b"),
    ("avariată", r"\b(?:auto\w*|masin\w*|vehicul\w*|usor|putin|e|este|fiind|vand|vandut\w*) avariat\w*\b"),
    ("pentru piese", r"\b(?:pentru piese|ptr? piese|la piese|dezmembr\w*)\b"),
    ("volan pe dreapta", r"\bvolan\w* (?:este |e )?pe (?:partea )?dreapta\b|\bvolanpedreapta\b"),
    ("cerere sau închiriere", r"\b(?:inchiriez|de inchiriat|ofer spre inchiriere)\b")]]
HARD.append(("nu pornește", re.compile(r"\bnu (?:mai )?porneste\b")))
LIGHT = re.compile(NO + r"\b(?:martor\w*(?: \w+){0,4} aprins\w*|check engine)\b")
RUN = re.compile(r"(?P<pre>[^\n]{0,28}?)(?<![\d.,])(?P<n>\d{2,3}(?:[. ]?\d{3})) ?(?:de )?(?P<u>km|kilometri|mile|miles|mi)\b", re.I)
NOT_RUN = re.compile(r"\b(la|limita|pana|peste|dupa|inainte|ultimii|ultimele|acum|schimbat\w*|garantie\w*|facut\w*|fiecare|distributie\w*|revizi\w*|sub|de la|autonomie|urmatorii|inca|aproximativ in|facuti|parcurs in)\b[^.;•^]*$")
NOHEAT = re.compile(NO + r"\b(?:nu da caldura|nu face frig|nu raceste|se incalzeste motorul|garnitur\w* de chiul\w* (?:arsa|de schimbat))\b")
ENGLAND = re.compile(r"\b(?:din|import|adus\w*) (?:recent )?(?:din )?(?:anglia|marea britanie|uk)\b")
LOAN = re.compile(r"\b(?:rate|leasing|avans)\b")
FLAGS = {"leasing_concession": "leasing de preluat", "monthly_payment": "leasing de preluat", "damaged": "avariată", "rhd": "volan pe dreapta"}


def parse_autovit(html: str) -> dict:
    """{desc, price, cur, flag}: pagina Autovit ține datele în __NEXT_DATA__, nu în JSON-LD ca OLX."""
    m = NEXT.search(html or "")
    try:
        ad = json.loads(m[1])["props"]["pageProps"]["advert"]
        desc = re.sub(r"<[^>]+>", " . ", ad.get("description") or "")
        price = ad.get("price") or {}
        flag = next((FLAGS[x["key"]] for x in ad.get("details") or [] if x.get("key") in FLAGS and norm_text(str(x.get("value") or "")) not in ("", "nu", "0", "pe stanga")), "")
        return {"desc": desc, "name": str(ad.get("title") or ""), "price": float(price.get("value") or 0) or None, "cur": str(price.get("currency") or "EUR").upper(), "flag": flag}
    except (TypeError, KeyError, ValueError, AttributeError):
        return {}


def mileage(desc: str, km: float) -> str:
    """Rulajul din descriere față de cel din câmpul anunțului: „350.000 km” la o mașină trecută cu 299.999, sau mile trecute drept km."""
    if not km:
        return ""
    for m in RUN.finditer(desc or ""):
        n, unit = int(re.sub(r"\D", "", m["n"])), m["u"].lower()
        if unit.startswith("mi") and unit != "min" and abs(n - km) <= 0.03 * km:
            return "mile trecute drept km"
        if unit.startswith("k") and 1.12 * km + 5000 < n <= 700000 and not NOT_RUN.search(norm_text(m["pre"])):
            return "alt kilometraj în descriere"
    return ""


MAKES = r"(gas ?gas|yamaha|honda|ktm|suzuki|kawasaki|husqvarna|beta|sherco)"


def other_frame(title: str, desc: str) -> bool:
    """„Yamaha WR250F cadru GasGas”: cadrul e de la altă marcă decât motocicleta, deci actele și valoarea sunt altele."""
    own = re.search(rf"\b{MAKES}\b", norm_text(title))
    m = re.search(rf"\bcadru\w*(?: (?:e|este|de|din|la|un)){{0,3}} {MAKES}\b", norm_text(f"{title} . {desc}"))
    return bool(m and own and m[1] != own[1])


def judge(desc: str, title: str = "", price: float = 0, flag: str = "", km: float = 0) -> tuple[str, list]:
    """(motiv de anulare sau "", avertismente). La mașini, „oglinda nu funcționează” e un avertisment, nu o anulare."""
    if flag:
        return flag, []
    if adcheck.reserved(title, desc):
        return "rezervată", []
    if other_frame(title, desc):
        return "cadru de la altă motocicletă", []
    t = norm_text(f"{title} . {desc}")
    if adcheck.in_euro(f"{title} . {desc}", price):
        return "preț în euro", []
    if why := mileage(desc, km):
        return why, []
    for name, rx in HARD:
        if rx.search(t):
            return name, []
    warn = [m[0] for m in (LIGHT.search(t), NOHEAT.search(t)) if m]
    if ENGLAND.search(t):
        warn.append("adusă din Anglia: întreabă pe ce parte e volanul")
    if adcheck.PLUS_TVA.search(desc or ""):
        warn.insert(0, "prețul pare fără TVA: adaugă 21%")
    warn += [w for w in adcheck.soft(desc) if not LOAN.search(w)]       # „avans 0, rate” e reclamă la credit, nu o problemă
    return "", warn[:3]
