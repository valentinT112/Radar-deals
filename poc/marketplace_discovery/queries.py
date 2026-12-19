"""Generatorul de interogări: pentru un produs dă căutări distincte per marketplace și per metodă.
Tipuri: model exact, sinonime, MPN, EAN/GTIN, categorie (doar unde marketplace-ul o acceptă)."""
import re
import unicodedata

DOMAIN = {"olx.ro": "olx.ro", "vinted.ro": "vinted.ro", "publi24.ro": "publi24.ro", "okazii.ro": "okazii.ro",
          "kleinanzeigen.de": "kleinanzeigen.de", "wallapop.com": "es.wallapop.com", "leboncoin.fr": "leboncoin.fr",
          "ebay": "ebay.de", "autovit.ro": "autovit.ro", "facebook.com/marketplace": "facebook.com/marketplace"}
# cum se scrie capacitatea pe fiecare piață (leboncoin: „256 Go”)
STORAGE_FMT = {"leboncoin.fr": "{n} Go"}
# cuvinte care scot accesoriile din rezultate (căutări web; OLX/eBay au filtrele lor)
NEG = {"RO": "-husa -folie -carcasa", "DE": "-hülle -panzerglas", "ES": "-funda -protector", "FR": "-coque -protection"}
COUNTRY = {"olx.ro": "RO", "vinted.ro": "RO", "publi24.ro": "RO", "okazii.ro": "RO", "kleinanzeigen.de": "DE",
           "wallapop.com": "ES", "leboncoin.fr": "FR", "ebay": "DE"}


def norm(q: str) -> str:
    q = unicodedata.normalize("NFKD", q).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", q).strip()


def _localize(text: str, market: str) -> str:
    fmt = STORAGE_FMT.get(market)
    if not fmt:
        return text
    return re.sub(r"\b(\d+)\s*gb\b", lambda m: fmt.format(n=m.group(1)), text, flags=re.I)


def generate(product: dict, market: str, method: str) -> list[dict]:
    """Întoarce [{q, kind}] fără duplicate (după forma normalizată)."""
    base = product["title"]
    out = []
    if method == "native":                       # căutarea site-ului: scurt, fără operatori
        out.append({"q": base, "kind": "model"})
        out += [{"q": s, "kind": "sinonim"} for s in product.get("synonyms", [])[:1]]
    elif method == "official_api":               # eBay Browse: q + gtin/mpn ca interogări separate
        out.append({"q": base, "kind": "model"})
        if product.get("ean"):
            out.append({"q": "", "gtin": product["ean"], "kind": "ean"})
        if product.get("mpn"):
            out.append({"q": product["mpn"], "kind": "mpn"})
    elif method in ("index_only", "search_api"):  # motor de căutare: site: + excluderi accesorii
        dom = DOMAIN[market]
        neg = NEG.get(COUNTRY.get(market, "RO"), "")
        out.append({"q": f'site:{dom} "{_localize(base, market)}" {neg}'.strip(), "kind": "model"})
        if product.get("mpn"):
            out.append({"q": f'site:{dom} "{product["mpn"]}"', "kind": "mpn"})
        if product.get("ean"):
            out.append({"q": f'site:{dom} "{product["ean"]}"', "kind": "ean"})
    seen, uniq = set(), []
    for x in out:
        k = norm(x["q"] + x.get("gtin", ""))
        if k and k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq
