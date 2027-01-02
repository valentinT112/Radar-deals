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
# Ce recunosc vânzătorii de vehicule și regulile obișnuite nu prind (1.238 de descrieri reale, 1.01.2027)
MORE = re.compile(r"^(?:vand |vindem )?(?:[2-9]|doua|trei|patru) (?:de )?(?:bucati|masini|autoturisme|motociclete)\b|\b(?:(?:abs|esp|airbag|clima|ac|aer\w* conditionat|geam|oglin|camer|senzor|navigati|radio|claxon|incalzir|pomp|alternator|vitezometr|kilometraj|turometr|bord|proiecto|trap|inchider|motoras|troliu|tractiun|marsarier|semnaliz)\w*"
                  r"(?: (?!nu\b)\w+){0,2} nu (?:mai )?(?:merge|merg|functioneaza|indica|afiseaza|raceste|incalzeste|raspunde)"
                  r"|check\w*(?: ?ul)?(?: engine)? (?:e |este |ramane )?aprins\w*|(?:se|s a) aprin\w+ (?:(?:un|o|uneori|cateodata|mereu|des|in|la|de|pe|bord\w*|bec\w*|motor) ){0,3}(?:check|martor|triunghi)\w*(?! control)"
                  r"|(?:pierde|curge|transpira) (?:un pic |putin |usor )?(?:ulei|antigel|lichid|apa|motorina|benzina)|(?:scurger|pierder)\w* (?:mici |usoare |fine )?de (?:ulei|antigel|lichid|combustibil)\w*"
                  r"|itp(?: ?ul)? (?:e |este )?(?:expirat|iesit)\w*|nu (?:mai )?are itp|ambreiaj\w* patineaza|trage (?:putin |usor )?(?:in )?(?:stanga|dreapta)"
                  r"|nu (?:mai )?(?:sta|tine) (?:la |in )?relanti\w*|(?:uneori|cateodata) (?:se )?(?:intrerupe|opreste|moare)"
                  r"|(?:trebuie?|ar trebui|are nevoie de) (?:sa )?(?:i |se |mai )*(?:\w+ ){0,3}?(?:schimb|facut|reglat|curatat|reparat|inlocuit|revizi|distributi|placut|anvelop|cauciucuri|ambreiaj|carburator|bateri|acumulator|sudat|incarcat|amortizo)\w*)\b")
NOHEAT = re.compile(NO + r"\b(?:nu da caldura|nu face frig|nu raceste|se incalzeste motorul|garnitur\w* de chiul\w* (?:arsa|de schimbat))\b")
ENGLAND = re.compile(r"\b(?:din|import|adus\w*) (?:recent )?(?:din )?(?:anglia|marea britanie|uk)\b")
LOAN = re.compile(r"\b(?:rate|leasing|avans)\b")
# La mașini, trei sferturi din „avertismente” erau întreținere făcută, schimburi propuse, dotări de siguranță sau scuze pentru greșeli de scriere (770 de anunțuri, 1.01.2027)
NOT = re.compile(r"\b(?:niciodata|nici cel mai mic|neavand|fara|nici ?o|nici ?un|niciun|nu a fost|nu (?:a avut|are|exista|prezinta))\b.{0,30}\b(?:defect\w*|problem\w*|martor\w*|erori?|eroare|accident\w*|daun\w*)"
                 r"|\b(?:excluse toate|acoperite de garantie|fara garantie de|raport daune|istoric de mentenanta|recunosc ca am o problema cu)\b")
