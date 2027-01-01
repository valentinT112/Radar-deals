"""Mărci și linii adăugate în Radar 2.0, plus modulele de memorie RAM.

Mărcile de aici contează doar când titlul nu are deja una din lista principală (`identify.BRANDS`). Așa „SSD Crucial” dintr-un
laptop Dell sau „Ninja” din „Kawasaki Ninja” nu schimbă nimic din ce era deja recunoscut corect."""
from __future__ import annotations

import re

MORE = {w: w for w in """proscenic gaomon amflow zte nubia redmagic blackview doogee ulefone oukitel cubot tecno infinix vivo meizu kobo starlink oura whoop polar suunto coros zepp
joyor kaabo vsett inmotion teverun techlife motus inokim hitway ausom engwe fiido ado himo eleglide duotts rks fafrees onesport bezior samebike pegas dhs rockrider btwin triban riverside brompton gazelle cowboy tern
mackie rcf behringer numark akai teac revox edifier creative kef dynaudio nad rotel dali jamo canton magnat heco cabasse telefunken luxman sansui nakamichi roland korg presonus focusrite zoom tascam boss fender gibson ibanez epiphone squier
seagate crucial lexar adata patriot verbatim xfx sapphire palit powercolor inno3d gainward kfa2 pny evga colorful seasonic nzxt noctua ubiquiti mikrotik synology qnap keychron thrustmaster fanatec moza redragon roccat cherry glorious wooting
oculus creality elegoo anycubic prusa bambu kitchenaid ninja cosori breville cecotec magimix vitamix nutribullet liebherr aeg candy indesit zanussi hotpoint ariston hansa arctic miele hoover bissell tineco proscenic ilife
zhiyun godox aputure profoto leica olympus pentax hasselblad polaroid celestron skywatcher bresser vortex swarovski
deye growatt victron hitachi wurth fein rothenberger rems trotec telwin esab kemppi rupes stabila graphite loncin hecht ruris villager gardena echo mtd bestway intex landmann rapala minelab nokta
babybjorn ergobaby doona lionelo kinderkraft krausman inglesina babyzen nespresso lavazza sage
pni midland president myria aiwa aqirys wacom algolaser horizon tenways shengmilo nilox thomson microgo boyueda niu artlii daikin coswheel jmgo dimplex junama svs crown babybus classe quadral xgody xppen viofo dahua hikvision reolink tomtom
beyerdynamic jvc sharp grundig blaupunkt kenwood alpine hertz focal infinity teufel soundcore nothing tassimo niubo hover ecoflow topdon humminbird lowrance brother singer janome pfaff husky cub landroid
deerc polygon elgato borner razor ghd syareach plantronics jabra poly jenz colmi amflow wanbo chauvet njoy ridgeback vodafone audiophony conway parasound slx spit coccolle sanyo schneider apeman maxcom lupuscam fimi cmf cellly
kalkhoff gudereit winora stevens felt bergamont ghost lapierre mondraker commencal santacruz rossignol raymon corratec ktm radon vanmoof super73 talaria luna crussis velors sunn zundapp
metz loewe vestel horizon star nei akai orion philco hyundai allview utok serioux nemo jvc orava telestar strong
behringer allen midas soundcraft yamaha mapex pearl tama zildjian sabian kawai casio nord moog arturia novation maschine traktor hercules denon
waterpik oralb oral foreo silkn remington gillette wahl moser andis jrl vgr valera gamma elchim parlux babyliss
bestgreen alko mcculloch oleo efco dolmar shindaiwa kubota iseki agria grillo bcs cramer segway navimow ecoflow champion senci kipor pramac
yaber isinbox medion odys trekstor walksnail akko ducky epomaker monsgeek nuphy koga kellys espiro besafe axkid rel kz moondrop ziigat shanling ibasso
vivitek teclast sherwood elops mova hiby oneodio nebula evercross""".split()}
MORE.update({"paperwhite": "kindle", "kindle": "kindle", "powerbeats": "beats", "surron": "sur-ron", "wd": "wd", "gskill": "gskill", "xtreamer": "xtreamer", "gtx": "nvidia", "geforce": "nvidia", "radeon": "amd", "threadripper": "amd", "tplink": "tp-link"})
# mărci din două cuvinte; și ele doar când nu e alta
PAIRS = {"western digital": "wd", "westerndigital": "wd", "bambu lab": "bambu", "meta quest": "meta", "oculus quest": "meta", "allen heath": "allen-heath", "cooler master": "cooler-master", "be quiet": "be-quiet", "g skill": "gskill", "tp link": "tp-link",
         "bowers wilkins": "bowers", "cambridge audio": "cambridge", "van rysel": "van-rysel", "sky watcher": "skywatcher", "light bee": "sur-ron", "instant pot": "instant-pot", "peg perego": "peg", "john deere": "john-deere", "hifi rose": "hifi-rose", "holy stone": "holy-stone", "audio space": "audiospace", "continental edison": "continental-edison", "xp pen": "xp-pen", "pure rock": "be-quiet", "dark rock": "be-quiet", "rocky mountain": "rocky-mountain", "turtle beach": "turtle-beach", "kikka boo": "kikka-boo", "silk n": "silkn", "hot wheels": "hot-wheels"}
