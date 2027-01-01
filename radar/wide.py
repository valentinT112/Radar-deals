"""Căutare largă: anunțurile noi din categorii întregi (orice marcă), nu doar modelele numite în config.

Mașinile stau într-un tabel propriu, cu marcă și model din datele site-ului; fiecare e comparată doar cu aceeași mașină."""
from __future__ import annotations

import re
import time

from . import vehicle
from .models import norm_text

MAKES = {181: "alfa-romeo", 182: "audi", 183: "bmw", 184: "chevrolet", 185: "chrysler", 186: "citroen", 187: "daewoo", 188: "fiat", 189: "ford", 190: "honda", 191: "hyundai", 192: "kia",
         193: "lancia", 194: "mazda", 195: "mercedes-benz", 196: "mitsubishi", 197: "nissan", 198: "opel", 199: "peugeot", 200: "renault", 201: "saab", 202: "seat", 203: "skoda",
         204: "subaru", 205: "suzuki", 206: "toyota", 207: "volkswagen", 208: "volvo", 296: "rover", 742: "dacia", 760: "smart", 762: "land-rover", 767: "lexus", 768: "jeep",
         769: "jaguar", 770: "dodge", 823: "ssangyong", 825: "mg", 829: "porsche", 831: "infiniti", 835: "isuzu", 837: "daihatsu", 841: "cadillac", 1638: "tesla"}
# categoriile OLX citite de la cele mai noi anunțuri în jos
CATS = {"Telefoane": "electronice-si-electrocasnice/telefoane-mobile", "Laptop și PC": "electronice-si-electrocasnice/laptop-calculator-gaming",
        "Componente PC": "electronice-si-electrocasnice/componente-laptop-pc", "Periferice": "electronice-si-electrocasnice/periferice-si-accesorii-laptop-pc-gaming",
        "Tablete": "electronice-si-electrocasnice/tablete", "Foto și gadgeturi": "electronice-si-electrocasnice/gadgets-wearables-si-camere-foto-video",
        "Drone": "electronice-si-electrocasnice/drone-si-accesorii", "Căști": "electronice-si-electrocasnice/casti-audio", "Audio": "electronice-si-electrocasnice/audio-hi-fi-si-profesionale",
        "Boxe și cinema": "electronice-si-electrocasnice/home-cinema-si-audio", "Televizoare": "electronice-si-electrocasnice/tv/televizoare", "Videoproiectoare": "electronice-si-electrocasnice/videoproiectoare-si-accesorii/videoproiectoare",
        "Electrocasnice": "electronice-si-electrocasnice/electrocasnice", "Îngrijire": "electronice-si-electrocasnice/ingrijire-personala", "Scule": "casa-gradina/scule-unelte-feronerie",
        "Grădină": "casa-gradina/gradina", "Biciclete": "hobby-sport-turism/biciclete-fitness/biciclete", "Biciclete electrice": "hobby-sport-turism/biciclete-fitness/biciclete-electrice",
        "Trotinete electrice": "hobby-sport-turism/trotinete-role-skateboard/trotinete-electrice", "Ceasuri": "moda-frumusete/ceasuri/ceasuri_barbati", "Cărucioare": "mama-si-copilul/carucioare-si-patuturi"}
CARS_OLX = "auto-masini-moto-ambarcatiuni/autoturisme"

SCHEMA = """CREATE TABLE IF NOT EXISTS cars(url TEXT PRIMARY KEY, mk TEXT, title TEXT, price REAL, year INTEGER, km INTEGER, fuel TEXT, hp INTEGER, cc INTEGER, gear TEXT, body TEXT,
  sport TEXT, sport_desc TEXT, var TEXT, awd INTEGER, rhd INTEGER, location TEXT, ts INTEGER, first INTEGER, ev INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS ix_cars ON cars(mk, year);
CREATE INDEX IF NOT EXISTS ix_cars_ev ON cars(ev, first);"""
COLS = ("url", "mk", "title", "price", "year", "km", "fuel", "hp", "cc", "gear", "body", "sport", "sport_desc", "var", "awd", "rhd", "location")


def family(make, model) -> str:
    """„skoda/octavia”; OLX și Autovit scriu altfel unele modele (c-class = c, 3-as-sorozat = seria-3, a4-avant = a4)."""
    m = str(model or "").lower().strip()
    make = str(make or "").lower().strip()
    if not m or not make or m in ("other", "altele", "alt-model", "diverse"):
        return ""
    m = re.sub(r"^(\d)-[a-zö]{2}-sorozat$", r"seria-\1", m)
    if make == "mercedes-benz":
        m = re.sub(r"^([a-z]{1,3})-(?:class|klasse|klass)$", r"\1", m)
    if make == "volvo":
        m = re.sub(r"^(xc|v|s|c)(\d0)$", r"\1-\2", m)
    m = re.sub(r"-(avant|limuzina|sportback|variant|combi|break|touring|estate|allroad)$", "", m)
    return f"{make}/{m}"


# Autovit ține separat modelele pe care noi le comparăm împreună, iar adresa „/mercedes-benz/e/” nu o știe: întoarce toate mașinile mărcii (1.01.2027)
ALSO = {"audi/a1": ("a1-sportback",), "audi/a3": ("a3-sportback", "a3-limuzina"), "audi/a4": ("a4-avant", "a4-allroad"), "audi/a5": ("a5-sportback", "a5-limuzina"), "audi/a6": ("a6-avant", "a6-allroad"),
        "audi/q3": ("q3-sportback",), "audi/q5": ("q5-sportback",)}


def autovit_url(mk: str, since: int) -> str:
    """Adresa căutării unui model pe Autovit, din anul dat; se completează cu filtre „&search[…]”."""
    make, model = mk.split("/", 1)
    if make not in ("mercedes-benz", "volvo") and mk not in ALSO:
        return f"https://www.autovit.ro/autoturisme/{mk}/de-la-{since}?"
    if make == "volvo":
        model = re.sub(r"^([vsc])-(\d0)$", r"\1\2", model)
    models = (model, *ALSO.get(mk, ()))
    return f"https://www.autovit.ro/autoturisme/{make}/de-la-{since}?" + "&".join(f"search%5Bfilter_enum_model%5D%5B{i}%5D={m}" for i, m in enumerate(models)) + "&"


def label(mk: str) -> str:
    return " ".join(w.upper() if len(w) <= 3 and not w.isdigit() else w.capitalize() for w in mk.replace("/", " ").replace("-", " ").split())


def limits(price: float) -> dict:
    """Pragurile pe clase de preț, la fel ca la modelele configurate până acum."""
    return {"profit_net_min": 1500 if price < 15000 else 2000 if price < 25000 else 3000 if price < 50000 else 4000, "roi_min": 15}


def save(db, ads, now=None) -> int:
    now, n = int(now or time.time()), 0
    for a in ads:
        if not a.get("mk") or not vehicle.complete(a) or a.get("bad"):
            continue
        v = [a.get(c) for c in COLS]
        for i, c in enumerate(COLS):
            if c in ("year", "km", "hp", "cc"):
                v[i] = vehicle.num(v[i])
            elif c in ("awd", "rhd"):
                v[i] = int(bool(v[i]))
        old = db.c.execute("SELECT price FROM cars WHERE url=?", (a["url"],)).fetchone()
        if old is None:
            db.c.execute(f"INSERT INTO cars({','.join(COLS)},ts,first) VALUES({','.join('?' * (len(COLS) + 2))})", (*v, now, now))
            n += 1
        else:                                              # la o scădere de cel puțin 5% o judecăm din nou
            db.c.execute("UPDATE cars SET price=?, ts=?, ev=CASE WHEN ? <= price*0.95 THEN 0 ELSE ev END WHERE url=?", (a["price"], now, a["price"], a["url"]))
    return n


def _rows(cur) -> list:
    """Rândurile salvate; cutia lipsă se ia din titlu, iar „230 km” devine 230.000 (mașinile salvate înainte de aceste reguli)."""
    return [ready(r) for r in cur]


def ready(r) -> dict:
    r = dict(r)
    r["gear"] = r["gear"] or vehicle.gear(r["title"])
    r["km"] = vehicle.real_km(r["km"], r["year"])
    return r


def pool(db, mk, year, days=30, now=None, back=1) -> list:
    cut = int(now or time.time()) - days * 86400
    return _rows(db.c.execute("SELECT * FROM cars WHERE mk=? AND year BETWEEN ? AND ? AND ts>=?", (mk, year - back, year, cut)))


