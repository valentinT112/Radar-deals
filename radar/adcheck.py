"""Ce spune descrierea anunțului: probleme care anulează alerta și avertismente de citit înainte să suni."""
from __future__ import annotations

import json
import re

from .models import norm_text

NEG = r"(?<!nu are )(?<!nu are nici )(?<!nu e )(?<!nu este )(?<!fara )(?<!fara niciun )(?<!nici un )(?<!niciun )(?<!zero )"
HARD = [(n, re.compile(NEG + "(?:" + rx + ")")) for n, rx in [      # negația păzește toate variantele, nu doar prima
   
    ("nu funcționează", r"\b(nu (?:mai )?(?:porneste|functioneaza|merge|se aprinde|da semne de viata)|(?:telefon|consola|placa|laptop|motor|aparat|produs)\w* (?:e |este )?defect\w*|se vinde (?:ca )?defect\w*|vand defect\w*|(?:a|au) incetat (?:sa|a) (?:mai )?(?:functione\w*|mearga|porneasca|incarce)|s a(?:u)? (?:ars|stricat|defectat)(?! (?:telecomanda|husa|folia)))\b"),
    ("pentru piese", r"\b(pentru piese|ptr? piese|(?:pentru|de|ptr?) reparat sau (?:de )?piese|piese sau (?:de |pentru )?reparat|de piese|la piese|dezmembr\w*)\b"),
    ("blocat", r"\b(plocat\w*|(?:blocat|activ|legat|are|cu) (?:pe |in |de |cu |cont )?icloud|icloud (?:blocat|activ|lock)|cont google (?:blocat|activ)|blocat\w* (?:pe |in |la )?(?:o )?(?:retea\w*|cont|operator\w*)|are cod(?:ul)? de blocare)\b"),
    ("ecran spart", r"(?<!folia )(?<!folie )(?<!folia de )(?<!folie de )\b(?:display\w*|ecran\w*|sticla) (?:e |este |are )?(?:spart\w*|crapat\w*|fisurat\w*)\b|\bspart\w* (?:ecran|display|sticla)\w*\b"),
    ("nu e produsul întreg", r"\b(doar cuti[ae]|numai cuti[ae]|doar carcasa|cutie goala|vand doar (?:husa|carcasa|incarcator\w*))\b"),
    ("cerere sau închiriere", r"\b(cumpar (?:telefoane|console|laptop\w*|orice)|inchiriez|de inchiriat|ofer spre inchiriere)\b"),
    ("copie", r"\b(replica|copie (?:1|fidela|aaa)|first copy|calitate(?:a)? 1 1|1 1 android|1 1 (?:cu|perfect|ca)\b|1 1 cu originalul|(?:arata |e |este )?(?:1 1|identic\w*|exact) ca (?:cel|cea|un|o) original\w*)\b"),
    ("nu e original", r"\bnu (?:e|este|sunt) original\w*\b"),
    ("nu e o vânzare", r"\b(?:castiga|obtine) (?:un |o )?(?:\w+ ){0,3}gratuit\b|\bprogramul prin care\b"),
    ("ecran defect", r"\b(?:puncte?|pete?) de presiune\b|\b(?:ecran|display)\w* (?:principal|interior|exterior|mare|mic|pliabil|din (?:interior|exterior))(?: (?!nu\b|fara\b|spate\w*|husa)\w+){0,2} (?:defect\w*|spart\w*|ars|mort|pocnit\w*)\b|\b(?:ecran|display)\w*(?: \w+){0,2} (?:s a facut|a ramas|e complet|este complet) negru\b|\b(?:ecran|display)\w* (?:ul )?defect\w*\b|\b(?:ecran|display)\w* (?:ul )?(?:e |este |are |prezinta )(?:un |o )?(?:defect\w*|pocnit\w*|spart\w*|dung[ai]|lini(?:e|i|a|ile)|pata|pete|ars\w*)\b|\b(?:dung[ai]|linii|linie) (?:verzi |verde |alb\w* |negre )?pe (?:ecran|display)\w*\b"),
    ("spate spart", r"\bspate spart\b|(?<!husa )(?<!husa de )(?<!folia )(?<!folia de )(?<!folie )(?<!folie de )(?<!capac )\b(?:spatele|capacul|sticla (?:din |de |pe |la )?spate|geamul (?:din |de |pe )?spate)(?: (?!nu\b|fara\b|nici\w*\b|husa\b|foli\w+\b)\w+){0,3}? (?:spart\w*|crapat\w*|fisurat\w*)\b|\b(?:spart|crapat|fisurat)\w* (?:putin )?(?:pe |la |in )?spate\w*\b"),
    ("fără semnal sau date", r"\bnu (?:imi |mai |ii )?(?:citeste|prinde|recunoaste|are) (?:datele|date mobile|cartela|sim\w*|semnal\w*|retea\w*)\b"),
    ("doar o parte din pachet", r"\b(?:se vinde|vand|vind) (?:doar|numai) (?:drona|aparatul fara|consola fara)\b"),
    ("ecran cu probleme", r"\b(?:doar|numai|singur\w* problem\w*|mai putin|in afara de) (?:ecran\w*|display\w*|sticla) (?:cum |asa |dupa |se |este |e |are )|\b(?:ecran|display)\w* (?:asa )?(?:cum|dupa cum) se vede\b|\bspatele(?: telefon\w*)? (?:este |e |arata )?(?:asa )?(?:cum|dupa cum) se vede\b"),
    ("baterii moarte", r"\b(?:bateri\w*|acumulator\w*)(?: \w+){0,4} nu (?:mai )?(?:tin|tine|incarca)\b"),
    ("cere bani în avans", r"\b(?:nu (?:trimit|expediez|livrez) (?:fara|decat cu) (?:avans|plata)|(?:doar|numai|trimit) (?:cu )?(?:plata )?(?:in )?avans|plata (?:doar |integral )?in avans|(?<!nu )cer avans|(?<!nu )se cere avans|(?:livr\w*|expedi\w*|trimit\w*|coletul\w*)(?: \w+){0,4} dupa (?:confirmarea |efectuarea |primirea |incasarea )?(?:plat\w*|ban\w*|transfer\w*)|dupa (?:confirmarea|efectuarea|primirea|incasarea) (?:plat\w*|ban\w*|transfer\w*))\b"),
    ("ocolire de blocare", r"\b(?:bay|by) ?pass?\w*\b|\bbaypas\w*\b|\bmdm\b|\bsupravegheat de (?:o )?organizati\w*\b|\bse reseteaza (?:singur|automat|la)\b"),
    ("fără rețea", r"\b(?:merge|functioneaza|folosit|folosi|bun)(?: \w+){0,2} (?:doar|numai) (?:prin|pe|cu|in|la) (?:wi ?fi|internet)\b|\bnu (?:are|prinde) retea\b|\bimei (?:blocat|blacklist)\b"),
    ("pixeli morți", r"\bpixel\w* (?:mort|morti|ars|arsi|defect)\w*\b"),
    ("ecran sau spate ciobit", r"\b(?:ecran|display|sticl|geam|spate|colt)\w*(?: \w+){0,4} ciobi\w*\b|\bciobi\w*(?: \w+){0,4} (?:ecran|display|sticl|geam|spate|colt)\w*\b"),
    ("spart față sau spate", r"\b(?:spart|crapat|fisurat|spartura|crapatur)\w*(?: \w+){0,2} (?:fata|spate\w*|ecran\w*|display\w*|sticla)\b|(?<!husa )(?<!husa de )(?<!folia )(?<!folia de )(?<!folie )(?<!folie de )(?<!capac )\b(?:fata|spate\w*)(?: si \w+)? (?:spart|crapat|fisurat)\w*\b"),
    ("fără Face ID", r"\b(?:face ?id|touch ?id|amprenta)\b(?: \w+){0,2} (?:nefunctional|nu (?:mai )?(?:merge|functioneaza)|defect|stricat|dezactivat|lipsa)\w*|\b(?:fara|nu (?:mai )?(?:merge|functioneaza|are)) (?:face ?id|touch ?id)\b"),
    ("ecran ars", r"\b(?:display|ecran)\w*(?: \w+){0,3} burn\w*|\bburn ?in\b(?! test)|\b(?:display|ecran)\w* nefunctional\w*"),
    ("fără imagine", r"\bnu (?:se vede|da|are|arata|mai da) (?:nicio )?imagine\w*\b|\bfara imagine\b|\bchip\w* grafic\b|\bcip\w* (?:ul )?grafic\b"),
    ("blocat cu parolă", r"\buitat (?:parola|contul|codul)\b|\bnu (?:mai )?stiu (?:parola|contul|codul)\b|\bcont(?:ul)? (?:de |pe )?icloud (?:vechi|strain|al altcuiva)\b"),
    ("e un joc, nu consola", r"\bphysical (?:cd|copy|disc)\b|\b(?:jocul|the game) (?:este|e|follows|is)\b|\bjoc (?:fizic|pe disc)\b"),
    ("doar o parte din produs", r"\b(?:se vinde|vand|vind|ofer|pretul (?:e|este) (?:pt|pentru)) (?:doar |numai )?(?:cadrul|landoul|scoica|carcasa|cutia|telecomanda|husa)\b(?! si)|\b(?:fara|nu include|nu are) (?:placa video|memorie ram|ram|procesor|sursa|hard|ssd)\b(?: si|,|\.| in pret)"),
    ("cititor de discuri defect", r"\b(?:cititor\w*|unitat\w* (?:de (?:disc|cd|dvd|blu)\w*|optic\w*)|laser\w*|blu ?ray\w*|dvd ?rom\w*)(?: (?!nu\b|fara\b|si\b|manet|controller|telecomand)\w+){0,3} (?:defect\w*|stricat\w*|ars\w*|blocat\w*)\b|\bnu (?:mai )?(?:citeste|citea|ia|trage|accepta|scoate) (?:\w+ )?(?:disc\w*|cd\w*|dvd\w*|jocurile pe disc)\b|\b(?:cititor\w*|unitat\w* (?:de disc|optic)\w*)(?: \w+){0,8} nu (?:mai )?(?:citeste|citea|merge|functioneaza)\b"),
    ("blocat în recovery", r"\b(?:recovery|dfu) ?mode\b|\b(?:ramas|blocat|intrat?|sta|este|e) (?:in |pe )?(?:recovery|dfu|boot ?loop)\b"),
    ("merge doar o cască", r"\b(?:functioneaza|merge|se aude|incarca|merg) (?:doar|numai) (?:intr o |o |una |in )?(?:singura )?(?:casca|ureche|parte)\w*\b|\b(?:o|una din|una dintre) (?:singura )?cas(?:ca|ti) nu (?:mai )?(?:merge|functioneaza|se aude|incarca)\b"),
    ("vrea schimb", r"\b(prefer\w* schimb\w*|(?:doar|numai) (?:la )?schimb\b|nu vand,? (?:doar )?schimb\w*)"),
    ("iCloud neclar", r"\bicloud (?:de verificat|necunoscut|nu stiu)\b")]]
