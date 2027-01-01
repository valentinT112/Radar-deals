"""Motociclete, scutere și ATV-uri: citite pe categorii întregi și comparate doar cu același model, motor și ani apropiați."""
from __future__ import annotations

import math
import re
import statistics
import time

from .models import norm_text
from .vehicle import num

P = "auto-masini-moto-ambarcatiuni/"
CATS = {"Motociclete": P + "motociclete", "Scutere și ATV": P + "scutere-atv-utv"}
SCOOTER, ATV, UTV = 2844, 2845, 2846
MAKES = {2804: "aprilia", 2809: "bmw", 2815: "cf-moto", 2824: "honda", 2825: "husqvarna", 2827: "kawasaki", 2828: "ktm", 2839: "suzuki", 2842: "yamaha"}
# marca din titlu bate câmpul completat de vânzător („Outlander” trecut la Polaris)
TITLE_MAKES = [("can-am", r"can ?am|outlander|renegade|maverick"), ("polaris", r"polaris|sportsman|scrambler|rzr"), ("cf-moto", r"cf ?moto|[czu]force"), ("arctic-cat", r"arctic ?cat"),
               ("harley-davidson", r"harley"), ("ducati", r"ducati"), ("triumph", r"triumph"), ("piaggio", r"piaggio|vespa"), ("royal-enfield", r"royal enfield"), ("segway", r"segway")] + [
               (m, m) for m in ("linhai", "tgb", "goes", "kymco", "sym", "gilera", "malaguti", "peugeot", "benelli", "voge", "keeway", "mash", "aprilia", "bmw", "honda", "husqvarna", "kawasaki", "ktm",
                                "suzuki", "yamaha", "hisun", "aeon", "beta", "sherco", "gasgas", "mbk", "derbi", "zontes")]
TITLE_MAKES = [(m, re.compile(rf"\b(?:{rx})")) for m, rx in TITLE_MAKES]
ATV_LINES = re.compile(r"\b(outlander|renegade|maverick|sportsman|scrambler|rzr|ranger|cforce|zforce|uforce|raptor|yfz|grizzly|kodiak|warrior|banshee|kingquad|king quad|ltz|ltr|foreman|rincon|rubicon|trx|fourtrax|"
                       r"brute force|kfx|mxu|snarler|villain|fugleman|terrox|cobalt|blade|promax|worker)\b")
DEFAULT_LINE = {"cf-moto": "cforce", "linhai": "linhai", "tgb": "blade"}      # la restul, un ATV fără linie numită nu se poate compara
# ce ridică prețul: o ofertă fără ele nu se compară cu una care le are
PREM = [(n, re.compile(rx)) for n, rx in [("max", r"\bmax\b"), ("xmr", r"\bx ?mr\b"), ("xxc", r"\bx ?xc\b"), ("xtp", r"\bxt ?p\b"), ("ltd", r"\b(ltd|limited)\b"), ("premium", r"\bpremium\b"), ("6x6", r"\b6 ?x ?6\b"),
                                          ("touring", r"\btouring\b"), ("lung", r"\b(\d{3,4} ?l|long)\b"), ("adventure", r"\badventure\b"), ("sp", r"\bsp\b"), ("rally", r"\brall?y\b"), ("dakar", r"\bdakar\b"), ("tractor", r"\b(l7|t3b?|numar negru|inmatriculat\w*)\b")]]
NOT_IT = re.compile(r"\b(snowmobil\w*|ski ?doo|sea ?doo|motoschi|skijet|jet ?ski|spyder|remorca|platforma|piese|dezmembr\w*|motor complet|casca|geaca|cizme|manusi|jante|anvelope|copii|jucarie|cumpar|inchiriez|rampa|troliu|cutie|"
                    r"go ?kart|golf ?cart|pista|circuit|track ?day|stunt|proiect|fara acte)\b")
STOP = set("vand vind vanzare schimb sau de cu si la din in an anul fabr fabricatie motor motocicleta motociclete moto motoreta scuter scooter atv quad utv buggy maxiscuter noua nou urgent pret impecabil impecabila stare "
           "foarte buna perfecta cc cm cmc ccm abs efi new model import germania italia recent".split())
# stil „58” pentru 58.000 km: la un vehicul de peste 3 ani nu e un număr credibil
SCHEMA = """CREATE TABLE IF NOT EXISTS motos(url TEXT PRIMARY KEY, mk TEXT, kind INTEGER, title TEXT, price REAL, year INTEGER, km INTEGER, cc INTEGER, hp INTEGER, prem TEXT, location TEXT,
  ts INTEGER, first INTEGER, ev INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_motos ON motos(mk, year);"""
