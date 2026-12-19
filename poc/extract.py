"""PoC pas 2: descoperire prin sitemap (permis de robots.txt) + extragere din JSON-LD Product/Offer.
Fiecare câmp păstrează sursa (jsonld / meta / html) și o încredere. Fără browser: HTML static."""
import gzip
import json
import random
import re
import sys
import time
from datetime import datetime, timezone

import requests

sys.path.insert(0, "poc")
from access_check import UA, allowed, rules_for_ua  # noqa: E402

SHOPS = {
    "dedeman.ro": {"base": "https://www.dedeman.ro", "sitemap": "https://www.dedeman.ro/media/sitemap/sitemap.xml"},
    "carrefour.ro": {"base": "https://carrefour.ro", "sitemap": "https://carrefour.ro/pub/sitemap/sitemap.xml"},
    "auchan.ro": {"base": "https://www.auchan.ro", "sitemap": "https://www.auchan.ro/sitemap.xml"},
}
S = requests.Session()
S.headers.update({"User-Agent": UA, "Accept-Language": "ro-RO,ro;q=0.9"})
random.seed(20261219)


def get(url):
    r = S.get(url, timeout=30)
    body = r.content
    if url.endswith(".gz") or body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return r.status_code, body.decode("utf-8", "replace")


def locs(xml):
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml)


KW = re.compile(r"bormasina|masina-de-gaurit|surubelnita-electrica|autofiletanta|polizor|flex|fierastrau|drujba|motocoasa|"
                r"compresor|generator|aspirator|telefon|smartphone|laptop|televizor|tableta|trotineta|bicicleta|cositoare|"
                r"rotopercutor|ciocan-rotopercutor|masina-de-insurubat|acumulator-|statie-de-lipit|nivela-laser|consola|casti|boxa", re.I)


def product_urls(cfg, rules, n=10):
    code, xml = get(cfg["sitemap"])
    urls, maps = [], locs(xml)
    subs = [u for u in maps if u.endswith((".xml", ".xml.gz")) or "sitemap" in u]
    pref = [u for u in subs if re.search(r"product|produs", u, re.I)] or subs
    if not subs:
        urls = maps
    for sm in pref[:40]:
        try:
            c, x = get(sm)
            urls += [u for u in locs(x) if not u.endswith((".xml", ".xml.gz"))]
        except Exception as e:
            print("  sitemap ERR", sm, e)
        time.sleep(1.5)
        if len([u for u in urls if KW.search(u)]) > 300:
            break
    from urllib.parse import urlparse
    ok = [u for u in urls if allowed(rules, urlparse(u).path + ("?" + urlparse(u).query if urlparse(u).query else ""))[0]]
    print(f"  sitemap: {len(subs)} sub-hărți, {len(urls)} URL-uri, {len(ok)} permise de robots.txt")
    rel = [u for u in ok if KW.search(u)]
    print(f"  din care relevante pentru revânzare (scule, electronice, biciclete): {len(rel)}")
    random.shuffle(rel)
    return rel[: n * 3]


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def extract(html, url):
    f = {}
    def put(k, v, src, conf):
        if v not in (None, "", []) and k not in f:
            f[k] = {"v": v, "src": src, "conf": conf}
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            data = json.loads(m.group(1).strip())
        except Exception:
            continue
        for d in walk(data):
            t = d.get("@type")
            t = t if isinstance(t, list) else [t]
            if "Product" not in t:
                continue
            put("name", d.get("name"), "jsonld", 0.95)
            b = d.get("brand")
            put("brand", b.get("name") if isinstance(b, dict) else b, "jsonld", 0.9)
            for g in ("gtin13", "gtin", "gtin12", "gtin14", "gtin8", "ean"):
                put("gtin", d.get(g), "jsonld:" + g, 0.95)
            put("mpn", d.get("mpn"), "jsonld", 0.9)
            put("sku", d.get("sku"), "jsonld", 0.9)
            put("model", d.get("model") if isinstance(d.get("model"), str) else None, "jsonld", 0.8)
            offers = d.get("offers")
            offs = [o for o in walk(offers) if isinstance(o, dict) and ("price" in o or "lowPrice" in o)] if offers else []
            if offs:
                o = offs[0]
                put("price", o.get("price") or o.get("lowPrice"), "jsonld:offers", 0.9)
                put("currency", o.get("priceCurrency"), "jsonld:offers", 0.95)
                put("availability", str(o.get("availability", "")).split("/")[-1], "jsonld:offers", 0.85)
                s = o.get("seller")
                put("seller", s.get("name") if isinstance(s, dict) else s, "jsonld:offers", 0.85)
                put("condition", str(o.get("itemCondition", "")).split("/")[-1], "jsonld:offers", 0.85)
                put("n_offers", len(offs) if len(offs) > 1 else None, "jsonld:offers", 0.8)
                ps = o.get("priceSpecification")
                if isinstance(ps, list):
                    for p in ps:
                        if "Strikethrough" in str(p.get("priceType", "")) or "ListPrice" in str(p.get("priceType", "")):
                            put("old_price", p.get("price"), "jsonld:priceSpecification", 0.8)
    # microdata schema.org (Dedeman / Magento): <meta itemprop="price" content="90.30">
    for prop, key, conf in (("price", "price", 0.9), ("priceCurrency", "currency", 0.95), ("gtin13", "gtin", 0.95), ("gtin", "gtin", 0.95),
                            ("mpn", "mpn", 0.9), ("sku", "sku", 0.85), ("availability", "availability", 0.85), ("name", "name", 0.85)):
        m = re.search(rf'itemprop="{prop}"[^>]*?(?:content|href)="([^"]+)"', html)
        if m:
            v = m.group(1).split("/")[-1] if prop == "availability" else m.group(1)
            put(key, v, "microdata:" + prop, conf)
    m = re.search(r'data-price-amount="([\d.]+)"[^>]*data-price-type="finalPrice"', html)
    if m:
        put("price", m.group(1), "html:finalPrice", 0.85)
    m = re.search(r'data-price-amount="([\d.]+)"[^>]*data-price-type="oldPrice"', html[:html.find("related") if "related" in html else len(html)])
    if m:
        put("old_price", m.group(1), "html:oldPrice", 0.8)
    for label, key in (("Cod producator", "mpn"), ("Cod produs", "sku"), ("EAN", "gtin"), ("Model", "model"), ("Brand", "brand"), ("Marca", "brand")):
        m = re.search(rf'<th[^>]*>\s*{label}\s*</th>\s*<td[^>]*>\s*([^<]{{1,60}})<', html, re.I)
        if m:
            put(key, m.group(1).strip(), "html:specificatii", 0.75)
    for prop, key in (("product:price:amount", "price"), ("product:price:currency", "currency"), ("og:title", "name"),
                      ("product:brand", "brand"), ("product:retailer_item_id", "sku")):
        m = re.search(rf'<meta[^>]+(?:property|name)="{re.escape(prop)}"[^>]+content="([^"]*)"', html, re.I)
        if m:
            put(key, m.group(1), "meta:" + prop, 0.7)
    try:
        if "price" in f:
            f["price"]["v"] = float(str(f["price"]["v"]).replace(",", "."))
    except ValueError:
        pass
    return f


