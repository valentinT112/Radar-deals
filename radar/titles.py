"""Curățarea titlului înainte de identificare (Radar 2.0, etapa Product Intelligence).

Din titlu ies numerele care nu țin de numele produsului: coduri și adrese de amanet, garanții, date, baterie, cicluri,
porturi, rezoluții. Ce e scris lipit sau prescurtat („14Pro”, „S26+”, „a7siii”) devine forma obișnuită. Tot aici se separă
memoria RAM de stocare și produsul de ce vine pe lângă el („iPhone 14 + husă”). Doar tipare sigure; nimic nu se ghicește."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

SIGNS = str.maketrans({"•": " | ", "·": " | ", "│": " | ", "¦": " | ", "●": " | ", "▪": " | ", "★": " ", "–": " - ", "—": " - ", "―": " - ", "‑": "-", "‐": "-", "−": "-",
                       "″": '"', "”": '"', "“": '"', "„": '"', "‟": '"', "’": "'", "‘": "'", "′": "'", "`": "'", "´": "'", "×": "x", "™": " ", "®": " ", "©": " ", "\u00a0": " ",
                       "\u200b": "", "\u200d": "", "\ufeff": "", "＋": "+", "½": ".5", "º": " grade ", "°": " grade ", "…": " "})


def fold(s: str) -> str:
    """Litere mici, fără diacritice, cu semnele de punctuație păstrate (contează la inch, „+” și separatori)."""
    s = unicodedata.normalize("NFKD", (s or "").translate(SIGNS))
    s = "".join(c if c.isascii() else "" if unicodedata.combining(c) else " " for c in s).lower()
    return re.sub(r"\s+", " ", s).strip()


@dataclass
class Title:
    text: str = ""                               # numele produsului, curățat
    extra: str = ""                              # ce vine pe lângă („+ husă”, „+ 3 jocuri”)
    ram: set = field(default_factory=set)
    storage: set = field(default_factory=set)
    inch: set = field(default_factory=set)
    cm: set = field(default_factory=set)
    net: set = field(default_factory=set)        # 4g, 5g, cellular
    battery: int = 0                             # sănătatea bateriei, dacă e scrisă


# ---------- 1. coduri de magazin și amanet ----------
CODES = [re.compile(rx) for rx in (
    r"\[[^\]]{0,3}[#\w.]*\d{3,}[^\]]*\]",                                     # [#32916], [16126]
    r"(?<!\w)#\s?\w*\d{3,}\w*#?",                                              # #D99221
    r"\(\s*(?:ag\s?\d+|b\s?[-.]?\s?\d{2,}|cod|id\b|nr)[^)]*\)",                # (AG32 B29372.1), (B-808), (cod 123)
    r"\((?!\s*(?:19|20)\d\d\s*\))\s*\d{4,7}\s*\)",                             # (57148), dar nu (2023)
    r"\bcod(?:ul)?(?: (?:produs|intern|anunt))?\s*[:.]?\s*\d{3,}\b",
    r"\|\s*\d{5,6}\s*(?=$|\|)")]
AMANET = re.compile(r"\bamanet\w*")
SHOP_HEAD = re.compile(r"^\W*(?:magazin(?:ul)? \w*\s*vinde|[^:]{0,40}\bofera spre vanzare)\s*:?\s*")
NOUN = re.compile(r"\b(?:telefon\w*|smartphone|laptop\w*|monitor\w*|ceas\w*|smartwatch|consol\w*|tablet\w*|cast[ii]|casti|box[ae]|soundbar|televizor\w*|tv|placa|bormasin\w*|rotopercutor\w*|"
                  r"drona|aparat\w*|camera|trotinet\w*|biciclet\w*|incarcator\w*|husa|acumulator\w*|controller\w*|maneta|joc|jocuri|aspirator\w*|masina|foarfec\w*|surubelnit\w*|polizor\w*|flex)\b")

# ---------- 2. garanții, vechime, baterie, stare în cifre ----------
NOISE = [re.compile(rx) for rx in (
    r"\b\d{1,2}(?:[.,]\d)?\s?-\s?\d{1,3}\s*(?:ani|luni|kg|cm|persoane)\b", r"\b\d{3,5}\s*\.{2,}\s*\d{2,5}\b", r"\b\d+(?:[.,]\d+)?\s?(?:kg|l|litri)\s?/\s?\d{1,2}\s?h\b", r"\b(?:pret|acum|redus|era|la oferta|nou)\s*:?\s*\d{3,5}\s*(?=(?:la|in) ofert)",
    r"\b\d{1,2}\s?[./-]\s?\d{1,2}\s?[./-]\s?20\d\d\b",                         # 28.01.2028
    r"\b(?:garant\w*|gar\.?|warranty)\s*(?:de\s|:|-|pana (?:in|la)\s|inca\s)*\s*\d{1,2}\s*(?:ani|an|luni|luna|zile|l|a)\b(?:\s*si\s*\d+\s*luni)?",
    r"\b(?:1\s*an|\d{1,2}\s*(?:ani|luni|luna|zile))\s*(?:de\s)?(?:garant\w*|gar\b)",
    r"\bgarant\w*\s*(?:pana\s)?(?:in|la|din)?\s*20\d\d\b",
    r"\b(?:1\s*an|\d{1,3}\s*(?:ani|luni|luna|zile|saptamani|ore|minute|min))\b",
    r"\b(?:ian(?:uarie)?|feb(?:ruarie)?|mar(?:tie)?|apr(?:ilie)?|mai|iun(?:ie)?|iul(?:ie)?|aug(?:ust)?|sept?(?:embrie)?|oct(?:ombrie)?|noi(?:embrie)?|nov|dec(?:embrie)?)\.?\s*20\d\d\b",
    r"\b(?:bater\w*|acumulator\w*|bat|bh|sanatat\w*(?: a)?(?: bater\w*)?|viata bater\w*|battery(?: health)?|capacitate)\.?(?:\s*original\w*)?\s*[:\-=]?\s*(?:de\s|la\s|cu\s|health\s|peste\s)*\d{2,3}\s*%",
    r"\b(?:bater\w*\s)?\d{2,3}\s*la\s*suta\b(?:\sbater\w*)?", r"\b\d{2,3}\s*%\s*(?:bater\w*|acumulator\w*|sanatat\w*|battery|bat\b)?(?:\s*bater\w*)?",
    r"\b\d{1,5}\s*(?:cicluri|cilcluri|ciclu|cycles|incarcari|incarcare|cadre|shutter|declansari)\b(?:\s*(?:de\s)?(?:incarcare|bater\w*))?",
    r"\b(?:doar|numai|cu)?\s*\d{1,3}(?:[.,]\d{3})*\s*(?:km|kilometri)\b",
    r"\b(?:10|[5-9](?:[.,]\d)?)\s?/\s?10\b",                                      # 9/10
    r"\b\d{1,3}(?:[.,]\d{3})*\s*(?:lei|ron|euro|eur|usd)\b|\b\d+\s*€|€\s*\d+",
    r"\b(?:tel|telefon|whatsapp|sunati|suna)\w*\s*:?\s*0?7[\d. ]{8,12}",
    r"\b\d\s?/\s?\d\s?(?:inch\w*|\")", r"\b(?:aur|gold)\b(?:\s\w+){0,3}?\s(?:9|10|14|18|22|24)\s?k\b",
    r"\bbater\w*\s*:?\s*(?:de\s|la\s|cu\s)*(?:[5-9]\d|100)\b(?!\s?(?:ah|mah|wh|v|w|kwh|ore|h|km)\b)", r"(?<!\d)[1-5][.,]\d{1,2}\s*\(?\s*\d+\s*(?:recenzii|recenzie|review\w*)\b\)?", r"\bkm\s?:?\s?\d{1,5}\b", r"\bdiagonala\s*(?:de\s)?\d{2,3}\b(?!\s?(?:\"|inch|cm))",
    r"\bnr\.?\s?\d+\b", r"\banii\s?'?\d\d(?:\d\d)?(?:\s?-\s?'?\d{2,4})?\b", r"\b[48]kuhd\b", r"\bzoom\s?\d+\s?x\w*\b", r"\b\d{1,2}[.,]\d\s?(?:l|litri)\b", r"\b\d[.,]\d\s?canale\b")]

# ---------- 3. specificații ale căror cifre nu sunt modelul ----------
SPECS = [re.compile(rx) for rx in (
    r"\bairplay\s?\d\b", r"\busb\s?-?\s?(?:c|a|type-?c)?\s?\d(?:[.,]\d)?(?:\s?gen\s?\d)?(?:x\d)?\b", r"\busb\s?-?c\b", r"\btype?\s?-?c\b(?=\s*\d+\s?w)", r"\bhdmi\s?\d(?:[.,]\d)?\b",
    r"\b(?:bluetooth|bt|ble)\s?v?\d(?:[.,]\d)?\b", r"\bwi-?fi\s?\d[a-z]?\b", r"\bwindows\s?(?:1[01]|[78](?:[.,]1)?|xp|vista)(?:\s?(?:pro|home))?\b", r"\bwin\s?(?:1[01]|[78])(?:\s?(?:pro|home))?\b",
    r"\bandroid\s?(?:auto\b|\d{1,2}(?:[.,]\d)?\b)", r"\bios\s?\d{1,2}(?:[.,]\d+)*\b", r"\bpci\s?-?e?(?:xpress)?\s?(?:gen\s?)?\d(?:[.,]\d)?(?:\s?x\s?\d+)?\b", r"\bpci-?e\b", r"\bm\.2\b(?:\s?(?:2230|2242|2280))?", r"(?<=ssd )m2\b|\bm2(?= (?:ssd|nvme|sata|2280))",
    r"(?<=ssd )22(?:30|42|80)\b", r"\bdci\s?-?\s?p3\b", r"\bmini\s?-?led\b", r"\b\d{2}\s?:\s?\d{1,2}\b", r"\b\d{4}\s?series\b", r"\b\d[.,]\d\s?k\b", r"\bha?[ce][cg]?-?\s?001\b", r"\bnvme\b", r"\bsata[\s-]?(?:iii|3|600)?\b", r"\buhs[\s-]?i{1,3}\b(?:\s?v\d{2}\b)?", r"\b\d{2,5}\s?metri\b", r"\bmodel\s+a\d{4,5}\b", r"\bddr\s?\d[a-z]?\b(?:\s?-?\s?\d{4}\b)?", r"\bgddr\s?\d\w?\b", r"\bhdr\s?\d{2,4}\+?", r"\bhdr10\+?", r"\bdolby\s?(?:atmos|vision)\b",
    r"\b(?:wpa|ip|ipx)\s?\d{1,2}\b", r"\bip\d\d\b", r"\bg-?sync\b", r"\bfree-?sync\b",
    r"(?<=\w )motor\w*\s(?:honda|briggs\w*(?:\s(?:&|and|si)?\s?stratton)?|loncin|kohler|yamaha|lombardini|perkins|kubota|mitsubishi|bafang|shimano|yanmar)\s?-?\s?[a-z]{0,3}\s?\d*\w*\b", r"\bcl\s?\d{2}\b", r"\b\d{1,2}\s?ch(?:annels?)?\b", r"\b\d{1,3}\s?ohm\w*\b", r"\b\d{3,4}-nits\b",
    r"\b\d{1,3}(?:[.,]?\d{3})*(?:[.,]\d+)?\s?k?(?:dpi|fps|hz|lumeni|lumen|ansi(?:\s?lumeni)?|lm|mpx|mp|megapixel\w*|kva|kwh|mah|wh|bar|bari|rpm|ppm|nits|ms|db|mhz|ghz|mt/s|mb/s|gb/s|mbps|gbps|biti|bit|btu|litri|mp/h|km/h|kmh|nm|psi|dpi)\b(?:/\d+\s?hz)?",
    r"\b\d{1,2}(?:[.,]\d)?\s?mpx?\b", r"\b(?:4|5|8)\s?k\b(?!\s?(?:km|\d))(?:\s?(?:uhd|ultra hd|hdr))?", r"\b(?:2160|1440|1080|720|480)\s?[pi]\b", r"\b\d{3,4}\s?x\s?\d{3,4}\b", r"\bultra\s?-?hd\b", r"\buhd\b", r"\bultra\s?-?(?:wide|slim|hdr|short throw|portabil\w*|usor\w*|silent\w*)\b",
    r"\bfull\s?-?hd\b", r"\b[123]\s?x\s?(?:[789]|1[0-3])\b(?!\s?(?:gb|tb))", r"\b\d\s?-?\s?in\s?-?\s?\d\b", r"\b(?:360|180|90)\s?(?:°|grade|de grade|gr\b)", r"\d+\s?°c?", r"\bf\s?/\s?\d(?:[.,]\d)?\b", r"\bf\d[.,]\d\b",
    r"\b[123]\s?x\s?\d{1,2}\s?(?:vit\w*|v|sp\w*)\b", r"\b\d\s?x\s?\d{1,4}\s?w\b", r"\b\d{2,4}\s?w\s?[*x]\s?\d\b", r"\b\d\s?x\s?\d{1,3}\s?gb\b", r"\b(?:am[45]|lga\s?\d{3,4}|socket\s?\w+)\b", r"\brot\w*\s*360\b|\b360\s*rot\w*",
    r"\b\d\s?/\s?\d\s?(?:inch\w*|\")?(?=\s|$)", r"\b\d{1,3}\s?-\s?\d{1,3}\s?(?:kg|cm|ani|luni|persoane)\b", r"\b(?:amd\s)?expo\b|\b(?:intel\s)?xmp\b", r"\bli\s?-?\s?ion\b", r"\s-\s?[a-z]\d?\s?-\s*$",
    r"\b(?:qualcomm\s)?snapdragon\b(?:\s?\d{1,3}\+?(?!\s?(?:gb|tb)))?(?:\s(?:elite|extreme|plus|gen\s?\d|s))*", r"\b(?:mediatek\s)?(?:dimensity|helio|exynos)\s?[a-z]?\d{2,4}\b", r"\btensor\s?g\d\b", r"\b\d{2,4}\s?(?:de\s)?(?:zone|niti)\b",
    r"\bnon-?stop\b", r"\btop\s?\d+\b", r"\b3\s?-?d\b", r"\bsds\s?-?\s?(?:max|plus|quick)?\b", r"\b\d{1,3}(?:[.,]\d+)?\s?j\b", r"\b(?:clasa|clasa energetica)\s?[a-g]\b\+*", r"\bnr\.?\s?\d\b", r"\beuro\s?[3-6]\+?(?!\d)", r"\bblu-?ray\b", r"\bgta\s?(?:vi|v|iv|[456])\b", r"\b(?:fc|fifa|ea fc)\s?'?2\d\b",
    r"\b\d{2,3}\s?x\s?\d{2,3}(?:\s?x\s?\d{2,3})?\s?(?:cm|mm)\b", r"\b2[679]er\b", r"\b\d{1,3}\s?cai\b", r"\b\d{3,4}\s?wat[ti]i?\b",
    r"\bgoogle\s?(?:tv|play|assistant|asistent|cast)\b", r"\bblack friday\b", r"\bwake? ?up\b", r"\b\d+\s?-?\s?core\b", r"\b\d+\s?(?:nuclee|threads|fire)\b")]

INCH = re.compile(r"\b(\d{1,2}(?:[.,]\d{1,2})?)\s?(?:\"|''|-?\s?inch\w*\b|-?\s?inci\w*\b|-?\s?toli\b|-?\s?tol\b)")
CM = re.compile(r"\b(\d{2,3})\s?cm\b")
SCREEN = re.compile(r"\b(?:tv|televizor\w*|monitor\w*)\b")
COMPUTER = re.compile(r"\b(?:laptop\w*|notebook|ultrabook|tablet\w*|ipad|macbook|thinkpad|ideapad|elitebook|probook|latitude|vivobook|zenbook)\b")

BIKE = re.compile(r"\b(?:biciclet\w*|mtb|cursiera|rockrider|btwin|triban|trek|specialized|cube|scott|giant|merida|canyon|cannondale|orbea|haibike|ktm|radon|ghost|kross)\b")
AUDIO_SET = re.compile(r"\b(?:home ?cinema|soundbar\w*|sistem\w*|box[ae]|boxe|receiver|amplificator\w*|surround|audio|subwoofer|bara|amplituner|casti)\b")
CARD = re.compile(r"\b(?:micro\s?sd|sd|card\w*)\s*(?:de\s)?(?:memorie\s)?(?:micro\s?sd\s|sd\s|de\s)?\d{1,4}\s?(?:gb|tb)\b|\b\d{1,4}\s?(?:gb|tb)\s*(?:memory\s|micro\s?sd\s?|sd\s?)*(?:card|micro\s?sd)\b")      # cardul dat cu consola nu e memoria ei
# ---------- 4. memorie ----------
RAM_LAST, RAM_FIRST = re.compile(r"(?<!rom )(?<!rom: )\b(\d{1,3})\s?(?:gb?|giga\w*)?\s*(?:de\s|memorie\s)*(?:\(?ram|rami)\b\)?"), re.compile(r"\bram\s*(?:de\s|:|-|=)*\s*(\d{1,3})\s?(?:gb?|giga\w*)?\b")
RAM_DDR = re.compile(r"\b(\d{1,3})\s?gb?\s*(?=(?:lp)?ddr\s?\d)|\b(?!)(\d)")
# „12GB/512GB”, „8/256”, „6+128”: primul e RAM, al doilea stocarea
PAIR = re.compile(r"\b(2|3|4|6|8|12|16|18|20|24|32|36|48|64|96|128)\s?(?:gb?|giga)?\s?(?:ram\s?)?[/+x|,\-]\s?(16|32|64|128|256|512|1024|1|2|4)\s?(gb|tb|g|t|giga)?\b(?!\s?(?:ram|zoll|mm|cm|/|\d|hz|mp|w|v|kg|ah|jocuri|manet|control|bat|acumul|buc|an|luni))")
RPAIR = re.compile(r"\b(64|128|256|512|1024|1|2)\s?(gb|tb|g|t)?\s?[/+]\s?(3|4|6|8|12|16|18|24)\s?(?:gb?)?(?:\s?ram)?\b(?!\s?(?:/|\d|mp|an|luni|w|v|ah))")
STORE = re.compile(r"\b(\d{1,4}(?:[.,]\d{1,2})?)\s?(gb|tb|giga\w*|terr?a\w*|teri|gigi|gib)\b")
SMALL_G = re.compile(r"\b(16|32|64|128|256|512)\s?g\b")
WORD_MEM = re.compile(r"\b(?:memorie|memoria|stocare|mem\.?|rom|capacitate|storage)\s*(?:interna|de|:|-|=|\s)*\s*(16|32|64|128|256|512|1024|1|2)\s?(gb|tb|g|t)?\b(?!\s?(?:mp|mah|%))")

# ---------- 5. forme lipite sau prescurtate ----------
TYPOS = {"classic": "clasic cassic clasik classik", "series": "seris seres seriess", "watch": "wach wacth whatch wath", "samsung": "samsumg samsug samung samsun samsungs sasmung sansung samsong", "kingston": "kingstone kinston", "logitech": "loghitech logitec", "acer": "accer", "wacom": "wacome vacom", "aqirys": "aqiris akirys", "technics": "tehnics thechnics technichs", "iphone": "iiphone iph ipfone ihone iphoone iphine iphon ihpone iphne iphonne aifon ipone iphome iphoe iohone", "asus": "assus asuss", "laptop": "laprop leptop lapop laptob", "nintendo": "nitendo nintedo nintindo ninetendo",
         "macbook": "mackbook macbok macboock", "huawei": "huawey huwawei huawai hwawei", "xiaomi": "xiomi xaomi xiami xiaomy", "google": "gogole goole", "dyson": "dayson dysson daison", "bosch": "boch bosh bosch", "makita": "makitta maikta",
         "milwaukee": "millwaukee milwakkee milwauke milwuakee milwauke milwaukke", "cannondale": "canondale", "specialized": "speciallized specilized spezialized", "playstation": "playstacion plastation pleistation platstation", "xbox": "xboks", "lenovo": "lenvo lenova",
         "motorola": "motorolla", "husqvarna": "husquarna husqwarna husqvarma husvarna", "stihl": "sthil stil still", "karcher": "kercher karher", "delonghi": "delongi dilonghi", "thermomix": "termomix", "ryzen": "rysen rizen ryzan razen", "galaxy": "galaxi galazy", "apple": "appel aple aplle", "diesel": "disel"}
TYPOS = {bad: good for good, v in TYPOS.items() for bad in v.split() if bad != good and bad not in ("still", "stil")}
ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8"}
VAR_TAIL = r"pro|promax|max|plus|ultra|mini|lite|fe|neo|se|xl|slim|air|classic|turbo|master"
# „Laptop gaming HP Victus 15 5060”: la un calculator de jocuri, numărul singur e placa video; la un OptiPlex 3080 e modelul
BARE_GPU = (r"^(?=.*\b(?:gaming|legion|rog|tuf|victus|omen|nitro|predator|helios|alienware|aorus|loq|katana|strix|zephyrus)\b)(?!.*\b(?:rtx|gtx|geforce|optiplex|latitude|precision|vostro|thinkcentre|celeron|pentium)\b)"
            r"(.*?)(?<![\d.,-])\b(20[678]0|30[5678]0|40[5678]0|4090|50[5678]0|5090)(?=\s?(?:ti|super)\b|\b)(?!\s?(?:gb|lei|ron|mah|mhz|hz|rpm|x\s?\d))")
SPLITS = [(re.compile(rx), rep) for rx, rep in (
    (r"\b(iphone|ipad|playstation|redmi|airpods|macbook|gopro)(?=\d)", r"\1 "), (r"\bgalaxy(?=[saz]\d|note|watch|tab|buds)", "galaxy "),                # „iPhone15Plus”, „GalaxyS23”
    (r"\b((?:[1-9]0[5-9]0|16[56]0)(?:\s?(?:ti|super|xt|xtx))*)\s+gigabyte\b", r"\1 , gigabyte"),                                              # „RTX 3070 Gigabyte”: producătorul, nu 3.070 GB
    (r"([a-z]{4,})(\d{3,5}\s?pa)\b", r"\1 \2"), (r"\b\d{3,5}\s?pa\b", " "), (r"\bthunderbolt\s?-?\s?\d\b", "thunderbolt"), (r"\bair\s?-?\s?fr[yi]er\b", "airfryer"), (r"\b(?:dji\s)?avinox(?:\sm\d\w?)?\b", " "),                                 # aspirația lipită de marcă, portul, motorul de bicicletă: nu sunt modele
    (r"(?:(?<=[,;|+/-])\s*|\b(?:compatibil\w*|control|prin|merge) (?:cu |prin )?)(?:google (?:home|assistant)|amazon alexa|alexa)\b(?! (?:mini|max|hub|echo|\d))", " "),          # cu ce se leagă aspiratorul, nu cine l-a făcut
    (r"(?<!hard )\bdisk\b", "disc"), (r"\bipad\s?\(?\s?a\s16\b\)?", "ipad a16"), (r"\b(?:phenix|feniks|fennix)\b", "fenix"),
    (r"\bfenix\s?([5-9])\s?x\b", r"fenix\1x"), (r"\bfenix\s?e\b", "fenixe"), (r"\binstinct\s?e\b", "instincte"), (r"\bedge\s?explore(?:\s?(2))?\b(?!\s?\d)", lambda m: "edgeexplore" + (m[1] or "1")),
    (r"\bxperia\s?(1|5|10|pro-?i)\s?(?:(?:mark|mk)\s?)?(ii|iii|iv|v|vi|vii|viii)?\b", lambda m: "xperia" + m[1].replace("-", "") + (f" mark {ROMAN[m[2]]}" if m[2] else "")),
    (r"\b(samsung|galaxy)\s(?:z\s)?([3-9])\s(flip|fold)\b", r"\1 z \3 \2"), (r"\bult\s?(tower|field)\s?(\d{1,2})\b", r"ult\1\2"), (r"\bdyson\sgen\s?5(?:\s?detect)?\b", "dyson gen5detect"), (r"\b(?:dji\s)?osmo\s?nano\b", "dji osmonano"),
    (r"\bnespresso(?=\s(?:by\s|de\s?la\s)?de['` ]?\s?longhi\b)", " "),
    (BARE_GPU, r"\1rtx \2"),
    (r"\b(?:mult |mai |net )*(?:mai )?(?:bun\w*|tare|ieftin\w*|puternic\w*) (?:ca|decat) .*$", " "), (r"\b(?:echivalent\w*|similar\w*|alternativa|asemanator\w*) (?:cu|la|pt|pentru) .*$", " "),                     # „mai bun ca un Kukirin G2”
    (r"\btab a ?(7|8|10)[.,]([0-9])\b", r"taba\1x\2"), (r"\btab a ?\(?(10)[.,](1|5)\)?\b", r"taba\1x\2"),       # Tab A 8.0 (2015–2019) ≠ Tab A8 (2021)
    (r"\b(e[bhw])\s?-\s?([a-z]?\d{2,4})([a-z]{1,2})\b", r"\1\2\3"),                                                # proiectoare Epson: EB-1780W
    (r"\b(iphone 1[6-9]) e\b", r"\1e"), (r"\bi\s?-\s?([3579])\b(?=\s?-?\s?\d{3,5})", r"i\1"), (r"\bkugoo[\s-]*(?:kukirin|kirin)\b|\bkugoo\b(?= (?:g\d|m4|g booster))", "kukirin"), (r"\b(airpods|watch|buds\s?\d?|iphone \d{2}) (pro|ultra)(\d)\b", r"\1 \2 \3"), (r"\b\d{1,2}(?=(?:consol|telefo|laptop|biciclet|trotinet|televizo|monitoa|tablet|ceas|boxa|boxe|drona|drone)\w*)", " "), (r"\bxdj\s?-?\s?xz\b", "xdjxz"), (r"\bwii\s?u\b", "wiiu"), (r"\bi\s?-\s?(spin|gemm|snug|level|anchor|prodigi|quest|harbour|plenti|venture|irvana)\b", r"i\1"), (r"\bizi\s?-?\s?(plus|twist|turn|kid|flex|go|combi|comfort|modular)\b", r"izi\1"), (r"\bp(?:ionn?eer|ionner|ioner|ionier|ionnier)\b", "pioneer"), (r"\b([23])\s?n\s?1\b", r"\1in1"),
    (r"\bps\s?-?\s?([2-5])\b", r"ps\1"), (r"\bx\s?box\b", "xbox"), (r"\bde\s?walt\b", "dewalt"), (r"\brock\s?rider\b", "rockrider"), (r"\bon[\s-]the[\s-]go\b", "onthego"), (r"\bmini[\s-]?(?=pc\b|laptop|itx)", ""), (r"\balpha\s?-?\s?(7|9|1|6\d{3})(?:\s?([crs]))?\b", r"a\1\2"), (r"\b(note \d{1,2})\s(t|s)\b", r"\1\2"), (r"\bs(\d) max ?v\b", r"s\1 maxv"), (r"\b[a-z]{4,}\+(?=\s(?!\s*(?:husa|huse|folie|folii|incarcator|cutie|casti|cablu|accesorii|bonus|cadou|joc|jocuri|manet|controller|card|geanta|suport|tastatura|mouse|curea|toc|carcasa|factura|garantie|\d)))", lambda m: m[0][:-1]),
    (r"(?<=\b[as]\d)\s\+(?=\s*(?:$|[(,|/-]))|(?<=\b[as]\d\d)\s\+(?=\s*(?:$|[(,|/-]))", " plus "),
    (r"\bpro\s?-?max\b", "pro max"), (r"\bair\s?-?pods?\b", "airpods"), (r"\bplay\s?-?station\b", "playstation"), (r"\bplay station\b", "playstation"), (r"\bi\s?-?phone\b", "iphone"), (r"\bi\s?-?pad\b", "ipad"), (r"\bmac\s?-?book\b", "macbook"),
    (r"\bsteam\s?-?deck\b", "steam deck"), (r"\bthink\s?-?pad\b", "thinkpad"), (r"\bidea\s?-?pad\b", "ideapad"), (r"\bde['` ]\s?longhi\b", "delonghi"), (r"\bmaxi\s?-?cosi\b", "maxi cosi"), (r"\bkirkin\b|\bkukirkin\b|\bkukirink\b|\bkukiring\b", "kukirin"),
    (r"\bconsol(?:a|e) (?:de )?jocuri\b", "consola"), (r"\b(fold|flip)\s?(\d)\s?g\b", r"\1 \2"), (r"\b(air|mavic)\s?2\s?s\b", r"\1 2s"), (r"\bally\s?(?:-\s?)?x\b", "allyx"), (r"\bz\s?1\s?extrem\w*\b", "z1extreme"), (r"\blegion\s?go\s?s\b", "legiongos"), (r"\blegion\s?go\b", "legiongo"), (r"\bfan edition\b", "fe"),
    (r"\ba\s?7\s?([crs])\s?(ii|iii|iv|v|2|3|4|5)\b", lambda m: f"a7{m[1]} mark {ROMAN.get(m[2], m[2])}"), (r"\ba\s?7\s?(?:m\s?)?(ii|iii|iv|v|(?<=m)[2345])\b", lambda m: f"a7 mark {ROMAN.get(m[1], m[1])}"), (r"\bilce-?\s?7m(\d)\b", r"a7 mark \1"),
    (r"\b(?:canon\s)?eos\s?(rp|r)\b(?!\s?\d)", r"canon eos\1"), (r"\bcanon rp\b", "canon eosrp"), (r"\beos\s?-?\s?(\d{1,4}d\w*|r\d+\w?|m\d+|\d{3,4}d?)\b", r"\1"),
    (r"\bx-(t|e|h|s|pro)\s?-?\s?(\d{1,2})\b", r"x-\1\2"), (r"\ba\s?-?\s?([2-9])\s?-?\s?a\s+gen\w*", r" gen \1 "), (r"\bgame\s?cube\b", "gamecube"), (r"\b(live|tune|tour|wave|vibe|endurance) pro (\d)\b", r"\1 \2 pro"), (r"\b([sq]\d)\s?max\s?v\b", r"\1 maxv"), (r"\bsi\s+ob\b\.?\s*(?=[a-z])", " + obiectiv "), (r"\bv(\d)\s?x\b", r"v\1x"), (r"(\d)[.,]0\b(?!\s?(?:tdi|tsi|ghz|l\b))", r"\1"), (r"\b([a-z]{1,3}\d{3,5})/\d\d\b", r"\1"), (r"(?<=philips )(\d{4})/(?:0[015]|1[02]|20|60|79)\b", r"\1"), (r"\b(\d{4})/\d\b(?!\s?\d)", r"\1"), (r"\ba (doua|treia|patra|cincea|sasea|saptea|opta|noua|zecea) generati\w*\b", lambda m: " gen " + str("doua treia patra cincea sasea saptea opta noua zecea".split().index(m[1]) + 2)),
    (r"\bgbh\s?(\d)\s?-\s?(\d\d)\b", r"gbh\1\2"), (r"\b(rotopercutor bosch|bosch) ([2-9])\s?-\s?(\d\d)\b(?= (?:d|sds|f))", r"\1 gbh\2\3"),
    (r"\bmagnificas\b", "magnifica s"), (r"\bg-?shock\b", "gshock"), (r"\bz\s?-?\s?(fold|flip)\b", r"z \1"),
    (rf"\b((?:[a-z]{{0,2}}|note|watch|buds|tab|reno|find|mate|nova|magic|pixel|iphone|mini|air|mavic|gt|series|poco|redmi)?\d{{1,3}}[a-z]?)({VAR_TAIL})\b", r"\1 \2"),      # 14Pro, S26FE, S24Ultra
    (rf"\b((?:[a-z]{{0,2}})\d{{1,2}}[a-z]?) ?({VAR_TAIL})(max|plus|ultra)\b", r"\1 \2 \3"),
    (r"\b((?:rx|rtx|gtx)?\s?\d{3,4})\s?(xtx|xt|ti|super|gre)(?:\s?(super))?\b", r"\1 \2 \3"),                                                          # 6700xt, 4070tisuper
    (r"\b(rtx|gtx|rx)(\d{3,4})\b", r"\1 \2"))]
BODY_GEN = re.compile(r"\b([a-z]{0,4}\s?\d{1,4}[a-z]?)[\s-]?(ii|iii|iv)(x?)\b")

# ---------- 6. produsul și ce vine pe lângă ----------
PLUS_BRAND = re.compile(r"\b(?:iphone|apple|samsung|galaxy|xiaomi|redmi|poco|honor|huawei|oneplus|motorola|realme|oppo|vivo|nokia|pixel|roborock|dreame|ecovacs|irobot|roomba|tab|note|kindle|ipad|watch|buds)\b")
PLUS_FIT = re.compile(r"(?:\b(?:[a-z]{0,4}\d{1,4}[a-z]{0,2}|pro|max|note|reno|edge))\+(?=\s|$|[,/|(\-)])")          # „S26+”, „Tab A9+”, „Pro+”
RADIO = re.compile(r"\b(?:wi-?fi|wlan|gps)\s*(?:\+|si|/|&|plus)\s*(?:cellular|cell|cel|4g|5g|lte|sim|gsm|gps)\b|\bcellular\b|\blte\b")
EXTRA_WORD = r"(?:un |o |doua |2 |3 |4 |5 |\d+ )?(?:husa|huse|folie|folii|incarcator\w*|cutie|casti|adaptor\w*|cablu\w*|accesorii|bonus|cadou|jocuri|joc|manet\w*|controller\w*|card\w*|geanta|rucsac|suport|stand|tastatura|mouse|ochelari|telecomanda|baterie|baterii|acumulator\w*|toc|carcasa|curea|curele|stylus|pen|dock\w*|factura|garantie)"
PLUS_WORD = re.compile(rf"\bplus\b(?=\s+{EXTRA_WORD}\b)")                                                          # „Switch OLED plus 3 jocuri”
TRADE = re.compile(r"\b(?:dau |fac |accept |sau |si |ori |vand |/ ?)*(?:la )?schimb\w*\s+(?:doar |numai |si |sau |eventual |doar )*(?:cu|pe|pt|pentru)\b.*$")
SE_VERB = re.compile(r"\bse(?=\s+(?:vind\w*|vand\w*|da|dau|ofera|poate|pot|schimb\w*|accept\w*|livr\w*|pred\w*|inchid\w*|conect\w*|trimit\w*|ved\w*|vad\w*|potriv\w*|negoci\w*|test\w*|probe\w*|incarc\w*|incalz\w*|monteaza|foloseste|elibereaza|inchiriaza|afla|gaseste|cumpara|cauta)\b)")


def _amanet(s: str) -> str:
    """Numele, codul și adresa casei de amanet ies; rămâne produsul, fie că e scris înainte, fie după."""
    m = AMANET.search(s)
    if not m:
        return s
    from .identify import ACC_WORDS, ALIAS, BRANDS
    tail = re.sub(r"\bnon\s?-?\s?stop\b", " ", s[m.end():])
    spots = [x.start() for x in re.finditer(r"[a-z][a-z0-9]*", tail) if x[0] in BRANDS or x[0] in ALIAS or x[0] in ACC_WORDS or NOUN.fullmatch(x[0])]
    if spots:
        sep = re.search(r"[:|/]|\s-\s?|(?<=[a-z]\d)-|(?<=[a-z]\d\d)-", tail[:spots[0]])
        return tail[sep.end():] if sep else tail[spots[0]:]
    head = s[:m.start()]
    return head if re.search(r"[a-z]{3}", head) else s


def _branded(s: str) -> bool:
    from .identify import ALIAS, BRANDS
    return any(w in BRANDS or w in ALIAS for w in re.findall(r"[a-z][a-z0-9]*", s))


def _gb(n: str, unit: str) -> str:
    n = n.replace(",", ".")
    if unit and unit[0] == "t" or not unit and n in ("1", "2", "4"):
        v = float(n) * 1024
    else:
        v = float(n)
    if v in (1000, 1024):
        return "1tb"
    return f"{v / 1024:g}tb" if v >= 1024 and v % 1024 == 0 else f"{v:g}gb"


PC_LIKE = re.compile(r"\b(?:laptop\w*|notebook|ultrabook|thinkpad|ideapad|elitebook|probook|zbook|latitude|precision|optiplex|inspiron|vostro|vivobook|zenbook|legion|surface|pc|calculator|desktop|workstation|unitate|i[3579][\s-]\d{3,5}\w*|ryzen|core i[3579])\b")
VRAM = re.compile(r"(\b(?:rtx|gtx|rx|quadro|geforce|radeon|nvidia)\s?[a-z]?\d{3,4}\w*(?:\s(?:ti|super|xt|xtx|gre))*)\s*-?\s*\d{1,2}\s?gb?\b(?:\s?gddr\d\w?)?")
DISK = re.compile(r"\b(?:ssd|hdd|nvme|hard|stocare)\W{0,3}(?:de\s|m2\s)?(\d{1,4}(?:[.,]\d)?)\s?(gb|tb|g|t|tera)?\b|\b(\d{1,4}(?:[.,]\d)?)\s?(gb|tb|g|t|tera|1tera)?\s*(?:de\s)?(?:ssd|hdd|nvme|m\.?2)\b")
val = lambda x: float(x[:-2]) * (1024 if x.endswith("tb") else 1)


MODEL_BEFORE = re.compile(r"\b(?:iphone|redmi|xiaomi|note|pixel|honor|oneplus|ipad|magic) $")      # „iPhone 12 / 128 GB”: 12 e modelul, nu memoria RAM


def _memory(s: str, out: Title) -> str:
    """Scoate din text memoria și o împarte în RAM și stocare."""
    def ram(m):
        out.ram.add(f"{int(m[1])}gb")
        return " "

    def disk(m):
        n, u = (m[1], m[2]) if m[1] else (m[3], m[4])
        if not u and n not in ("120", "128", "240", "250", "256", "480", "500", "512", "960", "1000", "1024", "2000", "2048"):
            return m[0]                                      # „Latitude 5490 SSD …”: e modelul, nu discul
        g = _gb(n, u or "")
        if val(g) < 100:                                     # „16GB SSD” lipsește rar; „8GB, SSD” e memoria RAM dinainte
            return m[0]
        out.storage.add(g)
        return " "
    pc = bool(PC_LIKE.search(s))
    s = re.sub(r"\b(\d{1,2})\s?(?:gb)?\s?\+\s?(\d{1,2})\s?gb?\b(?:\s?ram)?", lambda m: (out.ram.add(f"{int(m[1])}gb"), " ")[1] if int(m[1]) <= 24 and int(m[2]) <= 24 and not pc else m[0], s)      # „6+6 GB”: RAM extins
    if re.search(r"\b(?:ssd|nvme)\b", s) and "macbook" not in s:      # la un MacBook, M2 e cipul
        s = re.sub(r"\bm\.?\s?2\b(?:\s?22(?:30|42|80)\b)?", " ", s)
    if pc:
        s = DISK.sub(disk, VRAM.sub(r"\1", s))
    for rx in (RAM_DDR, RAM_LAST, RAM_FIRST):
        s = rx.sub(ram, s)
    if not out.ram:
        s = PAIR.sub(lambda m: (out.ram.add(f"{int(m[1])}gb"), out.storage.add(_gb(m[2], m[3] or "")), " ")[2] if _pair_ok(m) and (pc or int(m[1]) <= 24) and not MODEL_BEFORE.search(m.string[:m.start()]) else m[0], s)      # „128/256 GB” la un telefon: două capacități, nu RAM
        s = RPAIR.sub(lambda m: (out.storage.add(_gb(m[1], m[2] or "")), out.ram.add(f"{int(m[3])}gb"), " ")[2] if (m[2] or m[1] not in ("1", "2")) else m[0], s)
    found = []
    s = STORE.sub(lambda m: (found.append(_gb(m[1], m[2])), " ")[1], s)
    for g in found:                                          # la calculatoare, ce nu e scris lângă SSD și e până la 96 GB e RAM
        (out.ram if pc and val(g) <= 96 else out.storage).add(g)
    if not out.storage:
        s = WORD_MEM.sub(lambda m: (out.storage.add(_gb(m[1], m[2] or "")), " ")[1], s)
        s = SMALL_G.sub(lambda m: (out.storage.add(m[1] + "gb"), " ")[1], s)
    # două valori fără „RAM” scris: cea mică lângă una de cel puțin 64 GB e memoria RAM
    if len(out.storage) == 2 and not out.ram:
        a, b = sorted(out.storage, key=val)
        if val(a) <= 32 and val(b) >= 128 and val(b) / val(a) >= 4 or val(a) <= 24 and val(b) >= 64:
            out.ram, out.storage = {a}, {b}
    if any(val(x) >= 64 for x in out.storage) and any(val(x) <= 24 for x in out.storage):
        out.storage = {x for x in out.storage if val(x) > 24}
    if not out.ram and len(out.storage) == 1 and val(next(iter(out.storage))) <= 12 and COMPUTER.search(s):      # „Tabletă …, 8GB”
        out.ram, out.storage = out.storage, set()
    return s


def _pair_ok(m) -> bool:
    """„8/256”, „12GB+256GB”, „16/1TB”: da. „15 / 128” sau „14, 256” (iPhone 14, 256GB): nu, acolo primul număr e modelul."""
    a, b, unit = int(m[1]), m[2], m[3] or ""
    first_unit = re.match(r"\d+\s?g", m[0])
    if b in ("1", "2", "4") and unit[:1] != "t":
        return False
    if m[0].count(",") or "|" in m[0]:
        return bool(first_unit)
    if re.search(r"-|x", m[0]) and not first_unit:
        return False
    big = int(b) * (1024 if unit[:1] == "t" else 1)
    return big >= 2 * a and (bool(first_unit) or "/" in m[0] or "+" in m[0])


def _split_plus(s: str) -> tuple[str, str]:
    """(produsul, ce vine pe lângă). „S26+” e variantă; „iPhone 14 + husă” e un telefon cu husă."""
    s = RADIO.sub(" cellular ", s)
    if PLUS_BRAND.search(s):
        s = PLUS_FIT.sub(lambda m: m[0][:-1] + " plus ", s)
    s = PLUS_WORD.sub("+", s)
    s = re.sub(r"(?<=[a-z])\+\s(?=[a-z]*\d[a-z0-9]{3,}\b)", " ", s)                   # „OptiGrill+ GC712D34”
    parts = [p for p in re.split(r"\s*\+\s*", s)]
    head = parts[0]
    if len(parts) > 1 and not _branded(head) and not re.search(r"\d", head) and len(re.findall(r"[a-z]{3,}", head)) <= 2:
        return " ".join(parts), ""                          # „Bormașină + autofiletantă Makita DLX2127”
    return head, " + ".join(p for p in parts[1:] if p.strip())


def clean(title: str) -> Title:
    out, s = Title(), fold(title).replace("_", " ")
    for rx in CODES if "lego" not in s else CODES[:2]:       # la LEGO, numărul din paranteză e chiar setul
        s = rx.sub(" ", s)
    s = SHOP_HEAD.sub("", s)
    s = _amanet(s)
    if (m := TRADE.search(s)) and re.search(r"\d|[a-z]{4}", s[:m.start()]):
        s = s[:m.start()]
    if b := re.search(r"\b(?:bater\w*|acumulator\w*|bat|bh|sanatat\w*(?: bater\w*)?)(?: original\w*)?\W{0,3}(?:de\s|la\s)?(\d{2,3})\s?%|\b(\d{2,3})\s?%\W{0,2}(?:bater\w*|acumulator\w*|sanatat\w*)", s):
        out.battery = int(b[1] or b[2])
    s = SE_VERB.sub(" ", s)
    s = re.sub(r"[a-z]+", lambda m: TYPOS.get(m[0], m[0]), s)
    for rx, rep in SPLITS:
        s = rx.sub(rep, s)
    if "fuji" in s:
        s = re.sub(r"\bx\s?-?\s?(t|e|h|s|pro)\s?-?\s?(\d{1,2})\b", r"x-\1\2", s)
    if BIKE.search(s):
        s = re.sub(r"(?<![\d.,])(\d{1,2})[.,](\d)\b(?!\s?(?:\"|inch|inci|kg|ah|v\b|cm))", lambda m: m[0] if m[1] in ("26", "27", "28", "29") else f"{m[1]}p{m[2]}", s)
    # „DJI Mini 4K” și „Fire TV 4K” sunt modele: rezoluția iese doar când descrie altceva
    s = re.sub(r"\b(mini|stick|chromecast)\s?4\s?k\b", r"\1 4kx", s)
    s = re.sub(r"^\W*(?:vand |telefon |tel )?(?=1[1-9] (?:pro|plus|mini)\b)", "iphone ", s)          # „16 PRO MAX 512 Gb”, fără marcă
    for rx in NOISE:
        s = rx.sub(" ", s)
    if not re.match(r"\W*(?:vand )?card\b", s):
        s = CARD.sub(" ", s)
    s = _memory(s, out)
    screen = bool(SCREEN.search(s)) and not COMPUTER.search(s) and "iphone" not in s
    s = INCH.sub(lambda m: (out.inch.add(m[1].replace(",", ".")), " ")[1], s)
    if COMPUTER.search(s):                         # „ecran 15.6”, fără semnul de inch
        s = re.sub(r"\b(1[0-8])[.,](\d)\b(?!\s?gh)", lambda m: (out.inch.add(f"{m[1]}.{m[2]}"), " ")[1], s)
    if screen:
        s = re.sub(r"\bdiagonala\s*(?:de\s)?(\d{2,3})\b", r"\1 cm", s) if not out.inch else s
        s = CM.sub(lambda m: (out.cm.add(int(m[1])), " ")[1], s)
    if AUDIO_SET.search(s):
        s = re.sub(r"\b[2-9][.,][01](?:[.,][24])?\b(?!\s?(?:gb|tb|inch|\"))", " ", s)           # „sistem 5.1”: câte boxe, nu modelul
    if re.search(r"\b(?:ssd|hdd|hard)\b", s):
        s = re.sub(r"\b[23][.,]5\b(?!\s?(?:\"|inch|gb|tb))", " ", s)               # „SSD … 2.5 SATA3”: formatul, nu modelul
    if re.search(r"\b(?:lampi|tuburi|tube)\b", s):
        s = re.sub(r"\b(?:el34|el84|kt\d{2,3}|6l6\w*|6v6\w*|ecc8\d|12a[xtu]7)\b", " ", s)      # tuburile dintr-un amplificator
    for rx in SPECS:
        s = rx.sub(" ", s)
    for m in re.finditer(r"\b([45])\s?g\b", s):
        out.net.add(m[1] + "g")
    s = re.sub(r"\b[2345]\s?g\b", " ", s)
    if screen and not out.inch:                    # „Televizor LG 43’ 108cm”, „Monitor Dell 24”: mărime, nu model
        s = re.sub(r"\b(\d{2,3})(?:'|\b)(?!\s?[a-z]*\d)(?=\s|$|')", lambda m: (out.inch.add(m[1]), " ")[1] if 15 <= int(m[1]) <= 100 else m[0], s, count=1)
    s, out.extra = _split_plus(s)
    if "cellular" in s:
        out.net.add("cellular")
        s = s.replace("cellular", " ")
    s = BODY_GEN.sub(lambda m: f"{m[1]}{m[3]} mark {ROMAN[m[2]]} ", s)          # „s5iix” → s5x, a doua generație
    out.text = re.sub(r"\s+", " ", s.replace("4kx", "4k")).strip(" -|/,;:")
    return out
