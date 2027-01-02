// Rulează o singură dată, în pagina deschisă, doar când apeși pe extensie. Citește numai titlul, prețul, descrierea, starea și localitatea.
// Nu citește câmpuri de formular, parole, cookie-uri, mesaje sau date despre vânzător.
(() => {
  const clean = (t, n) => String(t ?? "").replace(/[\u200b-\u200f\u2060]/g, "").replace(/\s+/g, " ").trim().slice(0, n);
  const meta = (...names) => { for (const n of names) { const v = document.querySelector(`meta[property="${n}"],meta[name="${n}"],meta[itemprop="${n}"]`)?.content; if (v?.trim()) return v; } return ""; };
  // contactele din text nu pleacă de aici
  const hide = t => t.replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, "[email]").replace(/(?:\+?4?0|00 ?4 ?0)[\s.-]?7(?:[\s.-]?\d){8}\b/g, "[telefon]");
  const number = t => { const m = String(t ?? "").match(/\d[\d.,\s\u00a0]*/); if (!m) return null; let n = m[0].replace(/[\s\u00a0]/g, "").replace(/[.,]$/, ""); n = n.replace(/[.,](?=\d{3}(?!\d))/g, "").replace(",", "."); n = parseFloat(n); return n > 0 && n < 5e6 ? n : null; };
  const currency = t => /€|\beur(o|i)?\b/i.test(t) ? "EUR" : /\blei\b|\bron\b/i.test(t) ? "RON" : "";
  const PRICE = /(?:^|\s)((?:€\s?)?\d{1,3}(?:[.,\s\u00a0]\d{3})*(?:[.,]\d{1,2})?\s?(?:lei|ron|€|eur|euro)?)(?=$|\s)/i;
  const out = {title: "", price: null, currency: "", description: "", state: "", location: "", url: "", from: ""};

  const u = new URL(location.href); u.hash = ""; u.username = u.password = "";
  for (const k of [...u.searchParams.keys()]) if (!/^(id|p|item|sku|variant)$/i.test(k)) u.searchParams.delete(k);
  out.url = u.protocol === "https:" ? u.href.slice(0, 500) : "";

  // 1. datele pe care pagina le dă chiar ea despre produs
  const nodes = x => Array.isArray(x) ? x.flatMap(nodes) : x && typeof x === "object" ? [x, ...nodes(x["@graph"]), ...nodes(x.mainEntity)] : [];
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
    let all = []; try { all = nodes(JSON.parse(s.textContent)); } catch { continue; }
    for (const p of all.filter(x => /Product|Vehicle|Car|IndividualProduct|Offer$/.test(String(x["@type"])))) {
      const o = [p.offers].flat()[0] || {}, price = number(o.price ?? o.lowPrice ?? o.priceSpecification?.price ?? p.price);
      if (!p.name || !price) continue;
      Object.assign(out, {title: p.name, price, currency: String(o.priceCurrency || o.priceSpecification?.priceCurrency || p.priceCurrency || "").toUpperCase(), description: p.description || "", state: /Refurb/.test(o.itemCondition || p.itemCondition) ? "resigilat" : /New/.test(o.itemCondition || p.itemCondition) ? "nou" : /Used/.test(o.itemCondition || p.itemCondition) ? "folosit" : /Damaged/.test(o.itemCondition || p.itemCondition) ? "defect" : "", location: o.areaServed?.name || o.availableAtOrFrom?.address?.addressLocality || "", from: "datele paginii"});
      break;
    }
    if (out.price) break;
  }
  // 2. etichetele pentru distribuire și titlul mare de pe pagină
  const box = document.querySelector('[role="dialog"] h1') ? document.querySelector('[role="dialog"]:has(h1)') : document.querySelector("main, [role=main]") || document.body;
  const shown = e => e && e.getClientRects().length > 0 && !e.closest("input,textarea,form,[contenteditable=true],nav,header,footer");
  if (!out.title) { out.title = [...box.querySelectorAll("h1")].filter(shown).map(e => e.innerText).find(t => t.trim().length > 4) || meta("og:title", "twitter:title") || document.title; out.from ||= "pagina"; }
  if (!out.price) { const p = meta("product:price:amount", "og:price:amount", "price"); if (p) { out.price = number(p); out.currency = meta("product:price:currency", "og:price:currency", "priceCurrency").toUpperCase(); } }
  if (!out.price) {                                                // primul preț scris lângă titlu, nu prețurile altor produse de mai jos
    const h = [...box.querySelectorAll("h1")].find(shown);
    const walk = document.createTreeWalker(box, NodeFilter.SHOW_TEXT); let n, after = !h, seen = 0;
    while ((n = walk.nextNode()) && seen < 60) {
      if (!after) { if (h.contains(n)) after = true; continue; }
      const t = n.data.trim(); if (!t || !shown(n.parentElement) || n.parentElement.closest("del,s,script,style")) continue;
      seen++; const line = clean(n.parentElement.innerText.length < 40 ? n.parentElement.innerText : t, 60), m = line.match(PRICE);
      if (m && currency(line)) { out.price = number(m[1]); out.currency = currency(line); break; }
    }
  }
  if (!out.description) out.description = clean(document.querySelector('[itemprop="description"],[data-testid*="description" i],[data-cy*="description" i]')?.innerText, 3000) || meta("og:description", "description");
  out.title = hide(clean(out.title, 160)); out.description = hide(clean(out.description, 3000)); out.location = clean(out.location, 60);
  if (!["RON", "EUR"].includes(out.currency)) out.currency = out.currency === "LEI" ? "RON" : out.currency ? "ALTA" : "";
  return out;
})();
