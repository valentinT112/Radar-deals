"""Prețul din alte magazine pentru același model, ca o reducere să fie judecată față de piață, nu față de „prețul vechi” al magazinului.

Sursa web: Brave Search API (index propriu, interfață oficială, cheia BRAVE_KEY). Fără cheie, folosim doar magazinele 2Performant.
Rezultatele căutării nu se arhivează: păstrăm doar verdictul, cât timp oferta e în lista de azi."""
from __future__ import annotations

import re
import time
from urllib.parse import quote_plus, urlsplit

from . import compare, identify as ident
from .models import norm_text

URL = "https://api.search.brave.com/res/v1/web/search"
MIN_SAME, MIN_VS_NEW = 0.10, 0.25          # cât de jos sub cel mai ieftin din aceeași stare; resigilat față de nou
SPEC = re.compile(r"^(\d+x\d+.*|\d+[.,]?\d*(cm|mm|inch|in|ms|hz|ghz|mhz|mah|ah|wh|w|kw|v|gb|tb|mp|kg|g|l|ml|nm|rpm|cp|buc|bar|m|mbps|lm|k|cmc|cc|cp|rot|rot/min|curse\w*|bpm|psi|ppm|pcs|piese|trepte|rpm\w*)|ddr\d.*|ip\d+|wifi\d.*|usb.*|[a-z]+\d{1,2}|\d+|\d{4}mhz.*|core.*|m2.*|pcie.*|rtx.*|gtx.*|rx\d+.*|i[3579]\d+\w*|\d+bit|full.*|ultra.*)$")
SKIP = re.compile(r"\b(toner\w*|cartus\w*|unitate\w* (de )?imagin\w*|cilindr\w*|drum|developer|ribon\w*|consumabil\w*)\b")
KIT = re.compile(r"\b(kit|set|pachet|bundle|combo)\b|\+")
YEARS = re.compile(r"\b(19|20)\d\d\s*[-–]\s*(19|20)?\d\d\b")          # piese „pentru Opel 2011 - 2015”: modelul e al mașinii, nu al piesei
LEI = re.compile(r"(\d{1,3}(?:[. ]\d{3})+|\d{2,6})(?:[,.](\d{2}))?\s*(?:lei|ron)\b(?!\s*(?:/|pe|x)\s*lun)", re.I)
NOT_SHOP = ("olx.ro", "okazii.ro", "facebook.com", "youtube.com", "publi24.ro", "lajumate.ro", "price.ro", "compari.ro", "shopmania.ro", "skroutz.ro")


def shop_name(s: str) -> str:
    return re.sub(r"^(https?://)?(www\.)?", "", (s or "").strip().lower()).strip("/ ")


def tokens(title: str) -> set:
    """Cuvintele din titlu cu cratimele unite: 27GR93U-B → 27gr93ub (și 27gr93ub.aeu → 27gr93ub)."""
    out = set()
    for w in re.split(r"[\s,;:()\[\]/|\"']+", norm_text_keep(title)):
        w = w.strip(".-_")
        if w:
            out |= {w.replace("-", "").replace("_", ""), w.split(".")[0].replace("-", "").replace("_", "")}
    return {w for w in out if w}


def norm_text_keep(s: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).lower()


def code_of(title: str) -> str:
    """Codul producătorului din titlu (65c61ks, 27gr93ub), cel mai lung; "" dacă nu e unul sigur."""
    c = [w for w in tokens(title) if len(w) >= 6 and re.search(r"\d", w) and re.search(r"[a-z]", w) and re.fullmatch(r"[a-z0-9]+", w) and not SPEC.match(w)]
    return max(c, key=lambda w: (len(w), w)) if c else ""


def same(title: str, other: str) -> bool:
    """Același produs: cod de producător identic sau, fără cod, potrivire exactă de marcă, model și memorie."""
    if bool(KIT.search(norm_text_keep(title))) != bool(KIT.search(norm_text_keep(other))):
        return False
    o = ident.identify(other)
    if o.accessory or o.broken:
        return False
    code = code_of(title)
    if code:
        return code in tokens(other)
    if YEARS.search(title) or YEARS.search(other):
        return False
    me = ident.identify(title)
    return me.identifiable and ident.match(me, o)[0] == "exact"