PHONE = re.compile(r"\b(?:(iphone) ?(1[1-9]|2\d)|(?:galaxy |samsung )(?:galaxy )?(s2\d))\b")
BATTERY_WORD = re.compile(r"\b(?:bater\w*|sanatat\w* (?:a )?bater\w*|capacitat\w* (?:a )?bater\w*|battery(?: health)?)(?: \w+){0,4}? (\d{2,3})\b(?! ?(?:mah|ore|h|ah|wh|w|v|luni|ani|zile|lei|gb|cicl))|\b(\d{2,3}) ?(?:la suta |procent\w* )?(?:din |de )?(?:sanatat\w* |viata |capacitat\w* )?(?:a )?bater\w*\b")
BATTERY = re.compile(r"bater\w*[^.%\n]{0,40}?\b(\d{2})\s?%|\b(\d{2})\s?%\s*(?:sanatate\w* )?bater", re.I)
SOFT = re.compile(NEG + r"\b(stare (?:\w+ ){0,2}(?:rea|proasta|deplorabila)|eroare|erori|ciobi\w*|spartur\w*|(?:display|ecran|sticl|bater|spate)\w*(?: \w+){0,2} (?:schimbat|inlocuit|compatibil|neoriginal)\w*|schimbat\w* (?:display|ecran|sticl|bater)\w*|fara (?:lama|lant|telecomanda|obiectiv|cablu|teava|perie|suport)|nu mai (?:are|tine)|defect\w*|(?<!teren )(?<!terenuri )accident\w*|dauna|daune|stricat\w*|problem[ae]|spart(?:a|e|i|ur\w*)?|crapat\w*|fisur\w*|lovit\w*|avariat\w*|rugina|zgariat\w*|ars\w*|dung[ai]|lipse\w+|necesita|are ceva|nu stiu (?:din )?ce|trebuie (?:\w+ )?(?:schimbat|reparat|inlocuit)\w*|"
                        r"(?<!nu )(?<!nu mai )(?<!nu se )(?:se aude|se aud|aude|prezinta|face|scoate|are|cu) (?:un |o |niste |ceva |mic |usor )*(?:\w+ )?(?:zgomot|sunet|huruit|tiuit|fluierat|scartait|bubuit|vajait)\w*(?= (?:la|in|din|de la|cand|ciudat|suspect|metalic|anormal|deranjant)\w*\b)|"
                        r"(?<!nu )(?<!nu mai )(?:scartaie|trosneste|huruie|tiuie|rateaza)|"
                        r"nu (?:incarca|citeste|tine)|umflat\w*|fara (?:acte|factura|garantie|incarcator|baterie|itp|maneta|manete|controller\w*)|rate|leasing|avans|schimb)\b")


