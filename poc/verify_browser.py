"""Verificare independentă: pagina randată într-un browser real (Chromium/Playwright).
Citește prețul AFIȘAT în zona produsului principal (după titlul H1) și îl compară cu prețul extras din HTML static."""
import json
import re
import time

from playwright.sync_api import sync_playwright

SAMPLE = json.load(open("poc/sample.json"))
PRICE_RE = re.compile(r"(\d{1,3}(?:[.\s]\d{3})*(?:[.,]\d{1,2})?)\s*(?:lei|ron)\b", re.I)
SEL = {"dedeman.ro": ".product-info-main .price-box .price, .product-info-price .price",
       "carrefour.ro": ".product-info-main [data-price-type=finalPrice] .price, .product-info-main .price",
       "auchan.ro": "[class*=sellingPrice], [class*=price]"}


def num(s):
    s = s.replace("\xa0", " ").strip()
    m = PRICE_RE.search(s + " lei") if "lei" not in s.lower() else PRICE_RE.search(s)
    if not m:
        return None
    v = m.group(1).replace(" ", "")
    if "," in v and "." in v:
        v = v.replace(".", "").replace(",", ".")
    elif "," in v:
        v = v.replace(",", ".")
    elif v.count(".") == 1 and len(v.split(".")[1]) == 3:
        v = v.replace(".", "")
    try:
        return float(v)
    except ValueError:
        return None


out = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(locale="ro-RO", viewport={"width": 1366, "height": 900},
                        user_agent="Mozilla/5.0 (compatible; RadarDealsPoC/0.1; verificare)")
    pg = ctx.new_page()
    for row in SAMPLE:
        rec = {**row}
        try:
            resp = pg.goto(row["url"], wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(4000)
            rec["http"] = resp.status if resp else None
            h1 = pg.query_selector("h1")
            rec["h1"] = (h1.inner_text().strip()[:90] if h1 else None)
            vis = None
            for el in pg.query_selector_all(SEL[row["shop"]])[:8]:
                if el.is_visible():
                    t = el.inner_text().strip()
                    v = num(t) if re.search(r"\d", t) else None
                    if v:
                        vis = v
                        rec["sel_text"] = t[:40]
                        break
            if vis is None:   # rezervă: primul preț vizibil din text după H1
                body = pg.inner_text("main") if pg.query_selector("main") else pg.inner_text("body")
                i = body.find(rec["h1"][:30]) if rec.get("h1") else 0
                m = PRICE_RE.search(body[max(0, i):max(0, i) + 3000])
                vis = num(m.group(0)) if m else None
                rec["sel_text"] = m.group(0)[:40] if m else None
            body = pg.inner_text("body").lower()
            rec["unavailable_text"] = any(k in body for k in ("stoc epuizat", "indisponibil", "nu mai este disponibil", "produs indisponibil", "momentan indisponibil"))
            rec["visible_price"] = vis
            ex = row["price"]
            rec["match"] = (vis is not None and ex is not None and abs(vis - float(ex)) < 0.011)
            print(f"[{row['shop']}] extras={ex} afișat={vis} ({rec.get('sel_text')}) potrivire={rec['match']} indisponibil={rec['unavailable_text']} | {rec.get('h1')}")
        except Exception as e:
            rec["error"] = str(e)[:150]
            print(f"[{row['shop']}] EROARE {e}")
        out.append(rec)
        time.sleep(3)
    b.close()
print("JSON_START")
print(json.dumps(out, ensure_ascii=False))