def describe(rec):
    f = rec.get("fields", {})
    g = lambda k: (f.get(k) or {}).get("v")
    return (f"HTTP {rec.get('http')} {rec.get('ms')}ms | {str(g('name'))[:60]} | preț={g('price')} {g('currency')} "
            f"| vechi={g('old_price')} | gtin={g('gtin')} | mpn={g('mpn')} | sku={g('sku')} | stoc={g('availability')} "
            f"| vânzător={g('seller')} | id={rec.get('identity')} | {rec['url']}")


def identity_of(name):
    sys.path.insert(0, ".")
    from radar.identify import identify
    idt = identify(str(name or ""))
    return {"brand": idt.brand, "codes": sorted(idt.codes), "variants": sorted(idt.variants),
            "storage": sorted(idt.storage), "volts": sorted(idt.volts), "identifiable": idt.identifiable}


def main():
    out = {}
    for shop, cfg in SHOPS.items():
        print(f"\n===== {shop}")
        code, rtxt = get(cfg["base"] + "/robots.txt")
        rules = rules_for_ua(rtxt)
        cands = product_urls(cfg, rules)
        res = []
        for u in cands:
            if len(res) >= 10:
                break
            t0 = time.time()
            try:
                c, html = get(u)
            except Exception as e:
                res.append({"url": u, "error": str(e)[:120]})
                continue
            f = extract(html, u) if c == 200 else {}
            if c != 200 or ("price" not in f and "name" not in f):
                print(f"  (sărit: HTTP {c}) {u[:100]}")
                time.sleep(3)
                continue
            rec = {"url": u, "http": c, "ms": int((time.time() - t0) * 1000), "bytes": len(html),
                   "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fields": f,
                   "identity": identity_of((f.get("name") or {}).get("v"))}
            res.append(rec)
            print(f"  [{len(res)}] " + describe(rec))
            time.sleep(3)
        out[shop] = res
    print("\nJSON_START")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
