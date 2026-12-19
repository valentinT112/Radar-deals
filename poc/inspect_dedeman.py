"""De unde vine prețul la Dedeman? HTML static vs pagină randată (Playwright)."""
import re
import sys

sys.path.insert(0, "poc")
from extract import get  # noqa: E402

U = ["https://www.dedeman.ro/ro/topor-lumytools-lt33125-lama-otel-coada-fibra-1250-g/p/7004576",
     "https://www.dedeman.ro/ro/banda-adeziva-pentru-reparatii-tesa-duct-tape-56498-negru-50-m-x-48-mm/p/5007777"]
for u in U:
    c, h = get(u)
    print("=====", u, c, len(h))
    for kw in ("itemprop=\"price\"", "data-price", "\"price\"", "finalPrice", "price-final", "product-price", "lei", "ecommerce", "gtin", "ean"):
        for m in list(re.finditer(re.escape(kw), h))[:2]:
            print(f"  [{kw}] …{h[max(0, m.start() - 140): m.start() + 160]!r}")
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(user_agent="Mozilla/5.0 (compatible; RadarDealsPoC/0.1)")
        for u in U:
            pg.goto(u, wait_until="networkidle", timeout=45000)
            txt = pg.inner_text("body")
            prices = re.findall(r"\d{1,3}(?:\.\d{3})*,\d{2}\s*Lei|\d+[.,]\d{2}\s*lei", txt, re.I)[:6]
            print("RANDAT", u[-30:], "prețuri vizibile:", prices)
            for sel in ("[itemprop=price]", ".price", "[class*=price]", "[data-price]"):
                els = pg.query_selector_all(sel)[:3]
                print("   ", sel, [((e.get_attribute("content") or e.inner_text() or "")[:40]) for e in els])
        b.close()
except Exception as e:
    print("PLAYWRIGHT ERR", e)
