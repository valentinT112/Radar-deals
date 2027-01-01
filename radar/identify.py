"""Identificarea produsului din titlu: marcă, model, stare, accesorii, riscuri.

Determinist (reguli + dicționare). Un LLM poate completa clasificarea, dar nu stabilește prețuri.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache

from . import brands, laptop, titles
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
ducati benelli keeway
logitech steelseries hyperx corsair beats anker insta360 amazfit fitbit realme tcl hisense toshiba fujitsu gigabyte zotac asrock sandisk kingston epson benq optoma viewsonic xgimi
siemens electrolux whirlpool gorenje beko smeg saeco jura gaggia melitta kenwood braun remington babyliss tineco yeedi roomba hikoki stanley scheppach yato haibike kross
bianchi pinarello colnago rockrider longines hamilton certina citizen tudor breitling nuna joie thule recaro kugoo navee mobvoi denon onkyo pioneer technics kicker harman
elac klipsch focal yaesu baofeng wacom vorwerk marantz sigma tamron samyang tokina viltrox laowa zeiss bluetti ecoflow jackery nilfisk agt senci launch autel wera gedore hazet stahlwille
facom sonos bang marantz technogym concept2 rode shure akg audeze hifiman fiio topping rockbros insta360 parrot autel yuneec hubsan syma peg perego venicci anex cam joolz easywalker mutsy""".split()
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
    "posibil fals": r"\b(nou tip|tip le ?go|tip (?:iphone|airpods|dyson|samsung)|replica|copie|aaa|fake|imitatie|first copy|1:1)\b",
    "schimb": r"\b(schimb|variante|sau schimb)\b",
    "fără acte": r"\b(fara acte|fara factura si cutie|neinmatriculabil|fara cvi)\b",
    "închiriere/serviciu": r"\b(inchiriez|inchiriere|reparatii|(?<!store )service|cumpar|ofer (?:pana la )?\d{2,5}(?: ?(?:ron|lei|euro|eur))?)\b",
}
HIGH_RISK = {"posibil fals", "blocat/cont", "închiriere/serviciu"}
ACCESSORIES = {"cutie": r"\b(cutie|ambalaj)\b", "factură": r"\bfactur\w*\b", "garanție": r"\bgaranti(?:e|a|ei|i)\b",
               "încărcător": r"\b(incarcator|incarcatoare)\b", "acumulator": r"\b(acumulator\w*|baterii?)\b"}
NOT_HAVE = re.compile(r"\b(?:fara|nu (?:mai )?(?:are|am)|nici)(?: \w+ (?:si|sau|ori|nici))* $")      # „fără garanție”, „fără cutie și factură”
MISSING = r"\bfara (incarcator|acumulator\w*|baterie|cutie|telecomanda|cablu|maneta|manete|controller\w*)\b"
MODEL_RE = re.compile(r"\b(?=[a-z0-9-]*\d)(?=[a-z0-9-]*[a-z])[a-z0-9]+(?:-[a-z0-9]+)*\b|\b\d{2,5}\b")
# variante care schimbă produsul (Pro ≠ Pro Max ≠ standard; OLED ≠ Lite; Digital ≠ Disc)
PHONES = {"apple", "samsung", "xiaomi", "google", "oneplus", "huawei", "honor", "motorola", "oppo", "realme", "nothing"}
BOSCH_FAMILY = {"gsr", "gsb", "gbh", "gws", "gst", "gks", "gop", "gdx", "gdr", "gex", "gas", "gcm", "gho", "gof"}
MULTI_MODEL = (re.compile(r"\b(1[1-7]|[6-9])\b(?!\s*(?:gb|tb|ani|luni|zile|ore|mp|w|cm|buc|inch|ram))"), re.compile(r"\bv(\d{1,2})\b"), re.compile(r"\bs(2\d)\b"))
VARIANTS = {"pro", "max", "plus", "mini", "ultra", "lite", "se", "air", "fe", "neo", "turbo", "xl", "oled", "slim",
            "digital", "disc", "portal", "fold", "flip", "duo", "trifold", "nano", "classic", "premium", "compact", "evo", "qvo", "modat", "maxv", "master", "solar", "sapphire", "smart", "edge", "fusion", "power", "earbuds"}
CONSOLES = {"sony", "playstation", "xbox", "nintendo", "steam deck"}
VARIANT_OF = {"smart": {"honor"}, "edge": {"samsung"}, "fusion": {"motorola"}, "power": {"motorola"}, "earbuds": {"bose"}, "master": {"kukirin", "segway"}, "solar": {"garmin"}, "sapphire": {"garmin"}, "duo": {"apple"}, "trifold": {"samsung"}, "digital": CONSOLES, "disc": CONSOLES, "portal": CONSOLES, "slim": CONSOLES | {"lenovo"}, "classic": {"samsung", "dji", "huawei", "garmin"}, "premium": {"karcher"}, "compact": {"karcher", "festool"}, "nano": {"apple", "logitech"},
              "oled": {"nintendo", "steam deck"}, "fe": {"samsung"}, "mini": {"nintendo", "apple", "dji", "xiaomi", "samsung", "logitech", "dyson", "jbl", "marshall", "lenovo", "thermomix", "starlink", "bambu", "kitchenaid"}, "evo": {"samsung", "delonghi"}, "qvo": {"samsung"}, "maxv": {"roborock"}, "turbo": {"xiaomi", "specialized", "asus"}, "se": {"apple", "dji", "huawei", "xiaomi", "garmin", "honor", "tcl", "realme", "oneplus", "dreame", "roborock"}}
# accesorii/piese: un anunț cu ele ca produs principal nu e comparabil cu produsul întreg
ACC_WORDS = {"powercase", "husa", "huse", "folie", "folii", "carcasa", "incarcator", "incarcatoare", "cablu", "adaptor", "controller",
             "controllere", "maneta", "manete", "joystick", "telecomanda", "cauciucuri", "anvelope", "jante", "curea",
             "bratara", "dock", "stand", "suport", "suporturi", "geanta", "rucsac", "toc", "capac", "filtru", "filtre", "perie",
             "lant", "sina", "acumulator", "acumulatori", "baterie", "baterii", "display", "ecran", "tastatura",
             "piese", "piesa", "husă", "statie", "andocare", "obiectiv", "trepied", "blitz", "lama", "lame", "cartus", "cartuse", "elice", "grip", "perii", "elicii", "stylus", "keyboard", "saci", "burghiu", "burghie", "dalta", "dalti", "carota", "carote", "slideboard", "furtun", "furtunuri", "capat", "capatul", "capete", "curele", "bratari", "butoane", "tank", "toba", "jocuri", "joc", "valiza", "bol", "organizator", "organizatoare"}
CONJ = {"cu", "si", "plus", "impreuna", "inclusiv", "include", "contine", "x"}
# accesorii scrise ca expresie, oriunde în titlu (dacă nu sunt „cu/și/plus …”)
ACC_PHRASE = re.compile(r"\b(card (?:de )?(?:expansiune|memorie)|(?:storage )?expansion card|magic keyboard|smart keyboard|"
                        r"apple pencil|thermomix friend|friend tm\d|ghimbal camera|camera ghimbal|psvr ?2?|ps ?vr ?2?|vr2|playstation vr)\b")
# accesorii doar când titlul ÎNCEPE cu ele („cutie”, „memorie” apar normal și în titlurile produselor întregi)
ACC_FIRST = {"controler", "controlere", "controller", "maneta", "dualsense", "dualshock", "cutie", "cutii", "landou", "landoul", "scoica", "ambalaj", "memorie", "card", "spate", "rama", "mufa", "placa baza", "modul", "difuzor", "volan", "sticla", "accesorii", "manual", "manualul"}
# aparate la care mai multe cuvinte ÎNAINTEA mărcii înseamnă accesoriu sau joc („Super Mario … Nintendo Switch”)
DEVICES = {"iphone", "ipad", "macbook", "playstation", "ps5", "ps4", "xbox", "switch", "nintendo", "thermomix"}
DEVICE_NOUN = {"aspirator", "consola", "telefon", "drona", "laptop", "pistol", "masina", "robot", "tableta"}
LEAD_OK = {"apple", "sony", "microsoft", "vorwerk", "schimb", "ofer", "telefonul", "smartphone", "robot", "bucatarie", "multifunctional",
           "super", "oferta", "ocazie", "ieftin", "promotie", "bundle", "nintendo", "playstation", "ca", "unui", "un", "o",
           "tel", "mobil", "lichidare", "cadou", "ideal", "functional", "functionala", "consolele", "console", "jocuri"}
QTY_AFTER = {"buc", "bucati", "bucata", "acumulatori", "acumulator", "baterii", "controllere", "controller", "jocuri",
             "persoane", "locuri", "ani", "luni", "km", "zile", "ore", "lei", "ron", "euro", "eur", "set", "seturi", "piese", "axe", "axa", "axis", "picioare", "trepte", "viteze", "porturi", "moduri", "capete", "pcs", "pieces",
             "componente", "accesorii", "duze", "elemente", "programe", "functii", "pahare", "grame", "gr", "linii", "tuburi", "canale", "cutii", "usi", "ochiuri", "jucatori", "sertare", "chei"}
NO_JOIN = {"cu", "si", "de", "la", "in", "pt", "din", "nr", "set", "buc", "pe", "si", "x", "ani", "an", "sau"}
UNIT_TOKEN = re.compile(r"^(?!\d{4}x$)\d+(?:\.\d+)?(?:mm|cm|m|w|kw|ah|mah|kg|g|l|cc|cp|hp|nm|rpm|bar|inch|x|pcs|ml|hz|mp|j)$|^\d{1,2}k$")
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
# cuvinte de linie: numărul de după ele face parte din nume („Charge 5” ≠ „Flip 5”, „Aspect 970” ≠ „Scale 970”)
LINE_WORDS = set("""tuner vibe wave authentics tour superlight onthego charge flip go xtreme boombox partybox clip pulse live tune endurance quantum eon control
fenix forerunner venu epix instinct vivoactive vivosmart edge enduro tactix marq descent approach zumo montana
scale aspect spark genius addict contessa reaction stereo attention analog nuroad access marlin roscoe slash procaliber domane emonda madone checkpoint dual rockhopper stumpjumper epic chisel tarmac
roubaix allez diverge sirrus talon trance reign anthem fathom escape contend neuron spectral strive torque exceed aeroad endurace grizl grail oiz occam rallon alma laufey onna avant orca scalpel habit topstone synapse supersix
moterra macina scarp chicago nduro remedy rail powerfly fuelex exceed stoic grizl endurace tcr propel
mini air mavic avata inspire phantom neo action pocket mobile matrice osmo ronin hero
watch buds tab note fold band pad gt fit magic nova mate reno find pixel razr ally portal
cameleon fox donkey bee butterfly ant momentum soundlink quietcomfort stanmore acton woburn emberton basilisk blackshark viper deathadder kraken huntsman barracuda
nitro victus triton helios aspire swift yoga loq""".split()) | brands.LINE_WORDS
NO_JOIN |= {"gps", "lte", "esim", "tv", "cm", "nou", "noua", "noi", "hand", "roti", "size", "doar", "aur", "com", "dial", "late", "early", "mid", "fara", "plus", "led", "oled", "qled", "uhd", "fhd", "hd", "full", "new", "slot", "joc", "disk", "disc", "core",
            "lei", "an", "ani", "luni", "km", "lcd", "thin", "rf", "ef", "af", "fe", "mm", "ion", "li", "gold", "grey", "gray", "red", "blue", "pink", "navy", "rosu", "alb", "gri", "buc", "pcs", "cod", "wifi", "baza", "port", "lens", "hdd", "ssd", "ram", "kit", "gen", "raza", "de", "nr", "sau", "cap", "tip", "din", "usb", "ecran", "clasa", "seria", "euro", "eur"}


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
    ram: set = field(default_factory=set)        # memoria RAM, separată de stocare
    net: set = field(default_factory=set)        # 4g, 5g, cellular
    nouns: set = field(default_factory=set)      # ce fel de obiect spune titlul că e (aspirator, căști, monitor…)
    year: int = 0
    battery: int = 0                             # sănătatea bateriei, dacă scrie în titlu
    color: str = ""
    extra: str = ""                              # ce vine pe lângă produs („+ husă, 2 jocuri”)
    maker: str = ""                              # producătorul plăcii video, când produsul e cipul
    tier: int = 0                                # clasa procesorului: 3, 5, 7, 9
    specs: dict = field(default_factory=dict)    # laptop: generația procesorului și placa video
    pack: str = ""                               # cărucior: 3in1, 2in1 sau sport
    glass: tuple = ()                            # aparat foto vândut cu obiectiv: ({distanța focală: diafragma}, câte obiective)
    vague: str = ""                              # de ce numele nu ajunge ca să știm exact ce produs e
    choices: bool = False                        # „128/256/512 GB” la un singur preț: nu poate fi folosit ca reper de preț

    @property
    def handset(self) -> bool:
        """Telefon sau tabletă: la ele aceeași versiune se vinde cu mai multe memorii, iar o dublare mută prețul cu doar ~7%."""
        if self.brand not in PHONES or not (self.codes or self.variants) or self.accessory or self.system or any(self.mac) or self.kinds - {"tableta"} or self.nouns - {"ssd"}:
            return False
        return self.brand != "samsung" or any(re.match(r"(?:sm)?[a-z]", c) for c in self.codes) and not any(re.fullmatch(r"t[579]|mz\w*", c) for c in self.codes)      # Samsung 990 Pro și T7 sunt SSD-uri

    @property
    def radio(self) -> str:
        """„sim” (LTE, Cellular), „fara” (doar Bluetooth, GPS sau Wi-Fi) sau gol, dacă nu scrie."""
        return "sim" if self.net else "fara" if {"bt", "bluetooth", "gps", "wifi", "fi"} & set(self.tokens) else ""

    @property
    def cordless(self) -> bool:
        """Sculă pe acumulator: contează dacă vine cu el sau doar corpul."""
        return self.brand in TOOLS and bool(self.volts or any(re.search(r"(?:10|12|14|18|20|22|36|40|54)v|^d[a-z]{2}\d{3}|^dc[a-z]{1,2}\d{3}", c) for c in self.codes) or {"a22", "nuron", "m18", "m12"} & set(self.tokens))

    @property
    def coded(self) -> bool:
        """Are codul producătorului (UE32T4302AE, P2419H), nu doar numele familiei."""
        return any(STRONG.match(c) for c in self.codes)

    @property
    def gaps(self) -> list:
        """Ce lipsește din titlu, deși schimbă prețul. Cu o lipsă, oferta nu poate fi declarată sigură."""
        out, phone = [], self.brand in PHONES and self.codes and not self.nouns - {"ssd"} and not any(self.mac) and not self.system
        if not self.storage and (phone and not self.kinds or "tableta" in self.kinds or any(self.mac) or self.system == "laptop"):
            out.append("capacitatea")
        if "ps5" in self.codes and not self.variants & {"disc", "digital", "pro"}:
            out.append("dacă are cititor de discuri")
        if "switch" in self.codes and self.brand == "nintendo" and not {"v1", "v2", "standard", "joy", "joycon", "neon", "32gb", "hac"} & set(self.tokens):
            out.append("dacă e Switch standard sau Lite")
        if "ally" in self.codes and not self.codes & {"z1", "z1extreme"}:
            out.append("procesorul (Z1 sau Z1 Extreme)")
        if "apple" == self.brand and "casti" in self.kinds and self.variants == {"pro"} and not self.codes and not self.gen:
            out.append("generația")
        if "apple" == self.brand and not self.kinds - {"ceas"} and self.variants == {"se"} and not self.codes and not self.gen:
            out.append("generația")
        if self.brand == "dji" and not any(ch.isdigit() for c in self.codes for ch in c) and ("mavic" not in self.tokens and self.variants & {"mini", "air"} or self.codes & {"action", "pocket", "mobile", "ronin"}):
            out.append("generația")
        if "airwrap" in self.codes and not any(re.fullmatch(r"hs\d\d", c) for c in self.codes) and "coanda2x" not in self.kinds:
            out.append("modelul exact (HS01, HS05 sau mai nou)")
        if any(self.mac) and not self.mac[0]:
            out.append("mărimea ecranului")
        if self.system == "laptop" and not self.specs.get("cpu"):
            out.append("procesorul")
        if self.nouns & {"tv", "monitor"} and not self.coded:
            out.append("codul exact al modelului")
        if self.brand in BIKES and not self.year:
            out.append("anul")
        if self.brand in BIKES and self.codes & set(brands.BY_NAME.get(self.brand, "").split()) and not self.variants:
            out.append("versiunea (Sport, Comp, Expert…)")
        if self.brand == "jbl" and self.codes and not any(ch.isdigit() for c in self.codes for ch in c) and self.codes != {"onthego"}:
            out.append("modelul exact (numărul)")
        if self.cordless and not self.bundle:
            out.append("cu sau fără acumulator")
        if self.brand in CAMERAS and not self.bundle and "obiectiv" not in self.nouns and any(ILC.match(c) for c in self.codes):
            out.append("dacă are și obiectiv")
        if self.glass and not self.glass[0]:
            out.append("ce obiectiv are")
        if self.codes & STROLLERS:
            out += ([] if self.pack else ["ce conține setul"]) + ([] if self.year or any(c.isdigit() for c in self.codes) else ["anul sau generația"])
        if self.brand in JEWEL - {"casio"} and not any(len(c) >= 6 for c in self.codes):
            out.append("referința")
        if (self.brand == "nvidia" and self.codes & {"3050", "4060", "5060", "1060"} and self.variants <= {"ti"} or self.brand == "amd" and self.codes & {"580", "570", "480", "470"}) and not self.storage:
            out.append("memoria plăcii")
        return out

    @property
    def fingerprint(self) -> str:
        """Amprenta produsului: aceeași pentru același produs și aceeași configurație, oricum ar fi scris titlul."""
        if not self.identifiable or self.accessory:
            return ""
        mac = (["macbook", "neo"] if "neo" in self.mac else ["macbook", "air" if "air" in self.tokens else "pro", *(str(x) for x in self.mac if x)]) if any(self.mac) else []
        codes = sorted(c for c in self.codes if STRONG.match(c)) or sorted(self.codes) if not mac else []
        return " ".join([self.brand, *mac, *codes, *([] if mac else sorted(self.variants)), *([] if mac else sorted(self.gen)), *sorted(self.storage), *sorted(self.kinds),
                         *(["sim"] if self.kinds & {"ceas", "tableta"} and self.net else []), *([self.system] if self.system else []), *([self.bundle] if self.brand in TOOLS | CAMERAS and self.bundle else []), *([self.pack] if self.pack else []), *(["combo"] if self.combo else [])])

    @property
    def certainty(self) -> float:
        """Cât de sigur știm ce produs e (0–1): cod de producător sau model complet, fără lipsuri."""
        if not self.identifiable or self.accessory:
            return 0.0
        base = 0.97 if self.ean or self.coded else 0.92 if self.codes else 0.75
        return round(max(0.3, base - 0.2 * len(self.gaps)), 2)

    @property
    def high_risk(self) -> bool:
        return bool(HIGH_RISK & set(self.risks))

    @property
    def broken(self) -> bool:
        return self.condition == "defect"

    @property
    def identifiable(self) -> bool:
        if self.vague or self.mac and not self.accessory and not (self.mac[1] or self.mac[2]):
            return False                         # „MacBook Pro” fără an și fără cip poate valora 800 sau 8.000 lei
        return bool(self.brand and (self.codes or self.variants or any(self.mac)))

    def label(self) -> str:
        return " ".join(x for x in (self.brand, self.model) if x) or "neidentificat"


