"""Rulează testul PoC: 20 de produse × sursele pornite în sources.yaml.
În jurnalul public se afișează DOAR cifre agregate. Rezultatele complete (linkuri, titluri) se criptează
cu cheia publică din poc_public_key.pem; doar deținătorul cheii private le poate citi."""
import base64
import json
import re
import sys
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import requests
import yaml
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from adapters import BraveSearch, EbayBrowse, OlxNative, SerpApiSearch, Skip  # noqa: E402
from arbitrage import evaluate  # noqa: E402
from cache import Cache  # noqa: E402
from matching import INSUFFICIENT, MATCH, NO_MATCH, PROBABLE, classify, price_sanity  # noqa: E402
from products import HOLDOUT, PRODUCTS  # noqa: E402
from queries import COUNTRY, generate  # noqa: E402

DETAIL_PER_PRODUCT = 4


def bnr_rates(fallback):
    try:
        x = requests.get("https://www.bnr.ro/nbrfxrates.xml", timeout=20).text
        get = lambda c: float(re.search(rf'currency="{c}">([\d.]+)', x).group(1))  # noqa: E731
        return {"RON": 1.0, "EUR": get("EUR"), "USD": get("USD"), "GBP": get("GBP")}
    except Exception:
        return fallback


def condition_group(item):
    c = (item.get("condition") or "").lower()
    if re.search(r"\bnew\b|^nou|newcondition|brand new|neu|nuevo|neuf", c) and "open box" not in c:
        return "nou"
    if re.search(r"used|folosit|utilizat|gebraucht|usado|occasion|refurb|open box|usedcondition", c):
        return "folosit"
    return "necunoscut"


def encrypt(payload: dict, out_path: Path):
    pub = serialization.load_pem_public_key((HERE / "poc_public_key.pem").read_bytes())
    k = Fernet.generate_key()
    wrapped = pub.encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    out_path.write_text(json.dumps({"k": base64.b64encode(wrapped).decode(),
                                    "d": Fernet(k).encrypt(zlib.compress(json.dumps(payload, ensure_ascii=False).encode(), 9)).decode()}))
    # artefactele GitHub nu sunt accesibile din mediul de analiză: textul CRIPTAT se scrie și în jurnal
    blob = out_path.read_text()
    for i in range(0, len(blob), 4000):
        print("ENC:" + blob[i:i + 4000])