COLS = ("url", "mk", "kind", "title", "price", "year", "km", "cc", "hp", "prem", "location")


def make_of(title: str, param="", cat=None) -> str:
    t = norm_text(title)
    hits = sorted((m.start(), -m.end(), n) for n, rx in TITLE_MAKES if (m := rx.search(t)))
    param = str(param or "").lower()
    return hits[0][2] if hits else MAKES.get(cat) or ("" if param in ("other", "altele") else param)


def line_of(title: str, make: str, kind=None) -> str:
    """Modelul din titlu, când site-ul nu îl are ca dată: „Kymco X-Town 300i” → xtown."""
    t = norm_text(title)
    if kind in (ATV, UTV):
        m = ATV_LINES.search(t)
        return m[1].replace(" ", "") if m else DEFAULT_LINE.get(make, "")
    rx = dict(TITLE_MAKES).get(make)
    if rx and rx.search(t):
        t = t[rx.search(t).end():]                       # modelul stă după marcă
        t = re.sub(r"^\S+", "", t) if t[:1].strip() else t
    w = [x for x in t.split() if x not in STOP and x not in make.split("-") and not re.fullmatch(r"(19|20)\d\d", x)]
    for i, x in enumerate(w[:4]):
        if re.search(r"[a-z]", x):
            if re.fullmatch(r"\d+(cc|cm|cmc|cp|km|kw)", x):
                continue
            return x + (w[i + 1] if len(x) <= 2 and i + 1 < len(w) else "")
    return ""


def olx_params(a: dict, now=None) -> dict:
    """Datele tehnice ale unui vehicul cu două roți sau ATV; gol pentru altceva."""
    cat = (a.get("category") or {}).get("id")
    if not isinstance(cat, int) or not 2800 <= cat <= 2850:
        return {}
    p = {str(x.get("key")): x.get("normalizedValue") or x.get("value") for x in a.get("params") or [] if isinstance(x, dict)}
    title = str(a.get("title") or "")
    make, model = make_of(title, p.get("make"), cat), str(p.get("model") or "").lower()
    year, km = num(p.get("year")), num(p.get("rulaj_pana"))
    age = time.gmtime(now or time.time()).tm_year - (year or 9999)
    if km is not None and km < 1000 and age >= 3:
        km = None
    if model in ("", "other", "altele"):
        line = line_of(title, make, cat)
        model = "~" + line if line else ""
    kind = cat if cat in (SCOOTER, ATV, UTV) else 0
    t = norm_text(title)
    return {"moto": True, "kind": kind, "mk": f"{make}/{model}" if make and model else "", "year": str(year or ""), "km": km, "cc": num(p.get("enginesize")), "hp": num(p.get("engine_power")),
            "fuel": str(p.get("petrol") or ""), "prem": " ".join(n for n, rx in PREM if rx.search(t)), "new": p.get("state") == "new" or a.get("itemCondition") == "Nou"}


def usable(a: dict) -> bool:
    cc = num(a.get("cc"))
    return bool(a.get("mk") and num(a.get("year")) and cc and cc >= (200 if a.get("kind") in (ATV, UTV) else 49) and not a.get("new") and a.get("fuel") != "electric" and not NOT_IT.search(norm_text(a["title"])))


def family(mk: str, title: str = "") -> str:
    """Același model scris diferit de vânzători: suzuki/gsx-r-750, suzuki/gsx-r și suzuki/~gsxr sunt „suzuki/gsxr”. Motorul se compară separat."""
    a, _, b = mk.partition("/")
    w = "".join(x for x in re.split(r"[-\s]+", b.lstrip("~")) if x not in ("abs", "se", "a", "new"))
    f = re.sub(r"\d+", "", w)
    if f == "maverick":                                    # Trail, Sport, X3 și R costă de la 50.000 la 285.000 lei
        m = re.search(r"\bmaverick (?:\w+ )?(trail|sport|x3|r)\b", norm_text(title))
        f += m[1] if m else "?"
    return f"{a}/{f}" if f else mk