ZOOM = re.compile(r"(?<![\d.,])(\d{1,3}) ?[-–—‑:/] ?(\d{2,3})(?![\d]|[.,]\d| ?(?:mp|mpx|gb|fps|k|mii|cadre|%|lei|ron|eur|euro|zile|luni|ani|ore|min)\b)", re.I)
PRIME = re.compile(r"(?<![\d.,])(\d{1,3}) ?mm\b", re.I)
WIDE_OPEN = re.compile(r"^[^+\d]{0,14}?(?:f ?/? ?|1 ?: ?)?(\d(?:[.,]\d)?)\b", re.I)
HOW_MANY = re.compile(r"\b(?:(\d|doua|trei|patru|cinci) )?(?:\w+ )?obiective\b")
KIT_GLASS = {"18-55", "28-70", "16-50", "18-45", "15-45", "28-60"}        # obiectivele care vin de obicei în cutie cu aparatul


def lenses(title: str) -> tuple:
    """„Canon R7 + 18-150mm + 50mm f/1.8” → ({"18-150": None, "50": 1.8}, 2). La zoom, diafragma e doar 2.8 (luminos) sau 4 (obișnuit)."""
    got, left = {}, title or ""
    for m in ZOOM.finditer(left):
        lo, hi = int(m[1]), int(m[2])
        if 7 <= lo and 1.4 * lo <= hi <= 800:
            f = WIDE_OPEN.match(re.sub(r"^ ?mm", "", left[m.end():m.end() + 24], flags=re.I))
            f = float(f[1].replace(",", ".")) if f else None
            got[f"{lo}-{hi}"] = None if f is None or not 1 <= f <= 8 else 2.8 if f <= 2.8 else 4
    left = ZOOM.sub(" ", left)
    for m in PRIME.finditer(left):
        if 7 <= int(m[1]) <= 800:
            f = WIDE_OPEN.match(left[m.end():m.end() + 16])
            f = float(f[1].replace(",", ".")) if f else None
            got[m[1]] = f if f and 0.9 <= f <= 8 else None
    n = HOW_MANY.search(norm_text(title))
    said = {"doua": 2, "trei": 3, "patru": 4, "cinci": 5}.get(n[1]) or (int(n[1]) if n[1] and n[1].isdigit() else 2) if n else 1
    return got, max(len(got), said, 1)


def _glass_fit(a: "Identity", b: "Identity"):
    """Cât de sigur sunt aceleași obiective: 0 = la fel, 0.7 = nu scrie tot, None = b are altceva sau ceva în plus, deci nu e reper pentru a."""
    if a.bundle != b.bundle or not a.glass or not b.glass:
        return None
    (mine, n), (his, m) = a.glass, b.glass
    if m > n or set(his) - set(mine) and not (not mine and n == 1 and set(his) <= KIT_GLASS) or any(f and mine.get(k) and f != mine[k] for k, f in his.items()):
        return None
    return 0.0 if mine and set(mine) == set(his) and n == m else 0.7


STROLLERS = {"priam", "mios", "balios", "gazelle", "coya", "melio", "talos", "eezy", "fox", "donkey", "bee", "cameleon", "butterfly", "dragonfly", "kangaroo", "buffalo", "xplory", "trailz", "scoot", "beat"}
# corpuri foto cu obiectiv interschimbabil: fără el valorează mult mai puțin
ILC = re.compile(r"^(?:eos\w*|\d{1,4}d[sx]?|r\d{1,2}\w?|m\d{1,3}|d\d{1,4}\w?|z\d{1,2}\w*|a\d{1,4}\w*|fx\d+|zve\d+|x-?(?:t|e|s|h|pro)\d+\w*|gh\d\w*|g\d{1,3}|s\d\w*|gfx\w*)$")
# linii de produs fără cod numeric, dar care identifică produsul („Dyson Airwrap”, „DeLonghi Magnifica S”)
LINES = {
    "dyson": {"supersonic", "airwrap", "airstrait", "corrale"},
    "bugaboo": {"butterfly", "donkey", "fox", "cameleon", "bee", "ant", "runner", "dragonfly", "kangaroo", "buffalo"},
    "cybex": {"priam", "mios", "balios", "gazelle", "coya", "melio", "orfeo", "libelle", "eezy", "beezy", "talos", "sirona", "solution", "cloud", "aton", "anoris", "pallas"},
    "dji": {"mobile", "pocket", "action", "ronin", "osmonano", "fpv", "avata"}, "garmin": {"fenixe", "instincte"},
    "bose": {"quietcomfort", "soundlink", "soundtouch"},
    "maxi-cosi": {"axxis", "axissfix", "pearl", "titan", "tobi", "pebble", "cabriofix", "rodi", "rodifix", "kore", "mica", "marble", "coral", "adorra", "zelia", "lara", "leona", "nova"},
    "britax": {"dualfix", "trifix", "kidfix", "advansafix", "swingfix", "evolvafix", "safeway"},
    "stokke": {"xplory", "scoot", "trailz", "beat", "flexi", "sleepi"},
    "jbl": {"onthego", "partybox", "boombox", "xtreme", "charge", "flip", "pulse", "clip"},
    "lenovo": {"legiongo", "legiongos"}, "asus": {"ally", "allyx"}, "canon": {"eosr", "eosrp"},
    "delonghi": {"magnifica", "dedica", "eletta", "dinamica", "lattissima", "primadonna", "rivelia", "specialista"},
}
for _b, _v in brands.LINES.items():
    LINES[_b] = LINES.get(_b, set()) | _v
LINE_TRIM = {"t", "z", "g", "m", "x", "lux", "twist", "ultimate", "encore", "stage", "on", "the", "club", "essential", "pro", "r", "evo", "start", "smart", "s", "explore", "touch", "arte", "maestro", "prestigio", "one", "complete", "long", "origin"}
ALIAS = {"deebot": "ecovacs", "psp": "sony", "ninebot": "segway", "aovopro": "aovo", "iphone": "apple", "ipad": "apple", "macbook": "apple", "galaxy": "samsung", "redmi": "xiaomi",
         "playstation": "sony", "ps5": "sony", "ps4": "sony", "vw": "volkswagen", "rtx": "nvidia", "ryzen": "amd",
         "pixel": "google", "switch": "nintendo", "poco": "xiaomi", "airpods": "apple", "imac": "apple", "roomba": "irobot", "bravia": "sony", "gshock": "casio", "mavic": "dji",
         "rog": "asus", "forerunner": "garmin", "fenix": "garmin", "airwrap": "dyson", "airstrait": "dyson", "quietcomfort": "bose", "partybox": "jbl", "boombox": "jbl", "lumea": "philips", "lattego": "philips", "magnifica": "delonghi",
         "rockhopper": "specialized", "stumpjumper": "specialized", **dict.fromkeys("thinkpad ideapad legion thinkbook legiongo legiongos".split(), "lenovo"), **dict.fromkeys("elitebook probook zbook elitedesk prodesk".split(), "hp"),
         **dict.fromkeys("latitude vostro inspiron optiplex alienware".split(), "dell"), **dict.fromkeys("vivobook zenbook expertbook".split(), "asus")}
BRANDS += [w for w in ALIAS if w not in BRANDS]             # „ThinkPad T480”, „Forerunner 955”: marca se știe din numele liniei
UNIT_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s+(gb|tb|cc|cp|hp|w|v|mah|mm|cm|inch|kg|ah)\b")
GEN_RE = re.compile(r"\b(?:mark|mk)\s*(ii|iii|iv|v|vi|\d)\b|\bgen(?:eratia|eration)?\s*(\d)\b")
PHRASES = [(re.compile(r"\bseri(?:es|a|e)\s+([xs]|\d{1,2})\b"), r"series\1"), (re.compile(r"\b(?:modded|modata|hackuit\w*|jailbreak)\b"), "modat"), (re.compile(r"\bplaystation\s*(\d)\b"), r"ps\1"), (re.compile(r"\bps\s+(\d)\b"), r"ps\1"),
           (re.compile(r"\bsony\s+ps(\d)\b"), r"ps\1")]
# defecte descrise fără cuvântul „defect” (audit C2)
BROKEN_RE = r"\b(defect\w*|nefunctional\w*|nu (porneste|functioneaza|merge|incarca|aprinde|se aprinde)|pentru piese|piese|dezmembr\w*|blocat\w*|icloud|spart\w*|sparta|crapat\w*|fisurat\w*|ars\w*|inundat\w*|udat\w*|lovit\w*|dung[ai]|tamper|imagine|pixeli morti|dead pixel|bootloop|resetat|nu citeste|ecran negru|display spart|lipsa (?:sticla|geam\w*|capac\w*|display\w*|ecran\w*|camera)|baterie umflata|umflat\w*|cu probleme|problema|probleme|necesita reparatie|de reparat|reparatie|broken|(?:spare|for) parts)\b"


def _accessory_context(words: list, brand: str = "") -> str:
    """Accesorii pe care lista de cuvinte nu le prinde: după expresie, după primul cuvânt, după „pentru <marcă>”."""
    t = " ".join(words)
    m = ACC_PHRASE.search(t)
    if m and not (set(t[:m.start()].split()[-2:]) & CONJ):
        return m.group(1).replace(" ", "")
    if brand in PERIPH and GEAR.search(t):
        return ""
    if re.search(r"\baccesorii (?:pt|pentru|de)\b|\b(?:navigation|motion|move) (?:\w+ ){0,2}controller", t) and "consola" not in words:
        return "accesorii"
    lead = [w for w in words if w not in FILLER or w == "cutie"]
    if lead and lead[0] in ACC_FIRST and not _whole(lead[0], brand, t):
        return lead[0]
    for i, w in enumerate(words[:-1]):
        # „bol pentru Thermomix”; NU „iPhone 14 pentru piese” sau „vând pentru că …”
        if w in ("pentru", "pt", "compatibil", "compatibila", "compatibile") and i:
            nxt = [x for x in words[i + 1:i + 3] if x not in DEVICE_NOUN]
            if nxt and (nxt[0] in BRANDS or nxt[0] in ALIAS):
                return "pentru"
    if {"gsm", "mobile", "store"} & set(words[:3]):
        return ""                                            # „ATS GSM iPhone 11”: numele magazinului
    if re.search(r"\b(?:of|the|and|from|world|legends?|chronicles|remastered|deluxe edition)\b.*\b(?:nintendo|switch|ps[45]|xbox)\b", t) and "consola" not in words:
        return "joc"                                         # „Lies of P nintendo switch 2”
    di = next((i for i, w in enumerate(words) if w in DEVICES or re.match(r"^ps[45]$", w)), None)
    if di and not {"amanet", "shop", "magazin"} & set(words[:di]):
        extra = [w for w in words[:di] if w not in FILLER and w not in LEAD_OK and len(w) > 2 and not w.isdigit()]
        if len(extra) >= 2:
            return "context"
    return ""


PC_WORDS = re.compile(r"\b(pc|desktop|calculator|sistem|unitate|laptop|notebook|workstation)\b")
GPU_RE, CPU_RE = re.compile(r"\b(rtx|gtx|radeon|rx ?\d{3,4})\b"), re.compile(r"\b(ryzen|intel|i[3579])\b")


GPU_CHIP = re.compile(r"\b(rtx|gtx|rx|gt|quadro|arc) ?([a-z]?\d{3,4})\b(?: (ti super|ti|super|xtx|xt|gre))?")
CPU_CHIP = re.compile(r"\b(?:(ryzen|r[3579])(?: (?:[3579]|threadripper))?(?: pro)? (\d{4}[a-z0-9]{0,3})|(?:core )?(?:i([3579])|ultra ([579])) ?(\d{3,5}[a-z]{0,2})|(i[3579]) gen ?(\d{1,2}))\b")
CPU_OLD = re.compile(r"\b(?:pentium|celeron|xeon|athlon) (?:gold |silver |e\d )?([a-z]{0,2}\d{3,5}\w{0,2})\b")


