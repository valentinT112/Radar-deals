"""Mașini: ce le face comparabile. Două mașini cu același nume pot valora de două ori mai mult una decât alta
(Octavia RS și Octavia 1.6 TDI), așa că versiunea, motorul, puterea și cutia trebuie să fie aceleași."""
from __future__ import annotations

import re

from .models import norm_text

# versiuni sportive; „R-Line”, „S line”, „ST-Line”, „N Line”, „M pachet” sunt doar pachete de aspect
LOOK = re.compile(r"\b(r|s|st|n|gt|rs|amg|m|gti|opc) ?(line|pachet|paket|packet|pack|package|look|style|styling|sport ?paket)\b|\b(pachet|jante|scaune|volan|bara|bari|grila|eleron|kit|interior) (exterior |interior )?(v?rs|gti|amg|m|s|r|opc|st)\b")
SPORT = [(n, re.compile(rx)) for n, rx in [
    ("RS", r"\bv ?rs\b|\brs ?[3-7]?\b"), ("GTI", r"\bgti\b"), ("GTD", r"\bgtd\b"), ("GTE", r"\bgte\b"), ("Cupra", r"\bcupra\b"), ("OPC", r"\b(opc|vxr)\b"),
    ("ST", r"\bst ?(170|180|200|225)?\b"), ("AMG", r"\bamg\b"), ("M", r"\bm ?[2-6]\b|\bm ?(competition|performance)\b|\b(m1[34]0|m2[34]0|m3[34]0|m5[45]0)[id]?\b"),
    ("S", r"\bs ?[3-8]\b"), ("R", r"\b(golf|passat|polo|tiguan) ?[5-8]? r\b|\br32\b|\br36\b"), ("N", r"\bi[23]0 n\b"), ("Type R", r"\btype ?r\b"), ("GR", r"\bgr (yaris|corolla|sport)\b"),
    ("Abarth", r"\babarth\b")]]
VARIANT = re.compile(r"\b(plus|cc|sportsvan|cross|scout|alltrack|allroad|cabrio\w*|coupe|allspace|sportback|stepway|scenic|grand|gran turismo|gt|long|7 locuri)\b")
AWD = re.compile(r"\b(4 ?x ?4|x ?drive|quattro|4 ?motion|4 ?matic|awd|4wd|all ?grip|all4|e ?four|tod)\b")
AUTO = re.compile(r"\b(dsg|automat\w*|autimatic|automatic|s ?tronic|tiptronic|edc|powershift|cvt|e ?cvt|steptronic|multitronic|dct)\b")
MANUAL = re.compile(r"\b(manual\w*|[56] (?:trepte|viteze))\b")
WRECK = re.compile(r"(?<!nu a fost )(?<!nu e )(?<!nu este )(?<!nu are )(?<!fara )(?<!niciodata )(?<!ne)\b(avariat\w*|accidentat\w*|motor(?:ul)? (?:e |este )?(?:defect|batut|gripat|blocat)|cuti[ae]\w*(?: (?!fara|nu|si|motor)\w+){0,4} (?:e |este )?defect\w*|dauna totala|nu porneste|fara acte|lovit\w* (?:in |pe )?(?:fata|spate|lateral))\b")
FUEL = {"motorina": "diesel", "benzina": "petrol", "benzina+gpl": "lpg", "petrol-lpg": "lpg", "petrol-cng": "cng", "gpl": "lpg", "electric": "electric", "plug-in-hybrid": "plugin-hybrid"}
FUEL_RO = {"diesel": "motorină", "petrol": "benzină", "lpg": "benzină + GPL", "hybrid": "hibrid", "plugin-hybrid": "hibrid plug-in", "electric": "electric"}
BODY = {"cabriolet": "decapotabila", "coupe": "coupe"}


def num(x):
    d = re.sub(r"\D", "", str(x or "").split(",")[0].split(".")[0]) if not isinstance(x, (int, float)) else str(int(x))
    return int(d) if d else None


def fuel(x):
    x = str(x or "").lower().strip()
    return FUEL.get(x, x)


def _clean(text):
    return LOOK.sub(" ", norm_text(text))


def sport(text: str) -> str:
    """Versiunea sportivă din text (RS, GTI, GTD…) sau ""."""
    t = _clean(text)
    return next((n for n, rx in SPORT if rx.search(t)), "")


def _family(cat, model):
    from . import wide
    return wide.family(wide.MAKES.get(cat), model)