def comparable(ad: dict, c: dict, wider=False) -> bool:
    y, cy, cc, ccc = num(ad["year"]), num(c["year"]), num(ad["cc"]), num(c["cc"])
    back = 5 if wider else 2
    same = family(ad["mk"], ad["title"]) == family(c["mk"], c["title"]) if wider else ad["mk"] == c["mk"]
    if not same or ad.get("kind") != c.get("kind") or not (cc and ccc and y and cy) or not y - back <= cy <= y or abs(cc - ccc) > 0.08 * cc:
        return False
    hp, chp = num(ad.get("hp")), num(c.get("hp"))
    if ad.get("kind") == 0 and hp and chp and abs(hp - chp) > 0.15 * max(hp, chp):
        return False
    if set((c.get("prem") or "").split()) - set((ad.get("prem") or "").split()):
        return False
    km, ck = num(ad.get("km")), num(c.get("km"))
    return not (km and ck) or 0.7 * km - 1000 <= ck and (wider or ck <= 2 * km + 5000)


def comps(ad: dict, pool: list, wider=False) -> list:
    """wider: și cu până la 5 ani mai vechi sau mai rulate, cu modelul scris altfel. Prețul lor e mai mic
    (29.12.2026: mediana e la 97% din cea strictă), deci comparația rămâne prudentă."""
    out, seen = [], set()
    for c in pool:
        k = (norm_text(c["title"]), round(c["price"]))
        if c["url"] == ad["url"] or k in seen or k == (norm_text(ad["title"]), round(ad["price"])) or not comparable(ad, c, wider):
            continue
        seen.add(k)
        out.append({"url": c["url"], "title": c["title"], "price": c["price"], "source": "olx.ro", "match": 0.85, "year": str(c["year"]), "car": label(c)})
    return out


# Cât se schimbă prețul cu un an și cu 100.000 km, pe feluri și vârste; măsurat la 1.01.2027 pe 3.980 de anunțuri, între vehicule cu același model și motor
SLOPES = {0: ((2018, 0.052, 0.24), (9999, 0.049, 0.35)), SCOOTER: ((9999, 0.056, 0.44),), ATV: ((9999, 0.036, 1.0),), UTV: ((9999, 0.036, 1.0),)}


def digits(mk: str) -> list:
    """Numărul modelului: R 1200 RT și R 1250 RT sunt motociclete diferite, chiar dacă motoarele sunt apropiate."""
    return re.findall(r"\d+", mk.partition("/")[2])


def market(ad: dict, pool: list, top=15, near=0.15) -> list:
    """Cele mai apropiate vehicule cu același model și motor, de la cinci ani mai vechi la doi mai noi, cu prețul adus la anul și kilometrii lui ad.
    Pe 6.537 de anunțuri (1.01.2027): se pot judeca 44%, față de 34% înainte, iar eroarea medie a prețului scade de la 17% la 13%."""
    if not (ad.get("mk") and num(ad.get("year")) and num(ad.get("cc"))):
        return []
    year, km, cc, hp, kind, out, seen = num(ad["year"]), num(ad.get("km")), num(ad["cc"]), num(ad.get("hp")), ad.get("kind") or 0, [], {(norm_text(ad["title"]), round(ad["price"]))}
    mine, code, prem, rates = family(ad["mk"], ad["title"]), digits(ad["mk"]), set((ad.get("prem") or "").split()), next(x for x in SLOPES.get(kind, SLOPES[0]) if year <= x[0])
    for c in pool:
        cy, ccc, ck, chp, k = num(c["year"]), num(c["cc"]), num(c.get("km")), num(c.get("hp")), (norm_text(c["title"]), round(c["price"]))
        if c["url"] == ad["url"] or k in seen or (c.get("kind") or 0) != kind or not cy or not ccc or not -2 <= year - cy <= 5 or abs(cc - ccc) > 0.08 * cc or family(c["mk"], c["title"]) != mine:
            continue
        if code and (other := digits(c["mk"])) and other != code:
            continue
        if kind == 0 and hp and chp and abs(hp - chp) > 0.15 * max(hp, chp) or set((c.get("prem") or "").split()) - prem:
            continue
        dy, dk = year - cy, max(-0.6, min(0.6, (km - ck) / 100000)) if km is not None and ck is not None else 0
        close = math.exp(-abs(dy) / 3 - abs(dk) / 0.3 - (0.3 if (km is None) != (ck is None) else 0))
        if close < near:
            continue
        seen.add(k)
        out.append((close, {"url": c["url"], "title": c["title"], "price": round(c["price"] * math.exp(rates[1] * dy - rates[2] * dk)), "asked": c["price"], "source": "olx.ro", "match": 0.85, "year": str(cy), "car": label(c)}))
    out.sort(key=lambda x: -x[0])
    return [c for _, c in out[:top]]