def _computer(idt: Identity, t: str):
    """Placa video sau procesorul singur ≠ calculatorul care le conține. Un PC e definit de procesor + placă video, nu de marcă."""
    pc = not re.search(r"\bprocesor\w*\b|\b(?:volan|mouse|tastatura|casti|joystick|controller|microfon|webcam|boxe)\b", t) and re.search(r"\b(?:desktop|calculator|workstation)\b|\bpc\b(?! ?\d)|\b(?:unitate|sistem) (?:centrala|pc|gaming|desktop|calculator|office|birou)\b", t) and not re.search(r"\bpentru (?:pc|calculator|desktop)\b|\b(?:sursa|sursa alimentare|carcasa|cooler|ventilato\w*|hard|case) (?:de )?(?:pc|calculator|desktop)\b", t)
    build = re.search(r"\b(?:sursa|placa de baza|[bxzah]\d{3}[am]?|\d{3,4}w)\b", t)
    lap = re.search(r"\b(laptop\w*|notebook)\b", t) or idt.brand in MAKERS and FAMILY.search(t) and not (pc or build)
    gpu, cpu = GPU_CHIP.search(t), CPU_CHIP.search(t)
    if lap and gpu and not cpu and not re.search(r"\b(?:laptop\w*|notebook|i[3579]|ryzen|intel)\b", t) and ("placa video" in t or gpu.start() < 14 and not (idt.ram or idt.sizes or idt.storage)):
        lap = None                                           # „RTX 3070 Ti Asus TUF”
    missing = re.search(r"\bfara (?:placa )?(?:video|ram|memori\w*|ssd|hdd|hard|procesor|sursa|gpu|disk)\b", t)
    if missing and (lap or pc or gpu and cpu):
        idt.vague = "calculator incomplet"
    if lap:
        idt.system = "laptop"
        if idt.brand != "lenovo" or re.search(r"\bi[3579](?: \w+)? gen", t):
            idt.gen = set()                                  # „i5 gen 8” e generația procesorului, nu a laptopului
        if gpu:
            idt.codes -= {gpu[2], gpu[1] + gpu[2]}           # placa video dintr-un laptop nu e modelul laptopului
            idt.variants -= set((gpu[3] or "").split())
        if idt.brand in COMPONENT:
            idt.vague = idt.vague or "laptop fără marcă și model"
        return
    if pc or gpu and cpu:
        idt.system = "calculator"
        own = idt.codes - {"3", "5", "7", "9"} - {x for m in CPU_PART.findall(t) for x in m if x} - ({gpu[2], gpu[1] + gpu[2]} if gpu else set()) - ({cpu[2] or cpu[5]} if cpu else set())
        if idt.brand in MAKERS - BOARD_MAKERS - {"samsung"} and (own or not (gpu and cpu)):       # HP EliteDesk 800 G1: are model propriu
            return
        idt.brand = "pc"
        idt.codes = {x for x in (gpu and gpu[1] + gpu[2] + (gpu[3] or "").replace(" ", ""), cpu and "cpu" + (cpu[2] or cpu[5] or (cpu[6] or "") + "g" + (cpu[7] or ""))) if x}
        idt.variants, idt.gen = set(), set()
        idt.maker = ("amd" if cpu[1] else "intel") if cpu else ""      # i7-2600 (2011) ≠ Ryzen 5 2600 (2018)
        if not (gpu and cpu):
            idt.vague = idt.vague or "calculator fără procesor și placă video exacte"
        return
    if gpu and (idt.brand in COMPONENT | BOARD_MAKERS or not idt.brand and (gpu.start() < 14 or "placa video" in t)) and not re.search(r"\b(suport|cooler|backplate|bloc|ventilator\w*|riser|cutie)\b", t):
        idt.maker = idt.brand if idt.brand not in COMPONENT else ""
        idt.brand = "amd" if gpu[1] == "rx" else "intel" if gpu[1] == "arc" else "nvidia"
        idt.codes, idt.variants = {gpu[2]}, set((gpu[3] or "").split())
        idt.gen = set()
        idt.nouns -= {"monitor"}
        if not idt.codes & GPU_SIZES:
            idt.storage = set()                              # are o singură mărime de memorie, deci nu e o variantă
    elif not idt.brand and cpu and re.search(r"\b(?:procesor|cpu)\b", t):
        idt.brand, idt.codes, idt.variants = "amd" if cpu[1] else "intel", {cpu[2] or cpu[5] or (cpu[6] or "") + "g" + (cpu[7] or "")}, set()
    elif idt.brand not in COMPONENT and re.search(r"\bplaca video\b", t):
        idt.system = "placa"
    elif idt.brand in COMPONENT and cpu:
        idt.codes = {cpu[2] or cpu[5] or (cpu[6] or "") + "g" + (cpu[7] or "")}
        idt.variants -= {"ultra", "pro"}
    elif idt.brand in COMPONENT:
        old = CPU_OLD.search(t)
        idt.codes = {old[1]} if old else set()
        if not old:
            idt.vague = idt.vague or "componentă fără model"


BOARD_MAKERS = {"asus", "msi", "gigabyte", "zotac", "asrock", "razer", "corsair", "xfx", "sapphire", "palit", "powercolor", "inno3d", "gainward", "kfa2", "pny", "evga", "colorful"}
KINDS = [("ceas", re.compile(r"\b(watch|smartwatch)\d{0,2}\b")), ("tableta", re.compile(r"\b(ipad|tab|pad|tablet\w*)\d{0,2}\b|\btaba\d+x\d\b")), ("casti", re.compile(r"\b(airpods|buds|casti)\d?\b"))]
COMBO = re.compile(r"\b(combo|fly more)\b")
# ce fel de obiect e: două titluri care spun lucruri diferite nu pot fi același produs („aparat de ras Seria 3000” ≠ „cafetieră Seria 3000”)
NOUNS = [(k, re.compile(rf"\b(?:{rx})\b")) for k, rx in [
    ("ras", r"aparat\w* (?:electric )?de (?:ras|tuns|barbierit)|barbierit|shaver|oneblade|trimmer|masina de tuns (?:parul|barba)"), ("epilator", r"epilator\w*|ipl"), ("cafea", r"cafetier\w*|espressor\w*|espresor\w*|expresor\w*|expressor\w*|coffee|lattego"),
    ("friteuza", r"air ?fryer|friteuz\w*"), ("periuta", r"periut\w*|sonicare|irigator\w*"), ("uscator", r"uscat(?:or|oare)\w*|feon|foehn|hair ?dryer"), ("placa par", r"placa de (?:par|indreptat)|ondulator\w*|airwrap|airstrait"), ("volan", r"volan\w*|steering wheel"), ("memorie", r"memorii? ram"), ("aspirator", r"aspirator\w*|(?:robot\w* (?:de )?)?aspirare|vacuum"), ("calcat", r"(?:fier|statie) de calcat"), ("casti", r"cast[ii]|casti|headset|headphones|earbuds|airpods|buds"), ("boxa", r"box[ae]|speaker\w*"), ("soundbar", r"soundbar\w*"),
    ("tv", r"tv|televizor\w*"), ("monitor", r"monitor\w*"), ("proiector", r"(?:video)?proiector\w*"), ("mouse", r"mouse"), ("trackpad", r"trackpad"), ("tastatura", r"tastatura|keyboard"), ("consola", r"consol\w*|handheld"), ("drona", r"dron[ae]"),
    ("trotineta", r"trotinet\w*|scooter"), ("bicicleta", r"biciclet\w*|mtb|e ?bike"), ("carucior", r"carucior\w*|stroller"), ("scaun auto", r"scaun\w* auto|isofix|scoica auto"), ("navigatie", r"navigati\w*|navigator|cockpit|ceasuri (?:de bord|digitale)"),
    ("ceas", r"ceas|smartwatch|watch"), ("docking", r"dock\w*(?: station)?"), ("imprimanta", r"imprimant\w*|printer|multifunctional\w*"), ("obiectiv", r"obiectiv\w*|lens"), ("drujba", r"drujb\w*|motofierastrau"), ("motocoasa", r"motocoas\w*|trimmer gazon"),
    ("generator", r"generator\w*"), ("frigider", r"frigider\w*|combina frigorifica|congelator\w*"), ("spalat rufe", r"masin\w* de spalat (?:rufe|vase)"), ("placa video", r"placa video"), ("placa de baza", r"placa de baza"), ("ssd", r"ssd"), ("hdd", r"hdd|hard ?disk"),
    ("amplificator", r"amplificator\w*|receiver|amplituner"), ("casetofon", r"(?<!steam )deck|casetofon"), ("aragaz", r"aragaz|plita|cuptor"), ("robot", r"robot de bucatarie|thermomix")]]
# piese și accesorii auto: „Navigație Octavia 2” nu e o Octavia 2
CAR_PART = re.compile(r"\b(navigati\w*|radio\w*|casetofon|unitate|ceasuri|cockpit|volan\w*|jant[ae]|anvelop\w*|motor|cutie|far|faruri|stop|stopuri|bar[ai]|capota|portbagaj|modul\w*|calculator|camer[ae]|interfata|carplay|sd|harti|oglin\w*|scaun\w*|plansa|airbag\w*|"
                      r"turbin\w*|injecto\w*|alternator\w*|electromotor\w*|pompa|amortizo\w*|etrier\w*|covoras\w*|carlig|grila|eleron|retrofit|activare|codare|diagnoza|tester|cheie|breloc|motoras|aripa|aripi|usa|usi|haion|parbriz|luneta|praguri|ornament\w*|"
                      r"emblema|capace|hus[ae]|prezoane|macara|broasca|compresor\w*|sonda|catalizator\w*|radiator\w*|ventilator\w*|senzor\w*|chiulasa|volanta|ambreiaj|planetara|fuzeta|rulment\w*|piese|telescoape|bancheta|tapiterie|display|ecran|bord)\b")
CAR_SPEC = re.compile(r"\b(xenon|piele|trapa|incalzire|\d{3}[di]|\d{2,3} ?(?:cp|cai|hp)|tdi|tsi|tfsi|dci|hdi|cdi|cdti|crdi|jtd|mpi|diesel|benzina|motorina|hybrid|automat[a]?|automatic|break|combi|sedan|hatchback|facelift|\d+ ?km)\b")
# cuvinte care, puse ÎNAINTEA mărcii, arată o piesă, un serviciu sau un consumabil
PART_LEAD = {"racire", "ansamblu", "sasiu", "cadru", "cadrul", "brat", "bratul", "brate", "cot", "coturi", "shifter", "schimbator", "racord", "bobina", "stator", "alternator", "electromotor", "releu", "carena", "carene", "rezervor", "esapament", "chiulasa", "chiuloasa", "pinion", "arc", "cilindri", "set-motor", "regulator", "alimentator", "alimentatoare", "transformator", "diafragma", "membrana", "difuzor", "difuzoare", "cuie", "cuier", "maner", "manere", "pedale", "ghidon", "furca", "telescoape", "interfata", "deblocare", "decodare", "service", "reparatii",
             "reparatie", "filmari", "filmare", "fotografii", "inchiriez", "inchiriere", "portbagaj", "reductor", "carburator", "cilindru", "ambielaj", "rotor", "stator", "carbuni", "intrerupator", "mandrina", "tester", "diagnoza", "emblema", "autocolante", "stickere", "invelitoare", "angrenaj", "garnitura", "garnituri", "rezistenta", "termostat", "motoras", "curelusa", "cheder", "balama", "balamale", "raft", "sertar", "electrovalva", "pinioane"}
GIVEN = {"bonus", "cadou", "inclus", "inclusa", "incluse", "inclusiv", "include", "contine", "ofer", "primesti", "gratis"}
PART_WORDS = {"display", "ecran", "carcasa", "capac", "baterie", "baterii", "acumulator", "acumulatori", "tastatura"}
JEWEL = {"rolex", "omega", "tissot", "seiko", "casio", "longines", "hamilton", "certina", "citizen", "tudor", "breitling"}
COMPONENT = {"intel", "amd", "nvidia"}                       # marca unei componente, nu a aparatului
STRONG = re.compile(r"^(?=[a-z]*\d+[a-z0-9]*$)(?=.*[a-z])(?=(?:.*\d){2})[a-z0-9]{5,}$")
SEG = re.compile(r"\s-\s|\s-$|[|;()\[\]!]+|,(?!\d)|\s/|/\s|/(?=[a-z]{3})|:\s")
SKU = re.compile(r"^(?:sm)?[a-z]\d{3,4}[a-z]{1,8}\d?$|^m[a-z]{2}\d{2}[a-z]{0,2}$|^a\d{4,5}$|^(?:sm)?[a-z]\d{3}[a-z]?$|^[a-z]{2,3}\d{4}[a-z]{0,2}$|^\d{5,}\w*$")
JOINABLE = re.compile(r"^\d{1,4}[a-z]{0,2}$")


def _norm(text: str) -> str:
    return re.sub(r"\bpromax\b", "pro max", UNIT_RE.sub(r"\1\2", norm_text(text)))


def _brand(words: list) -> tuple:
    """(marca, celelalte mărci din titlu). Marca unei componente („Intel”, „RTX”, motorul „Bosch”) nu e a aparatului."""
    t = " ".join(words)
    first = next(((t.find(k), v) for k, v in MULTI.items() if re.search(rf"\b{k}\b", t)), None)
    hits = []
    for i, w in enumerate(words):
        if w not in BRANDS or w in PAIRED or w == "switch" and NOT_NINTENDO.search(t):                   # „black”, „deck”, „can”: doar în perechea lor
            continue
        b = ALIAS.get(w, w)
        if w == "beats" and "apple" not in words and len(words) > i + 1 and words[i + 1].isdigit():
            continue
        if w == "hp" and any(x not in MAKERS | COMPONENT for _, x in hits):
            continue                                         # „Surron Ultra Bee HP”: varianta cu putere mare, nu calculatoarele HP
        if b in ("bosch", "yamaha", "garmin") and BIKE_NOUN.search(t) or b == "honda" and "motor honda" in t:
            continue                                         # motorul bicicletei sau senzorul, nu marca ei
        hits.append((i, b))
    main = [b for _, b in hits if b not in COMPONENT]
    if re.search(r"\bsurface (?:pro|go|laptop|book|duo|studio)\b", t):
        first = (0, "surface")                               # Microsoft Surface; „microsoft” apare și la Xbox
    for house, own in (("huawei", "honor"), ("xiaomi", "roborock"), ("xiaomi", "dreame")):
        if house in main and own in main:                    # „Huawei Honor X7b”, „Xiaomi Roborock S6”: marca produsului e a doua
            main = [own] + [b for b in main if b not in (house, own)]
    if "thermomix" in main:
        main = ["thermomix"] + [b for b in main if b not in ("thermomix", "vorwerk")]
    lens = next((b for b in main if b in LENS), None)
    if lens and (cam := next((i for i, b in hits if b in CAMERAS), None)) is not None and cam < (at := next(i for i, b in hits if b in LENS)):
        # „Sony Handycam … Carl Zeiss”: obiectivul e al camerei. „Sony A6400 și Sigma 30mm”: se vinde aparatul, cu tot cu obiectiv. „Sony Zeiss 35mm” rămâne obiectiv
        if BODY.search(" ".join(words[cam + 1:at])) or not FOCAL.search(t) and not re.search(r"\bobiectiv|\blens\b", t):
            lens, main = None, [b for b in main if b not in LENS]
    if lens:                                                 # „Tamron 28-75 pentru Sony”: marca e a obiectivului
        main = [lens]
    gear = next((b for b in main if b in PERIPH), None)
    if gear and set(main) - {gear} <= {"xbox", "sony", "nintendo"} and GEAR.search(t) and not re.search(r"\bconsol\w*\b", t):       # „Volan Logitech G29 pentru PS5 și PC”
        main = [gear]
    if first:
        main = [first[1]] + [b for b in main if b not in first[1].split()]
    names = list(dict.fromkeys(main))
    return (names[0], names[1:]) if names else (brands.find(words) or hits[0][1] if hits else brands.find(words), [])


NOT_NINTENDO = re.compile(r"\b(tastatur\w*|keyboard|mecanic\w*|ethernet|gigabit|porturi|poe|cisco|mikrotik|ubiquiti|retea|managed|kvm|hdmi)\b")      # „switch” de tastatură sau de rețea
WATCH = re.compile(r"\bwatch (?:series|seria|serie|s) ?(\d{1,2})\b")      # „Apple Watch seria 9” = „Apple Watch 9”
FOCAL = re.compile(r"\b(\d{2,3})(?:\s?-\s?(\d{2,3}))?\s?mm\b")
APERTURE = re.compile(r"\bf\s?/?\s?(\d(?:[.,]\d)?)")
LENS = {"sigma", "tamron", "samyang", "tokina", "viltrox", "laowa", "zeiss"}
BODY = re.compile(r"\b(?:a ?\d{1,4}[a-z]{0,2}|alpha|eos|\d{1,4}d[sx]?|d ?\d{1,4}[a-z]?|z ?(?:\d{1,2}|fc|f)|x ?[tehs] ?\d{1,2}|r\d{1,2}|m\d{1,3}|rx ?\d{1,3}|zv ?e\d+|s\d{1,2}|gh\d)\b")      # codul unui aparat foto
PAIRED = {"black", "decker", "steam", "deck", "can", "am", "santa", "cruz", "maxi", "cosi"}
BIKE_NOUN = re.compile(r"\b(biciclet\w*|e ?bike|mtb|fully|full ?suspens\w*|cube|haibike|scott|ktm|trek|giant|specialized|canyon|merida|orbea|cannondale|kross)\b")
SAME_HOUSE = ({"vorwerk", "thermomix"}, {"segway", "xiaomi"}, {"piaggio", "vespa"}, {"apple", "beats"}, {"kukirin", "kugoo"})
INSIDE = re.compile(r"\b(?:ssd|hdd|ram|display|ecran|memorie|procesor|placa|motor|baterie|acumulator\w*|celule|incarcator\w*|sunet|audio|sound|by|frane|furca|schimbator|husa|folie|boxe|casti|difuzoare|compatibil\w*|pentru)(?: \w+){0,2} $")


def _several(brand: str, others: list, t: str) -> bool:
    """Două mărci principale în titlu: un lot sau o listă de cuvinte-cheie. „SSD Samsung” într-un laptop Dell nu contează."""
    if not others or brand == "lego":
        return False
    words = [k for k in BRANDS if ALIAS.get(k, k) in others]
    far = [m for w in words for m in re.finditer(rf"\b{re.escape(w)}\b", t) if not INSIDE.search(t[:m.start()])]
    return bool(far) and not any({brand, *others} <= h for h in SAME_HOUSE)


PRO_CHIP = {"1": 2021, "2": 2022, "4": 2024, "5": 2025}
PRO_GEN = {False: {1: 2018, 2: 2020, 3: 2021, 4: 2022}, True: {1: 2015, 2: 2017, 3: 2018, 4: 2020, 5: 2021, 6: 2022}}      # 11 inch, apoi 12,9 inch


def _ipad(t: str, T) -> set:
    """iPad: linia și generația (din număr, cip sau an). „iPad 10.2” a fost vândut în trei generații, deci nu ajunge."""
    t0 = f"{t} {' '.join(x.replace('.', ' ') for x in T.inch)}"
    t = re.sub(r"\b(7 9|8 3|9 7|10 2|10 5|10 9|12 9)\b", " ", re.sub(r"(?<=[a-z])(?=1[012] [259]\b)", " ", t))      # „iPad 9.7”, „Pro12,9”: ecranul, nu generația
    big = bool(re.search(r"\b12 9\b|\b13\b", t0)) if re.search(r"\b(?:11|12 9|13)\b", t0) else None
    line = next((x for x in ("pro", "air", "mini") if re.search(rf"\b{x}\b", re.sub(r"\ba1[05789]x? pro\b|\ba20 pro\b", "a17", t))), "")
    chip = re.search(r"\bm([1-9])\b", t)
    gen = re.search(r"\bgen\w* ?(?:a ?)?([1-9])\b", t) or re.search(r"\b([1-9])(?:st|nd|rd|th)? ?gen\w*\b", t)
    if line == "pro" and (chip and chip[1] in PRO_CHIP or gen and big is not None):
        y = PRO_CHIP.get(chip[1]) if chip else PRO_GEN[big].get(int(gen[1]))
        if y:
            return {"ipadpro" + {2021: "m1", 2022: "m2", 2024: "m4", 2025: "m5"}.get(y, str(y))}
    if line in ("pro", "air") and chip:
        g = {"air": {"1": "5", "2": "6", "3": "7", "4": "8"}}.get(line, {}).get(chip[1])
        return {f"ipad{line}{g or 'm' + chip[1]}"}
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)? ?gen\w*\b|\bgen\w* ?(?:a ?)?(\d{1,2})\b|\bipad (?:pro |air |mini )?(\d{1,2})(?:th)?\b(?! ?(?:inch|gb))", t)
    n = next((int(x) for x in m.groups() if x), 0) if m else 0
    if line in ("pro", "air") and n in (9, 10, 11, 12, 13):
        n = 0                                                # aici 11 și 13 sunt mărimea ecranului
    year = re.search(r"\b(20[12]\d)\b", t)
    if not n and year:
        n = {"": {2017: 5, 2018: 6, 2019: 7, 2020: 8, 2021: 9, 2022: 10, 2025: 11}, "air": {2013: 1, 2014: 2, 2019: 3, 2020: 4, 2022: 5, 2024: 6, 2025: 7}, "mini": {2019: 5, 2021: 6, 2024: 7}}.get(line, {}).get(int(year[1]), 0)
        if line == "pro" and int(year[1]) >= 2015:
            return {"ipadpro" + {"2021": "m1", "2022": "m2", "2024": "m4", "2025": "m5"}.get(year[1], year[1])}
    if not n and (a := re.search(r"\ba(1[0-9]|20)\b", t)):
        n = {"": {"12": 8, "13": 9, "14": 10, "16": 11}, "mini": {"15": 6, "17": 7, "20": 8}, "air": {"14": 4}}.get(line, {}).get(a[1], 0)
    return {f"ipad{line}{n}"} if n else set()


PERIPH = {"akko", "ducky", "epomaker", "monsgeek", "nuphy", "logitech", "razer", "corsair", "steelseries", "hyperx", "keychron", "thrustmaster", "fanatec", "moza", "redragon", "roccat", "cherry", "glorious", "wooting"}
GEAR = re.compile(r"\b(volan\w*|tastatur\w*|keyboard|mouse|joystick|casti|headset|pedale|controller\w*|maneta)\b")
SEATS = re.compile(r"\b(cloud|aton|cabriofix|pebble|coral|marble|rock|citi|baby ?safe|i ?snug|i ?gemm|primo ?viaggio|doona|cosmo|i ?level)\b")


def _whole(word: str, brand: str, t: str) -> bool:
    """Cuvântul e de accesoriu, dar la marca asta e chiar produsul: volan Logitech G29, tastatură Corsair K100, scoică Cybex Cloud Z."""
    return word == "obiectiv" and brand in LENS | CAMERAS and bool(FOCAL.search(t)) or brand in PERIPH and word in {"tastatura", "keyboard", "volan", "joystick", "controller", "manete", "maneta", "stand", "dock"} or word in ("scoica", "scoici") and bool(SEATS.search(t)) and not re.search(r"\b(priam|balios|gazelle|carucior\w*|landou\w*|sport)\b", t)


# „Cd PS4 Minecraft” e un joc, „Camera VR PS4” un accesoriu; „PS5 disc edition” și „PS4 cu cameră” rămân console
CONSOLE_THING = re.compile(r"^(?:vand |un |o |lot |pachet )?(?:(?P<joc>cduri|discuri|(?:cd|dvd|disc|blu ?ray)(?: uri)?)(?! (?:edition|version|editie|versiune|drive|slim))|(?P<camera>camera)(?: (?:vr|video|web|foto|pentru|pt|sony))*(?= (?:ps ?\d|playstation|play station|xbox|kinect)))\b")
CONSOLE_WORD = re.compile(r"\b(?:ps ?\d|playstation|play station|xbox|nintendo|switch|wii)\b")
BARE_BODY = re.compile(r"^(?:vand )?corp (?:principal|motor|aspirator|central|cu motor)\b")                # „Corp principal cu motor Dyson V15”: fără perie și tub
TWO_IPHONES = re.compile(r"\biphone (?:\d{1,2}|x[rs]?|se|air)\b(?: \w+){0,4} (?:si|sau|plus) (?:un |vand )?iphone (?:\d{1,2}|x[rs]?|se|air)\b")      # „iPhone 7 și iPhone X”: nu știm la care e prețul
BARE_TUBE = re.compile(r"^(?:\w+ ){0,2}(?:teava|tub|furtun|cap perie|filtru)\b(?: \w+){0,2} aspirator")                                         # „Teava, tub aspirator Dyson V12”
TWO_IPADS = re.compile(r"\bipad (?:\w+ ){0,3}(?:si|sau|plus) (?:\w+ )?ipad\b")


def _accessory(idt: Identity, toks: list, bi) -> str:
    """Cuvântul care arată că se vinde un accesoriu sau o piesă, nu produsul. „cu husă”, „+ husă”, „bonus folie” nu contează."""
    words = [w for w, _ in toks]
    model = next((i for i, w in enumerate(words) if bi is not None and i > bi and re.search(r"\d", w)), None)
    after = sum(w in ACC_WORDS for w in words[(model if model is not None else len(words)):])
    for i, w in enumerate(words):
        lead = bi is not None and i < bi
        if w in PART_LEAD and (lead or i == 0) and not (w == "interfata" and "audio" in words[i + 1:i + 2]):
            return w
        if w in ("joc", "jocuri") and lead and "consola" not in words[:i]:
            return w                                         # „Pachet 9 jocuri PS4”: se vând jocurile
        if w not in ACC_WORDS or _whole(w, idt.brand, " ".join(words)) or w == "statie" and not {"incarcare", "andocare", "docking"} & set(words[i + 1:i + 4]):
            continue
        if bi is None and i >= 4 and words[i - 1] not in ("vand", "set"):
            continue                                         # marcă necunoscută, iar cuvântul vine târziu: „Coswheel R19 … baterie 40Ah”
        prev = words[max(0, i - 2):i]
        if any(p in CONJ for p in prev) or (i > 0 and words[i - 1].isdigit() and i > 1) or i > 0 and words[i - 1] == "fara" or GIVEN & set(words[max(0, i - 3):i]):
            continue
        if model is not None and i > model:
            if w in ("baterie", "acumulator") and idt.brand in PHONES and idt.storage and re.match(r"(?:nou|schimbat|inlocuit|original|\d)", (words[i + 1:i + 2] or [""])[0]):
                continue                                     # „iPhone 12 64GB baterie nouă”: telefonul, cu bateria schimbată
            if idt.brand in CONSOLES and w in ("jocuri", "joc", "maneta", "manete", "controller", "controllere"):
                continue
            if idt.brand in MAKERS and w in PART_WORDS and (FAMILY.search(" ".join(words)) or "laptop" in words):
                continue                                     # „ProBook 470 G5 … ecran mare 17 inch”
            if after >= 2:                                   # „… husă, folie, încărcător”: lista a ce primești
                continue
            nxt = words[i + 1] if i + 1 < len(words) else ""
            if toks[i][1] > toks[model][1] and not (w in PART_WORDS and idt.brand in PHONES and "laptop" not in words and nxt in ("original", "originala", "nou", "noua", "swap", "compatibil", "compatibila")):
                continue                                     # „Garmin 955 - …, cutie originală”
        return w
    return ""


def _signature(idt: Identity, T):
    t = _norm(T.text)
    idt.gen |= {"gen" + titles.ROMAN.get(m[1] or m[2], m[1] or m[2]) for m in GEN_RE.finditer(t)}
    t = GEN_RE.sub(" ", t)
    t = re.sub(r"\b(ii|iii|iv)\b", lambda m: (idt.gen.add("gen" + titles.ROMAN[m[1]]), " ")[1], t)
    if idt.brand in BIKES or BIKE_NOUN.search(t):
        t = re.sub(r"\b(?:marim\w*|masura|cadru|size|talie) ?(?:de )?(?:xxs|xs|s|m|l|xl|xxl|\d{2})\b|\b(?:roti|roata) ?(?:de |pe )?(?:2[04679]|27 5|28)\b|\b27 5\b|\bs[1-6]\b", " ", t)
    toks = []
    for i, seg in enumerate(SEG.split(re.sub(r"\b(\d{2}) ?v +- +(?=\d{2,3}\b)", r"\1v-", T.text) if idt.brand == "bosch" else T.text)):
        q = _norm(seg)
        q = re.sub(r"\b(ii|iii|iv)\b", " ", GEN_RE.sub(" ", q))
        if idt.brand in BIKES or BIKE_NOUN.search(t):
            q = re.sub(r"\b(?:marim\w*|masura|cadru|size|talie) ?(?:de )?(?:xxs|xs|s|m|l|xl|xxl|\d{2})\b|\b(?:roti|roata) ?(?:de |pe )?(?:2[04679]|27 5|28)\b|\b27 5\b|\bs[1-6]\b", " ", q)
        if idt.brand == "apple":
            q = WATCH.sub(r"watch \1", q)
        if idt.brand in ("xiaomi", "oneplus"):
            q = re.sub(r"\b(redmi \d{1,2}) ([acs])\b", r"\1\2", re.sub(r"\b(\d{1,2}) t\b", r"\1t", q))       # „Xiaomi 13 T Pro” nu e un 13 Pro; „Redmi 13 C” nu e un Redmi 13
        elif idt.brand == "oppo":
            q = re.sub(r"\breno ?(\d{1,2}) (f|fs|z)\b", r"reno\1\2", q)
        elif idt.brand == "honor":
            q = q.replace("smart watch", "smartwatch")
        if idt.brand in MAKERS:
            q = CPU_TEXT.sub(" ", q)
        if idt.brand == "bosch":                             # GBH 18V-22 ≠ GBH 18V-34 CF; GSR 12V-15 ≠ GSR 12V-15 FC
            q = re.sub(r"\b(g[a-z]{2}) ?(10|12|14|18|36) ?v ?(?:li )?(\d{2,3})(?: ?(x|c|cf|fc|hx|rc|ec|h|f|b|pc|ch|s|p|n|k))?\b(?! ?(?:ah|nm|mm))", lambda m: f"{m[1]}{m[2]}v{m[3]}{m[4] or ''}", q)
        elif idt.brand == "lenovo":
            q = re.sub(r"\blegion pro (\d)\b", r"legion pro\1", q)      # Legion Pro 5 (din 2023) ≠ Legion 5 Pro
        for rx, rep in PHRASES:
            q = rx.sub(rep, q)
        toks += [(w, i) for w in q.split()]
    words = [w for w, _ in toks]
    bi = next((i for i, w in enumerate(words) if w in BRANDS and w not in PAIRED or w in ALIAS), None)
    if bi is None and idt.brand:
        bi = next((i for i, w in enumerate(words) if w in brands.WORDS_OF.get(idt.brand, ())), None)
    idt.accessory = _accessory(idt, toks, bi) or _accessory_context(words, idt.brand)
    text = " ".join(words)
    if not idt.accessory and idt.brand in CONSOLES and (m := CONSOLE_THING.match(text)) and CONSOLE_WORD.search(text):
        idt.accessory = m.lastgroup
    elif not idt.accessory and (m := BARE_TUBE.search(text)):
        idt.accessory = "piesa de aspirator"
    elif not idt.accessory and BARE_BODY.search(text) and idt.brand not in CAMERAS:
        idt.accessory = "corp"
    elif not idt.accessory and (TWO_IPADS.search(text) or TWO_IPHONES.search(text)):
        idt.accessory = "mai multe modele"
    rx = MULTI_MODEL[0] if "iphone" in words else MULTI_MODEL[1] if idt.brand == "dyson" else MULTI_MODEL[2] if idt.brand == "samsung" else None
    if rx and not idt.accessory and len(set(rx.findall(" ".join(words[words.index("iphone"):]) if "iphone" in words else text))) >= 2:
        idt.accessory = "mai multe modele"
    if idt.brand == "bosch" and not idt.accessory and len({w[:3] if w[3:4].isdigit() else w for w in words} & BOSCH_FAMILY) >= 2 or len({w for w in words if re.fullmatch(r"g[a-z]{2}\d{2}v\d+[a-z]*", w)}) >= 2:
        idt.accessory = "mai multe modele"                   # lot GBH + GSR; „iPhone 12/14/15”: nu știm la care e prețul
    full = text + " " + _norm(T.extra)
    if BODY_RE.search(full):
        idt.bundle = "corp"
    elif KIT_RE.search(full):
        idt.bundle = "kit"
    _codes(idt, _join(toks, idt), words)
    _query(idt, words, bi)