SPOT = re.compile(r'\\*"map\\*"\s*:\s*\{[^{}]*?\\*"lat(?:itude)?\\*"\s*:\s*(-?\d+(?:\.\d+)?)[^{}]*?\\*"lon(?:gitude)?\\*"\s*:\s*(-?\d+(?:\.\d+)?)')


def position(html: str):
    """Unde e anunțul: (latitudine, longitudine), din harta paginii OLX sau Autovit; None dacă nu scrie."""
    m = SPOT.search(html or "")
    return (float(m[1]), float(m[2])) if m else None


def parse_detail(html: str) -> dict:
    """{desc, price, pos} din JSON-LD Product și din hartă; gol dacă pagina nu le are."""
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
                return {"desc": re.sub(r"<[^>]+>", " ", str(x.get("description") or "")), "price": price, "name": str(x.get("name") or ""), **({"pos": pos} if (pos := position(html)) else {}),
                        "cur": str((off or {}).get("priceCurrency") or "RON").upper() if isinstance(off, dict) else "RON"}
    return {}


NEGATE = re.compile(r"\b(fara|nu (?:prezinta|are|exista|au|este|e|sunt)|nici un\w*|niciun\w*|zero)\b")
BUT = re.compile(r"\b(dar|doar|insa|singur\w*|decat|in afara|cu exceptia)\b")
AGAIN = re.compile(r"(?<!nu )\b(?:este|e|are|prezinta) (?:un |o |putin |usor |cam )?$")      # „fără defecte fizice, este crăpat în spate”: verbul spune din nou ceva