NEED = re.compile(r"\b(?:necesita|trebuie|de schimbat|are nevoie|aprins\w*|defect\w*|fisur\w*|spart\w*|crapat\w*|prezinta (?:o )?eroare)\b")
FINE = re.compile(r"\b(?:eroare|erori|erorii|greseli)\b(?!.*\b(?:motor|bord|martor|parcare)\b)|\b(?:omisiuni|inexactitat\w*|raspunderea|birou\w* de credit|presafe|assist|urgenta 112)\b|\b(?:caz de|caz de sesizare|evitarea? (?:unui )?|anticipare) ?accident"
                  r"|\b(?:la|nu|fac|accept\w*(?: si)?|cu|sau|face?|variante|o|imi|ca|pentru|urmatorul|finantare) schimb\b|\bschimb (?:auto\w*|cu|manual|diferenta|pret|pe|pentru|bt)\b|\bschimb\w* (?:de |la )?(?:ulei\w*|filtr\w*)|\bprimim (?:masina|auto)"
                  r"|\b(?:placute\w*|discuri\w*|filtr\w*|ulei\w*|distributi\w*|bateri\w*|telescoape\w*|pern\w*|fulie|grupuri\w*|becuri\w*|ambreiaj\w*|anvelope\w*)\b.{0,60}\b(?:schimbat\w*|inlocuit\w*|noi|nou\w?)\b"
                  r"|\b(?:nici ?o|niciun|nici un) (?:problem\w*|accident\w*|dauna)|\bnu a (?:pus|fost implicat\w*)|\b0 daune\b|\bcheltuieli de facut|\binvestitii de facut in\b|\bcurs\w* de schimb")
SMALL = set("si la de in cu pe o un a e este nu mai ca se sa din pentru are".split())
MINOR = re.compile(r"\b(?:estetic\w*|uzur\w*|varst\w*|zgariet\w*|zgariat\w*|julitur\w*|ciobitur\w*)\b")
FLAGS = {"leasing_concession": "leasing de preluat", "monthly_payment": "leasing de preluat", "damaged": "avariată", "rhd": "volan pe dreapta"}


TICKS = {"original_owner": "primul proprietar", "no_accident": "fără accident", "service_record": "carte service"}


def _advert(html: str) -> dict:
    m = NEXT.search(html or "")
    try:
        return json.loads(m[1])["props"]["pageProps"]["advert"] or {}
    except (TypeError, KeyError, ValueError, AttributeError):
        return {}


def info(html: str) -> dict:
    """Ce spune fișa Autovit și lista nu: cutia, caroseria, generația, tracțiunea, cine vinde și ce a bifat. La mașinile mult sub piață „fără accident”
    e bifat la 25%, față de 50% la celelalte (436 de fișe, 1.01.2027), deci ce lipsește e o întrebare de pus."""
    ad = _advert(html)
    if not ad:
        return {}
    d, p = {x.get("key"): str(x.get("value") or "") for x in ad.get("details") or []}, ad.get("parametersDict") or {}

    def val(k):
        v = str(next((x.get("value") for x in (p.get(k) or {}).get("values") or [] if isinstance(x, dict)), "") or "")
        return v if re.fullmatch(r"[a-z0-9-]{2,40}", v) else ""
    yes = [n for k, n in TICKS.items() if norm_text(d.get(k, "")) == "da"]
    return {"gear": {"automatic": "automata", "manual": "manuala"}.get(val("gearbox"), ""), "body": val("body_type"), "gen": val("generation"), "awd": d.get("transmission", "").startswith("4x4"),
            "yes": yes, "no": [n for n in TICKS.values() if n not in yes], "seller": {"PRIVATE": "particular", "PROFESSIONAL": "dealer"}.get((ad.get("seller") or {}).get("type"), "")}


NET = re.compile(r"(\d[\d .]{2,8}\d)\s*(?:€|euro?\b)?\s*(?:\+|plus)\s*tva\b", re.I)
NET2 = re.compile(r"f[aă]r[aă] tva\b\W{0,6}(\d[\d .]{2,8}\d)|(\d[\d .]{2,8}\d)\s*(?:€|euro?\b)?\s*\(?f[aă]r[aă] tva\b", re.I)      # „Preț fără TVA: 22.290 euro”
SAYS_NET = re.compile(r"\bpre[tțţ](?:ul|urile)\s+(?:afi[sșş]at\s+|din anun[tțţ]\s+)?(?:este|e|sunt)\s+f[aă]r[aă] tva\b", re.I)            # „Prețul este fără TVA”


def without_vat(desc: str, eur: float):
    """True dacă prețul anunțului e cel scris înainte de „+ TVA”, False dacă îl include deja, None dacă nu se poate ști."""
    if not adcheck.PLUS_TVA.search(desc or ""):
        return False
    if not eur:
        return None
    seen = [int(re.sub(r"\D", "", m[1])) for m in NET.finditer(desc)] + [int(re.sub(r"\D", "", m[1] or m[2])) for m in NET2.finditer(desc)]
    if any(abs(n * 1.21 - eur) <= 0.03 * eur for n in seen):
        return False
    return True if any(abs(n - eur) <= 0.02 * eur for n in seen) or (not seen and SAYS_NET.search(desc)) else None