def olx_params(a: dict) -> dict:
    """Datele tehnice din anunțul OLX; gol dacă nu e mașină."""
    p = {str(x.get("key")): x.get("normalizedValue") or x.get("value") for x in a.get("params") or [] if isinstance(x, dict)}
    if not p.get("petrol") or not p.get("rulaj_pana"):
        return {}
    return {"fuel": fuel(p["petrol"]), "hp": num(p.get("engine_power")), "cc": num(p.get("enginesize")), "gear": {"automatic": "automata", "manual": "manuala"}.get(p.get("gearbox"), ""),
            "body": BODY.get(p.get("car_body"), ""), "year": str(p.get("year") or ""), "km": num(p["rulaj_pana"]), "rhd": p.get("steering_wheel") == "rhd", "car": True,
            "mk": _family((a.get("category") or {}).get("id"), p.get("model"))}


def enrich(ad: dict, desc: str = "") -> dict:
    """Pune pe anunț versiunea, varianta, cutia și dacă e avariat, din titlu, versiune și descriere."""
    t = f"{ad.get('title') or ''} {str(ad.get('version') or '').replace('-', ' ')}"
    n = norm_text(t)
    ad["fuel"] = fuel(ad.get("fuel"))
    ad["sport"] = sport(t)
    d = norm_text(desc)[:1500]
    # în descriere acceptăm doar „model + versiune” (Octavia vRS); „jante RS” sau o listă de cuvinte-cheie nu fac din ea un RS
    ad["sport_desc"] = "" if ad["sport"] else sport(d[:160])
    ad["var"] = " ".join(sorted(set(m.group(0) for m in VARIANT.finditer(LOOK.sub(" ", n)))))
    if not ad.get("gear"):
        ad["gear"] = "automata" if AUTO.search(n) else "manuala" if MANUAL.search(n) else ""
    ad["awd"] = bool(AWD.search(n) or AWD.search(d[:400]))
    if WRECK.search(n) or WRECK.search(d):
        ad["bad"] = ad.get("bad") or "avariată, defectă sau fără acte"
    if ad.get("rhd") or re.search(r"\bvolan (?:pe )?(?:partea )?dreapta\b", n + " " + d):
        ad["rhd"] = True
    return ad


def complete(ad: dict) -> bool:
    return bool(num(ad.get("km")) and num(ad.get("year")) and ad.get("fuel") and num(ad.get("hp")))


def comparable(ad: dict, c: dict) -> bool:
    """Aceeași versiune, combustibil, putere ±12%, motor ±10%, cutie și caroserie. Datele obligatorii lipsă = nu comparăm."""
    if not complete(ad) or not complete(c) or ad["fuel"] != fuel(c["fuel"]):
        return False
    hp, ch = num(ad["hp"]), num(c["hp"])
    if abs(ch - hp) > 0.12 * hp:
        return False
    cc, cch = num(ad.get("cc")), num(c.get("cc"))
    if cc and cch and abs(cch - cc) > 0.10 * cc:
        return False
    # o versiune sportivă nu intră la prețul uneia obișnuite; una obișnuită nu coboară prețul uneia sportive
    if (c.get("sport") or c.get("sport_desc") or "") != (ad.get("sport") or ""):
        return False
    # cutia automată și 4x4 costă mai mult: dacă anunțul nu spune că le are, nu îl ridicăm la prețul celor care le au
    if c.get("gear") == "automata" and ad.get("gear") != "automata" or ad.get("gear") == "automata" and c.get("gear") == "manuala" or c.get("awd") and not ad.get("awd"):
        return False
    if (ad.get("body") or "") != (c.get("body") or "") and ad.get("body") and c.get("body") or (ad.get("var") or "") != (c.get("var") or ""):
        return False
    return bool(ad.get("rhd")) == bool(c.get("rhd"))


def label(x: dict) -> str:
    f = lambda n: f"{n:,}".replace(",", ".")
    p = [str(x.get("year") or ""), x.get("sport") or "", FUEL_RO.get(fuel(x.get("fuel")), x.get("fuel") or ""), f"{num(x['cc'])} cmc" if num(x.get("cc")) else "",
         f"{num(x['hp'])} CP" if num(x.get("hp")) else "", x.get("gear") or "", "4x4" if x.get("awd") else "", f"{f(num(x['km']))} km" if num(x.get("km")) else ""]
    return " · ".join(v for v in p if v)
