"""Potrivire exactă în 4 niveluri, pe regulile deterministe din radar/identify.py (aceleași ca botul),
plus o pregătire a textului specifică anunțurilor (RAM, baterie %, „+ accesoriu”, diagonale, clone).
Un model AI poate doar SUGERA (`ai_hint`); verdictul îl dau regulile. radar/identify.py nu se modifică."""
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from radar.identify import identify, match  # noqa: E402

MATCH, PROBABLE, NO_MATCH, INSUFFICIENT = "MATCH", "PROBABLE MATCH", "NO MATCH", "INSUFFICIENT DATA"
QUALIFIERS = {"cappuccino", "smart", "plus", "prestige", "pronto", "elegance", "intensa", "latte", "cmpt"}
RISKY = re.compile(r"\b(modat|modata|modded|chipat|chipata|jailbreak|replica|copie)\b")
TRIMS = {"sport", "comp", "expert", "elite", "race", "sl", "slx", "ex", "pro", "evo", "start", "s", "base", "one"}
STRONG_BROKEN = re.compile(r"(?<!nu e )(?<!nu este )(?<!fara )\b(defect[a-z]*|pentru piese|nu porneste|nu functioneaza|"
                           r"display spart|ecran spart|icloud blocat|placa de baza arsa)\b")
ACC_START = re.compile(r"^(vand |vind )?(accesoriu|accesorii|husa|huse|folie|carcasa|cablu|incarcator|piston|perie|duza|filtru|"
                       r"baterie|acumulator|dock|suport|geanta|telecomanda|controller|maneta)\b")