def waiting(db, hours=168, now=None, limit=12000) -> list:
    """Mașini nejudecate încă, din ultimele 7 zile: cu timpul se adună destule la fel ca să le putem compara. Plus cele mai vechi, văzute chiar acum cu un preț mai mic."""
    now = int(now or time.time())
    return _rows(db.c.execute("SELECT * FROM cars WHERE ev=0 AND (first>=? OR ts>=?) ORDER BY first DESC LIMIT ?", (now - hours * 3600, now - 3600, limit)))


PARTS = 24


def second(db, table: str, part: int, parts=None, days=30, now=None) -> list:
    """O felie din vehiculele deja judecate (sau care au așteptat degeaba o săptămână), ca să le comparăm cu ce s-a strâns între timp.
    Cine a mai fost candidat nu se întoarce decât cu un preț mai mic."""
    now = int(now or time.time())
    cur = db.c.execute(f"""SELECT v.* FROM {table} v WHERE v.rowid % ? = ? AND v.first>=? AND (v.ev=1 OR v.first<?)
        AND NOT EXISTS (SELECT 1 FROM listings l JOIN deal_analyses a ON a.listing_id=l.id WHERE l.url=v.url AND a.price<=v.price*1.03)""", (parts or PARTS, part, now - days * 86400, now - 168 * 3600))
    return _rows(cur) if table == "cars" else [dict(r) for r in cur]


def cheap_first(db, ads) -> list:
    """Cele care par ieftine față de mașini de același an și putere, de orice marcă: pentru ele merită o căutare în plus."""
    import statistics
    groups = {}
    for r in db.c.execute("SELECT year, hp, price FROM cars"):
        groups.setdefault((r["year"], r["hp"] // 30), []).append(r["price"])
    med = {k: statistics.median(v) for k, v in groups.items() if len(v) >= 4}
    return sorted(ads, key=lambda a: a["price"] / med.get((a["year"], a["hp"] // 30), a["price"] / 0.9))


SAID_MAKES = {w: mk for mk, v in {"volkswagen": "volkswagen vw wv wolkswagen volswagen", "mercedes-benz": "mercedes", "hyundai": "hyundai hyunday", "land-rover": "rover", "alfa-romeo": "alfa",
                             **{x: x for x in "bmw audi renault dacia skoda ford peugeot volvo toyota nissan opel kia mazda porsche seat citroen mitsubishi tesla jeep jaguar suzuki lexus fiat honda cupra subaru chevrolet infiniti".split()}}.items() for w in v.split()}
MAKE = re.compile(r"\b(" + "|".join(SAID_MAKES) + r")\b")


def models(db) -> dict:
    """{marcă: {mk: numele modelului}}, pentru modelele văzute de cel puțin 15 ori."""
    out = {}
    for r in db.c.execute("SELECT mk, COUNT(*) n FROM cars GROUP BY mk HAVING n>=15"):
        make, _, model = r["mk"].partition("/")
        out.setdefault(make, {})[r["mk"]] = norm_text(model.replace("-", " ").lstrip("~"))
    return out


def misfiled(names: dict, mk: str, title: str) -> str:
    """Ce mașină spune titlul, când vânzătorul a ales alta din listă („VW Arteon” trecut la Audi A6): prețul s-ar compara cu altceva. "" când se potrivesc."""
    t, (make, _, model) = norm_text(title), mk.partition("/")
    said = {SAID_MAKES[x] for x in MAKE.findall(t)}
    if said and make in SAID_MAKES.values() and make not in said:
        return " ".join(sorted(said))
    own = norm_text(model.replace("-", " ").lstrip("~"))
    if make in ("bmw", "mercedes-benz") or not own or all(re.search(rf"\b{re.escape(w)}", t) for w in own.split()):     # „320d” și „C220” nu spun „Seria 3” sau „Clasa C”
        return ""
    return next((w for w in sorted(names.get(make, {}).values(), key=len, reverse=True) if len(w) > 1 and w not in own and own not in w and re.search(r"\b" + re.escape(w).replace(r"\ ", " ?") + r"\b", t)), "")


def done(db, urls):
    db.c.executemany("UPDATE cars SET ev=1 WHERE url=?", [(u,) for u in urls])


def prune(db, now=None, keep=60000):
    from . import archive
    archive.move(db, "masina", "ts<?", (int(now or time.time()) - 45 * 86400,))
    n = db.c.execute("SELECT COUNT(*) FROM cars").fetchone()[0]
    if n > keep:
        archive.move(db, "masina", "url IN (SELECT url FROM cars ORDER BY ts LIMIT ?)", (n - keep,))
