"""Ce spune descrierea anunțului: probleme care anulează alerta și avertismente de citit înainte să suni."""
from __future__ import annotations

import json
import re

from .models import norm_text

NEG = r"(?<!nu are )(?<!nu are nici )(?<!nu e )(?<!nu este )(?<!fara )(?<!fara niciun )(?<!nici un )(?<!niciun )(?<!zero )"
HARD = [(n, re.compile(NEG + rx)) for n, rx in [
    ("nu funcționează", r"\b(nu (?:mai )?(?:porneste|functioneaza|merge|se aprinde|da semne de viata)|(?:telefon|consola|placa|laptop|motor|aparat|produs)\w* (?:e |este )?defect\w*|se vinde (?:ca )?defect\w*|vand defect\w*)\b"),
    ("pentru piese", r"\b(pentru piese|ptr piese|de piese|la piese|dezmembr\w*)\b"),
    ("blocat", r"\b((?:blocat|activ|legat|are|cu) (?:pe |in |de |cu |cont )?icloud|icloud (?:blocat|activ|lock)|cont google (?:blocat|activ)|blocat (?:pe )?(?:retea|cont|operator)|are cod(?:ul)? de blocare)\b"),
    ("ecran spart", r"\b(?:display\w*|ecran\w*|sticla) (?:e |este |are )?(?:spart\w*|crapat\w*|fisurat\w*)\b"),
    ("nu e produsul întreg", r"\b(doar cuti[ae]|numai cuti[ae]|doar carcasa|cutie goala|vand doar (?:husa|carcasa|incarcator\w*))\b"),
    ("cerere sau închiriere", r"\b(cumpar (?:telefoane|console|laptop\w*|orice)|inchiriez|de inchiriat|ofer spre inchiriere)\b"),
    ("copie", r"\b(replica|copie (?:1|fidela|aaa)|first copy|1 1 cu originalul|(?:arata |e |este )?(?:1 1|identic\w*|exact) ca (?:cel|cea|un|o) original\w*)\b"),
    ("doar o parte din pachet", r"\b(?:se vinde|vand|vind) (?:doar|numai) (?:drona|aparatul fara|consola fara)\b"),
    ("iCloud neclar", r"\bicloud (?:de verificat|necunoscut|nu stiu)\b")]]
PHONE = re.compile(r"\b(?:(iphone) ?(1[1-9]|2\d)|(?:galaxy |samsung )(?:galaxy )?(s2\d))\b")
BATTERY = re.compile(r"bater\w*[^.%\n]{0,40}?\b(\d{2})\s?%|\b(\d{2})\s?%\s*(?:sanatate\w* )?bater", re.I)
SOFT = re.compile(NEG + r"\b(defect\w*|problem[ae]|spart\w*|crapat\w*|fisur\w*|lovit\w*|avariat\w*|rugina|zgariat\w*|ars\w*|dung[ai]|lipse\w+|necesita|trebuie (?:schimbat|reparat|inlocuit)\w*|"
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
                return {"desc": re.sub(r"<[^>]+>", " ", str(x.get("description") or "")), "price": price,
                        "cur": str((off or {}).get("priceCurrency") or "RON").upper() if isinstance(off, dict) else "RON"}
    return {}


def _phones(t):
    return {(m[1] or "samsung", m[2] or m[3]) for m in PHONE.finditer(t)}


def judge(desc: str, title: str = "") -> tuple[str, list]:
    """(motiv de anulare sau "", avertismente scurte cu contextul lor)."""
    t = norm_text(desc)
    for name, rx in HARD:
        if rx.search(t):
            return name, []
    mine, theirs = _phones(norm_text(title)), _phones(t[:130])
    # „S26 Ultra” în titlu, dar descrierea începe cu „vând S23 Ultra”; modelele cerute la schimb apar mai târziu sau alături de cel vândut
    if mine and theirs and not mine & theirs and not re.search(r"\bschimb", t[:130]):
        return "descrierea spune alt model", []
    warn, last = [], -99
    b = BATTERY.search(desc or "")
    if b and int(b[1] or b[2]) < 80:
        warn.append(f"baterie {b[1] or b[2]}% (de schimbat)")
    for m in SOFT.finditer(t):
        if m.start() - last < 40:
            continue
        last = m.start()
        a, b = max(0, t.rfind(" ", 0, max(0, m.start() - 22)) + 1), t.find(" ", min(len(t), m.end() + 22))
        warn.append(t[a:b if b > 0 else len(t)].strip())
        if len(warn) >= 3:
            break
    return "", warn