def _join(toks: list, idt: Identity) -> list:
    """Lipește „ms 251” → ms251, „mini 3” → mini3, „charge 5” → charge5, doar în aceeași bucată de titlu."""
    out, i = [], 0
    while i < len(toks):
        w, seg = toks[i]
        nxt = toks[i + 1][0] if i + 1 < len(toks) and toks[i + 1][1] == seg else ""
        if w in ("wh", "wf") and nxt[:4] == "1000":
            out.append((w + nxt, seg))                       # WH-1000XM5 (peste ureche) ≠ WF-1000XM5 (în ureche)
            i += 2
            continue
        year = nxt.isdigit() and 1990 <= int(nxt) <= 2035
        if idt.brand in BIKES and nxt in ("20", "24", "26", "27", "28", "29"):
            out.append((w, seg))
            i += 1
            continue
        short = w.isalpha() and len(w) <= 4 and (w not in NO_JOIN or (idt.brand, w) in (("karcher", "hd"), ("stihl", "km"))) and w not in BRANDS and nxt[:1].isdigit() and len(nxt) <= 5 \
            and not (w in ("max", "plus", "pro", "ultra", "air", "slim", "lite", "fe", "bat", "ram") and nxt.isdigit() and not (w == "air" and idt.brand == "dji"))
        line = w in LINE_WORDS and JOINABLE.match(nxt) and not (w == "air" and idt.brand != "dji")
        if (short or line) and not year and not UNIT_TOKEN.match(nxt) and not STORAGE.match(nxt) and (idt.brand == "bosch" or not VOLTS.match(nxt)):
            out.append((w + nxt, seg))
            i += 2
            continue
        out.append((w, seg))
        i += 1
    return out


def _codes(idt: Identity, toks: list, words: list):
    """Codurile, variantele și mărimile din cuvinte. După ce modelul a fost găsit, numerele din restul titlului nu mai contează."""
    at = None                                                # bucata de titlu în care am găsit modelul
    for j, (w, seg) in enumerate(toks):
        prev = toks[j - 1][0] if j else ""
        nxt = toks[j + 1][0] if j + 1 < len(toks) and toks[j + 1][1] == seg else ""      # „AirPods Pro 3, carcasă”: nu sunt 3 carcase
        late = at is not None and seg > at
        if STORAGE.match(w):
            idt.storage.add(w)
        elif w in ("m12", "m18", "c12", "c14", "c18") and "milwaukee" in words:
            idt.volts.add(w[1:] + "v")                       # M18 e platforma de acumulatori, nu modelul sculei
        elif VOLTS.match(w):
            idt.volts.add(w)
        elif re.match(r"^\d+(?:\.\d+)?(?:mm|inch)$", w):
            idt.sizes.add(w)
        elif UNIT_TOKEN.match(w) or w in ACC_WORDS:
            continue
        elif w in ("64", "128", "256", "512") and idt.brand in PHONES:
            idt.storage.add(w + "gb")                        # „iPhone 15 Pro Max 256”
        elif w in ("ti", "super", "xt", "xtx", "gre") and re.search(r"\d{4}$", prev):
            idt.variants.add(w)                              # RTX 4070 ≠ 4070 Super ≠ 4070 Ti
        elif w.isdigit():
            n = int(w)
            if late or len(w) >= 6 or 1990 <= n <= 2035 or prev in CONJ or nxt in QTY_AFTER or nxt in ACC_WORDS and len(w) <= 2 and prev != "iphone" or len(w) == 1 and any(re.search(r"[a-z].*\d{3}", c) for c in idt.codes):
                continue                                     # „Miele W 3741 1”: cifra rămasă la sfârșit nu e modelul
            idt.codes.add(w)
            at = seg if at is None else at
        elif any(c.isdigit() for c in w) and any(c.isalpha() for c in w):
            if late and not STRONG.match(w):
                continue
            if not re.match(r"^(\d+)(gb|tb)?$", w):
                idt.codes.add(w)
                at = seg if at is None else at
        elif w.startswith("series") and len(w) > 6:
            idt.codes.add(w)                                 # Series X ≠ Series S, Series 8 ≠ Series 7
            at = seg if at is None else at
        elif w == "plus" and idt.brand in CONSOLES:
            continue                                         # „PS5 Pro 2TB plus GTA VI”
        elif w in VARIANTS:
            # „Boombox 4, …, Pro Sound”: departe de model, cuvântul descrie altceva; la telefoane și console rămâne variantă
            if idt.brand in VARIANT_OF.get(w, {idt.brand}) and (not late or idt.brand in PHONES | CONSOLES):
                idt.variants.add(w)
        elif w in LINES.get(idt.brand, ()):
            idt.codes.add(w)
            at = seg if at is None else at
        elif w in LINE_TRIM and prev in LINES.get(idt.brand, ()):
            idt.codes.add(prev + "-" + w)                    # Magnifica S ≠ Magnifica Evo


def _query(idt: Identity, words: list, bi):
    if bi is None:
        return
    after = [w for w in words[bi + 1:] if w.isalpha() and w not in FILLER and w not in VARIANTS
             and w not in BRANDS and w not in ACC_WORDS and len(w) > 2]
    idt.line = after[0] if after else ""
    # interogarea: marca + cuvintele de model în ordinea din titlu (fără stocare și filler)
    keep = [words[bi]]
    for w in words[bi + 1:]:
        if len(keep) >= 6:
            break
        if w == "plus" and idt.brand in CONSOLES:
            continue
        if w in VARIANTS or (w.isalnum() and any(c.isdigit() for c in w) and not STORAGE.match(w)
                             and not UNIT_TOKEN.match(w) and not (w.isdigit() and (len(w) >= 6 or 1990 <= int(w) <= 2035))):
            keep.append(w)
        elif w == idt.line or (w.isalpha() and len(w) <= 4 and w not in NO_JOIN and w not in FILLER and w not in ACC_WORDS):
            keep.append(w)
    idt.query = " ".join(dict.fromkeys(keep)) if len(keep) > 1 else ""


def _short_query(idt: Identity) -> str:
    """Produsul numit într-un singur cuvânt („PlayStation 5”, „Airwrap”) se caută după marcă și cod."""
    if not idt.identifiable or idt.accessory or idt.brand == "pc":
        return ""
    words = [re.sub(r"^(iphone|[a-z]{3,}(?=\d))(x[rs]?|\d+\w?)$", r"\1 \2", c) for c in sorted(idt.codes)[:3]] + sorted(idt.variants)
    return " ".join(["consola" if idt.brand == "sony" and any(c.startswith("ps") for c in idt.codes) else idt.brand, *words])


PLATFORM = r"(?:nintendo )?switch(?: ?2)?(?: edition)?|ps ?[2345]|playstation ?[2345](?: ?pro)?|xbox(?: ?(?:series ?(?:x|s)(?: ?/ ?s)?|one(?: ?[xs])?|360))?|nintendo(?: ?3?ds)?"
CONSOLE = re.compile(r"\b(consol\w*|ps ?[2345]|playstation|xbox|nintendo|switch|bundle|pachet|set|slim|digital|oled|lite|controller\w*|manet\w*|joystick\w*)\b", re.I)
GAME = re.compile(r"\b(gta|grand theft auto|fifa|ea ?fc|fc ?2\d|mario|zelda|pokemon|call of duty|cod|spider ?man|god of war|elden ring|minecraft|forza|gran turismo|resident evil|assassin'?s|hogwarts|mortal kombat|tekken|nba|ufc|f1 ?2\d|need for speed|"
                  r"red dead|rdr ?2?|pes(?: ?20\d\d)|nhl|wwe|madden|battlefield|far cry|watch dogs|dark souls|sekiro|witcher|borderlands|just dance|the sims|crash bandicoot|skyrim|fallout|diablo|rocket league|it takes two|dying light|days gone|ghost of|infamous|bloodborne|nioh|final fantasy|kingdom hearts|"
                  r"silent hill|alan wake|hitman|wolfenstein|titanfall|rainbow six|ghost recon|wrc|moto ?gp|snowrunner|farming simulator|injustice|cyberpunk|the last of us|horizon|uncharted|splatoon|animal crossing|jocuri?|joc)\b", re.I)


IS_CONSOLE = re.compile(r"\b(consol\w*|slim|pro|fat|digital\w*|dis[ck]\w*|controller\w*|manet\w*|jocuri|\d+ ?[gt]b|ssd|hdd|modat\w*|hen|jailbreak|cfi\w*|cuh\w*|standard|lite|oled|series|one|accesorii|cablu\w*|complet\w*|garantie|amanet\w*)\b", re.I)
SALE_WORDS = set("vand vind vanzare schimb urgent ofer pret negociabil stare buna foarte perfecta perfect functional functionala impecabil impecabila nou noua noi sigilat sigilata folosit folosita putin utilizat original originala cutie factura nefolosit deoarece mai ca cu si la in de pe un o il nu cadou copii fara defecte ieftin merge bine".split())


def _foreign_title(c: str) -> bool:
    """„PS4 Berserk and the Band of the Hawk”: un joc. „Un PS4, îl vând că nu-l mai folosesc”: o consolă."""
    if IS_CONSOLE.search(c):
        return False
    rest = [w for w in re.findall(r"[a-z]{2,}", re.sub(rf"\b(?:{PLATFORM}|sony|microsoft)\b", " ", c)) if w not in SALE_WORDS and w not in FILLER and w not in COLORS]
    return len(rest) >= 2 and (bool(set(rest) & {"of", "the", "and", "for", "from", "edition", "remastered", "legends", "world"}) or not set(c.split()) & SALE_WORDS)


def game_for(title: str) -> bool:
    """„Injustice 3 (Nintendo Switch 2)” e un joc; „PlayStation 5 (PS5) Slim” și „PS5 cu GTA 6” sunt console."""
    m = re.match(rf"\s*(.{{2,}}?)\s*[(\[]\s*(?:joc |pentru |for )?(?:{PLATFORM})\s*[)\]]", title, re.I)
    if m and not CONSOLE.search(m[1]):
        return True
    if re.search(r"\bps ?4\b.{0,8}\bps ?5\b|\bps ?5\b.{0,8}\bps ?4\b", title, re.I) and not re.search(r"\bconsol|\b(?:slim|pro|\d+ ?[gt]b|disk|disc)\b", title, re.I):
        return True                               # „Deadpool PS4 PS5”: consola nu e pentru amândouă
    p = re.search(rf"\b(?:{PLATFORM})\b", title, re.I)
    return bool(p and GAME.search(title[:p.start()]) and not CONSOLE.search(title[:p.start()]) and not re.search(r"\bconsol", title, re.I))


@lru_cache(maxsize=60000)
def identify(title: str, description: str = "") -> Identity:
    """Identitatea produsului. Rezultatul e ținut minte și folosit de mai multe ori: se citește, nu se modifică."""
    raw = re.sub(r"(?i)\bamanet\w*\s+[a-z]{1,2}\s?\d+\b", " ", f"{title} {description}")      # „Amanet F28” e magazinul, nu modelul
    raw = re.sub(r"(?i)de['’` ]\s*longhi", "delonghi", raw).replace("+", " plus ")
    t = _norm(raw)
    T = titles.clean(f"{title} {description}" if description else title)
    c = _norm(T.text)
    idt = Identity(ram=set(T.ram), storage=set(T.storage), net=set(T.net), battery=T.battery, extra=T.extra)
    idt.sizes |= {f"{float(x):g}inch" for x in T.inch}
    idt.brand, others = _brand(c.split())
    if not idt.brand and not T.extra:
        idt.brand, others = _brand(re.sub(r"\bgoogle (?:tv|play|assistant|cast|home)\b", " ", _norm(titles.TRADE.sub(" ", titles.fold(raw)))).split())      # fără ce vrea la schimb
    ean = re.search(r"\b\d{8}(\d{4,5})?\b", t)
    idt.ean = ean.group(0) if ean and len(ean.group(0)) in (8, 12, 13) else ""
    idt.tokens = sorted(set(t.split()) - {"de", "si", "cu", "la", "in", "pt", "pentru", "vand", "vanzare"})
    _state(idt, t)
    _signature(idt, T)
    _computer(idt, c)
    if y := re.search(r"\b(20[012]\d)\b", c):
        idt.year = int(y[1])
    idt.color = next((w for w in c.split() if w in COLORS), "")
    idt.nouns = {k for k, rx in NOUNS if rx.search(c)}
    if idt.brand != "pc" and _several(idt.brand, others, c):
        idt.vague = "mai multe mărci în titlu"
    _special(idt, t, c, T, title or "")
    if len(idt.storage) >= (2 if idt.brand in PHONES and not idt.system and not any(idt.mac) else 3):
        idt.storage, idt.choices = set(), True              # „128/256/512 GB”: nu știm la care e prețul
    if kit := brands.ram_kit(titles.fold(title or "")):
        gen, gb, form, speed = kit
        idt.brand, idt.codes, idt.variants, idt.gen, idt.sizes, idt.ram = "ram", {gen}, set(), set(), set(), set()
        idt.storage, idt.kinds, idt.nouns, idt.specs = {f"{gb}gb"} if gb else set(), {form}, {"memorie"}, {"mhz": speed} if speed else {}
        idt.system, idt.accessory, idt.extra, idt.bundle, idt.vague = "", "", "", "", "" if gb else "memorie fără capacitate clară"
        idt.query = f"memorie ram {gen} {gb}gb" + {"sodimm": " laptop", "server": " ecc"}.get(form, "") if gb else ""
    if not idt.brand and not idt.accessory and not idt.system:
        _by_code(idt, c)
    if idt.brand not in VARIANT_ONLY and idt.variants and not idt.codes and not any(idt.mac) and not idt.accessory:
        idt.vague = idt.vague or "fără model exact"        # „Chicco Goody Plus”: „plus” singur nu spune ce produs e
    idt.model = " ".join((sorted(idt.codes) + sorted(idt.variants) + sorted(idt.storage))[:5])
    idt.query = re.sub(r"\bseries([xs\d]+)\b", r"series \1", _short_query(idt) if idt.brand == "dji" and idt.identifiable else idt.query or _short_query(idt))
    return idt


