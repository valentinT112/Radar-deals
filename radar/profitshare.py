"""Interfața oficială Profitshare pentru afiliați (doc.profitshare.com). Doar citire: magazine, feeduri și produse.

Secrete GitHub: PROFITSHARE_USER și PROFITSHARE_KEY. Cheia nu se trimite niciodată, doar semnătura HMAC-SHA1."""
from __future__ import annotations

import hashlib
import hmac
from email.utils import formatdate

HOST = "https://api.profitshare.ro/"
READ = {"affiliate-advertisers", "affiliate-feeds", "affiliate-products", "affiliate-campaigns", "affiliate-vouchers"}


def headers(method: str, route: str, query: str, user: str, key: str, now=None) -> dict:
    date = formatdate(now, usegmt=True)
    sign = hmac.new(key.encode(), f"{method}{route}/?{query}/{user}{date}".encode(), hashlib.sha1).hexdigest()
    return {"Date": date, "X-PS-Client": user, "X-PS-Accept": "json", "X-PS-Auth": sign}


def call(user: str, key: str, route: str, params=None, get=None):
    """Răspunsul („result”) al unei cereri de citire; ridică RuntimeError cu codul erorii, fără date din cont."""
    if route not in READ:
        raise ValueError("doar citire")
    if get is None:
        import requests
        get = requests.get
    query = "&".join(f"{k}={v}" for k, v in (params or {"page": 1}).items())     # fără parametri, „?” dispare din adresă și semnătura nu mai corespunde
    r = get(f"{HOST}{route}/?{query}", headers=headers("GET", route, query, user, key), timeout=20)
    try:
        d = r.json()
    except ValueError:
        raise RuntimeError(f"HTTP {r.status_code}") from None
    if r.status_code != 200 or not isinstance(d, dict) or d.get("error"):
        e = d.get("error") if isinstance(d, dict) else None
        raise RuntimeError(f"HTTP {r.status_code} {(e or {}).get('code', '') if isinstance(e, dict) else ''}".strip())
    return d.get("result")


def product(x: dict) -> dict | None:
    """{title, link, price, old, state}. „price_discounted” vine fără TVA (unde magazinul raportează TVA), deci îl aducem la prețul plătit."""
    import html
    import re
    f = lambda v: float(v or 0)
    try:
        net, gross, cut = f(x.get("price")), f(x.get("price_vat")), f(x.get("price_discounted"))
    except (TypeError, ValueError):
        return None
    title, link = " ".join(html.unescape(str(x.get("name") or "")).split()), str(x.get("link") or "").split("?utm_")[0]
    if gross <= 0 or not title or not link.startswith("http"):
        return None
    price = round(cut * (gross / net if 0 < net <= gross else 1), 2) if cut else gross
    if not 0 < price <= gross:
        price = gross
    used = re.search(r"resig|refurbished|reconditionat|recondiționat|open ?box", f"{title} {link}", re.I)
    return {"title": title, "link": link, "price": price, "old": gross if price < gross else None, "state": "resigilat" if used else "nou"}


def step(user: str, key: str, state: dict, shops: dict, pages: int, tick=lambda: None, get=None) -> tuple[list, list]:
    """Următoarele `pages` pagini, magazin după magazin; continuă de unde a rămas. (rânduri, magazine cu erori)."""
    import time
    names, rows, bad = list(shops), [], []
    for _ in range(pages):
        n = names[state.get("shop", 0) % len(names)]
        page = state.get("page", 1)
        try:
            r = call(user, key, "affiliate-products", {"filters[advertiser]": shops[n], "page": page}, get=get) or {}
        except RuntimeError as e:
            # limita de cereri sau o problemă trecătoare: ne oprim și reluăm aceeași pagină data viitoare; după 3 refuzuri la rând trecem la alt magazin
            state["fail"] = state.get("fail", 0) + 1
            if state["fail"] >= 3:
                state.update(shop=(state.get("shop", 0) + 1) % len(names), page=1, fail=0)
            bad.append(f"{n} ({e})")
            break
        state.pop("fail", None)
        rows += [(n, p) for p in map(product, r.get("products") or []) if p]
        if page >= int(r.get("total_pages") or 0):
            state.update(shop=(state.get("shop", 0) + 1) % len(names), page=1)
        else:
            state["page"] = page + 1
        tick()
        time.sleep(1.5)                                    # sub limita lor de 60 de cereri pe minut
    return rows, sorted(set(bad))
