"""Mașini: ce le face comparabile. Două mașini cu același nume pot valora de două ori mai mult una decât alta
(Octavia RS și Octavia 1.6 TDI), așa că versiunea, motorul, puterea și cutia trebuie să fie aceleași."""
from __future__ import annotations

import math
import re
import time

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
AUTO = re.compile(r"\b(dsg ?[67]?|automat\w*|autimatic|aut|at|[sxg] ?tronic|[79] ?g ?tronic|tiptronic|edc|powershift|cvt|e ?cvt|steptronic|multitronic|geartronic|easytronic|lineartronic|speedshift|[678]?dct|eat ?[68]|pdk|dkg|tct|etg ?[56]?)\b")
MANUAL = re.compile(r"\b(manual\w*|[56] (?:trepte|viteze)|bvm ?[56])\b")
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


def real_km(km, year, now_year=None):
    """„230 km” la o mașină din 2021 înseamnă 230.000. Alte valori sub 3.000 km la o mașină de peste trei ani nu sunt de crezut: None."""
    km, year = num(km), num(year)
    if km is None or not year or (now_year or time.gmtime().tm_year) - year < 3 or km >= 3000:
        return km
    return km * 1000 if 5 <= km <= 400 else None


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
            "body": BODY.get(p.get("car_body"), ""), "year": str(p.get("year") or ""), "km": real_km(p["rulaj_pana"], p.get("year")), "rhd": p.get("steering_wheel") == "rhd", "car": True,
            "mk": _family((a.get("category") or {}).get("id"), p.get("model"))}


def gear(text: str) -> str:
    """Cutia scrisă în titlu sau în versiune: „520d Aut.”, „1.5 BlueHDi EAT8”, „T6 Geartronic”. Lista Autovit nu o dă separat."""
    t = norm_text(text)
    return "automata" if AUTO.search(t) else "manuala" if MANUAL.search(t) else ""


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
        ad["gear"] = gear(n)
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


# Cât se schimbă prețul cu un an, cu 100.000 km și cu puterea, pe vârste. Măsurat la 1.01.2027 pe 34.583 de mașini, doar între mașini cu același model și combustibil.
SLOPES = ((2006, 0.05, 0.12, 0.60), (2010, 0.095, 0.09, 0.50), (2014, 0.09, 0.11, 0.42), (2018, 0.084, 0.16, 0.45), (2021, 0.062, 0.19, 0.41), (9999, 0.068, 0.23, 0.43))


def bring(ad: dict, c: dict) -> tuple:
    """Prețul mașinii c adus la anul, kilometrii și puterea lui ad, și cât de apropiate sunt (0–1)."""
    year, km, hp = num(ad["year"]), num(ad["km"]), num(ad["hp"])
    _, per_year, per_km, per_hp = next(x for x in SLOPES if year <= x[0])
    dy, dk, dh = year - num(c["year"]), (km - num(c["km"])) / 100000, math.log(hp / num(c["hp"]))
    return c["price"] * math.exp(per_year * dy - per_km * dk + per_hp * dh), math.exp(-abs(dy) / 1.5 - abs(dk) / 0.7 - abs(dh) / 0.1)


# modelele care se vând și ca dubă, și ca microbuz, sub același nume
VANS = re.compile(r"/(?:vito|transporter|trafic|vivaro|transit|sprinter|crafter|master|movano|boxer|jumper|ducato|daily|caddy|berlingo|partner|kangoo|doblo|combo|citan|expert|jumpy|scudo|proace|talento|dokker|nv200|nv300|rifter)\b")
GOODS = re.compile(r"\b(?:mixt\w*|dub[ai]|furgon\w*|kasten|cargo|autoutilitar\w*|n1|[23] locuri(?! (?:in |pe )?(?:fata|spate|rand))|izoterm\w*|frigorific\w*|platforma|prelata|bena|doka|van)\b")
PEOPLE = re.compile(r"\b(?:[78] ?\+ ?1|[7-9] (?:locuri|persoane|pers)|tourer|kombi|combi|shuttle|microbuz|minibus|caravelle|multivan|tourneo|m1)\b")
TRIMS = re.compile(r"\b(?:life|family|laureate|ambiance|stepway|trendline|comfortline|highline)\b")
SHAPE = re.compile(r"\bl[1-4] ?h[1-3]\b")


