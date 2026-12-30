"""Identificarea produsului din titlu: marcă, model, stare, accesorii, riscuri.

Determinist (reguli + dicționare). Un LLM poate completa clasificarea, dar nu stabilește prețuri.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .laptop import FAMILY, MAKERS
from .models import norm_text

BRANDS = """apple iphone ipad macbook samsung galaxy xiaomi redmi huawei honor google pixel oneplus oppo motorola nokia sony
playstation ps5 ps4 xbox nintendo switch steam deck lenovo dell hp asus acer msi razer lg philips panasonic canon nikon
fujifilm gopro dji garmin bose jbl marshall sennheiser bosch makita dewalt milwaukee hilti metabo festool einhell ryobi
stihl husqvarna karcher worx black decker parkside knipex wera dyson roborock irobot delonghi nespresso krups tefal
thermomix lego trek specialized cube giant scott cannondale merida canyon santa cruz orbea ktm husqvarna yamaha honda
suzuki kawasaki polaris can am cfmoto segway linhai tgb bmw audi mercedes volkswagen vw skoda dacia renault ford opel
toyota hyundai kia peugeot citroen volvo mazda nissan seat porsche tesla rolex omega tissot seiko casio cybex stokke
bugaboo maxi cosi britax chicco ikea weber traeger nvidia rtx amd ryzen intel
dreame ecovacs rowenta cecotec eufy ninebot kukirin aovo aovopro dualtron aprilia piaggio vespa malaguti kymco sym triumph
ducati benelli keeway""".split()
MULTI = {"e twow": "e-twow", "sur ron": "sur-ron", "black decker": "black+decker", "can am": "can-am", "maxi cosi": "maxi-cosi", "santa cruz": "santa cruz",
         "steam deck": "steam deck"}

CONDITION = [  # ordinea contează: prima potrivire câștigă
    ("defect", r"\b(defect\w*|nu (porneste|functioneaza)|pentru piese|piese|dezmembr\w*|blocat\w*|icloud|spart\w*|ars\w*)\b"),
    ("resigilat", r"\b(resigilat\w*|reconditionat\w*|refurbished|renewed|open box|desigilat\w*|reambalat\w*)\b"),
    ("ca_nou", r"\b(ca nou(a)?|impecabil\w*|stare perfecta|fara urme)\b"),
    ("nou", r"\b(nou(a|t)?|sigilat\w*|nedesfacut\w*|in tipla|cu eticheta)\b"),
    ("folosit", r"\b(folosit\w*|second|utilizat\w*|uzat\w*)\b"),
]
RISKS = {
    "piese/defect": r"\b(defect\w*|pentru piese|piese|nu porneste|nu functioneaza|dezmembr\w*)\b",
    "blocat/cont": r"\b(blocat\w*|icloud|mdm|bypass|by pass|remote management|rezidual\w*|cont google|frp|codat)\b",
    "posibil fals": r"\b(replica|copie|aaa|fake|imitatie|first copy|1:1)\b",
    "schimb": r"\b(schimb|variante|sau schimb)\b",
    "fără acte": r"\b(fara acte|fara factura si cutie|neinmatriculabil|fara cvi)\b",
    "închiriere/serviciu": r"\b(inchiriez|inchiriere|reparatii|service|cumpar)\b",
}
HIGH_RISK = {"posibil fals", "blocat/cont", "închiriere/serviciu"}
ACCESSORIES = {"cutie": r"\b(cutie|ambalaj)\b", "factură": r"\bfactur\w*\b", "garanție": r"\bgarant\w*\b",
               "încărcător": r"\b(incarcator|incarcatoare)\b", "acumulator": r"\b(acumulator\w*|baterii?)\b"}
MISSING = r"\bfara (incarcator|acumulator\w*|baterie|cutie|telecomanda|cablu)\b"
MODEL_RE = re.compile(r"\b(?=[a-z0-9-]*\d)(?=[a-z0-9-]*[a-z])[a-z0-9]+(?:-[a-z0-9]+)*\b|\b\d{2,5}\b")
# variante care schimbă produsul (Pro ≠ Pro Max ≠ standard; OLED ≠ Lite; Digital ≠ Disc)
PHONES = {"apple", "samsung", "xiaomi", "google", "oneplus", "huawei", "honor", "motorola", "oppo", "realme", "nothing"}
BOSCH_FAMILY = {"gsr", "gsb", "gbh", "gws", "gst", "gks", "gop", "gdx", "gdr", "gex", "gas", "gcm", "gho", "gof"}
MULTI_MODEL = (re.compile(r"\b(1[1-7]|[6-9])\b(?!\s*(?:gb|tb|ani|luni|zile|ore|mp|w|cm|buc|inch|ram))"), re.compile(r"\bv(\d{1,2})\b"), re.compile(r"\bs(2\d)\b"))
VARIANTS = {"pro", "max", "plus", "mini", "ultra", "lite", "se", "air", "fe", "neo", "turbo", "xl", "oled", "slim",
            "digital", "disc", "portal", "fold", "flip", "nano", "classic", "premium", "compact", "brushless"}
# accesorii/piese: un anunț cu ele ca produs principal nu e comparabil cu produsul întreg
ACC_WORDS = {"powercase", "husa", "huse", "folie", "folii", "carcasa", "incarcator", "incarcatoare", "cablu", "adaptor", "controller",
             "controllere", "maneta", "manete", "joystick", "telecomanda", "cauciucuri", "anvelope", "jante", "curea",
             "bratara", "dock", "stand", "suport", "geanta", "rucsac", "toc", "capac", "filtru", "filtre", "perie",
             "lant", "sina", "acumulator", "acumulatori", "baterie", "baterii", "display", "ecran", "tastatura",
             "piese", "piesa", "husă", "statie", "andocare", "obiectiv", "trepied", "blitz", "lama", "lame", "cartus", "cartuse", "elice", "grip", "perii", "elicii", "stylus", "keyboard", "saci", "furtun", "furtunuri", "capete", "curele", "bratari", "butoane", "tank", "toba", "jocuri", "joc", "manual", "valiza", "bol"}
CONJ = {"cu", "si", "plus", "impreuna", "inclusiv", "include", "contine", "x"}
# accesorii scrise ca expresie, oriunde în titlu (dacă nu sunt „cu/și/plus …”)
ACC_PHRASE = re.compile(r"\b(card (?:de )?(?:expansiune|memorie)|(?:storage )?expansion card|magic keyboard|smart keyboard|"
                        r"apple pencil|thermomix friend|friend tm\d|ghimbal camera|camera ghimbal|psvr ?2?|ps ?vr ?2?|vr2|playstation vr)\b")
# accesorii doar când titlul ÎNCEPE cu ele („cutie”, „memorie” apar normal și în titlurile produselor întregi)
ACC_FIRST = {"controler", "controller", "maneta", "dualsense", "dualshock", "cutie", "landou", "landoul", "scoica", "ambalaj", "memorie", "card", "spate", "rama", "mufa", "placa baza", "modul", "difuzor", "volan", "sticla", "accesorii"}
# aparate la care mai multe cuvinte ÎNAINTEA mărcii înseamnă accesoriu sau joc („Super Mario … Nintendo Switch”)
DEVICES = {"iphone", "ipad", "macbook", "playstation", "ps5", "ps4", "xbox", "switch", "nintendo", "thermomix"}
DEVICE_NOUN = {"aspirator", "consola", "telefon", "drona", "laptop", "pistol", "masina", "robot", "tableta"}
LEAD_OK = {"apple", "sony", "microsoft", "vorwerk", "schimb", "ofer", "telefonul", "smartphone", "robot", "bucatarie", "multifunctional",
           "super", "oferta", "ocazie", "ieftin", "promotie", "bundle", "nintendo", "playstation", "ca", "unui", "un", "o",
           "tel", "mobil", "lichidare", "cadou", "ideal", "functional", "functionala", "consolele", "console", "jocuri"}
QTY_AFTER = {"buc", "bucati", "bucata", "acumulatori", "acumulator", "baterii", "controllere", "controller", "jocuri",
             "persoane", "locuri", "ani", "luni", "km", "zile", "ore", "lei", "ron", "euro", "eur", "set", "seturi", "piese"}
NO_JOIN = {"cu", "si", "de", "la", "in", "pt", "din", "nr", "set", "buc", "pe", "si", "x", "ani", "an", "sau"}
UNIT_TOKEN = re.compile(r"^(?!\d{4}x$)\d+(?:\.\d+)?(?:mm|cm|m|w|kw|ah|mah|kg|g|l|cc|cp|hp|nm|rpm|bar|inch|x|pcs|ml|hz|mp|k)$")
CHIP = re.compile(r"^m[1-9]$")
STORAGE = re.compile(r"^\d+(?:gb|tb)$")
VOLTS = re.compile(r"^\d+v$")
BODY_RE = re.compile(r"\b(doar corp|corp|solo|body only|tool only|bare tool|fara acumulator\w*|fara baterie|fara baterii)\b")
KIT_RE = re.compile(r"\b(kit|(?<!fara )acumulator\w*|(?<!fara )baterii?|(?<!fara )incarcator)\b")
FILLER = {"vand", "vind", "vanzare", "de", "cu", "si", "la", "in", "pt", "pentru", "nou", "noua", "folosit", "folosita",
          "impecabil", "impecabila", "stare", "buna", "perfecta", "original", "originala", "urgent", "pret", "negociabil",
          "consola", "telefon", "drona", "bormasina", "masina", "aspirator", "ceas", "laptop", "tableta", "bicicleta",
          "aparat", "set", "kit", "gaurit", "insurubat", "negru", "neagra", "alb", "alba", "albastru", "gri", "rosu",
          "verde", "argintiu", "auriu", "sigilat", "sigilata", "garantie", "factura", "cutie", "full", "complet",
          "completa", "pachet", "edition", "editie", "professional", "and"}
STOP_MODEL = {"2023", "2024", "2025", "2026", "1", "2", "3", "4"}


@dataclass
class Identity:
    brand: str = ""
    model: str = ""
    tokens: list = field(default_factory=list)
    condition: str = "necunoscut"
    accessories: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    risks: list = field(default_factory=list)
    ean: str = ""
    # semnătura produsului (pentru potrivire strictă)
    codes: set = field(default_factory=set)      # coduri și numere de model: dhp484, ms251, 14, s23, mini3
    variants: set = field(default_factory=set)
    storage: set = field(default_factory=set)
    sizes: set = field(default_factory=set)      # 41mm, 45mm, 55inch
    gen: set = field(default_factory=set)        # Mark II, gen 2
    volts: set = field(default_factory=set)
    line: str = ""                               # primul cuvânt de linie după marcă (switch, fenix, marlin)
    accessory: str = ""                          # cuvântul de accesoriu, dacă anunțul E un accesoriu
    bundle: str = ""                             # corp | kit | ""
    kinds: set = field(default_factory=set)      # ceas, tabletă sau căști de la un producător de telefoane
    family: set = field(default_factory=set)     # laptopuri: Victus ≠ Pavilion, IdeaPad ≠ IdeaPad Gaming
    combo: bool = False                          # DJI Fly More Combo ≠ doar drona
    system: str = ""                             # calculator | laptop | placa: sistemul întreg ≠ piesa din el
    mac: tuple = ()                              # MacBook: (mărime, an, cip, variantă cip)
    query: str = ""                              # interogare scurtă pentru o căutare dedicată

    @property
    def high_risk(self) -> bool:
        return bool(HIGH_RISK & set(self.risks))

    @property
    def broken(self) -> bool:
        return self.condition == "defect"

    @property
    def identifiable(self) -> bool:
        if self.mac and not self.accessory and not (self.mac[1] or self.mac[2]):
            return False                         # „MacBook Pro” fără an și fără cip poate valora 800 sau 8.000 lei
        return bool(self.brand and (self.codes or self.variants))

    def label(self) -> str:
        return " ".join(x for x in (self.brand, self.model) if x) or "neidentificat"


# linii de produs fără cod numeric, dar care identifică produsul („Dyson Airwrap”, „DeLonghi Magnifica S”)
LINES = {
    "dyson": {"supersonic", "airwrap", "airstrait", "corrale"},
    "bugaboo": {"butterfly", "donkey", "fox", "cameleon", "bee", "ant", "runner", "dragonfly", "kangaroo", "buffalo"},
    "cybex": {"priam", "mios", "balios", "gazelle", "coya", "melio", "orfeo", "libelle", "eezy"},
    "dji": {"mobile", "pocket", "action", "ronin"},
    "delonghi": {"magnifica", "dedica", "eletta", "dinamica", "lattissima", "primadonna", "rivelia", "specialista"},
}
LINE_TRIM = {"evo", "start", "smart", "s", "explore", "touch", "arte", "maestro", "prestigio", "one", "complete", "long", "origin"}
ALIAS = {"ninebot": "segway", "aovopro": "aovo", "iphone": "apple", "ipad": "apple", "macbook": "apple", "galaxy": "samsung", "redmi": "xiaomi",
         "playstation": "sony", "ps5": "sony", "ps4": "sony", "vw": "volkswagen", "rtx": "nvidia", "ryzen": "amd",
         "pixel": "google", "switch": "nintendo"}
UNIT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s+(gb|tb|cc|cp|hp|w|v|mah|mm|inch|kg|ah)\b")
GEN_RE = re.compile(r"\b(?:mark|mk)\s*(ii|iii|iv|v|vi|\d)\b|\bgen(?:eratia|eration)?\s*(\d)\b")
PHRASES = [(re.compile(r"\bseries\s+([a-z0-9]{1,2})\b"), r"series\1"), (re.compile(r"\bplaystation\s*(\d)\b"), r"ps\1"), (re.compile(r"\bps\s+(\d)\b"), r"ps\1"),
           (re.compile(r"\bsony\s+ps(\d)\b"), r"ps\1")]
# defecte descrise fără cuvântul „defect” (audit C2)
BROKEN_RE = r"\b(defect\w*|nu (porneste|functioneaza|merge|incarca|aprinde|se aprinde)|pentru piese|piese|dezmembr\w*|blocat\w*|icloud|spart\w*|sparta|crapat\w*|fisurat\w*|ars\w*|inundat\w*|udat\w*|lovit\w*|tamper|imagine|pixeli morti|dead pixel|bootloop|resetat|nu citeste|ecran negru|display spart|baterie umflata|umflat\w*|cu probleme|problema|probleme|necesita reparatie|de reparat|reparatie)\b"


def _accessory_context(words: list) -> str:
    """Accesorii pe care lista de cuvinte nu le prinde: după expresie, după primul cuvânt, după „pentru <marcă>”."""
    t = " ".join(words)
    m = ACC_PHRASE.search(t)
    if m and not (set(t[:m.start()].split()[-2:]) & CONJ):
        return m.group(1).replace(" ", "")
    lead = [w for w in words if w not in FILLER or w == "cutie"]
    if lead and lead[0] in ACC_FIRST:
        return lead[0]
    for i, w in enumerate(words[:-1]):
        # „bol pentru Thermomix”; NU „iPhone 14 pentru piese” sau „vând pentru că …”
        if w in ("pentru", "pt") and i:
            nxt = [x for x in words[i + 1:i + 3] if x not in DEVICE_NOUN]
            if nxt and (nxt[0] in BRANDS or nxt[0] in ALIAS):
                return "pentru"
    di = next((i for i, w in enumerate(words) if w in DEVICES or re.match(r"^ps[45]$", w)), None)
    if di and not {"amanet", "shop", "magazin"} & set(words[:di]):
        extra = [w for w in words[:di] if w not in FILLER and w not in LEAD_OK and len(w) > 2 and not w.isdigit()]
        if len(extra) >= 2:
            return "context"
    return ""


PC_WORDS = re.compile(r"\b(pc|desktop|calculator|sistem|unitate|laptop|notebook|workstation)\b")
GPU_RE, CPU_RE = re.compile(r"\b(rtx|gtx|radeon|rx ?\d{3,4})\b"), re.compile(r"\b(ryzen|intel|i[3579])\b")


def _computer(idt: Identity, t: str):
    """Placa video sau procesorul singur ≠ calculatorul care le conține; „Ryzen 7” fără model nu identifică nimic."""
    if idt.brand not in ("amd", "nvidia", "intel"):
        if re.search(r"\bplaca video\b", t):
            idt.system = "placa"               # Asus RTX 3070 (placă) ≠ laptop Asus cu RTX 3070
        return
    if "ryzen" in t:
        idt.codes -= {"3", "5", "7", "9"}
    lap = re.search(r"\b(laptop|notebook)\b", t)
    if lap or PC_WORDS.search(t) or (GPU_RE.search(t) and CPU_RE.search(t)):
        idt.system = "laptop" if lap else "calculator"


KINDS = [("ceas", re.compile(r"\b(watch|smartwatch)\b")), ("tableta", re.compile(r"\b(ipad|tab|pad|tablet\w*)\b")), ("casti", re.compile(r"\b(airpods|buds|casti)\b"))]
COMBO = re.compile(r"\b(combo|fly more)\b")


def _signature(idt: Identity, t: str):
    for m in GEN_RE.finditer(t):
        idt.gen.add("gen" + (m.group(1) or m.group(2)))
    t = GEN_RE.sub(" ", t)
    t = re.sub(r"\b(ii|iii|iv)\b", lambda m: (idt.gen.add("gen" + m.group(1)), " ")[1], t)
    for rx, rep in PHRASES:
        t = rx.sub(rep, t)
    words = t.split()
    bi = next((i for i, w in enumerate(words) if w in BRANDS or w in ALIAS), None)
    # accesoriu = cuvânt de accesoriu care NU e precedat de „cu/și/plus/2 …” (adică nu e inclus în pachet)
    for i, w in enumerate(words):
        if w in ACC_WORDS:
            prev = words[max(0, i - 2):i]
            if any(p in CONJ for p in prev) or (i > 0 and words[i - 1].isdigit() and i > 1):
                continue
            if i > 0 and words[i - 1] == "fara":
                continue
            idt.accessory = w
            break
    if not idt.accessory:
        idt.accessory = _accessory_context(words)
    rx = MULTI_MODEL[0] if "iphone" in words else MULTI_MODEL[1] if idt.brand == "dyson" else MULTI_MODEL[2] if idt.brand == "samsung" else None
    if rx and not idt.accessory and len(set(rx.findall(" ".join(words[words.index("iphone"):]) if "iphone" in words else t))) >= 2:
        idt.accessory = "mai multe modele"
    if idt.brand == "bosch" and not idt.accessory and len({w for w in words if w in BOSCH_FAMILY}) >= 2:
        idt.accessory = "mai multe modele"         # lot GBH + GSR; „iPhone 12/14/15”: nu știm la care e prețul
    if BODY_RE.search(t):
        idt.bundle = "corp"
    elif KIT_RE.search(t):
        idt.bundle = "kit"
    # lipim „ms 251” → ms251, „gsr 18v” → gsr18v, „mini 3” → mini3, „note 13” → note13
    joined, i = [], 0
    while i < len(words):
        w = words[i]
        if w in ("wh", "wf") and i + 1 < len(words) and words[i + 1][:4] == "1000":
            joined.append(w + words[i + 1])        # WH-1000XM5 (peste ureche) ≠ WF-1000XM5 (în ureche)
            i += 2
            continue
        if (i + 1 < len(words) and w.isalpha() and len(w) <= 4 and w not in NO_JOIN and w not in BRANDS
                and not (w in ("max", "plus", "pro", "ultra", "air", "slim", "lite", "fe", "bat", "ram") and words[i + 1].isdigit())
                and words[i + 1][:1].isdigit() and not UNIT_TOKEN.match(words[i + 1]) and not STORAGE.match(words[i + 1])
                and len(words[i + 1]) <= 5):
            joined.append(w + words[i + 1])
            i += 2
            continue
        joined.append(w)
        i += 1
    for j, w in enumerate(joined):
        prev = joined[j - 1] if j else ""
        nxt = joined[j + 1] if j + 1 < len(joined) else ""
        if STORAGE.match(w):
            idt.storage.add(w)
        elif w in ("m12", "m18") and "milwaukee" in words:
            idt.volts.add(w[1:] + "v")             # M18 e platforma de acumulatori, nu modelul sculei
        elif VOLTS.match(w):
            idt.volts.add(w)
        elif re.match(r"^\d+(?:\.\d+)?(?:mm|inch)$", w):
            idt.sizes.add(w)
        elif UNIT_TOKEN.match(w) or w in ACC_WORDS:
            continue
        elif w in {"24", "26", "27", "28", "29"} and "roti" in joined[max(0, j - 2):j + 2]:
            idt.sizes.add(w + "inch")              # „roți de 29” e mărimea roții, nu modelul bicicletei
        elif w in ("64", "128", "256", "512") and idt.brand in PHONES:
            idt.storage.add(w + "gb")              # „iPhone 15 Pro Max 256”
        elif w in ("ti", "super", "xt", "xtx", "gre") and re.search(r"\d{4}$", prev):
            idt.variants.add(w)                    # RTX 4070 ≠ 4070 Super ≠ 4070 Ti
        elif w.isdigit():
            n = int(w)
            if len(w) >= 6 or 1990 <= n <= 2035 or prev in CONJ or nxt in QTY_AFTER or nxt in ACC_WORDS:
                continue
            idt.codes.add(w)
        elif any(c.isdigit() for c in w) and any(c.isalpha() for c in w):
            m = re.match(r"^(\d+)(gb|tb)?$", w)
            if not m:
                idt.codes.add(w)
        elif w.startswith("series") and len(w) > 6:
            idt.codes.add(w)                       # Series X ≠ Series S, Series 8 ≠ Series 7
        elif w in VARIANTS:
            idt.variants.add(w)
        elif w in LINES.get(idt.brand, ()):
            idt.codes.add(w)
        elif w in LINE_TRIM and prev in LINES.get(idt.brand, ()):
            idt.codes.add(prev + "-" + w)          # Magnifica S ≠ Magnifica Evo
    if bi is not None:
        after = [w for w in words[bi + 1:] if w.isalpha() and w not in FILLER and w not in VARIANTS
                 and w not in BRANDS and w not in ACC_WORDS and len(w) > 2]
        idt.line = after[0] if after else ""
        # interogarea: marca + cuvintele de model în ordinea din titlu (fără stocare și filler)
        keep = [words[bi]]
        for w in words[bi + 1:]:
            if len(keep) >= 6:
                break
            if w in VARIANTS or (w.isalnum() and any(c.isdigit() for c in w) and not STORAGE.match(w)
                                 and not UNIT_TOKEN.match(w) and not (w.isdigit() and (len(w) >= 6 or 1990 <= int(w) <= 2035))):
                keep.append(w)
            elif w == idt.line or (w.isalpha() and len(w) <= 4 and w not in NO_JOIN and w not in FILLER and w not in ACC_WORDS):
                keep.append(w)
        idt.query = " ".join(dict.fromkeys(keep)) if len(keep) > 1 else ""
    parts = sorted(idt.codes) + sorted(idt.variants) + sorted(idt.storage)
    idt.model = " ".join(parts[:5])


PLATFORM = r"(?:nintendo )?switch(?: ?2)?(?: edition)?|ps ?[2345]|playstation ?[2345](?: ?pro)?|xbox(?: ?(?:series ?(?:x|s)(?: ?/ ?s)?|one(?: ?[xs])?|360))?|nintendo(?: ?3?ds)?"
CONSOLE = re.compile(r"\b(consol\w*|ps ?[2345]|playstation|xbox|nintendo|switch|bundle|pachet|set|slim|digital|oled|lite|controller\w*|manet\w*|joystick\w*)\b", re.I)
GAME = re.compile(r"\b(gta|grand theft auto|fifa|ea ?fc|fc ?2\d|mario|zelda|pokemon|call of duty|cod|spider ?man|god of war|elden ring|minecraft|forza|gran turismo|resident evil|assassin'?s|hogwarts|mortal kombat|tekken|nba|ufc|f1 ?2\d|need for speed|"
                  r"red dead|cyberpunk|the last of us|horizon|uncharted|splatoon|animal crossing|jocuri?|joc)\b", re.I)


def game_for(title: str) -> bool:
    """„Injustice 3 (Nintendo Switch 2)” e un joc; „PlayStation 5 (PS5) Slim” și „PS5 cu GTA 6” sunt console."""
    m = re.match(rf"\s*(.{{2,}}?)\s*[(\[]\s*(?:joc |pentru |for )?(?:{PLATFORM})\s*[)\]]", title, re.I)
    if m and not CONSOLE.search(m[1]):
        return True
    if re.search(r"\bps ?4\b.{0,8}\bps ?5\b|\bps ?5\b.{0,8}\bps ?4\b", title, re.I) and not re.search(r"\bconsol|\b(?:slim|pro|\d+ ?[gt]b|disk|disc)\b", title, re.I):
        return True                               # „Deadpool PS4 PS5”: consola nu e pentru amândouă
    p = re.search(rf"\b(?:{PLATFORM})\b", title, re.I)
    return bool(p and GAME.search(title[:p.start()]) and not CONSOLE.search(title[:p.start()]) and not re.search(r"\bconsol", title, re.I))


def identify(title: str, description: str = "") -> Identity:
    raw = re.sub(r"(?i)\bamanet\w*\s+[a-z]{1,2}\s?\d+\b", " ", f"{title} {description}")      # „Amanet F28” e magazinul, nu modelul
    raw = re.sub(r"(?i)de['’` ]\s*longhi", "delonghi", raw).replace("+", " plus ")
    t = re.sub(r"\bpromax\b", "pro max", UNIT_RE.sub(r"\1\2", norm_text(raw)))
    idt = Identity()
    for k, v in MULTI.items():
        if re.search(rf"\b{k}\b", t):
            idt.brand = v
            break
    if not idt.brand:
        idt.brand = next((w for w in t.split() if w in BRANDS), "")
    idt.brand = ALIAS.get(idt.brand, idt.brand)
    ean = re.search(r"\b\d{8}(\d{4,5})?\b", t)
    idt.ean = ean.group(0) if ean and len(ean.group(0)) in (8, 12, 13) else ""
    idt.tokens = sorted(set(t.split()) - {"de", "si", "cu", "la", "in", "pt", "pentru", "vand", "vanzare"})
    if re.search(BROKEN_RE, t) and not re.search(r"\bfara (probleme|defecte|zgarieturi|fisuri)\b", t):
        idt.condition = "defect"
    else:
        for name, rx in CONDITION[1:]:
            if re.search(rx, t):
                idt.condition = name
                break
    idt.risks = [k for k, rx in RISKS.items() if re.search(rx, t)]
    if idt.condition == "defect" and "piese/defect" not in idt.risks:
        idt.risks.append("piese/defect")
    idt.accessories = [k for k, rx in ACCESSORIES.items() if re.search(rx, t)]
    idt.missing = [m.group(1) for m in re.finditer(MISSING, t)]
    miss_map = {"incarcator": "încărcător", "cutie": "cutie", "baterie": "acumulator"}
    gone = {miss_map.get(m, "acumulator" if m.startswith("acumulator") else m) for m in idt.missing}
    idt.accessories = [a for a in idt.accessories if a not in gone]
    _signature(idt, t)
    _computer(idt, t)
    if idt.brand in PHONES:
        idt.kinds = {k for k, rx in KINDS if rx.search(t)}
    if idt.brand in MAKERS:
        idt.codes -= {"i3", "i5", "i7", "i9"}         # „Laptop Dell i5” poate avea 3 sau 13 ani
        idt.family = set(FAMILY.findall(t)) | ({"gaming"} if re.search(r"\bideapad gaming\b", t) else set())
    if idt.brand in PHONES and not idt.accessory and re.search(r"(?<!cu )\bplac[ai] (?:de )?baza\b", t):
        idt.accessory = "placa de baza"
    if idt.brand in BIKES:
        idt.codes -= {"20", "24", "26", "27", "275", "28", "29"}        # mărimea roții nu e un model
    if idt.brand == "seiko":
        idt.codes -= {"5"}                                 # Seiko 5 are sute de modele, de la 500 la 2.500 lei
    if idt.brand == "rolex":
        idt.codes -= {"26", "28", "31", "34", "36", "39", "40", "41", "42"}    # diametrul e același la unul din 1970 și la unul din 2024
    if idt.brand == "xbox" and (one := re.search(r"\bxbox one(?: series)?(?: ([sx])\b)?", t)):
        idt.codes = {c for c in idt.codes if not c.startswith("series")} | {"one" + (one[1] or "")}
    if idt.brand in ("sony", "playstation") and not idt.accessory and re.search(r"\bplaystation portal\b|\bps portal\b|\bremote play\b", t):
        idt.accessory = "playstation portal"
    if idt.brand == "xiaomi" and not idt.accessory and (sb := re.search(r"\b(soundbar|boxa|televizor|aspirator|purificator|monitor|ceas|router)\b", t)):
        idt.accessory = sb[1]                              # Xiaomi Pro 2 e trotinetă; Soundbar Pro 2.0, nu
    if not idt.accessory and SCOOTER.search(t) and PART_FIRST.match(t):
        idt.accessory = "piesa"
    if idt.brand == "dyson":                              # Nural, i.d. și Co-anda 2x sunt modele noi, cu alt preț
        idt.kinds = {k for k, rx in DYSON if rx.search(t)}
    if idt.brand == "hilti":                              # platforma de acumulatori: TE 6-A (36 V, veche) ≠ TE 6-A22 ≠ TE 6-22 (Nuron)
        idt.kinds = {"nuron"} if re.search(r"\bnuron\b|(?<![a-z\d])22\b", t) else set(re.findall(r"\ba ?(?:12|18|22|36)\b", t.replace("a 22", "a22")))
    if idt.codes == {"primadonna"}:
        idt.codes = set()                                  # PrimaDonna: de la ESAM 6600 din 2010 la Elite
    idt.combo = idt.brand == "dji" and bool(COMBO.search(t))
    if "macbook" in t:
        size = re.search(r"\b(1[1-7])(?: ?(?:inch\w*|inchi))?\b", re.sub(r"\b(macbook|i[579]|a\d{4})\b", " ", t))
        year, chip = re.search(r"\b(20[012]\d)\b", t), re.search(r"\bm([1-9])\b(?: (pro|max|ultra)\b)?", t)
        idt.mac = (size and size[1] or "", year and int(year[1]) or 0, chip and chip[1] or "", chip and chip[2] or "")
    if idt.brand in ("sony", "xbox", "nintendo", "microsoft") and not idt.accessory and game_for(title or ""):
        idt.accessory = "joc"
    # „Motor complet … Passat B6 (2005 - 2010)”: intervalul de ani e al mașinii căreia i se potrivește piesa
    if re.search(r"\((?:19|20)\d\d ?- ?(?:(?:19|20)\d\d|prezent)\)", title or "") and not idt.accessory:
        idt.accessory = "piesa auto"
    return idt


SCOOTER = re.compile(r"\b(trotinet\w*|kukirin|kugoo|ninebot|segway|xiaomi|dualtron|inmotion|navee)\b")
PART_FIRST = re.compile(r"^(?:(?:vand|vind|ofer|un|o|nou|noua) )*(?:motor(?!ola)\w*|roata|roti|furca|controler\w*|display|ghidon|anvelop\w*|cauciuc\w*|camera de aer|bord|placa)\b")
DYSON = [("nural", re.compile(r"\b(nural|hd1[67])\b")), ("id", re.compile(r"\b(i ?d(?: ?\d\w*)?|hs08)\b")), ("coanda2x", re.compile(r"\bco ?anda ?2x?\b"))]
CAR_BRANDS = {"bmw", "audi", "mercedes", "volkswagen", "vw", "skoda", "dacia", "renault", "ford", "opel", "toyota", "hyundai", "kia", "peugeot", "citroen", "volvo", "mazda", "nissan", "seat", "porsche", "tesla"}
MOTO_BRANDS = {"suzuki", "kawasaki", "aprilia", "piaggio", "vespa", "ducati", "triumph", "kymco", "sym", "benelli", "keeway", "malaguti"}
MOTO_WORD = re.compile(r"\b(motocicl\w*|scuter\w*|moto|cbr\w*|burgman|varadero|hornet|transalp|africa|goldwing|xmax|tmax|nmax|mt ?\d\d|r[16]|yzf|tracer|tenere|duke|enduro|supermoto)\b")
BIKES = {"cube", "trek", "specialized", "scott", "canyon", "orbea", "cannondale", "giant", "merida", "haibike", "ktm", "focus", "ghost", "bulls", "kross"}
EBIKE = {"hybrid", "electrica", "electric", "ebike", "emtb", "powertube", "bosch"}


def match(a: Identity, b: Identity) -> tuple[str, float]:
    """Potrivire STRICTĂ (audit C1): „exact” doar dacă nimic din semnătură nu se contrazice.
    Doar „exact” intră în calculul prețului; „similar” = informativ, „different” = altceva."""
    if a.ean and a.ean == b.ean:
        return "exact", 0.98
    if a.brand and b.brand and a.brand != b.brand:
        return "different", 0.0
    if a.broken != b.broken:
        return "different", 0.05              # stricat ≠ funcțional
    if bool(a.accessory) != bool(b.accessory):
        return "different", 0.05              # accesoriu ≠ produsul întreg
    if a.accessory and a.accessory != b.accessory:
        return "different", 0.05              # volan ≠ card de memorie, chiar dacă ambele sunt „pentru PS5”
    if a.kinds != b.kinds:
        return "different", 0.05              # iPhone 12 ≠ Apple Watch 12; Galaxy S9 ≠ Tab S9
    if a.combo != b.combo:
        return "different", 0.15
    if a.brand in MAKERS and a.family != b.family and not a.accessory and not (a.family & b.family and "gaming" not in a.family ^ b.family):
        return "different", 0.15              # HP 15 ≠ HP Victus 15
    if a.brand in ("bugaboo", "dji") and any(c.isdigit() for c in a.codes) != any(c.isdigit() for c in b.codes):
        return "similar", 0.4                 # Donkey fără număr poate fi prima generație
    if a.brand in BIKES and bool(EBIKE & set(a.tokens)) != bool(EBIKE & set(b.tokens)):
        return "different", 0.1               # Cube Reaction Pro ≠ Cube Reaction Hybrid Pro (electrică)
    if a.brand == "dyson" and "supersonic" in a.tokens and any(re.fullmatch(r"hd\d\d", c) for c in a.codes) != any(re.fullmatch(r"hd\d\d", c) for c in b.codes):
        return "similar", 0.4                 # fără HD07/HD16 în titlu nu știm ce generație e
    if bool(a.mac) != bool(b.mac) and "apple" in (a.brand, b.brand):
        return "different", 0.1
    if a.mac and b.mac and not a.accessory:
        (s1, y1, c1, v1), (s2, y2, c2, v2) = a.mac, b.mac
        if c1 != c2 or v1 != v2 or s1 and s2 and s1 != s2 or not c1 and abs(y1 - y2) > 1:
            return "different", 0.15          # Intel ≠ M1 ≠ M1 Pro; 13 ≠ 16 inch; 2014 ≠ 2019
        if ("air" in a.tokens) != ("air" in b.tokens):
            return "different", 0.15
        return "exact", 0.85
    if {a.bundle, b.bundle} == {"corp", "kit"}:
        return "different", 0.1               # doar corp ≠ kit cu acumulatori
    if a.variants != b.variants:
        return "different", 0.15              # Pro ≠ Pro Max ≠ standard
    if a.storage and b.storage and a.storage != b.storage:
        return "different", 0.2               # 128GB ≠ 512GB
    if a.volts and b.volts and a.volts != b.volts:
        return "different", 0.2
    if a.sizes and b.sizes and a.sizes != b.sizes:
        return "different", 0.2               # 41mm ≠ 45mm
    if a.gen != b.gen:
        return "different", 0.15              # R6 ≠ R6 Mark II
    if a.system != b.system:
        return "different", 0.1               # RTX 3070 singură ≠ PC cu RTX 3070 ≠ laptop cu RTX 3070
    ca, cb = a.codes, b.codes
    if {c for c in ca if CHIP.match(c)} != {c for c in cb if CHIP.match(c)}:
        return "different", 0.15              # MacBook Intel ≠ M1 ≠ M4; lipsa cipului nu e potrivire
    if {c for c in ca if "-" in c and c.split("-")[0] in LINES.get(a.brand, ())} != \
            {c for c in cb if "-" in c and c.split("-")[0] in LINES.get(b.brand, ())}:
        return "different", 0.15              # Magnifica S ≠ Magnifica Evo ≠ Magnifica nespecificat
    if a.accessory:                           # la accesorii codul e de obicei al aparatului, deci cerem și același text
        ta, tb = set(a.tokens), set(b.tokens)
        if ca != cb or len(ta & tb) / max(1, len(ta | tb)) < 0.5:
            return "different", 0.1
    if ca and cb:
        if ca == cb:
            return "exact", 0.95
        if ca <= cb or cb <= ca:
            return "exact", 0.85              # una are un detaliu în plus (ex. „Daytona SP3”)
        return "different", 0.1               # Mini 3 ≠ Mini 4, GSR ≠ GSB, DHP484 ≠ DHP482
    ta, tb = set(a.tokens), set(b.tokens)
    j = len(ta & tb) / max(1, len(ta | tb))
    if not ca and not cb and a.variants and a.brand and a.brand == b.brand and j >= 0.5:
        return "exact", 0.75                  # Switch OLED = Switch OLED (fără coduri, variantă identică)
    return ("similar" if j >= 0.45 else "different"), round(j, 2)


def vehicle(title: str) -> bool:
    """Mașină sau motocicletă întreagă: fără an și km, prețul nu se poate compara doar după titlu."""
    a = identify(title)
    return not a.accessory and (a.brand in CAR_BRANDS | MOTO_BRANDS or a.brand in ("honda", "yamaha", "ktm") and bool(MOTO_WORD.search(norm_text(title))))
