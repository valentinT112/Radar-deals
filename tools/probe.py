import re, json, requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; RadarDeals/1.0; uz personal)"}
def nd(u):
    t = requests.get(u, headers=UA, timeout=30).text
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
    return json.loads(m.group(1)) if m else None
d = nd("https://www.vavato.com/en/c/household-equipment/c18fad6d-7f6c-4785-bc21-f7f2d894b53f")
cats = d["props"]["pageProps"]["menuCategories"]
for c in cats:
    print("CAT", c.get("title"), c.get("slug") or c.get("id"), "| copii:", [ (x.get("title"), x.get("slug")) for x in (c.get("children") or [])][:12])
lots = d["props"]["pageProps"]["lotsData"]
print("lotsData chei:", list(lots.keys()))
r0 = lots["results"][0]
print("exemplu structură lot (fără titlu):", json.dumps({k: (v if k not in ("title", "description", "image") else "…") for k, v in r0.items()})[:900])
slug = r0["urlSlug"]
L = nd(f"https://www.vavato.com/en/l/{slug}")
pp = L["props"]["pageProps"] if L else {}
s = json.dumps(pp)
for kw in ("premium", "Premium", "vat", "VAT", "fee", "Fee", "additionalCost", "costs", "handling", "transport", "shipping", "delivery"):
    idx = [m.start() for m in re.finditer(kw, s)][:3]
    for i in idx:
        print(f"  [{kw}]", s[max(0, i - 150): i + 200].replace("\n", " "))
print("lot pageProps chei:", list(pp.keys())[:40])