def cabin(mk: str, title: str, says: str = ""):
    """„marfă”, „pasageri” sau "" când nu scrie; None la modelele care nu se vând și ca dubă. says: descrierea, dacă a fost citită."""
    if not VANS.search(mk or ""):
        return None
    name, t = norm_text(title), norm_text(f"{title} . {says}")
    if GOODS.search(t):
        return "marfă"
    return "pasageri" if PEOPLE.search(re.sub(r"(?<=\d) (?=1\b)", "+", f"{name} {t}")) or TRIMS.search(name) else "marfă" if SHAPE.search(name) else ""


def same_cabin(kind: str, mk: str, comps: list) -> list:
    """Un Vito Tourer se cere cu 30–50% mai mult decât un Vito dubă, iar câmpurile anunțului nu spun care e. Microbuzul se compară cu microbuze; duba, cu dube și cu jumătatea mai ieftină
    a celor la care nu scrie; iar când nu scrie la el, cu jumătatea mai ieftină din toate. Măsurat la 1.01.2027: din 460 de dube și microbuze, 59 păreau oferte, de două ori mai des decât celelalte mașini."""
    kinds = [(c, cabin(mk, c["title"])) for c in comps]
    if kind == "pasageri":
        return [c for c, k in kinds if k != "marfă"]
    sure = [c["url"] for c, k in kinds if k == "marfă"] if kind else []
    rest = sorted((c for c, k in kinds if not kind or k == ""), key=lambda c: c["price"])
    keep = {*sure, *(c["url"] for c in rest[:max(4 - len(sure), (len(rest) + 1) // 2)])}
    return [c for c in comps if c["url"] in keep]


def same_car(a: dict, b: dict) -> bool:
    """Același an și rulaj (le-a verificat cine întreabă), pe cele două site-uri, la aproape același preț. Din 1.705 astfel de perechi la kilometraj rotund (1.01.2027),
    1.673 au și aceeași putere: vânzătorul pune anunțul și pe OLX, și pe Autovit. Altfel mașina se compară cu ea însăși."""
    return ("autovit." in a["url"]) != ("autovit." in b["url"]) and abs(a["price"] - b["price"]) <= 0.03 * max(a["price"], b["price"])


def market(ad: dict, pool, top=20, near=0.15) -> list:
    """Cele mai apropiate mașini de aceeași versiune (motor, putere, cutie, tracțiune), cu prețul adus la anul și kilometrii ei.
    Cel mult doi ani mai vechi și niciuna mai nouă, care poate fi altă generație. Măsurat la 1.01.2027 pe 38.627 de mașini: eroarea medie 11%
    (fără aducere 14%); din cele proaspete cu 30% sub preț au dispărut în cinci zile 11 din 57, iar din cele la prețul pieței 12 din 245."""
    if not complete(ad):
        return []
    year, km, out, had, urls = num(ad["year"]), num(ad["km"]), [], {}, {ad["url"]}
    for c in pool:
        cy, ck = num(c.get("year")), num(c.get("km"))
        if not cy or not ck or not 0 <= year - cy <= 2 or c["url"] in urls or c.get("fuel") != ad["fuel"] and fuel(c.get("fuel")) != ad["fuel"]:
            continue
        if cy == year and ck == km and (ck % 1000 or same_car(ad, c)):
            continue                                        # aceiași kilometri la unitate: aceeași mașină, pusă și pe celălalt site
        if any(round(c["price"], -2) == round(x["price"], -2) or same_car(x, c) for x in had.get((cy, ck), ())) or not comparable(ad, c):
            continue
        price, close = bring(ad, c)
        if close < near:
            continue
        had.setdefault((cy, ck), []).append(c)
        urls.add(c["url"])
        out.append((close, {"url": c["url"], "title": c["title"], "price": round(price), "asked": c["price"], "match": 0.85, "year": str(cy), "car": label(c)}))
    out.sort(key=lambda x: -x[0])
    best, kind = [c for _, c in out[:top]], cabin(ad.get("mk"), ad["title"], ad.get("says") or "")
    return best if kind is None else same_cabin(kind, ad["mk"], best)