def parse_autovit(html: str) -> dict:
    """{desc, price, cur, flag}: pagina Autovit ține datele în __NEXT_DATA__, nu în JSON-LD ca OLX."""
    m = NEXT.search(html or "")
    try:
        ad = json.loads(m[1])["props"]["pageProps"]["advert"]
        desc = re.sub(r"<[^>]+>", " . ", ad.get("description") or "")
        price = ad.get("price") or {}
        pos = adcheck.position(json.dumps({"map": ((ad.get("seller") or {}).get("location") or {}).get("map") or {}}))
        flag = next((FLAGS[x["key"]] for x in ad.get("details") or [] if x.get("key") in FLAGS and norm_text(str(x.get("value") or "")) not in ("", "nu", "0", "pe stanga")), "")
        return {"desc": desc, "name": str(ad.get("title") or ""), "price": float(price.get("value") or 0) or None, "cur": str(price.get("currency") or "EUR").upper(), "flag": flag, **({"pos": pos} if pos else {})}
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


ENGINE = re.compile(r"\b(\d[.,]\d) ?(?:l |litri )?-?(?:tdi|tsi|tfsi|fsi|dci|hdi|bluehdi|cdti|jtd|multijet|mjet|crdi|cdi|tdci|ecoboost|ecoblue|d-?4d|i-?dtec|diesel|motorina|benzina|mpi|sdi|tce|puretech|t?gdi|vvti|vvt|16v|biturbo)\b", re.I)


def other_engine(desc: str, cc) -> str:
    """„2.5 TDI” în descriere, la o mașină trecută în fișă cu 1.968 cmc: am compara-o cu alte mașini. Gol dacă descrierea spune și motorul din fișă."""
    said = [(float(m[1].replace(",", ".")), m[0]) for m in ENGINE.finditer(desc or "")]
    return said[0][1].strip() if cc and said and all(abs(d - cc / 1000) > 0.2 for d, _ in said) else ""


MAKES = r"(gas ?gas|yamaha|honda|ktm|suzuki|kawasaki|husqvarna|beta|sherco)"


def other_frame(title: str, desc: str) -> bool:
    """„Yamaha WR250F cadru GasGas”: cadrul e de la altă marcă decât motocicleta, deci actele și valoarea sunt altele."""
    own = re.search(rf"\b{MAKES}\b", norm_text(title))
    m = re.search(rf"\bcadru\w*(?: (?:e|este|de|din|la|un)){{0,3}} {MAKES}\b", norm_text(f"{title} . {desc}"))
    return bool(m and own and m[1] != own[1])


def judge(desc: str, title: str = "", price: float = 0, flag: str = "", km: float = 0, rate: float = 0) -> tuple[str, list]:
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
    if where := adcheck.other_price(title, desc, price, rate or 5.2):
        return where + " scrie alt preț", []
    if why := mileage(desc, km):
        return why, []
    for name, rx in HARD:
        if rx.search(t):
            return name, []
    warn = [m[0] for m in (LIGHT.search(t), NOHEAT.search(t)) if m]
    if ENGLAND.search(t):
        warn.append("adusă din Anglia: întreabă pe ce parte e volanul")
    if without_vat(desc, price / (rate or 5.1)) is not False:
        warn.insert(0, "prețul pare fără TVA: adaugă 21%")
    warn += [w for w in adcheck.soft(desc) if not LOAN.search(w) and not NOT.search(w) and (NEED.search(w) or not FINE.search(w))]       # „avans 0, rate” e reclamă la credit, nu o problemă
    warn += [w for w in adcheck.soft(desc, MORE) if not any(set(w.split()) & set(x.split()) - SMALL for x in warn)]                       # aceeași frază nu se spune de două ori
    return "", warn[:3]


def serious(warn) -> list:
    """Avertismentele care schimbă calculul; zgârieturile și uzura de vârstă nu coboară o mașină veche."""
    return [w for w in warn if not MINOR.search(w)]