# cuvinte prea obișnuite ca să fie mărci singure: cer lângă ele un cuvânt din domeniul lor
ONLY_WITH = {"ninja": r"friteuz|air ?fry|blender|creami|gratar|grill|foodi|woodfire", "creative": r"box[ae]|boxe|casti|placa de sunet|sound|gigaworks|pebble|t\d\d|stage", "echo": r"drujb|motocoas|suflant|motofierastrau|foarfec|cs ?\d|srm", "sage": r"espress|expres|barista|rasnit|grinder|bambino|oracle",
             "boss": r"pedal|chitar|efect|katana|gt ?\d|rc ?\d|amplificator", "zoom": r"record|reporto|h\d|podtrak|efect|pedal", "polar": r"ceas|centur|h10|vantage|grit|pacer|ignite|unite", "cherry": r"tastatur|mouse|mx|kw", "arctic": r"frigider|combina|spalat|lada|aragaz|cuptor|cooler", "candy": r"spalat|cuptor|frigider|uscator|vase|plita",
             "moza": r"volan|baza|r\d|pedal|racing|gimbal", "zepp": r"ceas|watch|bratar", "echo ": r"", "vortex": r"luneta|optic|binoclu|red dot|viper|crossfire|razor|expresor|friteuz", "hansa": r"plita|cuptor|aragaz|frigider|spalat|baterie", "intex": r"piscin|saltea|jacuzzi|spa|barca", "ado": r"biciclet|bike|a\d\d", "himo": r"biciclet|bike|z\d\d|c\d\d",
             "coros": r"ceas|watch|pace|apex|vertix", "dali": r"box[ae]|boxe|oberon|zensor|opticon|spektor|soundbar", "canton": r"box[ae]|boxe|soundbar|gle|karat|ergo", "gibson": r"chitar|les paul|sg|es", "akai": r"mpc|mpk|magnetofon|deck|casetofon|amplificator|tv|televizor|gx|receiver|apc|midi", "graphite": r"bormasin|flex|polizor|fierastrau|ciocan|rotopercutor|energy",
             "razor": r"scooter|trotinet|kart|cart|crazy|electric", "poly": r"casti|headset|voyager|blackwire", "spit": r"pistol|cuie|rotoperc|picam|demolator|pulsa|\d{3}", "star": r"televizor|tv", "strong": r"receiver|router|tv", "orion": r"televizor|tv|telescop|radio", "horizon ": r"", "champion": r"generator|motopomp", "luna": r"compresor|strung|ferastrau", "felt": r"biciclet|bike|cursiera", "stevens": r"biciclet|bike|mtb|cursiera",
             "ghost": r"biciclet|bike|mtb|kato|lector", "pearl": r"tobe|toba|cinel|premier", "nord": r"stage|electro|lead|piano|sintetiz", "hercules": r"dj|controller|consola", "allen": r"heath|mixer|zed|qu", "gamma": r"masina|uscator|trimmer|clipper|tuns", "oral": r"periut|irigator|b", "nemo": r"televizor|tv|masina", "metz": r"blit|televizor|tv", "midas": r"mixer|m32|preamp", "vodafone": r"tab|smart|telefon|router", "elgato": r"", "grillo": r"motocult|masina|tractor", "agria": r"motocult|masina",
             "schneider": r"televizor|tv|radio|linie|amplificator|tuner|amplituner|deck|combina", "hyundai ": r"", "conway": r"biciclet|bike|mtb|grv|wme|\d\d\d", "polygon": r"biciclet|bike|mtb|siskiu", "hori": r"", "cmf": r"", "crown": r"xti|xls|dc ?\d|amplificator|statie|drivecore", "horizon": r"televizor|tv|\d{2}hl|smart", "president": r"statie|cb|radio", "nothing": r"phone|ear|cmf", "husky": r"", "hover": r"", "cub": r"", "infinity": r"box[ae]|boxe|subwoofer", "focal": r"box[ae]|boxe|casti|difuz|subwoofer|utopia|clear|elex|aria|chora|alpha|shape", "alpine": r"player|casetofon|subwoofer|amplificator|statie|ilx|cda|procesor", "brother": r"masina|imprimant|brodat|cusut|ptouch|mfc|dcp|hl",
             "classe": r"amplificator|cam|cap|cdp|monobloc", "niu": r"kqi|trotinet|scuter|nqi|mqi", "thomson": r"tv|televizor|camera|vm|casetofon|\d{2}[a-z]{2}", "vivo": r"telefon|x\d|v\d|y\d|5g|gb", "whoop": r"", "dhs": r"biciclet|bike|trotinet|mtb", "heco": r"box[ae]|boxe|victa|aurora|direkt",
             "rel": r"subwoofer|\b[rst]\d|\bht ?\d", "kz": r"casti|iem|in ?ear|z[a-z]\w*\d|as\d", "koga": r"biciclet|bike|roadchamp|myata|miyata"}
LINES = {
    "kindle": {"paperwhite", "oasis", "scribe", "colorsoft", "voyage"}, "sonos": {"one", "arc", "beam", "move", "roam", "five", "ray", "sub", "amp", "port", "connect", "ace"}, "beats": {"solo", "studio", "flex", "pill", "powerbeats"},
    "marshall": {"motif", "minor", "major", "monitor", "stanmore", "acton", "woburn", "emberton", "middleton", "willen", "tufton", "kilburn", "stockwell", "heston", "bromley"}, "harman": {"onyx", "aura", "citation", "luna", "soundsticks"}, "pioneer": {"xdjxz"}, "nintendo": {"ds", "dsi", "wii", "wiiu", "gamecube"}, "xgimi": {"elfin", "horizon", "halo", "mogo"}, "besafe": {"iziplus", "izitwist", "iziturn", "izikid", "iziflex", "izigo", "izicombi", "izicomfort", "izimodular"},
    "joie": {"ispin", "igemm", "isnug", "ilevel", "ianchor", "iprodigi", "iquest", "iharbour", "iplenti", "iventure", "iirvana", "parcel", "litetrax", "tourist", "mytrax", "versatrax", "pact", "finiti", "nitro", "vinca", "ramble", "calmi"}, "espiro": {"only", "galaxy", "sonic", "nano", "yoga", "fuel", "bueno", "next"}, "axkid": {"minikid", "rekid", "wolmax", "move", "bigkid", "modukid", "nextkid", "rearface"},
    "sony": {"linkbuds"}, "wd": {"blue", "black", "red", "green", "purple", "gold"}, "wacom": {"one", "intuos", "cintiq", "bamboo"}, "roborock": {"qrevo", "saros", "flexione"}, "kitchenaid": {"artisan", "classic", "mini"}, "sur-ron": {"bee", "ultra", "storm"}, "kaabo": {"mantis", "wolf", "skywalker"}, "doona": {"doona"}, "brompton": {"c", "p", "t", "g"}, "babyzen": {"yoyo"}, "rode": {"podmic", "videomic", "procaster", "podcaster"}, "dji": {"fpv"}, "surface": {"book", "go", "laptop", "studio"},
}
LINES["razer"] = set("deathadder blackshark huntsman viper basilisk kraken barracuda naga orochi cynosa ornata seiren blackwidow kishi wolverine leviathan nommo hammerhead kiyo tartarus iskur enki cobra blade".split())
LINES["orbea"] = set("laufey occam alma onna rise wild oiz rallon orca avant terra gain kemen diem carpe urrun keram denna".split())
LINES["cube"] = set("reaction stereo nuroad agree attain nulane litening aim analog attention acid access kathmandu touring ams two15 one44 aerium numove supreme elly".split())
# biciclete cunoscute după nume, fără număr; versiunea (Sport, Comp, Expert) și anul rămân de lămurit dacă nu scriu
BY_NAME = {"specialized": "rockhopper stumpjumper epic chisel tarmac roubaix allez diverge sirrus levo vado como kenevo enduro status aethos crux hardrock demo camber venge", "trek": "marlin roscoe fuel slash procaliber domane emonda madone checkpoint supercaliber xcaliber rail powerfly verve",
           "scott": "spark scale aspect genius addict foil speedster contessa patron strike ransom", "canyon": "neuron spectral aeroad endurace ultimate grail grizl torque strive lux exceed roadlite precede sender", "giant": "trance reign talon anthem defy tcr propel revolt contend escape fathom stance",
           "merida": "reacto scultura silex expresso matts ninety", "cannondale": "synapse supersix topstone trail scalpel habit moterra quick superv jekyll bad", "ghost": "kato lector riot nirvana", "ktm": "macina scarp chicago lycan"}
for _b, _w in BY_NAME.items():
    LINES[_b] = LINES.get(_b, set()) | set(_w.split())