def checkable(title: str) -> bool:
    me = ident.identify(title)
    return not SKIP.search(norm_text(title)) and not me.accessory and bool(code_of(title) or me.identifiable and not YEARS.search(title))


def query(title: str) -> str:
    me, code = ident.identify(title), code_of(title)
    if code:
        raw = next((w.strip(".,()[]") for w in title.split() if re.sub(r"[^a-z0-9]", "", norm_text_keep(w)) == code), code)
        return " ".join(x for x in (me.brand, raw) if x)
    return " ".join([me.query, *(g for g in sorted(me.storage) if g not in me.query)]).strip()


def google_link(title: str) -> str:
    return "https://www.google.com/search?udm=28&gl=ro&hl=ro&q=" + quote_plus(query(title) or title[:80])


def _num(v):
    try:
        return float(str(v).replace("\u00a0", "").replace(" ", "").replace(",", "."))
    except ValueError:
        return None


def _schema_prices(node, out):
    if isinstance(node, list):
        for x in node:
            _schema_prices(x, out)
    elif isinstance(node, dict):
        if str(node.get("priceCurrency", "")).upper() in ("RON", "LEI"):
            p = _num(node.get("lowPrice") or node.get("price"))
            if p:
                out.append(p)
        for v in node.values():
            if isinstance(v, (dict, list)):
                _schema_prices(v, out)


def result_price(r: dict, near: float):
    """Prețul dintr-un rezultat: datele structurate ale paginii; altfel cel mai mic preț plauzibil în lei din rezumat."""
    p: list = []
    _schema_prices([r.get("schemas"), r.get("product")], p)
    if not p:
        text = re.sub(r"<[^>]+>", "", " ".join([r.get("title") or "", r.get("description") or "", *(r.get("extra_snippets") or [])])).replace("\u00a0", " ")
        for m in LEI.finditer(text):
            p.append(float(re.sub(r"[. ]", "", m[1]) + "." + (m[2] or "00")))
    p = [x for x in p if 0.4 * near <= x <= 8 * near]          # rate lunare, taxe, accesorii
    return min(p) if p else None


def web_offers(data: dict, title: str, price: float, shop: str = "") -> list:
    out = {}
    for r in ((data or {}).get("web") or {}).get("results") or []:
        host = shop_name(urlsplit(r.get("url") or "").netloc)
        if not host.endswith(".ro") or host == shop_name(shop) or any(host == h or host.endswith("." + h) for h in NOT_SHOP):
            continue
        t = re.sub(r"<[^>]+>", "", r.get("title") or "")
        p = result_price(r, price) if same(title, t) else None
        if p and (host not in out or p < out[host]["price"]):
            out[host] = {"shop": host, "price": p, "url": r["url"], "title": t[:120], "state": compare.state_of(t) or "nou"}
    return sorted(out.values(), key=lambda x: x["price"])


def search(key: str, title: str, get=None) -> dict:
    if get is None:
        import requests
        get = requests.get
    r = get(URL, params={"q": query(title) + " preț lei", "count": 20, "country": "ALL", "search_lang": "ro", "extra_snippets": "true"},
            headers={"X-Subscription-Token": key, "Accept": "application/json"}, timeout=20)
    r.raise_for_status()
    return r.json()


def judge(price: float, state: str, offers: list) -> dict:
    """{"v": bun|slab|necunoscut, ...}. Comparăm cu cea mai ieftină ofertă din aceeași stare; resigilatul, în lipsă, cu produsul nou."""
    v = sorted((o for o in offers if o["state"] == state), key=lambda o: o["price"])
    need, basis = MIN_SAME, state
    if not v and state == "resigilat":
        v, need, basis = sorted((o for o in offers if o["state"] == "nou"), key=lambda o: o["price"]), MIN_VS_NEW, "nou"
    if not v:
        return {"v": "necunoscut", "ts": int(time.time())}
    low = v[0]
    save = 1 - price / low["price"]
    return {"v": "bun" if save >= need else "slab", "ref": low["price"], "shop": low["shop"], "url": low["url"], "n": len(v), "basis": basis,
            "save": round(save * 100), "ts": int(time.time())}