def _ascii(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def prepare(title: str) -> str:
    """Curăță zgomotul tipic din titlurile de anunț înainte de identificare."""
    t = _ascii(title).replace("’", "'")
    t = re.sub(r"\bde\s*'?\s*longhi\b", "delonghi", t)
    t = re.sub(r"\b(ca si|ca la|tip|similar[a]?|asemanator|compatibil[a]? cu|replica|copie|for)\s+[a-z0-9]+", " ", t)
    t = re.sub(r"\b(\d{1,2})\s*/\s*(\d{2,4})\s*gb\b", r"\2gb", t)                  # 12/256GB -> 256gb
    t = re.sub(r"\b(\d{2,4})\s*/\s*(\d{1,2})\s*gb\b", r"\1gb", t)                  # 256/12GB -> 256gb
    t = re.sub(r"\b\d{1,2}\s*gb\s*(ram|ddr\d?|lpddr\d?x?)\b|\bram\s*:?\s*\d{1,2}\s*gb\b|\b\d+\s*\+\s*\d+\s*ram\b", " ", t)
    t = re.sub(r"\b(baterie|bateria|battery|akku|sanatate)?\s*:?\s*\d{1,3}\s*%\s*(baterie|bateria)?", " ", t)
    t = re.sub(r"\b13[.,]6\b|\b13[.,]3\b", "13 inch", t)
    t = re.sub(r"\b15[.,]3\b", "15 inch", t)
    t = re.sub(r"\b(\d{2})\s*-?\s*(inch|inches|\"|''|”|″|toli)\b", r"\1 inch", t)
    t = re.sub(r"\s\+\s|\s&\s", " cu ", t)                                          # „X + dock” = pachet, nu „X Plus”
    t = re.sub(r"\b(model|an|anul|din)\s+20\d\d\b|\b20[12]\d\b", " ", t)           # anul fabricației nu e cod de model
    return re.sub(r"\s+", " ", t).strip()


def _code(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _line_match(product, t):
    """Produse fără cod numeric (biciclete, espressoare): marcă + linie + nivel de echipare."""
    words = set(re.findall(r"[a-z0-9]+", t))
    if product["brand"] not in words:
        return (NO_MATCH, ["altă marcă"]) if identify(t).brand else (INSUFFICIENT, ["marca lipsește"])
    if product["line"] not in words:
        return NO_MATCH, [f"altă linie decât {product['line']}"]
    want, got = set(product.get("trim", [])), (TRIMS & words) - {product["line"]}
    extra = (QUALIFIERS & words) - want
    if extra:
        return NO_MATCH, [f"versiune diferită ({', '.join(sorted(extra))})"]
    if not got:
        return PROBABLE, ["nivelul de echipare lipsește din titlu"]
    if got == want:
        return MATCH, ["marcă, linie și echipare identice"]
    return NO_MATCH, [f"echipare {sorted(got)} ≠ {sorted(want)}"]


def classify(product: dict, item: dict, ai_hint: str | None = None) -> tuple[str, list[str]]:
    title = item.get("title", "")
    desc = _ascii(item.get("description", "") or item.get("snippet", ""))
    t = prepare(title)
    why = []

    gtin = _code(item.get("gtin"))
    if product.get("ean") and gtin:
        return (MATCH, ["EAN identic"]) if gtin == _code(product["ean"]) else (NO_MATCH, ["EAN diferit"])
    if ACC_START.search(t):
        return NO_MATCH, ["accesoriu (primul cuvânt din titlu)"]
    lid = identify(t)                                      # semnătura: DOAR din titlu
    if lid.broken or STRONG_BROKEN.search(desc):
        return NO_MATCH, ["defect / pentru piese"]
    if product.get("line"):
        return _line_match(product, t)
    target = identify(prepare(product["title"]))
    if lid.accessory and not target.accessory:
        return NO_MATCH, [f"accesoriu ({lid.accessory})"]
    if product.get("mpn") and _code(product["mpn"]) in _code(title + " " + desc):
        why.append("MPN găsit")
    if not lid.identifiable and not why:
        return INSUFFICIENT, ["marca sau modelul nu se pot citi din titlu"]

    if len(lid.storage) > 1:                                # „128GB ... 6GB” = stocare + RAM
        big = {x for x in lid.storage if int(re.sub(r"\D", "", x) or 0) >= 32 or x.endswith("tb")}
        if big and big != lid.storage:
            lid.storage = big
    # capacitatea lipsă din titlu se poate lua din descriere (o singură valoare)
    if target.storage and not lid.storage and desc:
        d_st = identify(prepare(desc[:400])).storage
        if len(d_st) == 1:
            lid.storage = d_st
            why.append("capacitate din descriere")
    level, conf = match(target, lid)
    if level == "different":
        if target.storage and len(lid.storage) > 1 and target.storage < lid.storage:
            saved, lid.storage = lid.storage, set(target.storage)
            same = match(target, lid)[0] == "exact"
            lid.storage = saved
            if same:
                return PROBABLE, ["anunț cu mai multe capacități"]
        if not target.gen and lid.gen and target.codes and target.codes <= lid.codes:
            return PROBABLE, ["generația nu e specificată în produsul căutat"]
        diffs = []
        if target.variants != lid.variants:
            diffs.append(f"variantă {sorted(lid.variants) or '-'} ≠ {sorted(target.variants) or '-'}")
        if target.storage and lid.storage and target.storage != lid.storage:
            diffs.append(f"capacitate {sorted(lid.storage)}")
        if target.sizes and lid.sizes and target.sizes != lid.sizes:
            diffs.append(f"diagonală {sorted(lid.sizes)}")
        if target.gen != lid.gen:
            diffs.append("generație diferită")
        if target.codes and lid.codes and not (target.codes <= lid.codes or lid.codes <= target.codes):
            diffs.append(f"model {sorted(lid.codes)}")
        return NO_MATCH, diffs or ["semnătură diferită"]
    if level == "similar":
        return (PROBABLE if why else INSUFFICIENT), why + ["doar cuvinte comune, fără cod de model"]

    missing = []
    if target.storage and not lid.storage:
        missing.append("capacitatea lipsește")
    if target.sizes and not lid.sizes and len(target.sizes) == 1 and "macbook" in t:
        missing.append("diagonala lipsește")
    if target.codes and not lid.codes and not why:
        missing.append("codul de model lipsește")
    if lid.bundle == "corp" and target.bundle != "corp":
        missing.append("doar corp (fără acumulatori)")
    no_codes_rule = conf == 0.75 and not target.codes      # ex. „Switch OLED”: variantă identică, fără cod
    if RISKY.search(t):
        missing.append("modificat / replică")
    if missing or (conf < 0.85 and not no_codes_rule):
        return PROBABLE, why + missing + ([f"încredere {conf}"] if conf < 0.85 and not no_codes_rule else [])
    if ai_hint == NO_MATCH:
        why.append("AI a sugerat NO MATCH – de verificat manual")
    return MATCH, why + [f"semnătură identică ({conf})"]


def price_sanity(items: list[dict]) -> int:
    """MATCH cu preț sub 35% din mediana MATCH-urilor aceluiași produs = probabil clonă/accesoriu → PROBABLE."""
    vals = sorted(i["price_ron"] for i in items if i.get("level") == MATCH and i.get("price_ron"))
    if len(vals) < 4:
        return 0
    med, n = vals[len(vals) // 2], 0
    for i in items:
        if i.get("level") == MATCH and i.get("price_ron") and i["price_ron"] < 0.35 * med:
            i["level"], i["why"] = PROBABLE, i["why"] + ["preț anormal de mic față de mediana potrivirilor"]
            n += 1
    return n
