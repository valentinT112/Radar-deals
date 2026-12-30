"""Ce spune descrierea anunțului: probleme care anulează alerta și avertismente de citit înainte să suni."""
from __future__ import annotations

import json
import re

from .models import norm_text

NEG = r"(?<!nu are )(?<!nu are nici )(?<!nu e )(?<!nu este )(?<!fara )(?<!fara niciun )(?<!nici un )(?<!niciun )(?<!zero )"
HARD = [(n, re.compile(NEG + rx)) for n, rx in [
    ("nu funcționează", r"\b(nu (?:mai )?(?:porneste|functioneaza|merge|se aprinde|da semne de viata)|(?:telefon|consola|placa|laptop|motor|aparat|produs)\w* (?:e |este )?defect\w*|se vinde (?:ca )?defect\w*|vand defect\w*)\b"),
    ("pentru piese", r"\b(pentru piese|ptr? piese|(?:pentru|de|ptr?) reparat sau (?:de )?piese|piese sau (?:de |pentru )?reparat|de piese|la piese|dezmembr\w*)\b"),
    ("blocat", r"\b((?:blocat|activ|legat|are|cu) (?:pe |in |de |cu |cont )?icloud|icloud (?:blocat|activ|lock)|cont google (?:blocat|activ)|blocat\w* (?:pe |in |la )?(?:o )?(?:retea\w*|cont|operator\w*)|are cod(?:ul)? de blocare)\b"),
    ("ecran spart", r"(?<!folia )(?<!folie )(?<!folia de )(?<!folie de )\b(?:display\w*|ecran\w*|sticla) (?:e |este |are )?(?:spart\w*|crapat\w*|fisurat\w*)\b|\bspart\w* (?:ecran|display|sticla)\w*\b"),
    ("nu e produsul întreg", r"\b(doar cuti[ae]|numai cuti[ae]|doar carcasa|cutie goala|vand doar (?:husa|carcasa|incarcator\w*))\b"),
    ("cerere sau închiriere", r"\b(cumpar (?:telefoane|console|laptop\w*|orice)|inchiriez|de inchiriat|ofer spre inchiriere)\b"),
    ("copie", r"\b(replica|copie (?:1|fidela|aaa)|first copy|calitate(?:a)? 1 1|1 1 android|1 1 (?:cu|perfect|ca)\b|1 1 cu originalul|(?:arata |e |este )?(?:1 1|identic\w*|exact) ca (?:cel|cea|un|o) original\w*)\b"),
    ("nu e original", r"\bnu (?:e|este|sunt) original\w*\b"),
    ("nu e o vânzare", r"\b(?:castiga|obtine) (?:un |o )?(?:\w+ ){0,3}gratuit\b|\bprogramul prin care\b"),
    ("ecran defect", r"\b(?:puncte?|pete?) de presiune\b|\b(?:ecran|display)\w* (?:ul )?defect\w*\b|\b(?:ecran|display)\w* (?:ul )?(?:e |este |are |prezinta )(?:un |o )?(?:defect\w*|pocnit\w*|spart\w*|dung[ai]|lini(?:e|i|a|ile)|pata|pete|ars\w*)\b|\b(?:dung[ai]|linii|linie) (?:verzi |verde |alb\w* |negre )?pe (?:ecran|display)\w*\b"),
    ("spate spart", r"\bspate spart\b|(?<!husa )(?<!husa de )(?<!folia )(?<!folia de )(?<!folie )(?<!folie de )(?<!capac )\b(?:spatele|capacul|sticla (?:din |de |pe |la )?spate|geamul (?:din |de |pe )?spate)(?: (?!nu\b|fara\b|nici\w*\b|husa\b|foli\w+\b)\w+){0,3}? (?:spart\w*|crapat\w*|fisurat\w*)\b|\b(?:spart|crapat|fisurat)\w* (?:putin )?(?:pe |la |in )?spate\w*\b"),
    ("fără semnal sau date", r"\bnu (?:imi |mai |ii )?(?:citeste|prinde|recunoaste|are) (?:datele|date mobile|cartela|sim\w*|semnal\w*|retea\w*)\b"),
    ("doar o parte din pachet", r"\b(?:se vinde|vand|vind) (?:doar|numai) (?:drona|aparatul fara|consola fara)\b"),
    ("ecran cu probleme", r"\b(?:doar|numai|singur\w* problem\w*|mai putin|in afara de) (?:ecran\w*|display\w*|sticla) (?:cum |asa |dupa |se |este |e |are )|\b(?:ecran|display)\w* (?:asa )?(?:cum|dupa cum) se vede\b|\bspatele(?: telefon\w*)? (?:este |e |arata )?(?:asa )?(?:cum|dupa cum) se vede\b"),
    ("baterii moarte", r"\b(?:bateri\w*|acumulator\w*)(?: \w+){0,4} nu (?:mai )?(?:tin|tine|incarca)\b"),
    ("cere bani în avans", r"\b(?:nu (?:trimit|expediez|livrez) (?:fara|decat cu) (?:avans|plata)|(?:doar|numai|trimit) (?:cu )?(?:plata )?(?:in )?avans|plata (?:doar |integral )?in avans|(?<!nu )cer avans|(?<!nu )se cere avans)\b"),
    ("vrea schimb", r"\b(prefer\w* schimb\w*|(?:doar|numai) (?:la )?schimb\b|nu vand,? (?:doar )?schimb\w*)"),
    ("iCloud neclar", r"\bicloud (?:de verificat|necunoscut|nu stiu)\b")]]