def _undone(between: str) -> bool:
    """Negația de dinainte nu mai ține: urmează „dar…” sau o afirmație nouă."""
    return bool(BUT.search(between) or AGAIN.search(between))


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
    ("nu suportă resetare", r"\bnu (?:suporta|accepta|permite|trebuie|se poate|i se poate|poate fi) (?:reset\w*|update\w*|actualiz\w*|restaur\w*)|\bla fiecare resetare\b"),
    ("ecran spart", r"(?<!folia )(?<!folie )\b(?:geam\w*|ecran\w*|display\w*) (?:e |este |putin |usor )?(?:crapat|spart|fisurat)\w*"),
    ("fără wifi", r"\b(?:in afara de|nu merge|nu functioneaza|fara) (?:wi ?fi|retea|semnal)\b"),
    ("pentru piese", r"\bpt?r?u? ?(?:pese|pise)\b|\bpentru (?:pese|pise)\b")]]
CRACK = re.compile(r"(?<!nu )\b(?:prezinta|are|cu) (?:o |mici |cateva )?(?:mica |mici )?(?:crapatur\w*|fisur\w*)\b|\b(?:fisur|crapatur)\w* (?:fina |mica |mici |fine )?(?:de )?(?:pe|in|la) (?:ecran|display|sticl|spate|geam)\w*")
FOIL = re.compile(r"\bfoli\w*(?: (?:de|din|pe|sticla|protectie|ecran|e|este|are|cu|putin|usor|doar|un|pic|o|a|fost|mica|mici))* (?:spart|crapat|fisurat|ciobit|zgariat|fisur|crapatur)\w*")      # „folia e spartă, ecranul e perfect”
SMALL = re.compile(r"\b(?:stop(?:ul|uri|urile)?|far(?:ul|uri|urile)?|claxon\w*|soneri\w*|semnaliz\w*|lumin\w* (?:de )?(?:spate|fata|frana|pozitie))(?: (?:de|pe|din))?(?: (?:spate|fata|stanga|dreapta|frana|ghidon)){0,2} "
                   r"(?:nu (?:se )?(?:mai )?(?:merge|functioneaza|se aprinde|aprind\w*)|(?:e|este|sunt) (?:arse?|defect\w*|spart\w*|stricat\w*))\b")      # „stopul spate nu merge”: se repară cu câțiva lei, trotineta merge


