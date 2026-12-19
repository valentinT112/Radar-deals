"""Adaptoarele de surse. Niciunul nu ocolește blocări: fără proxy, fără browser automat, fără autentificare.
Fiecare întoarce anunțuri în același format:
{source, listing_id, url, title, price, currency, condition, location, description, published, image,
 seller_public, verified, method, query}"""
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import scanner  # noqa: E402  (doar funcții de citire; nu pornește botul)

UA = scanner.UA
DELAY = 3.0
PRICE_SNIPPET = re.compile(
    r"(?:(?:US\s?)?\$|€|£)\s?(\d{1,3}(?:[.,\s]\d{3})*(?:[.,]\d{1,2})?)|"
    r"(\d{1,3}(?:[.,\s\u00a0]\d{3})*(?:[.,]\d{1,2})?)\s?(lei|ron|€|eur|euro|\$)", re.I)
COND_RE = re.compile(r"\b(Nou|Utilizat|Defect|Pentru piese)\b")


class Skip(Exception):
    """Sursa nu poate rula (fără cheie, interzisă) – motivul intră în raport, nu e o eroare."""


def _num(s: str) -> float | None:
    s = s.replace("\u00a0", " ").strip()
    if re.search(r"[.,]\d{1,2}$", s):            # zecimale la final
        dec = s[-3:] if s[-3] in ".," else s[-2:]
        s = re.sub(r"[.,\s]", "", s[: -len(dec)]) + "." + dec[1:]
    else:
        s = re.sub(r"[.,\s]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


def price_from_text(text: str):
    m = PRICE_SNIPPET.search(text or "")
    if not m:
        return None, None
    if m.group(1):
        sym = re.match(r"(US\s?)?\$|€|£", m.group(0)).group(0)
        return _num(m.group(1)), {"€": "EUR", "£": "GBP"}.get(sym, "USD")
    cur = m.group(3).lower()
    return _num(m.group(2)), ("RON" if cur in ("lei", "ron") else "USD" if cur == "$" else "EUR")


# ---------------------------------------------------------------- detalii din pagina publică (JSON-LD)
def extract_detail(html: str) -> dict:
    """Câmpuri publice din JSON-LD Product/Offer. Nu salvăm nume/telefon de vânzător."""
    soup = BeautifulSoup(html, "html.parser")
    out = {}
    for sc in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(sc.string or "{}")
        except Exception:
            continue
        for d in (data if isinstance(data, list) else data.get("@graph", [data])):
            if not isinstance(d, dict) or "Product" not in str(d.get("@type", "")):
                continue
            off = d.get("offers") or {}
            off = off[0] if isinstance(off, list) and off else off
            out.update({
                "title": d.get("name") or out.get("title"),
                "description": (d.get("description") or "")[:600],
                "price": _num(str(off.get("price"))) if off.get("price") is not None else None,
                "currency": off.get("priceCurrency"),
                "condition": str(off.get("itemCondition") or d.get("itemCondition") or "").rsplit("/", 1)[-1] or None,
                "availability": str(off.get("availability") or "").rsplit("/", 1)[-1] or None,
                "image": (d.get("image") or [None])[0] if isinstance(d.get("image"), list) else d.get("image"),
                "sku": d.get("sku"), "gtin": d.get("gtin13") or d.get("gtin"), "mpn": d.get("mpn"),
            })
    pub = soup.find(attrs={"data-cy": "ad-posted-at"}) or soup.find(attrs={"data-testid": "ad-posted-at"})
    if pub:
        out["published"] = pub.get_text(" ", strip=True)
    return {k: v for k, v in out.items() if v not in (None, "")}


# ---------------------------------------------------------------- OLX (metoda botului: căutare publică)
class OlxNative:
    name, method = "olx.ro", "native"

    def __init__(self, fx):
        self.fx = fx
        self.requests = 0

    def search(self, q: dict) -> list[dict]:
        url = scanner.build_url({"q": q["q"]}, {"zona": ""})
        if not scanner.allowed_by_robots(url):
            raise Skip("robots.txt interzice căutarea")
        time.sleep(DELAY)
        self.requests += 1
        html = scanner.fetch(url)
        ads = scanner.get_listings(html, url, self.fx["EUR"])
        cond = self._conditions(html, url)
        out = []
        for a in ads:
            m = re.search(r"-ID(\w+)\.html", a["url"])
            out.append({"source": self.name, "listing_id": m.group(1) if m else a["url"], "url": a["url"],
                        "title": a["title"], "price": a["price"], "currency": "RON",
                        "condition": cond.get(a["url"]), "location": a.get("location") or None,
                        "verified": True, "method": self.method, "query": q["q"], "promoted": a.get("promoted")})
        return out

    @staticmethod
    def _conditions(html, page_url):
        """Starea (Nou/Utilizat) din cardul de rezultat, ca să nu deschidem fiecare anunț."""
        soup = BeautifulSoup(html, "html.parser")
        res = {}
        for a in soup.find_all("a", href=re.compile(r"/d/oferta/")):
            url = requests.compat.urljoin(page_url, a["href"]).split("?")[0].split("#")[0]
            node = a
            for _ in range(8):
                node = node.parent
                if node is None:
                    break
                m = COND_RE.search(node.get_text(" ", strip=True))
                if m:
                    res.setdefault(url, {"Nou": "nou", "Utilizat": "folosit"}.get(m.group(1), "defect"))
                    break
        return res

    def detail(self, item: dict) -> dict:
        if not scanner.allowed_by_robots(item["url"]):
            return {"detail_error": "robots"}
        time.sleep(DELAY)
        self.requests += 1
        try:
            return extract_detail(scanner.fetch(item["url"]))
        except Exception as e:                    # anunț șters, redirect etc.
            return {"detail_error": type(e).__name__}


# ---------------------------------------------------------------- eBay Browse API (oficial)
class EbayBrowse:
    name, method = "ebay", "official_api"
    TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
    SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"

    def __init__(self, marketplace="EBAY_DE"):
        cid, sec = os.environ.get("EBAY_CLIENT_ID"), os.environ.get("EBAY_CLIENT_SECRET")
        if not (cid and sec):
            raise Skip("lipsesc EBAY_CLIENT_ID / EBAY_CLIENT_SECRET (cont eBay Developers)")
        auth = base64.b64encode(f"{cid}:{sec}".encode()).decode()
        r = requests.post(self.TOKEN_URL, headers={"Authorization": f"Basic {auth}"},
                          data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"},
                          timeout=30)
        if r.status_code != 200:
            raise Skip(f"eBay a refuzat tokenul (HTTP {r.status_code})")
        self.token, self.mkt, self.requests = r.json()["access_token"], marketplace, 0

    def search(self, q: dict) -> list[dict]:
        params = {"limit": 50}
        if q.get("gtin"):
            params["gtin"] = q["gtin"]
        else:
            params["q"] = q["q"]
        self.requests += 1
        r = requests.get(self.SEARCH_URL, params=params, timeout=30,
                         headers={"Authorization": f"Bearer {self.token}", "X-EBAY-C-MARKETPLACE-ID": self.mkt})
        if r.status_code == 403:
            raise Skip("Browse API neaprobat în producție pentru această aplicație")
        r.raise_for_status()
        out = []
        for it in r.json().get("itemSummaries", []):
            p = it.get("price") or {}
            out.append({"source": self.name, "listing_id": it.get("itemId"), "url": it.get("itemWebUrl"),
                        "title": it.get("title", ""), "price": _num(str(p.get("value"))) if p.get("value") else None,
                        "currency": p.get("currency"), "condition": it.get("condition"),
                        "location": (it.get("itemLocation") or {}).get("country"),
                        "image": (it.get("image") or {}).get("imageUrl"),
                        "seller_public": {"feedback_pct": (it.get("seller") or {}).get("feedbackPercentage")},
                        "buying_options": it.get("buyingOptions"), "verified": True,
                        "method": self.method, "query": q.get("q") or q.get("gtin")})
        return out


# ---------------------------------------------------------------- motoare de căutare (doar rezultate indexate)
class _WebSearch:
    method = "search_api"

    def to_items(self, market, results, q):
        out = []
        for r in results:
            url, text = r.get("url", ""), f"{r.get('title', '')} {r.get('snippet', '')}"
            price, cur = price_from_text(text)
            out.append({"source": market, "listing_id": url, "url": url, "title": r.get("title", ""),
                        "snippet": r.get("snippet", "")[:300], "price": price, "currency": cur,
                        "page_type": page_type(market, url), "verified": False,   # pagina nu se deschide
                        "method": f"{self.name}:index_only", "query": q["q"]})
        return out


class BraveSearch(_WebSearch):
    name = "brave"
    URL = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self):
        self.key = os.environ.get("BRAVE_API_KEY")
        if not self.key:
            raise Skip("lipsește BRAVE_API_KEY")
        self.requests = 0

    def search(self, market, q):
        self.requests += 1
        r = requests.get(self.URL, params={"q": q["q"], "count": 20}, timeout=30,
                         headers={"X-Subscription-Token": self.key, "Accept": "application/json"})
        r.raise_for_status()
        res = [{"title": x.get("title", ""), "url": x.get("url", ""),
                "snippet": " ".join([x.get("description", "")] + (x.get("extra_snippets") or []))}
               for x in (r.json().get("web") or {}).get("results", [])]
        return self.to_items(market, res, q)