def label(x: dict) -> str:
    f = lambda n: f"{n:,}".replace(",", ".")
    return " · ".join(v for v in [name(x["mk"]), str(x.get("year") or ""), f"{num(x['cc'])} cmc" if num(x.get("cc")) else "", f"{num(x['hp'])} CP" if num(x.get("hp")) else "",
                                  (x.get("prem") or "").replace("tractor", "înmatriculat").upper().replace("ÎNMATRICULAT", "înmatriculat").strip(), f"{f(num(x['km']))} km" if num(x.get("km")) else "km nespecificați"] if v)


def name(mk: str) -> str:
    mk = re.sub(r"/~", "/", mk)
    a, _, b = mk.partition("/")
    b = "" if b == a else b
    return " ".join(w.upper() if len(w) <= 3 or re.search(r"\d", w) else w.capitalize() for w in (a.replace("-", " ") + " " + b.replace("-", " ")).split())


def query(ad: dict) -> str:
    a, _, b = ad["mk"].partition("/")
    b = b.lstrip("~")
    extra = "" if re.search(r"\d", b) else f" {num(ad['cc'])}" if ad.get("kind") in (ATV, UTV) and num(ad["cc"]) % 10 == 0 else ""
    return re.sub(r"\s+", " ", (a if a == b else f"{a} {b}").replace("-", " ") + extra)


def limits(price: float) -> dict:
    return {"profit_net_min": 700 if price < 5000 else 1200 if price < 15000 else 2000 if price < 30000 else 3500, "roi_min": 15}


# ---------- memorie ----------
def save(db, ads, now=None) -> int:
    now, n = int(now or time.time()), 0
    for a in ads:
        if not usable(a) or a.get("bad") or a.get("defect"):
            continue
        v = [num(a.get(c)) if c in ("year", "km", "cc", "hp") else a.get(c) for c in COLS]
        if db.c.execute("SELECT 1 FROM motos WHERE url=?", (a["url"],)).fetchone() is None:
            db.c.execute(f"INSERT INTO motos({','.join(COLS)},ts,first) VALUES({','.join('?' * (len(COLS) + 2))})", (*v, now, now))
            n += 1
        else:
            db.c.execute("UPDATE motos SET price=?, ts=?, ev=CASE WHEN ? <= price*0.95 THEN 0 ELSE ev END WHERE url=?", (a["price"], now, a["price"], a["url"]))
    return n


def pool(db, ad, days=45, now=None) -> list:
    y = num(ad["year"])
    return [dict(r) for r in db.c.execute("SELECT * FROM motos WHERE mk=? AND year BETWEEN ? AND ? AND ts>=?", (ad["mk"], y - 2, y, int(now or time.time()) - days * 86400))]


def pool_make(db, ad, days=45, now=None) -> list:
    """Toate modelele mărcii, pentru comparația largă."""
    return [dict(r) for r in db.c.execute("SELECT * FROM motos WHERE mk LIKE ? AND ts>=?", (ad["mk"].partition("/")[0] + "/%", int(now or time.time()) - days * 86400))]


def waiting(db, hours=336, now=None, limit=8000) -> list:
    now = int(now or time.time())
    return [dict(r) for r in db.c.execute("SELECT * FROM motos WHERE ev=0 AND (first>=? OR ts>=?) ORDER BY first DESC LIMIT ?", (now - hours * 3600, now - 3600, limit))]


def cheap_first(db, ads) -> list:
    """Întâi cele care par ieftine față de altele de același tip, vârstă și motor."""
    g = {}
    key = lambda r: (r["kind"], (r["year"] or 0) // 4, (r["cc"] or 0) // 250)
    for r in db.c.execute("SELECT kind, year, cc, price FROM motos"):
        g.setdefault(key(r), []).append(r["price"])
    med = {k: statistics.median(v) for k, v in g.items() if len(v) >= 4}
    return sorted(ads, key=lambda a: a["price"] / med.get(key(a), a["price"] / 0.9))


def done(db, urls):
    db.c.executemany("UPDATE motos SET ev=1 WHERE url=?", [(u,) for u in urls])


def prune(db, now=None):
    from . import archive
    archive.move(db, "moto", "ts<?", (int(now or time.time()) - 60 * 86400,))