PHONE = re.compile(r"\b(?:(iphone) ?(1[1-9]|2\d)|(?:galaxy |samsung )(?:galaxy )?(s2\d))\b")
BATTERY = re.compile(r"bater\w*[^.%\n]{0,40}?\b(\d{2})\s?%|\b(\d{2})\s?%\s*(?:sanatate\w* )?bater", re.I)
SOFT = re.compile(NEG + r"\b(defect\w*|accident\w*|dauna|daune|stricat\w*|problem[ae]|spart\w*|crapat\w*|fisur\w*|lovit\w*|avariat\w*|rugina|zgariat\w*|ars\w*|dung[ai]|lipse\w+|necesita|are ceva|nu stiu (?:din )?ce|trebuie (?:\w+ )?(?:schimbat|reparat|inlocuit)\w*|"
                        r"nu (?:incarca|citeste|tine)|umflat\w*|fara (?:acte|factura|garantie|incarcator|baterie|itp)|rate|leasing|avans|schimb)\b")


def parse_detail(html: str) -> dict:
    """{desc, price} din JSON-LD Product; gol dacă pagina nu le are."""
    for m in re.finditer(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", html, re.S | re.I):
        try:
            d = json.loads(m.group(1), strict=False)
        except ValueError:
            continue
        for x in d if isinstance(d, list) else [d]:
            if isinstance(x, dict) and x.get("offers"):
                off = x["offers"][0] if isinstance(x["offers"], list) and x["offers"] else x["offers"]
                try:
                    price = float((off or {}).get("price") or 0) or None
                except (TypeError, ValueError, AttributeError):
                    price = None
                return {"desc": re.sub(r"<[^>]+>", " ", str(x.get("description") or "")), "price": price, "name": str(x.get("name") or ""),
                        "cur": str((off or {}).get("priceCurrency") or "RON").upper() if isinstance(off, dict) else "RON"}
    return {}


NEGATE = re.compile(r"\b(fara|nu (?:prezinta|are|exista|au|este|e|sunt)|nici un\w*|niciun\w*|zero)\b")
BUT = re.compile(r"\b(dar|doar|insa|singur\w*|decat|in afara|cu exceptia)\b")


def _phones(t):
    return {(m[1] or "samsung", m[2] or m[3]) for m in PHONE.finditer(t)}


PLUS_TVA = re.compile(r"(?:\+|\bplus)\s*tva\b|\bf[aă]r[aă] tva\b", re.I)
WORDS = re.compile(r"[a-z0-9]{3,}")


def same_text(a: str, b: str) -> bool:
    """Aceeași descriere, repostată cu mici schimbări."""
    x, y = set(WORDS.findall(norm_text(a))), set(WORDS.findall(norm_text(b)))
    return min(len(x), len(y)) >= 12 and len(x & y) / len(x | y) >= 0.7


GLASS = re.compile(r"\b(iphone|samsung|galaxy|ipad|tablet\w*|telefon|xiaomi|redmi|pixel|huawei|honor|oneplus|motorola|watch)\b")
ONE_ONE = re.compile(r"(?<![\d.,:/])1\s?[:/]\s?1(?![\d.,:/])")
COPY_NAME = re.compile(r"\b(iphone|samsung|airpods|watch|dyson|telefon)\b")
SAMSUNG = re.compile(r"\b[saz]\d{2}\b")
PHONE_STOP = [(n, re.compile(rx)) for n, rx in [
    ("blocat", r"(?<!nu e )(?<!nu este )(?<!fara )(?<!nu )\bblocat\b(?! ecran)"),
    ("nu suportă resetare", r"\bnu suporta (?:resetar\w*|update\w*|actualiz\w*)|\bla fiecare resetare\b"),
    ("ecran spart", r"(?<!folia )(?<!folie )\b(?:geam\w*|ecran\w*|display\w*) (?:e |este |putin |usor )?(?:crapat|spart|fisurat)\w*"),
    ("fără wifi", r"\b(?:in afara de|nu merge|nu functioneaza|fara) (?:wi ?fi|retea|semnal)\b"),
    ("pentru piese", r"\bpt?r?u? ?(?:pese|pise)\b|\bpentru (?:pese|pise)\b")]]
CRACK = re.compile(r"(?<!nu )\b(?:prezinta|are|cu) (?:o |mici |cateva )?(?:mica |mici )?(?:crapatur\w*|fisur\w*)\b")
FOREIGN = re.compile(r"(?:whats?\s?app?|viber|telegram|tel\w*)[^.\n]{0,40}(?:\+|\b00)(?!\s?40)\d{1,3}[\s.\d*-]{5,}", re.I)      # „scrie-mi pe WhatsApp +33…”: schema clasică de țeapă
EURO = re.compile(r"(\d[\d., ]*\d)\s*(?:€|eur\b|euro\b)", re.I)


def in_euro(text: str, price: float) -> bool:
    """„Preț 4800€” la un anunț pus cu 4.800 lei: vânzătorul a ales moneda greșită."""
    return bool(price) and any(abs(float(re.sub(r"\D", "", re.sub(r"[.,]\d\d?$", "", m[1].strip())) or 0) - price) < 1 for m in EURO.finditer(text or ""))


def reserved(title: str, desc: str) -> bool:
    """„REZERVATĂ” în titlu sau chiar la începutul descrierii; „nu rezerv” și „drepturi rezervate” nu contează."""
    rx = r"(?<!nu e )(?<!nu este )(?<!nu )\brezervat[a]?\b"
    return bool(re.search(rx, norm_text(title)) or re.match(r"(?:\W*\w+){0,2}\W*" + r"\brezervat[a]?\b", norm_text(desc or "")) and re.search(rx, norm_text(desc or "")[:60]))


def judge(desc: str, title: str = "", price: float = 0) -> tuple[str, list]:
    """(motiv de anulare sau "", avertismente scurte cu contextul lor)."""
    t = norm_text(desc)
    if re.match(r"(?:ofer (?:la |spre |pentru )?)?schimb\b", norm_text(title)):
        return "vrea schimb", []
    if in_euro(f"{title} . {desc}", price):
        return "preț în euro", []
    if reserved(title, desc):
        return "rezervat", []
    name = norm_text(title)
    if COPY_NAME.search(name) and ONE_ONE.search(f"{title} . {desc}"):
        return "copie", []
    if GLASS.search(name):
        for why, rx in PHONE_STOP:
            if rx.search(f"{name} . {t}"):
                return why, []
        mine, said = set(SAMSUNG.findall(name)), set(SAMSUNG.findall(t))
        if re.search(r"\bsamsung\b", name) and mine and said and not mine & said:
            return "alt model în descriere", []
    if GLASS.search(name) and CRACK.search(t):
        return "sticlă crăpată", []
    if FOREIGN.search(desc or ""):
        return "contact din străinătate", []
    for name, rx in HARD:
        if rx.search(t):
            return name, []
    mine, theirs = _phones(norm_text(title)), _phones(t[:130])
    # „S26 Ultra” în titlu, dar descrierea începe cu „vând S23 Ultra”; modelele cerute la schimb apar mai târziu sau alături de cel vândut
    if mine and theirs and not mine & theirs and not re.search(r"\bschimb", t[:130]):
        return "descrierea spune alt model", []
    warn = []
    b = BATTERY.search(desc or "")
    if b and int(b[1] or b[2]) < 80:
        warn.append(f"baterie {b[1] or b[2]}% (de schimbat)")
    return "", (warn + soft(desc))[:3]


def soft(desc: str) -> list:
    """Fragmentele de citit înainte să suni."""
    warn = []
    for part in re.split(r"[.!?;\n•*]+", desc or ""):          # pe propoziții, ca negația să nu treacă dincolo de ele
        p, last = norm_text(part), -99
        for m in SOFT.finditer(p):
            before = p[:m.start()]
            neg = [x.end() for x in NEGATE.finditer(before)]
            if neg and not m[0].startswith(("fara", "nu ")) and not BUT.search(before[neg[-1]:]):
                continue                                         # „nu prezintă urme de utilizare, zgârieturi sau alte defecte”
            if re.search(r"\b(nu|nici)$", before.strip()) and re.match(r"necesita|trebuie|are ceva", m[0]):
                continue
            if m.start() - last < 40:
                continue
            last = m.start()
            a, z = max(0, p.rfind(" ", 0, max(0, m.start() - 22)) + 1), p.find(" ", min(len(p), m.end() + 22))
            warn.append(p[a:z if z > 0 else len(p)].strip())
            if len(warn) >= 6:
                return warn
    return warn