CODE_WORD = re.compile(r"^(?=(?:.*[a-z]){2})(?=(?:.*\d){3})[a-z0-9]{5,14}$|^(?!max|min|cca|tip|nou|euro)[a-z]{2,4}\d{2,4}(?!(?:km|kg|cm|mm|ah|w|v|l|h|lei|ron|min|gb|tb|hz|mp|inch)$)[a-z]{1,4}$")
NOT_CODE = re.compile(r"^\d+(?:w|v|a|ah|mah|wh|kw|cp|hp|cc|ml|l|kg|g|gr|mm|cm|m|km|mp|mc|hz|khz|mhz|ghz|gb|tb|mb|dpi|fps|rpm|nm|bar|psi|lm|btu|buc|x\d+\w*|th|ths|ron|lei|eur|euro|k|p|i|inch|min|sec|ore|ani|luni|pa|db)$|^(?:ip|ipx|usb|hdmi|ddr|gddr|ssd|hdd|rj|cr|aa|lr|sr|en|iso|din|euro|e|ral|nema|m\d+x)\d+\w*$|^\d+(?:x\d+)+\w*$|^[a-z]+20[12]\d$|^20[12]\d[a-z]+$")


def _by_code(idt: Identity, c: str):
    """Marcă necunoscută, dar titlul are codul producătorului („Drona … HS720E”, „purificator MC55WVM”). Codul e numele produsului."""
    words = re.sub(r"\b([a-z]{2,3}) (\d{3,4}[a-z]{0,2})\b", lambda m: m[0] if m[1] in NO_JOIN | FILLER | {"pana", "max", "min", "cca", "cam", "doar", "tel", "pret", "lei", "set", "pan", "ref", "kw", "lx", "mod", "art", "ser", "sta"} or UNIT_TOKEN.match(m[2]) else m[1] + m[2], c).split()
    hits = [w for w in words if CODE_WORD.match(w) and not NOT_CODE.match(w)]
    if len(set(hits)) != 1 or idt.vague:
        return
    i = words.index(hits[0])
    idt.maker = next((w for w in reversed(words[:i]) if w.isalpha() and len(w) >= 3 and w not in FILLER), "")
    idt.brand, idt.codes, idt.variants, idt.gen, idt.storage = "cod", {hits[0]}, set(), set(), set()
    idt.query = f"{idt.maker} {hits[0]}".strip()


COLORS = set("negru neagra alb alba argintiu gri rosu rosie albastru albastra verde auriu roz mov black white silver gold blue green red pink purple graphite titanium titan natural desert midnight starlight orange burgundy "
             "sierra pacific cosmic lavender space gray grey".split())


def _state(idt: Identity, t: str):
    """Starea, riscurile și accesoriile, din tot textul."""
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
    idt.accessories = [k for k, rx in ACCESSORIES.items() if any(not NOT_HAVE.search(t[:m.start()]) and not re.match(r" (?:a )?(?:expirat|iesit)", t[m.end():]) for m in re.finditer(rx, t))]
    idt.missing = [m.group(1) for m in re.finditer(MISSING, t)]
    miss_map = {"incarcator": "încărcător", "cutie": "cutie", "baterie": "acumulator"}
    gone = {miss_map.get(m, "acumulator" if m.startswith("acumulator") else m) for m in idt.missing}
    idt.accessories = [a for a in idt.accessories if a not in gone]