class SerpApiSearch(_WebSearch):
    name = "serpapi"

    def __init__(self):
        self.key = os.environ.get("SERPAPI_KEY")
        if not self.key:
            raise Skip("lipsește SERPAPI_KEY")
        self.requests = 0

    def search(self, market, q):
        self.requests += 1
        r = requests.get("https://serpapi.com/search.json", timeout=40,
                         params={"engine": "google", "q": q["q"], "num": 20, "api_key": self.key})
        r.raise_for_status()
        res = [{"title": x.get("title", ""), "url": x.get("link", ""), "snippet": x.get("snippet", "")}
               for x in r.json().get("organic_results", [])]
        return self.to_items(market, res, q)


AD_PATTERNS = {"olx.ro": r"/d/oferta/", "vinted.ro": r"/items/\d+", "publi24.ro": r"/anunt/",
               "okazii.ro": r"-a\d+(\.html)?$", "kleinanzeigen.de": r"/s-anzeige/", "wallapop.com": r"/item/",
               "leboncoin.fr": r"/ad/", "ebay": r"/itm/"}


def page_type(market, url):
    """Anunț individual sau pagină de listă (categorie/căutare)? Doar anunțurile individuale se numără ca anunțuri."""
    pat = AD_PATTERNS.get(market)
    return "anunt" if pat and re.search(pat, url) else "lista"