def whole(desc: str) -> str:
    """Descrierea normalizată, fără defectele mărunte care nu țin de produsul întreg."""
    return SMALL.sub(" ", FOIL.sub(" ", norm_text(desc)))

FOREIGN = re.compile(r"(?:whats?\s?app?|viber|telegram|tel\w*)[^.\n]{0,40}(?:\+|\b00)(?!\s?40)\d{1,3}[\s.\d*-]{5,}", re.I)      # „scrie-mi pe WhatsApp +33…”: schema clasică de țeapă
EURO = re.compile(r"(\d[\d., ]*\d)\s*(?:€|eur\b|euro\b)", re.I)


def in_euro(text: str, price: float) -> bool:
    """„Preț 4800€” la un anunț pus cu 4.800 lei: vânzătorul a ales moneda greșită."""
    return bool(price) and any(abs(float(re.sub(r"\D", "", re.sub(r"[.,]\d\d?$", "", m[1].strip())) or 0) - price) < 1 for m in EURO.finditer(text or ""))


SAID = re.compile(r"\bpret(?:ul)?\b(?: (?:fix|final|este|e|de|vanzare|anunt|cerut|negociabil)){0,3} (\d{1,3}(?: \d{3})+|\d{3,6}) ?(lei|ron|euro?|eur)\b(?! ?[1-7]\b)")


OLD_PRICE = re.compile(r"\b(?:platit\w*|dat|cumparat\w*|achizit\w*|noua?|initial\w*|magazin\w*|era|vechi\w*|de la|redus\w*|fata de|original\w*|costa\w*)\b(?: \w+){0,3} $")      # „am plătit prețul de 2.000 lei”


IN_TITLE = re.compile(r"(?<![\w.,/-])(\d{1,3}(?:[ .]\d{3})+|\d{3,6})(?:[.,]\d\d)?\s?(lei\b|ron\b|euro?\b(?!\s?-?[1-7]\b)|eur\b(?!\s?-?[1-7]\b)|€)", re.I)      # „2016 euro 6” e norma de poluare


def _lei(value: str, cur: str, rate: float) -> float:
    return int(re.sub(r"\D", "", value)) * (1 if cur.lower() in ("lei", "ron") else rate)


def told_price(desc: str, rate=5.2) -> list:
    """Prețurile spuse clar în descriere („Preț: 7.800 lei”), în lei. Un anunț pus cu 3.700 care scrie 7.800 în text e o momeală."""
    t = norm_text(re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", desc or "").replace("€", " euro "))
    return [_lei(m[1], m[2], rate) for m in SAID.finditer(t) if not OLD_PRICE.search(t[max(0, m.start() - 35):m.start()])]


def title_price(title: str, rate=5.2) -> list:
    """Prețurile scrise în titlu, în lei. „Redus de la 1.098” și „preț magazin 7.500” nu se numără."""
    return [_lei(m[1], m[2], rate) for m in IN_TITLE.finditer(title or "") if not OLD_PRICE.search(norm_text(title[:m.start()]) + " ") and not re.search(r"\b(?:avans|rata|rate|taxe|valoare|peste|garantie)\b(?: \w+){0,2} $", norm_text(title[:m.start()]) + " ")]


def other_price(title: str, desc: str, price: float, rate=5.2) -> str:
    """„în titlu” sau „în descriere” când acolo scrie un preț mult mai mare decât cel afișat; altfel gol."""
    return next((where for where, said in (("în titlu", title_price(title, rate)), ("în descriere", told_price(desc, rate))) if price and said and min(said) > 1.25 * price), "")


def reserved(title: str, desc: str) -> bool:
    """„REZERVATĂ” sau „S-A DAT” în titlu, ori „rezervat” chiar la începutul descrierii; „nu rezerv” și „drepturi rezervate” nu contează."""
    if re.search(r"\b(?:s a (?:dat|vandut)|(?<!de )vandut[a]?|nu mai (?:e|este) disponibil\w*|indisponibil\w*)\b", norm_text(title)):
        return True
    rx = r"(?<!nu e )(?<!nu este )(?<!nu )\brezervat[a]?\b"
    return bool(re.search(rx, norm_text(title)) or re.match(r"(?:\W*\w+){0,2}\W*" + r"\brezervat[a]?\b", norm_text(desc or "")) and re.search(rx, norm_text(desc or "")[:60]))


BATTERY_NOTE = "baterie"                     # avertismentul ăsta nu coboară clasa: schimbarea bateriei e deja în costuri (analyze.battery_cost)


def battery(text: str) -> int:
    """Sănătatea bateriei (50–100), scrisă cu sau fără procent; 0 dacă nu scrie."""
    for m in BATTERY_WORD.finditer(norm_text(text or "")):
        n = int(m[1] or m[2])
        if 50 <= n <= 100:
            return n
    return 0


DAMAGE = {"ecran spart", "ecran defect", "spate spart", "pixeli morți", "ecran sau spate ciobit", "spart față sau spate", "ecran cu probleme", "sticlă crăpată", "blocat"}


def _denied(desc: str, rx) -> bool:
    """„Fără sticlă crăpată sau spate spart”, „nu are ecranul ars”: defectul e pomenit doar ca să spună că nu există."""
    for part in re.split(r"[.!?;\n•*]+", desc or ""):
        p = norm_text(part)
        for m in rx.finditer(p):
            neg = [x.end() for x in NEGATE.finditer(p[:m.start()])]
            if not neg or m.start() - neg[-1] > 60 or _undone(p[neg[-1]:m.start()]):
                return False
    return True                                              # negat peste tot, sau „găsit” doar peste granița dintre două propoziții


SPARE = re.compile(r"\b(?:bonus\w*|cadou|la pachet|motorul vechi|bateria veche|ecranul vechi|display ?ul vechi)\b")


def _only_the_gift(desc: str, rx) -> bool:
    """„Bonus: motorul vechi, bun pentru piese”: se vinde o trotinetă întreagă, iar piesele sunt pe lângă."""
    hits = [p for part in re.split(r"[.!?;\n•*]+", desc or "") if rx.search(p := norm_text(part))]
    return bool(hits) and all(SPARE.search(p) for p in hits)


# Transportul plătit înainte sau câțiva lei ca să nu se întoarcă pachetul sunt ceva obișnuit; toți banii sau un avans mare, nu.
MONEY_FIRST = "cere bani înainte"
ASKS = re.compile(r"\bavans\b|\bbanii? inainte\b|\bplata (?:integrala |intreaga )?(?:inainte|anticipata)\b")
NO_ASK = re.compile(r"(?<!trimit )(?<!expediez )(?<!livrez )\bfara (?:niciun |nici un )?avans\b|\bnu (?:se )?(?:cer|cere|solicit|iau|vreau)\w*(?: \w+)? avans\b|\bavans(?:ul)? (?:de la |incepand de la )?0\b|\b0 avans\b|\bavans automat\b|"
                    r"\b(?:rate|rata|leasing|credit|tbi|rezerv\w*|foto\w*|focaliz\w*|buy back|persoane (?:fizice|juridice))\b")
ROAD_ONLY = re.compile(r"\b(?:transport\w*|curier\w*|livrar\w*|expedier\w*|ramburs)(?: (?:se )?(?:achita|plateste|face|platit))?(?: \w+)? in avans\b|"
                       r"\bavans(?:ul)? (?:doar |numai |care sa acopere |pentru |de |pt |ptr )*(?:banii |costul |costurile |contravaloarea |plata |taxa )?(?:de |pentru )?(?:transport|curier|livrar|expedier|retur)\w*|\b(?:mic|simbolic) avans\b|\bavans (?:mic|simbolic|minim)\b")
ADVANCE_SUM = re.compile(r"\bavans(?:ul)?(?: minim)?(?: de)? (\d{1,4})\b|\b(\d{1,4}) (?:de )?(?:lei|ron) avans\b")
IN_PERSON = re.compile(r"\b(?:preda(?:re|u)?|ridicare|se ridica|intalni\w*|intaln\w*|vizion\w*|proba|personal|sediu\w*|magazin\w*|showroom|in (?:toata )?tara)\b")
COMPANY = re.compile(r"\b(?:factur\w*|bon fiscal|firm[aei]\w*|societat\w*|amanet\w*)\b")


def advance(desc: str) -> tuple[int, str]:
    """(0 nu cere · 1 doar transportul sau cel mult 60 de lei · 2 bani înainte, dar se poate lua și personal · 3 bani înainte și nicio altă cale; fraza)."""
    best = (0, "")
    for part in re.split(r"[.!?;\n•*]+", desc or ""):
        t = norm_text(part)
        if not ASKS.search(t) or NO_ASK.search(t):
            continue
        s = ADVANCE_SUM.search(t)
        level = 1 if ROAD_ONLY.search(t) or s and int(s[1] or s[2]) <= 60 else 2
        if level > best[0]:
            best = (level, " ".join(part.split()).strip(" -–,:")[:110])
    if best[0] == 2:
        t = norm_text(desc)
        here = IN_PERSON.search(t)
        return (1 if here and COMPANY.search(t) else 2 if here else 3), best[1]      # o firmă cu magazin și factură nu e omul care dispare cu avansul
    return best


def judge(desc: str, title: str = "", price: float = 0) -> tuple[str, list]:
    """(motiv de anulare sau "", avertismente scurte cu contextul lor)."""
    t = whole(desc)
    if re.match(r"(?:ofer (?:la |spre |pentru )?)?schimb\b", norm_text(title)):
        return "vrea schimb", []
    if in_euro(f"{title} . {desc}", price):
        return "preț în euro", []
    if reserved(title, desc):
        return "rezervat", []
    if where := other_price(title, desc, price):
        return where + " scrie alt preț", []
    name = norm_text(title)
    if COPY_NAME.search(name) and ONE_ONE.search(f"{title} . {desc}"):
        return "copie", []
    if GLASS.search(name):
        for why, rx in PHONE_STOP:
            if rx.search(name) or rx.search(t) and not (why in DAMAGE and _denied(desc, rx)):
                return why, []
        mine, said = set(SAMSUNG.findall(name)), set(SAMSUNG.findall(t))
        if re.search(r"\bsamsung\b", name) and mine and said and not mine & said:
            return "alt model în descriere", []
    if GLASS.search(name) and CRACK.search(t) and not _denied(desc, CRACK):
        return "sticlă crăpată", []
    if FOREIGN.search(desc or ""):
        return "contact din străinătate", []
    for name, rx in HARD:
        if rx.search(t) and not (name in DAMAGE and _denied(desc, rx)) and not (name == "pentru piese" and _only_the_gift(desc, rx)):
            return name, []
    mine, theirs = _phones(norm_text(title)), _phones(t[:130])
    # „S26 Ultra” în titlu, dar descrierea începe cu „vând S23 Ultra”; modelele cerute la schimb apar mai târziu sau alături de cel vândut
    if mine and theirs and not mine & theirs and not re.search(r"\bschimb", t[:130]):
        return "descrierea spune alt model", []
    level, said = advance(desc)
    if level == 3:
        return "cere bani în avans", []
    b = battery(desc)
    worn = [f"aparatul a tras deja {n:,} de cadre: obturator uzat".replace(",", ".")] if (n := frames(desc)) >= 100_000 else []
    told = soft(desc)[:3]
    small = [m[0] for m in SMALL.finditer(norm_text(desc))][:1]
    if small and any(len(set(small[0].split()) & set(x.split())) >= 3 for x in told):       # spus deja, cu mai mult context
        small = []
    return "", ([f"{BATTERY_NOTE} {b}% (de schimbat)"] if 0 < b < 80 else []) + ([f"{MONEY_FIRST}: {said}"] if level == 2 else []) + worn + small + told


NO_SHIP = re.compile(r"\bnu (?:mai |se )?(?:trimit\w*|expedi\w*|livr\w*|fac (?:livrari|livrare|trimiteri))(?! (?:cu (?:plata|bani|avans)|poze|alte (?:poze|detalii)|mesaj|altfel|prin olx|numar))(?!(?: \w+){0,3} (?:fara|decat)\b(?! (?:cu )?(?:predare|ridicare|personal)))|"
                     r"\bnu (?:se )?(?:accept\w*|ofer\w*|asigur\w*|folosesc|lucrez cu) (?:si )?(?:livrar\w*|curier\w*|expedier\w*)|\bfara (?:curier\w*|livrare|expediere)\b|\bnu (?:prin |cu |pun (?:la |pe )?)?curier\w*|"
                     r"\b(?:doar|numai|exclusiv) (?:cu |prin )?(?:predare|ridicare|preluare|livrare) (?:personal\w*|in persoana)|\b(?:doar|numai|exclusiv) (?:f2f|fata in fata|personal)\b|\b(?:predare|ridicare|preluare) (?:personal\w* )?(?:doar|numai) (?:in|din|de la)\b|"
                     r"\bse ridica (?:doar|numai) (?:personal|din|de la)\b|\bvalabil (?:doar|numai) in (?:orasul )?\w+")
HAND = re.compile(r"(?<!prefer )(?<!prefera )(?<!preferabil )\b(?:predar\w*|ridicar\w*|preluar\w*) (?:se face )?(?:personal\w*|in persoana)\b|\bse (?:preda|ridica) (?:personal|din|de la)\b|(?<!de )\bridicare (?:din|de la|de pe)\b(?! \d)")
SHIPS = re.compile(r"\bcurier\w*|\blivr(?:ez|am|area|are)\b|\btrimit\w*|\bexpedi\w*|\beasybox\w*|\bsameday\b|\bfan\b|\bcargus\b|\bdpd\b|\bcolet\w*|\bramburs\b|\bposta\b|\btransport(?:ul)? (?:gratuit|inclus|suplimentar|separat|la cumparator)\b")


def handover(desc: str) -> str:
    """Cum ajunge produsul la tine: „personal” (vânzătorul nu trimite), „curier” (spune că trimite) sau "" (nu spune)."""
    t = norm_text(desc or "")
    left = NO_SHIP.sub(" ", t)
    if re.search(r"\b(?:la nevoie|daca e nevoie|eventual) (?:se poate |pot )?(?:trimit|expedi|livr)\w*", t):
        return "curier"
    if NO_SHIP.search(t):
        return "personal"
    return "curier" if SHIPS.search(left) else "personal" if HAND.search(left) else ""


SHUTTER = re.compile(r"\b(\d{2,3}) ?(\d{3}) (?:de )?(?:cadre|declansari|actionari|actuari)\b")


def frames(desc: str) -> int:
    """Câte cadre a tras aparatul foto, dacă scrie; peste 100.000, obturatorul se apropie de capătul vieții."""
    return max((int(a + b) for a, b in SHUTTER.findall(norm_text(desc or ""))), default=0)


INSTALMENTS = re.compile(r"\b(?:posibil\w*|se poate|achizition\w*|cumpar\w*|finantare|credit|unicredit|tbi|klarna|buletin\w*|rate (?:fixe|egale|lunare|fara|prin)|(?:si |sau )?(?:in|prin) rate)\b")
OWED = re.compile(r"\brate(?:le)? (?:ramase|neplatite|restante|de plata|de achitat)|\b(?:preiau|preluare|mai are|mai sunt)\b.{0,20}\brate\b")


def soft(desc: str, rx=None) -> list:
    """Fragmentele de citit înainte să suni. rx: alte formulări decât cele obișnuite (vehiculele le au pe ale lor)."""
    warn = []
    for part in re.split(r"[.!?;\n•*]+", desc or ""):          # pe propoziții, ca negația să nu treacă dincolo de ele
        p, last = norm_text(part), -99
        for m in (rx or SOFT).finditer(p):
            before = p[:m.start()]
            neg = [x.end() for x in NEGATE.finditer(before)]
            if neg and not m[0].startswith(("fara", "nu ")) and not _undone(before[neg[-1]:]):
                continue                                         # „nu prezintă urme de utilizare, zgârieturi sau alte defecte”
            if re.search(r"\b(nu|nici)$", before.strip()) and re.match(r"necesita|trebuie|are ceva", m[0]):
                continue
            if m[0].startswith("problem") and re.search(r"\bnu (?:am|ai|aveti|avem)(?: avut)?(?: nici ?o| alte)?$", before.strip()):
                continue                                         # „cauciucuri pline, nu aveți probleme cu pana”
            if m.start() - last < 40:
                continue
            if m[0] == "rate" and not OWED.search(p) and INSTALMENTS.search(p[max(0, m.start() - 60):m.end() + 40]):
                continue                                         # „posibilitate de achiziționare în rate”: reclama magazinului, nu o datorie
            last = m.start()
            a, z = max(0, p.rfind(" ", 0, max(0, m.start() - 22)) + 1), p.find(" ", min(len(p), m.end() + 22))
            warn.append(p[a:z if z > 0 else len(p)].strip())
            if len(warn) >= 6:
                return warn
    return warn