def _special(idt: Identity, t: str, c: str, T, title: str):
    """Reguli pe mărci: unde același număr înseamnă lucruri diferite. t = tot titlul, c = titlul curățat."""
    idt.codes -= {idt.brand} | ({"ps2", "ps3", "ps4", "ps5"} if idt.brand in PERIPH else set())          # „Insta360 X4”: 360 e în numele mărcii; „volan G29 PS5”: consola cu care merge
    if idt.brand == "rode" and (w := re.search(r"\bwireless (go|pro|me|micro)\b(?: ?(ii|iii|2|3)\b| ?gen ?(\d))?", c)):
        idt.codes, idt.gen = {"wireless" + w[1] + titles.ROMAN.get(w[2] or "", w[2] or w[3] or "")}, set()
    if idt.brand == "marshall" and re.search(r"\b(?:major|minor) v\b", c):
        idt.gen.add("gen5")
    if idt.brand == "nintendo" and "wii" in idt.codes:
        idt.codes -= {"rvl001", "rvl101", "rvl201"}              # numărul de pe etichetă, același la toate
    if idt.brand == "nintendo" and not idt.codes and not idt.variants - {"standard"} and re.search(r"\bswitch\b", c) and not re.search(r"\b(?:joc|jocuri pentru|lite|oled)\b", c):
        idt.codes, idt.storage = {"switch"}, idt.storage - {"32gb"}      # V1 și V2 costă aproape la fel; dacă nu scrie, poate fi și Lite (vezi `gaps`)
    if idt.brand == "oura":
        idt.codes = {x for x in idt.codes if x.startswith("ring")}      # „mărime 10”
    if idt.brand == "meta":
        idt.codes = {"quest" + (q[1] or "")} if (q := re.search(r"\bquest ?(2|3s|3|pro)?\b", c)) else set()
    if idt.brand in PHONES:
        idt.kinds = {k for k, rx in KINDS if rx.search(c)}
        if idt.brand == "apple" and "casti" in idt.kinds and idt.codes & {"4", "5"} and re.search(r"\banc\b|\bnoise cancel\w*|\banular\w* (?:activa )?(?:a )?zgomot\w*", t):
            idt.variants.add("anc")                        # AirPods 4 cu ANC costă cu o treime mai mult
        if "ceas" in idt.kinds and len(idt.codes) > 1:
            idt.codes -= {"38", "40", "41", "42", "43", "44", "45", "46", "47", "49"}      # „Apple Watch 12 GPS 46”: mărimea carcasei
    if idt.brand in MAKERS:
        idt.codes -= {"i3", "i5", "i7", "i9"}         # „Laptop Dell i5” poate avea 3 sau 13 ani
        idt.codes -= {x for m in CPU_PART.findall(c) for x in m if x} | {"x360"}      # procesorul e configurația, nu modelul; x360 e doar balamaua
        if idt.system or FAMILY.search(c) or "laptop" in c:
            idt.specs, idt.tier = laptop.specs(c), laptop.tier(c)
            if len(idt.codes) > 1 and not re.search(r"\bzbook 1[4-7]\b", c):
                idt.codes -= {"12", "13", "14", "15", "16", "17"}        # „840 G5 … 14 FHD”: diagonala
        idt.family = set(FAMILY.findall(c)) | ({"gaming"} if re.search(r"\bideapad gaming\b", c) else set())
    if idt.brand in PHONES and not idt.accessory and re.search(r"(?<!cu )\bplac[ai] (?:de )?baza\b", c):
        idt.accessory = "placa de baza"
    if idt.brand in CAMERAS:
        idt.codes = {x for x in idt.codes if not any(y != x and re.fullmatch(re.escape(x) + r"[a-z]{1,2}", y) for y in idt.codes)}
    if idt.brand in LENS | CAMERAS and (f := FOCAL.search(head := re.split(r"\s\+|\bcu\b|\bsi ob", titles.fold(title))[0])) and (idt.brand in LENS or re.match(r"\W*(?:\w+ ){0,2}(?:obiectiv|lens|lentila)\b", head) or not any(STRONG.match(x) or re.fullmatch(r"(?!f\d)[a-z]{1,2}\d{1,4}[a-z]{0,2}|\d{1,4}d\w?", x) for x in idt.codes)):
        stop = APERTURE.search(head)         # obiectiv: distanța focală și diafragma sunt numele lui
        idt.codes, idt.nouns = {f[1] + ("-" + f[2] if f[2] else "") + "mm"} | ({"f" + stop[1].replace(",", ".")} if stop else set()), {"obiectiv"}
        idt.bundle, idt.sizes, idt.variants = "", set(), set()
        idt.vague = "" if stop else "obiectiv fără diafragmă"
    if idt.brand in BIKES:
        idt.codes -= {"20", "24", "26", "27", "275", "28", "29"}        # mărimea roții nu e un model
        if re.search(r"\b(?:copii|copil\w*|junior|kids?|baiat\w*|baieti|fete|fetite|\d{1,2} ?-? ?\d{1,2} ani)\b|\b(?:12|14|16|18|20|24) ?(?:inch|inci|\")", t + " " + titles.fold(title)):
            idt.kinds.add("copii")                         # Cube Acid de copii, 600 lei ≠ Cube Acid, 1.900
        if idt.brand in ("orbea", "cube"):
            idt.variants |= set(c.split()) & {"race", "pro", "sl", "slx", "ex", "exc", "one", "allroad", "team", "rs", "hpc", "tm", "lt", "ltd", "max", "performance"}      # Aim ≠ Aim Race
        if idt.brand in ("orbea", "cube") and not idt.codes & LINES[idt.brand]:
            idt.codes = {x for x in idt.codes if not re.fullmatch(r"[hm]\d{2}|c6[28]|hpa|\d{3}", x)}      # „Orbea H30”, „Cube C:62”: echiparea sau cadrul, comune la zeci de modele
        named = idt.codes & set(brands.BY_NAME.get(idt.brand, "").split())
        if named and not any(ch.isdigit() for x in idt.codes for ch in x):
            idt.codes = named                              # „Specialized Rockhopper Sport”: numele și versiunea
            idt.variants = set(c.replace("s works", "sworks").split()) & brands.TRIMS
        if idt.codes <= {"400", "500", "540", "545", "600", "625", "630", "720", "725", "750", "800", "850"} and not idt.variants:
            idt.codes = set()                              # doar bateria, în Wh: nu e un model
    if idt.brand == "surface":
        idt.codes -= {"i3", "i5", "i7", "i9"}
    if idt.nouns & {"tv", "frigider", "spalat rufe", "aragaz"} or "uscator" in idt.nouns and re.search(r"\brufe\b", c):
        idt.codes = {x for x in idt.codes if not re.fullmatch(r"series\d", x)}      # „Seria 7” la un televizor: zeci de modele
    if idt.brand == "samsung" and re.search(r"\bflip ?5 ?g\b", titles.fold(title)) and not re.search(r"\bflip ?[3-9]\b(?! ?g\b)", titles.fold(title)):
        idt.vague = idt.vague or "poate fi Flip 5G din 2020 sau Flip5"
    if idt.brand == "seiko":
        idt.codes -= {"5"}                                 # Seiko 5 are sute de modele, de la 500 la 2.500 lei
    if idt.brand == "rolex":
        idt.codes -= {"26", "28", "31", "34", "36", "39", "40", "41", "42"}    # diametrul e același la unul din 1970 și la unul din 2024
    if idt.brand == "tissot":                              # T120.417.17.051.00 → familia și mecanismul: t120417
        idt.codes = {x for x in idt.codes if not re.fullmatch(r"t?\d{1,3}[a-z]?|1853|\d{2,4}", x) or x == "t"} | {"t" + re.sub(r"\D", "", m[1])[:6] + (m[2] or "") for m in re.finditer(r"\bt\s?(\d{2,3}[.\s]?\d{1,3}[.\s]?\d{0,3})([a-z]?)", T.text)}
    if "ps5" in idt.codes:                                 # memoria spune modelul: 1 TB = Slim, 2 TB = Pro; nu e o variantă de ales
        if "1tb" in idt.storage and "pro" not in idt.variants:
            idt.variants.add("slim")
        idt.storage -= {"1tb", "2tb", "825gb", "850gb"}
    if idt.brand == "dji":
        if mic := re.search(r"\bmic (mini )?(\d)?\b", c + " "):       # DJI Mic Mini 2 e un microfon, nu drona Mini 2
            idt.codes, idt.variants = {"mic" + ("mini" if mic[1] else "") + (mic[2] or "1")}, idt.variants - {"mini"}
        elif not idt.accessory and re.search(r"\bg(?:h)?imbal\b", c) and re.search(r"\b(?:mini|mavic|air|avata|neo|phantom|inspire) ?\d?\b", c) and not re.search(r"\b(?:osmo|ronin|rs ?\d|dron\w*)\b", c):
            idt.accessory = "gimbal"
        elif re.search(r"\bmavic mini\b(?! ?[2-5])", c):
            idt.codes, idt.variants = {"mini1"}, idt.variants - {"mini"}       # prima generație
        elif any(x.startswith("mini") for x in idt.codes):
            idt.variants -= {"mini"}
        if not idt.accessory and (re.search(r"\b(?:pentru|pt|compatibil\w*(?: cu)?) (?:dji |drona )*(?:matrice|mavic|mini|air|avata|neo|phantom|inspire|fpv|osmo|action|pocket)\b", c) or re.search(r"\brc\b|\brc-?n\d\b|\brcn\d\b", c) and not re.search(r"\b(?:matrice|mavic|mini|air|avata|neo|phantom|inspire|fpv|spark|flip|lito)\d*\b", c)):
            idt.accessory = "telecomandă sau accesoriu"
        if not idt.codes and idt.variants <= {"plus", "pro", "ultra", "lite"} and idt.variants:
            idt.vague = idt.vague or "fără model exact"
    if idt.brand == "xbox" and (one := re.search(r"\bxbox one(?: series)?(?: ([sx])\b)?", c)):
        idt.codes = {x for x in idt.codes if not x.startswith("series")} | {"one" + (one[1] or "")}
        if re.search(r"\bone series? ?[xs]\b", c):
            idt.vague = idt.vague or "poate fi Xbox One sau Xbox Series"      # „Xbox One series X”: unii cer 1.300 lei, alții 4.200
    if idt.brand == "xbox" and "seriesx" in idt.codes:
        idt.variants -= {"disc"}                           # Series X are mereu cititor de discuri
    if idt.brand == "xiaomi" and "redmi" in c.split():         # Redmi 13 costă 600 lei, Xiaomi 13 costă 1.500
        idt.codes = {"redmi" + x if re.fullmatch(r"\d{1,2}|(?:buds|watch|pad)\d+", x) else x for x in idt.codes}
    if idt.brand == "xiaomi" and "trotineta" in idt.nouns:
        idt.variants |= {w for w in ("elite", "essential", "go") if re.search(rf"\b{w}\b", c)}
    if idt.brand == "lego":                                # setul are 4 sau 5 cifre
        idt.codes = {x for x in idt.codes if re.fullmatch(r"\d{4,5}", x)}
    if idt.brand == "steam deck" and not idt.variants and ("lcd" in c.split() or idt.storage & {"64gb", "256gb"}):
        idt.variants.add("lcd")                            # 64 și 256 GB au existat doar cu ecran LCD
    if idt.brand == "milwaukee" and not idt.codes and (mw := re.search(r"\b(?:m1[28]|c1[248]) (?:fuel )?(?!fuel|set|kit|cu|force|one|key|solo|body|si|brushless)([a-z]{3,7}\d?)\b", c)):
        idt.codes = {mw[1]}                                # M18 CBLDD, M12 BLPRS: cod fără cifre
    if idt.brand in JEWEL and re.search(r"\b(?:automati\w+|automat|powermatic|swissmatic|mecanic\w*)\b", c):
        idt.variants.add("automatic")                      # PRC 200 cu baterie: 700 lei; automatic: 1.800
    if idt.brand == "tissot" and not idt.codes and (sea := re.search(r"\bseastar (1000|2000)\b", c)) and (kind := re.search(r"\b(powermatic|chrono\w*)\b", c)):
        idt.codes = {"seastar" + sea[1], "seastar" + sea[1] + "-" + kind[1][:6]}      # aceeași familie și același mecanism
    if idt.brand == "tissot" and "prx" in c.split() and (kind := re.search(r"\b(powermatic|quartz|chrono\w*|digital)\b", c)):
        idt.codes = {"prx", "prx-" + kind[1][:6]}          # PRX Powermatic ≠ PRX quartz; restul familiilor cer referința
    if idt.brand in {"rolex", "omega", "tudor", "breitling", "longines", "hamilton", "certina"}:       # fără referință, un „Submariner” poate fi din 1970 sau din 2024
        idt.codes = {re.sub(r"\D", "", m[0])[:14] for m in re.finditer(r"\b\d{5,6}[a-z]{0,4}\b|\b\d{3}\.\d{2}(?:\.\d{2}){2,}(?:\.\d{3})?\b|\b[hlmc]\d{3}[\d.]{4,}\b", T.text)}
    elif idt.brand in JEWEL and idt.brand != "tissot":                                 # calibrul (ETA 2824) nu e referința ceasului
        idt.codes = {x for x in idt.codes if not re.match(r"(?:eta|cal|sw)\d", x)}
        if any(re.search(r"\d{3}", x) and not x.isdigit() for x in idt.codes):
            idt.codes = {x for x in idt.codes if not x.isdigit()}
    if idt.brand == "sony" and not any(x.startswith("ps") for x in idt.codes):
        idt.variants -= {"digital", "disc", "slim"}        # „aparat foto digital”
    if "ps5" in idt.codes and re.search(r"\bps5 (?:remote|portabil\w*)\b(?! ?control)", c):
        idt.vague = idt.vague or "poate fi PlayStation Portal, nu PS5"
    if idt.brand in ("sony", "playstation") and not idt.accessory and re.search(r"\bplaystation portal\b|\bps portal\b|\bremote play\b", c):
        idt.accessory = "playstation portal"
    if idt.brand == "xiaomi" and (sb := re.search(r"\b(soundbar|boxa|televizor|aspirator|aspirare|vacuum|purificator|monitor|ceas|router|proiector|videoproiector|friteuza|camera)\b", c)):
        idt.kinds |= {sb[1].replace("vacuum", "aspirator").replace("aspirare", "aspirator")}    # Xiaomi Pro 2 e trotinetă; Soundbar Pro 2.0, nu
    if not idt.accessory and SCOOTER.search(c) and PART_FIRST.match(c):
        idt.accessory = "piesa"
    if idt.brand == "dyson":                              # Nural, i.d. și Co-anda 2x sunt modele noi, cu alt preț
        idt.kinds = {k for k, rx in DYSON if rx.search(t)}
    if idt.brand == "husqvarna":                          # 372 XP ≠ 372; 365 X-Torq ≠ 365 Special
        idt.kinds = {k for k, rx in (("xp", r"\bxpg?\b"), ("x-torq", r"\bx ?torq\b"), ("special", r"\bspecial\b")) if re.search(rx, c)}
    if idt.brand in KIDS:
        idt.codes -= {"360", "3in1", "2in1", "4in1"}       # rotirea scaunului și componența setului, nu modelul
        land, seat = re.search(r"\blandou\w*\b", t), re.search(r"\bscoic\w*\b", t)
        idt.pack = "3in1" if re.search(r"\b3 ?in ?1\b", t) or land and seat else "2in1" if re.search(r"\b2 ?in ?1\b", t) or land else "sport" if re.search(r"\bsport\b", t) else ""
    if not idt.accessory and (part := re.search(r"\b(?:doar|numai|only) (landou\w*|scoic\w*|cadru\w*|sasiu\w*|husa\w*|cuti\w*|telecomand\w*|dron[ae]|aparatul|carcasa)\b", c)):
        idt.accessory = "doar " + part[1]
    if not idt.accessory and SCOOTER.search(c) and re.search(r"\bcadru\w*\b(?! (?:din |de )?(?:aluminiu|magneziu|otel|pliabil|metalic))", c):
        idt.accessory = "cadru"
    if idt.brand == "apple" and not idt.kinds and (old := re.search(r"\biphone (x[rs]?|se)\b", c)):
        idt.codes = {x for x in idt.codes if not SKU.match(x)}
        if old[1] == "se":                                 # trei generații: 2016, 2020, 2022
            idt.gen |= {{2016: "gen1", 2020: "gen2", 2022: "gen3"}[y] for y in (2016, 2020, 2022) if str(y) in c}
        elif not any(ch.isdigit() for x in idt.codes for ch in x):
            idt.codes = {"iphone" + old[1]}
    if idt.brand in PHONES and not idt.kinds and not idt.system and not re.search(r"\b(?:macbook|imac|mac|ipad|airpods)\b", c):
        nums = {x for x in idt.codes if re.search(r"\d", x) and not SKU.match(x)}
        if nums:
            idt.codes -= {x for x in idt.codes if SKU.match(x)}          # „S24 SM-S921B”: codul de fabrică al aceluiași telefon
        if not idt.accessory and any(x not in y and y not in x for x in nums for y in nums if x != y):
            idt.accessory = "mai multe modele"             # „Pixel 11 și Pixel 10a”: nu știm la care e prețul
    if idt.brand in CAMERAS:
        idt.bundle = ""                                    # „2 baterii” nu înseamnă aparat cu obiectiv
    if idt.brand in CAMERAS and any(ILC.match(x) for x in idt.codes):
        lens = re.search(r"\bobiectiv\w*\b|\blens\b|\b(?:18|16|24|28|70) ?(?:-|/)? ?(?:50|55|70|105|135|140|200)\b|\b(?:35|50|85) ?mm\b", _norm(title)) and not re.search(r"\bfara obiectiv", t)
        idt.bundle = "kit" if lens or lenses(title)[0] and not re.search(r"\bfara obiectiv", t) else "corp" if re.search(r"\bbody\b|\bfara obiectiv\w*\b|\bdoar (?:corp\w*|aparatul)\b", t) else ""
        idt.codes = {x for x in idt.codes if not re.fullmatch(r"\d{2,3}|\d{2,3}mm", x)} or idt.codes
        idt.nouns -= {"obiectiv"}
    if idt.brand == "apple" and (idt.variants or len(idt.codes) > 1):
        idt.codes = {x for x in idt.codes if not re.fullmatch(r"a[12345]\d{3}", x)}      # „AirPods Max (A3184)”: numărul de pe spate, nu alt produs
    if idt.brand == "hilti":
        idt.codes -= {"a12", "a18", "a22", "a36"}
        if not idt.accessory and len(set(re.findall(r"\b(?:te|sf|sid|siw|sc|ag|dd|dx|gx|bx) ?\d+", c))) >= 2:
            idt.accessory = "mai multe modele"                              # platforma de acumulatori: TE 6-A (36 V, veche) ≠ TE 6-A22 ≠ TE 6-22 (Nuron)
        idt.kinds = {"nuron"} if re.search(r"\bnuron\b|(?<![a-z\d])22\b", t) else set(re.findall(r"\ba ?(?:12|18|22|36)\b", t.replace("a 22", "a22")))
    if idt.codes == {"primadonna"}:
        idt.codes = set()                                  # PrimaDonna: de la ESAM 6600 din 2010 la Elite
    idt.combo = idt.brand == "dji" and bool(COMBO.search(re.sub(r"\bstandard combo\b", " ", t)))
    if "macbook" in c:
        inch = next((x.split(".")[0] for x in sorted(T.inch) if 11 <= float(x) < 18), "")
        size = re.search(r"\b(1[1-7])\b", re.sub(r"\b(macbook|i[579]|a\d{4})\b", " ", c))
        year, chip = re.search(r"\b(20[012]\d)\b", c), re.search(r"\bm([1-9])\b(?: (pro|max|ultra)\b)?", c)
        idt.mac = (inch or size and size[1] or "", year and int(year[1]) or 0, chip and chip[1] or "", chip and chip[2] or "")
        if not chip and not year and idt.mac[0] == "16" and re.search(r"\b(?:intel|i[79])\b", norm_text(title)):
            idt.mac = ("16", 2019, "", "")                 # cu Intel, 16 inch a existat doar în 2019
        if not chip and re.search(r"\bneo\b", c):           # MacBook Neo: o singură generație, cu cip de iPhone
            idt.mac, idt.variants = (idt.mac[0] or "13", 0, "neo", ""), idt.variants - {"neo"}
    if "ipad" in c.split():
        idt.codes, idt.variants = _ipad(c, T), idt.variants - {"pro", "air", "mini"}
        idt.gen = set()
        if not idt.codes and not idt.accessory:
            idt.vague = idt.vague or "iPad fără generație"
    if idt.brand in ("sony", "xbox", "nintendo", "microsoft") and not idt.accessory and (game_for(title) or idt.codes & {"ps2", "ps3", "ps4", "ps5", "seriesx", "seriess", "switch2"} and _foreign_title(c)):
        idt.accessory = "joc"
    # „Motor complet … Passat B6 (2005 - 2010)”: intervalul de ani e al mașinii căreia i se potrivește piesa
    if re.search(r"\((?:19|20)\d\d ?- ?(?:(?:19|20)\d\d|prezent)\)", title) and not idt.accessory:
        idt.accessory = "piesa auto"
    if idt.brand in CAR_BRANDS and not idt.accessory and (p := CAR_PART.search(c)) and (p.start() < min((c.find(w) for w in c.split() if ALIAS.get(w, w) == idt.brand), default=0) or not CAR_SPEC.search(c)):
        idt.accessory = p[1]
    if "tv" in idt.nouns and not idt.codes and not idt.accessory:
        idt.vague = idt.vague or "televizor fără codul modelului"       # „Samsung Neo QLED 55”: zeci de modele
    if idt.codes and all(x.isdigit() and len(x) <= 2 for x in idt.codes) and idt.brand in GENERALIST | TOOLS | {"black+decker", "parkside", "worx", "ikea", "jbl", "bose", "marshall", "harman", "garmin", "logitech", "razer"} and not idt.kinds:
        idt.vague = idt.vague or "fără model exact"          # „Black & Decker … 32”: o mărime, nu un model
    if not idt.accessory and (two := re.search(r"\b([a-z]{1,4}) ?(\d{2,4}[a-z]?) (?:si|and|plus|sau) (?:[a-z]+ )?\1 ?(\d{2,4}[a-z]?)\b", c)) and two[2] != two[3] and {two[1] + two[2], two[1] + two[3]} <= idt.codes:
        idt.accessory = "mai multe modele"                   # „Jamo S606 și S506”: un preț pentru amândouă
    if idt.brand in NEED_CODE and not idt.codes and not any(idt.mac) and not idt.accessory:
        idt.vague = idt.vague or "fără model exact"        # „Laptop Asus mini 500GB”
    if len(idt.codes) > 3 and not any(STRONG.match(x) for x in idt.codes) and idt.system != "calculator":
        idt.vague = idt.vague or "prea multe numere în titlu"
    if not idt.accessory and re.search(r"\b(radiocomanda\w*|telecomandat\w*|jucari\w*|macheta|diecast|scara 1)\b", c) and idt.brand in CAR_BRANDS | MOTO_BRANDS | {"honda", "yamaha", "ktm"}:
        idt.accessory = "jucărie"
    if not idt.accessory and idt.brand in ("steam deck", "sony", "xbox", "nintendo", "apple") and re.match(r"(?:vand |kit )?(?:ssd|hdd|hard|card|memorie)\b", c):
        idt.accessory = "piesa"                            # „SSD 512GB … (Steam Deck / ROG Ally)”
    if not idt.accessory and LOT.search(c):
        idt.accessory = "mai multe bucăți"
    if not idt.accessory and not (idt.system == "calculator" and not idt.vague) and re.search(r"\bplaca de baza\b", c) and re.search(r"\bprocesor\b|\bcpu\b", c) and re.search(r"\bi[3579]\b|\bryzen\b|\bxeon\b|\bpentium\b", norm_text(title)):
        idt.accessory = "pachet"
    if T.extra and not idt.accessory and idt.brand in COMPONENT and re.search(rf"\b({'|'.join(BOARD_MAKERS)})\b", T.extra):
        idt.accessory = "pachet"                           # procesor + placă de bază
    if idt.brand in CAMERAS and (lens := re.search(r"\b(obiectiv\w*|\d{2} \d{2,3} ?mm|\d{2,3}mm|nikon|canon|sigma|tamron)\b", _norm(T.extra))):
        idt.bundle = "kit"
        if T.extra.count("+") >= 2 and re.search(r"\bblitz\b", T.extra) and not idt.accessory:
            idt.accessory = "pachet"                       # aparat + obiectiv + blitz
    if T.extra and not idt.accessory and (MAIN_EXTRA.search(re.sub(r"\([^)]*\)", " ", T.extra)) or idt.brand in BOARD_MAKERS and not idt.system and CPU_RE.search(T.extra)):
        idt.accessory = "pachet"                           # „iPhone 11 + Apple AirPods 2”: prețul e pentru amândouă
    if idt.bundle == "kit" and idt.brand in CAMERAS:
        idt.glass = lenses(title)


LOT = re.compile(r"\blot\b|^(?:vand |vind )?\d{1,3} ?x ?(?!\d)[a-z]|\b(?:doua|trei|patru|[2-9]|1\d) ?(?:buc\w*|perechi)\b|^(?:vand |vind )?(?:doua|trei|patru|cinci) |^(?:vand |vind )?[2-9] (?:ceasuri|telefoane|laptopuri|monitoare|boxe|drone|biciclete|console|placi|scaune|aspiratoare|trotinete|tablete)\b|^(?:vand |vind )?[2-9] (?!mobile|runner|series|serie|degree)[a-z]{4,}(?:uri|ere|oare|ate|ete|ori|ane|ane|use|ite)\b")
CAMERAS = {"canon", "nikon", "sony", "fujifilm", "panasonic"}
CPU_TEXT = re.compile(r"\b(?:intel |amd )?(?:core )?(?:i[3579](?: ?gen ?\d{1,2}| \d{1,2} ?gen\b| \d{1,2}th\b)?|ultra [3579]|core [3579](?= \d{3}[a-z]?\b)|ryzen(?: ai)?(?: [3579])?|celeron|pentium|xeon|athlon|snapdragon)(?: (?:pro|gold|silver|e\d|x|elite|plus))*(?: ?\d{3,5}\w{0,3})?(?: v\d)?\b|"
                      r"\b(?:nvidia |geforce |amd |radeon |quadro )*(?:rtx|gtx|mx|rx)(?: pro)? ?[at]?\d{3,4}(?: ?ti)?\b|\b\d{1,2} ?gen\b")
CPU_PART = re.compile(r"\b(\d{4,5}(?:[uhpgkty]|hx|hq|hk|qm|g\d|u\d)\w?|\d{4,5}x3d|n\d{2,4}|e[357]|1[0-4]th|[6-9]th)\b|\bi[3579] (\d{4,5})\b")
NEED_CODE = {"asus", "hp", "dell", "lenovo", "acer", "msi", "toshiba", "fujitsu", "gigabyte", "lg", "philips", "bosch", "makita", "panasonic"}
MAIN_EXTRA = re.compile(r"(?<!pentru )\b(tester|diagnoza|casti (?:sony|pulse|wireless|jbl|bose)|pulse (?:3d|explore|elite)|placa de baza|placa video|procesor|iphone \d\d|ipad|macbook|laptop|telefon|ps[45]|playstation|xbox|nintendo switch|apple watch|airpods|galaxy (?:buds|watch|tab|s\d\d)|monitor|televizor|drona|trotineta)\b(?! pen)")