LINES["logitech"] = {"superlight"}
TRIMS = {"sport", "comp", "expert", "pro", "elite", "sworks", "limited", "ltd", "base", "carbon", "race", "sl", "slx", "exc", "team", "advanced", "evo", "fsr", "alloy", "ex"}
LINE_WORDS = {"quest", "ring", "ender", "era", "studio", "solo", "play", "move", "roam", "pace", "vantage", "mantis", "wolf"}
WORDS_OF = {}
for _w, _b in MORE.items():
    WORDS_OF.setdefault(_b, set()).add(_w)
for _w, _b in PAIRS.items():
    WORDS_OF.setdefault(_b, set()).update(_w.split())


def find(words: list) -> str:
    """Marca din lista suplimentară; gol dacă nu e sau dacă cuvântul e prea obișnuit și nimic din jur nu-l confirmă."""
    t = " ".join(words)
    for k, b in PAIRS.items():
        if re.search(rf"\b{k}\b", t):
            return b
    for w in words:
        if w in MORE and (w not in ONLY_WITH or re.search(ONLY_WITH[w], t)):
            return MORE[w]
    return ""


# ---------- module de memorie RAM: produsul e tipul, capacitatea totală și forma, nu marca ----------
DDR = re.compile(r"\b(?:lp)?ddr\s?-?\s?([345])l?\b|\bpc([345])[l-]")
RAM_WORD = re.compile(r"\b(?:memori[ei]\w*|rami?|ecc|registered|vengeance|ripjaws|trident|fury|dominator|ballistix|t-?force|kit|cl\s?\d\d|so-?\s?dimm|u?r?dimm|placut\w*)\b")
NOT_RAM = re.compile(r"\b(?:i[3579][\s-]?\d{3,5}\w*|ryzen|xeon|celeron|pentium|rtx|gtx|rx \d|ssd|hdd|nvme|procesor|placa|unitate|sistem|monitor|telefon|tableta|emmc|cooler|sursa|carcasa)\b")
# „Laptop Acer 16 GB RAM DDR5 … Windows 11” e un laptop, nu o memorie pentru laptop
WHOLE_PC = re.compile(r"^\W*(?:(?:vand|vind|de vanzare|schimb|super|oferta|urgent)\W+)*(?:laptop|notebook|ultrabook|pc|calculator)\b(?!\W*(?:memori|ram|ddr|so))|\b(?:rtx|gtx|rx|i[3579]|ryzen)\s?-?\s?\d{3,5}|\bwindows \d|\b(?:aspire|nitro|ideapad|thinkpad|vivobook|zenbook|pavilion|elitebook|probook|latitude|inspiron|victus|swift)\b")
SPEED = re.compile(r"\b(\d{4,5})\s?(?:mhz|mt/?s|cl\s?\d\d)|\b(2133|2400|2666|2933|3000|3200|3600|4000|4800|5200|5600|6000|6400|6800|7200|8000)\b")


def ram_kit(s: str):
    """(„ddr5”, capacitatea totală în GB sau 0, „sodimm/dimm/server”, viteza) pentru un anunț de memorii; None dacă nu e așa ceva. `s` = titles.fold(titlu)."""
    m = DDR.search(s)
    if not m or not RAM_WORD.search(s) or NOT_RAM.search(s) or WHOLE_PC.search(s):
        return None
    form = "server" if re.search(r"\b(?:ecc|reg|registered|rdimm|lrdimm|server\w*)\b", s) else "sodimm" if re.search(r"\bso-?\s?dimm\b|\b(?:laptop\w*|notebook)\b", s) else "dimm"
    speed = SPEED.search(s)
    kits = [(int(x[1]), int(x[2])) for x in re.finditer(r"\b([1-9]|1[0-6])\s?(?:x|\*|buc(?:ati)? (?:de )?)\s?(\d{1,3})\s?g", s)] + [(int(x[2]), int(x[1])) for x in re.finditer(r"\b(\d{1,3})\s?gb?\s?(?:x|\*)\s?([1-9]|1[0-6])\b(?!\s?g)", s)]
    sizes = {int(x[1]) for x in re.finditer(r"\b(\d{1,3})\s?gb?\b(?!\s?(?:x|\*)\s?\d)", s)} & {1, 2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256}
    total = {n * k for n, k in kits}
    if kits:
        sizes -= {k for _, k in kits}
        gb = total.pop() if len(total) == 1 and (not sizes or sizes == {n * k for n, k in kits}) else 0
    else:
        many = re.match(r"\W*(?:vand |vind |set |kit )*(?:[2-9]|doua|patru) ?(?:x |buc|module|placut|memori)", s)
        gb = sizes.pop() if len(sizes) == 1 and not many else 0
    return f"ddr{m[1] or m[2]}", gb, form, int(speed[1] or speed[2]) if speed else 0