def main():
    cfg = yaml.safe_load((HERE / "sources.yaml").read_text())
    fx = bnr_rates(cfg["fx_to_ron"])
    cache = Cache(cfg["cache"]["path"])
    ttl = cfg["cache"]["search_ttl_hours"]

    # furnizori: fiecare poate lipsi (fără cheie) – motivul ajunge în raport
    providers, skipped = {}, {}
    for key, ctor in {"olx": lambda: OlxNative(fx), "ebay": EbayBrowse, "brave": BraveSearch,
                      "serpapi": SerpApiSearch}.items():
        if key in ("brave", "serpapi") and not cfg["search_providers"][key]["enabled"]:
            skipped[key] = "oprit în config"
            continue
        try:
            providers[key] = ctor()
        except Skip as e:
            skipped[key] = str(e)
    web = providers.get("brave") or providers.get("serpapi")

    stats = defaultdict(lambda: Counter())
    sets = defaultdict(Counter)
    reasons = defaultdict(Counter)
    results, t0 = [], time.time()
    for prod in PRODUCTS + [dict(h, holdout=True) for h in HOLDOUT]:
        prow = {"product": prod, "sources": {}}
        matched = []
        for src, sc in cfg["sources"].items():
            st = stats[src]
            if not sc["enabled"] or sc["method"] == "disabled":
                st["oprită"] = 1
                continue
            if sc["method"] == "native" and src == "olx.ro":
                runner = lambda q: providers["olx"].search(q)  # noqa: E731
            elif sc["method"] == "official_api":
                if "ebay" not in providers:
                    st["fără_acces"] = 1
                    continue
                runner = lambda q: providers["ebay"].search(q)  # noqa: E731
            elif sc["method"] == "index_only":
                if not web:
                    st["fără_acces"] = 1
                    continue
                runner = lambda q, s=src: web.search(s, q)  # noqa: E731
            else:
                continue
            items, seen = [], set()
            for q in generate(prod, src, sc["method"]):
                qkey = q["q"] or f"gtin:{q.get('gtin')}"
                got = cache.get_search(src, qkey, ttl)
                if got is None:
                    try:
                        got = runner(q)
                        st["căutări"] += 1
                    except Skip as e:
                        st["fără_acces"] = 1
                        reasons[src][str(e)] += 1
                        got = []
                    except Exception as e:
                        st["erori"] += 1
                        reasons[src][type(e).__name__] += 1
                        got = []
                    cache.put_search(src, qkey, got)
                else:
                    st["din_cache"] += 1
                for it in got:
                    k = (it["source"], it["listing_id"])
                    if k in seen:
                        st["dubluri_în_produs"] += 1
                        continue
                    seen.add(k)
                    it["country"] = COUNTRY.get(src, "RO") if src != "ebay" else (it.get("location") or "DE")
                    if it.get("page_type") == "lista":           # pagină de categorie/căutare, nu anunț
                        st["linkuri_listă"] += 1
                        it["level"], it["why"] = "LISTĂ", ["pagină de rezultate, nu anunț individual"]
                        items.append(it)
                        continue
                    st["anunțuri_noi" if cache.upsert_listing(it) else "anunțuri_revăzute"] += 1
                    st["anunțuri"] += 1
                    st["cu_preț"] += it.get("price") is not None
                    it["level"], it["why"] = classify(prod, it)
                    items.append(it)
            # verificarea prețului în pagina anunțului (doar OLX: e singura sursă pe care o deschidem)
            if src == "olx.ro":
                for it in [x for x in items if x.get("level") in (MATCH, PROBABLE)][:DETAIL_PER_PRODUCT]:
                    d = providers["olx"].detail(it)
                    st["verificate_în_pagină"] += 1
                    if d.get("detail_error"):
                        st["pagină_inaccesibilă"] += 1
                        continue
                    if d.get("price") is not None:
                        st["preț_în_pagină"] += 1
                        st["preț_identic"] += abs(d["price"] - (it["price"] or -1)) <= 1
                    it["detail"] = d
                    it["description"] = d.get("description", "")
                    if d.get("condition"):
                        it["condition"] = d["condition"]
                    old = it["level"]
                    it["level"], it["why"] = classify(prod, it)
                    if old != it["level"]:
                        st["reclasificate_după_descriere"] += 1
            for it in items:
                if it.get("price") is not None:
                    it["price_ron"] = it["price"] * fx.get(it.get("currency") or "RON", 1.0)
            st["preț_anormal"] += price_sanity(items)
            for it in items:
                if it.get("level") in (MATCH, PROBABLE, NO_MATCH, INSUFFICIENT):
                    st[it["level"]] += 1
                    sets[("holdout" if prod.get("holdout") else "reglare")][it["level"]] += 1
                it["condition_group"] = condition_group(it)
                if it.get("level") == MATCH and it.get("price"):
                    matched.append(it)
            prow["sources"][src] = items
        prow["arbitrage"] = evaluate(matched, fx)[:5]
        prow["sources_with_match"] = sorted({m["source"] for m in matched})
        results.append(prow)

    # ------------------------------------------------ raport agregat (fără anunțuri)
    print(f"\nPoC marketplace discovery – {len(results)} produse, {time.time() - t0:.0f}s, curs EUR {fx['EUR']}")
    print("Furnizori indisponibili:", json.dumps(skipped, ensure_ascii=False))
    cols = ["căutări", "din_cache", "anunțuri", "anunțuri_noi", "cu_preț", MATCH, PROBABLE, NO_MATCH, INSUFFICIENT,
            "linkuri_listă", "verificate_în_pagină", "preț_în_pagină", "preț_identic", "pagină_inaccesibilă", "preț_anormal",
            "reclasificate_după_descriere", "erori", "fără_acces", "oprită"]
    for src, st in stats.items():
        print(f"{src:26s} " + " | ".join(f"{c}={st[c]}" for c in cols if st[c]))
        if reasons[src]:
            print("   motive:", dict(reasons[src]))
    for k, v in sets.items():
        print(f"Set {k}: " + json.dumps(dict(v), ensure_ascii=False))
    multi = sum(1 for r in results if len(r["sources_with_match"]) >= 2)
    with_opp = sum(1 for r in results if r["arbitrage"])
    print(f"Produse cu MATCH pe ≥2 marketplace-uri: {multi}/{len(results)}; cu calcul de arbitraj: {with_opp}")
    print(f"Cache: {cache.hits} hit / {cache.misses} miss; dubluri între surse (amprentă): {cache.cross_source_duplicates()}")
    requests_made = {k: getattr(p, "requests", 0) for k, p in providers.items()}
    print("Cereri efective per furnizor:", requests_made)

    encrypt({"fx": fx, "stats": {k: dict(v) for k, v in stats.items()}, "skipped": skipped,
             "results": results, "requests": requests_made}, Path("poc_results.enc"))
    print("Rezultatele complete sunt în poc_results.enc (criptat).")


if __name__ == "__main__":
    main()