SCOOTER = re.compile(r"\b(trotinet\w*|kukirin|kugoo|ninebot|segway|xiaomi|dualtron|inmotion|navee)\b")
PART_FIRST = re.compile(r"^(?:(?:vand|vind|ofer|un|o|nou|noua) )*(?:motor(?!ola)\w*|scaun\w*|suspensi\w*|amortizo\w*|aparato\w*|roata|roti|furca|controler\w*|display|ghidon|anvelop\w*|cauciuc\w*|camera de aer|bord|placa)\b")
DYSON = [("nural", re.compile(r"\b(nural|hd1[67])\b")), ("id", re.compile(r"\b(i ?d(?: ?\d\w*)?|hs08)\b")), ("coanda2x", re.compile(r"\bco ?anda ?2x?\b"))]
CAR_BRANDS = {"bmw", "audi", "mercedes", "volkswagen", "vw", "skoda", "dacia", "renault", "ford", "opel", "toyota", "hyundai", "kia", "peugeot", "citroen", "volvo", "mazda", "nissan", "seat", "porsche", "tesla"}
MOTO_BRANDS = {"suzuki", "kawasaki", "aprilia", "piaggio", "vespa", "ducati", "triumph", "kymco", "sym", "benelli", "keeway", "malaguti"}
MOTO_WORD = re.compile(r"\b(motocicl\w*|scuter\w*|moto|cbr\w*|burgman|varadero|hornet|transalp|africa|goldwing|xmax|tmax|nmax|mt ?\d\d|r[16]|yzf|tracer|tenere|duke|enduro|supermoto)\b")
BIKES = {"cube", "trek", "specialized", "scott", "canyon", "orbea", "cannondale", "giant", "merida", "haibike", "ktm", "focus", "ghost", "bulls", "kross"}
EBIKE = {"hybrid", "electrica", "electric", "ebike", "emtb", "powertube", "bosch"}


def _clash(x: set, y: set) -> bool:
    """Ambele sunt cunoscute și nu au nimic în comun."""
    return bool(x and y and not x & y)


def _sizes_clash(a: Identity, b: Identity) -> bool:
    """41mm ≠ 45mm, 13 inch ≠ 16 inch; inch-ul se compară cu o marjă (15.6 = 16), iar unitățile diferite nu se compară între ele."""
    for unit in ("mm", "inch"):
        x, y = ([float(v[:-len(unit)]) for v in i.sizes if v.endswith(unit)] for i in (a, b))
        if x and y and min(abs(p - q) for p in x for q in y) > (0.6 if unit == "inch" else 0):
            return True
    return False


def match(a: Identity, b: Identity) -> tuple[str, float]:
    """Potrivire STRICTĂ (audit C1): „exact” doar dacă nimic din semnătură nu se contrazice.
    Doar „exact” intră în calculul prețului; „similar” = informativ, „different” = altceva.
    Cifra e încrederea în potrivire: 0.95 identic, 0.85 un detaliu lipsește la unul, 0.7 nu știm capacitatea unuia."""
    if a.ean and a.ean == b.ean:
        return "exact", 0.98
    if a.brand and b.brand and a.brand != b.brand:
        return "different", 0.0
    if a.broken != b.broken:
        return "different", 0.05              # stricat ≠ funcțional
    if b.choices and not a.choices:
        return "similar", 0.4                 # un preț pentru mai multe capacități: „de la”, nu prețul acesteia
    if bool(a.accessory) != bool(b.accessory):
        return "different", 0.05              # accesoriu ≠ produsul întreg
    if a.accessory and a.accessory != b.accessory:
        return "different", 0.05              # volan ≠ card de memorie, chiar dacă ambele sunt „pentru PS5”
    if a.kinds != b.kinds or _clash(a.nouns, b.nouns):
        return "different", 0.05              # iPhone 12 ≠ Apple Watch 12; aparat de ras Seria 3000 ≠ cafetieră Seria 3000
    if a.combo != b.combo:
        return "different", 0.15
    if a.brand == "ram":
        x, y = a.specs.get("mhz"), b.specs.get("mhz")
        if a.codes != b.codes or a.storage != b.storage:
            return "different", 0.1           # DDR4 ≠ DDR5, 16 GB ≠ 32 GB
        return ("similar", 0.4) if x and y and max(x, y) > 1.25 * min(x, y) else ("exact", 0.95 if x and y else 0.85)
    if (a.brand in GENERALIST and a.codes and all(c.isdigit() for c in a.codes | b.codes) or a.brand in PERIPH and not a.codes) and not a.nouns & b.nouns and a.kinds == b.kinds == set():
        return "similar", 0.4                 # „Philips 9000” e și epilator, și periuță, și aparat de ras
    if a.brand in MAKERS and a.family != b.family and not a.accessory and not (a.family & b.family and "gaming" not in a.family ^ b.family):
        return "different", 0.15              # HP 15 ≠ HP Victus 15
    if a.brand in ("bugaboo", "dji", "stokke") and any(c.isdigit() for c in "".join(a.codes)) != any(c.isdigit() for c in "".join(b.codes)):
        return "similar", 0.4                 # Donkey fără număr poate fi prima generație
    if a.brand in BIKES and bool(EBIKE & set(a.tokens)) != bool(EBIKE & set(b.tokens)):
        return "different", 0.1               # Cube Reaction Pro ≠ Cube Reaction Hybrid Pro (electrică)
    if a.brand == "dyson" and "supersonic" in a.tokens and any(re.fullmatch(r"hd\d\d", c) for c in a.codes) != any(re.fullmatch(r"hd\d\d", c) for c in b.codes):
        return "similar", 0.4                 # fără HD07/HD16 în titlu nu știm ce generație e
    if _clash(a.net & {"4g", "5g"}, b.net & {"4g", "5g"}):
        return "different", 0.2               # Galaxy A14 4G ≠ Galaxy A14 5G
    if (a.kinds | b.kinds) & {"ceas", "tableta"} and (b.radio == "sim" != a.radio or a.radio == "sim" and b.radio == "fara"):
        return "different", 0.2               # Watch 8 LTE ≠ Watch 8 Bluetooth. Unde nu scrie de SIM, prețul e al celor fără (la fel pe 19 produse); cu SIM se cere cu 14% mai mult (1.01.2027)
    unsure = 0.0                              # un detaliu care mută prețul e scris doar la unul din ei
    if a.storage and b.storage and a.storage != b.storage:
        return "different", 0.2               # 128GB ≠ 512GB
    if bool(a.storage) != bool(b.storage) and not a.accessory and not (a.brand in ("nvidia", "amd") and not a.system and not a.codes & GPU_SIZES):
        unsure = 0.7
    if (a.nouns | b.nouns) & {"tv", "monitor"} and not (a.coded and b.coded):
        unsure = 0.7                          # „Monitor Odyssey G5”: sunt zeci de modele G5
    if bool(a.mac) != bool(b.mac) and "apple" in (a.brand, b.brand):
        return "different", 0.1
    if a.mac and b.mac and not a.accessory:
        return _mac_match(a, b, unsure)
    if a.ram and b.ram and a.ram != b.ram and (a.system or a.brand in MAKERS - PHONES):
        return "similar", 0.4                 # laptop cu 8 GB ≠ laptop cu 32 GB
    if a.tier and b.tier and a.tier != b.tier:
        return "similar", 0.4                 # același laptop cu i3 și cu i7
    if a.brand in MAKERS and (a.specs or b.specs):
        if (ok := laptop.same(a.specs, b.specs)) is False:
            return "different", 0.15          # același model, altă generație de procesor sau altă placă video
        unsure = unsure or (0 if ok else 0.7)
    if a.brand in CAMERAS and "kit" in (a.bundle, b.bundle):      # unde nu scrie de obiectiv, prețul e cel al corpului (0,99), iar cu obiectiv de 1,26 ori mai mare (19 modele, 1.01.2027)
        fit = _glass_fit(a, b)
        if fit is None:
            return "different", 0.1
        unsure = unsure or fit
    if {a.bundle, b.bundle} == {"corp", "kit"}:
        return "different", 0.1               # doar corp ≠ kit cu acumulatori
    if a.bundle != b.bundle and (a.cordless or b.cordless):
        if "corp" in (a.bundle, b.bundle) and a.brand in TOOLS:
            return "similar", 0.5             # unul e doar corpul, la celălalt nu scrie: de obicei are acumulatori
        unsure = 0.7
    if a.pack != b.pack:
        if a.pack and b.pack:
            return "different", 0.15          # cărucior 3 în 1 ≠ doar partea sport
        unsure = 0.7
    if a.brand == "dyson" and "airwrap" in a.codes & b.codes and any(re.fullmatch(r"hs\d\d", c) for c in a.codes) != any(re.fullmatch(r"hs\d\d", c) for c in b.codes):
        unsure = 0.7                          # HS10 (2026) ≠ un Airwrap oarecare
    va, vb = a.variants, b.variants
    if "ps5" in a.codes & b.codes and bool(va & DRIVE) != bool(vb & DRIVE) and "pro" not in va | vb:
        va, vb, unsure = va - DRIVE, vb - DRIVE, 0.7       # „PS5 Slim” fără să spună dacă are cititor de discuri
    if va != vb:
        return "different", 0.15              # Pro ≠ Pro Max ≠ standard
    if a.volts and b.volts and a.volts != b.volts:
        return "different", 0.2
    if _sizes_clash(a, b):
        return "different", 0.2               # 41mm ≠ 45mm
    if a.gen != b.gen:
        return "different", 0.15              # R6 ≠ R6 Mark II
    if a.system != b.system:
        return "different", 0.1               # RTX 3070 singură ≠ PC cu RTX 3070 ≠ laptop cu RTX 3070
    return _code_match(a, b, unsure)


def _gb(storage: set) -> float:
    s = next(iter(storage))
    return float(s[:-2]) * (1024 if s.endswith("tb") else 1)


def capacity_step(a: Identity, b: Identity) -> float:
    """Același telefon sau aceeași tabletă, cu altă memorie: de câte ori se dublează memoria de la b la a (−1 = a are jumătate). 0 dacă nu e cazul."""
    if len(a.storage) != 1 or len(b.storage) != 1 or a.storage == b.storage or not a.handset or not b.handset:
        return 0.0
    step = math.log2(_gb(a.storage) / _gb(b.storage))
    return step if abs(step) <= 2.01 and match(a, replace(b, storage=a.storage))[0] == "exact" else 0.0


def _mac_match(a: Identity, b: Identity, unsure: float) -> tuple[str, float]:
    (s1, y1, c1, v1), (s2, y2, c2, v2) = a.mac, b.mac
    if c1 != c2 or v1 != v2 or s1 and s2 and s1 != s2 or not c1 and abs(y1 - y2) > 1:
        return "different", 0.15              # Intel ≠ M1 ≠ M1 Pro; 13 ≠ 16 inch; 2014 ≠ 2019
    if ("air" in a.tokens) != ("air" in b.tokens):
        return "different", 0.15
    if a.ram and b.ram and a.ram != b.ram:
        return "similar", 0.4
    return "exact", unsure or 0.85


def _code_match(a: Identity, b: Identity, unsure: float) -> tuple[str, float]:
    ca, cb = a.codes, b.codes
    if {c for c in ca if CHIP.match(c)} != {c for c in cb if CHIP.match(c)}:
        return "different", 0.15              # MacBook Intel ≠ M1 ≠ M4; lipsa cipului nu e potrivire
    lines = lambda i: {c for c in i.codes if "-" in c and c.split("-")[0] in LINES.get(i.brand, ())}
    if lines(a) != lines(b):
        return "different", 0.15              # Magnifica S ≠ Magnifica Evo ≠ Magnifica nespecificat
    if a.accessory:                           # la accesorii codul e de obicei al aparatului, deci cerem și același text
        ta, tb = set(a.tokens), set(b.tokens)
        if ca != cb or len(ta & tb) / max(1, len(ta | tb)) < 0.5:
            return "different", 0.1
    if a.brand == "pc" and a.maker and b.maker and a.maker != b.maker:
        return "different", 0.1
    if ca and cb:
        if ca == cb:
            return "exact", unsure or 0.95
        if a.brand == "pc":
            return "different", 0.1           # același procesor cu altă placă video e alt calculator
        sa, sb = {c for c in ca if STRONG.match(c)}, {c for c in cb if STRONG.match(c)}
        if sa & sb:
            return "exact", unsure or 0.9     # același cod de producător (BRI973), alte numere diferă
        if ca <= cb or cb <= ca:
            extra = ca ^ cb
            if a.brand in TOOLS | KIDS | BIKES | PERIPH and any(ch.isdigit() for c in extra for ch in c) or a.brand in MAKERS - PHONES:
                return "similar", 0.5         # „GSR 12V” nu spune dacă e GSR 12V-15 sau 12V-35
            return "exact", unsure or 0.85    # una are un detaliu în plus (ex. „Daytona SP3”)
        return "different", 0.1               # Mini 3 ≠ Mini 4, GSR ≠ GSB, DHP484 ≠ DHP482
    ta, tb = set(a.tokens), set(b.tokens)
    j = len(ta & tb) / max(1, len(ta | tb))
    if not ca and not cb and a.variants and a.brand and a.brand == b.brand and j >= 0.5:
        return "exact", unsure or 0.75        # Switch OLED = Switch OLED (fără coduri, variantă identică)
    return ("similar" if j >= 0.45 else "different"), round(j, 2)


VARIANT_ONLY = PHONES | CONSOLES | {"dji", "beats", "starlink", "logitech", "kitchenaid", "steam deck", "oura", "razer", "surface"}
KIDS = {"cybex", "bugaboo", "stokke", "joolz", "anex", "venicci", "thule", "uppababy", "chicco", "peg", "joie", "inglesina", "kinderkraft", "lionelo", "cam", "maxi-cosi", "recaro", "britax", "nuna", "babyzen"}
DRIVE = {"disc", "digital"}
GENERALIST = {"philips", "sony", "lg", "panasonic", "bosch", "siemens", "toshiba", "yamaha", "samsung", "rowenta", "tefal", "braun", "electrolux", "beko", "remington", "babyliss", "kenwood", "hitachi"}
GPU_SIZES = {"1060", "3050", "3060", "3080", "4060", "5060", "960", "580", "570", "480", "470", "7600", "9060"}      # plăci video vândute cu două mărimi de memorie
TOOLS = {"bosch", "makita", "dewalt", "milwaukee", "hilti", "metabo", "festool", "einhell", "ryobi", "hikoki"}


def vehicle(title: str, idt=None) -> bool:
    """Mașină sau motocicletă întreagă: fără an și km, prețul nu se poate compara doar după titlu. idt: identitatea, dacă o avem deja."""
    a = idt or identify(title)
    if re.search(r"\b(?:atv|quad|utv|motocicl\w*|moped|motoret\w*|scuter(?! electric))\b", norm_text(title)) and not re.search(r"\b(?:copii|electric\w*|jucari\w*|telecomand\w*)\b", norm_text(title)):
        return not a.accessory
    return not a.accessory and (a.brand in CAR_BRANDS | MOTO_BRANDS or a.brand in ("honda", "yamaha", "ktm") and bool(MOTO_WORD.search(norm_text(title))))
