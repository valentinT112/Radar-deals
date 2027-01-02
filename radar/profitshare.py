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


def product(x: dict, vat_add: float = 0, reduced: bool = False) -> dict | None:
    """{title, link, price, old, state}. „price_discounted” e fără TVA: cu TVA-ul produsului e prețul de pe pagină (19 din 21 verificate la 02.01.2027).

    reduced: ia prețul redus; fără el, produsul cu reducere se sare. Oricum, înainte de alertă prețul se citește pe pagină (pagecheck).

    vat_add: magazine care trimit prețul fără TVA și în „price_vat” (PCMadd: 397 în listă, 480 pe pagină)."""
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
    if cut and not (reduced and not vat_add and 0 < cut <= net <= gross):
        return None
    price = round(cut * gross / net, 2) if cut else round((net or gross) * (1 + vat_add), 2) if vat_add else gross
    used = re.search(r"resig|refurbished|reconditionat|recondiționat|open ?box", f"{title} {link}", re.I)
    return {"title": title, "link": link, "price": price, "old": None, "upd": str(x.get("last_update") or ""), "state": "resigilat" if used else "nou"}


def step(user: str, key: str, state: dict, shops: dict, pages: int, tick=lambda: None, get=None, no_vat=()) -> tuple[list, list]:
    """Câte o pagină din fiecare magazin, pe rând, ca ofertele să vină amestecat din toate. (rânduri, magazine cu erori)."""
    import time
    names, at, rows, bad = list(shops), state.setdefault("at", {}), [], []
    empty = state.setdefault("empty", {})                  # magazin fără produse prin API: îl reîncercăm a doua zi
    state.pop("page", None)
    day = int(time.time() // 86400)
    live = [n for n in names if empty.get(n) != day]
    for _ in range(pages if live else 0):
        i = state["shop"] = (state.get("shop", -1) + 1) % len(live)
        n = live[i]
        page = at.get(n, 1)
        try:
            r = call(user, key, "affiliate-products", {"filters[advertiser]": shops[n], "page": page}, get=get) or {}
        except RuntimeError as e:
            # limita de cereri sau o problemă trecătoare: ne oprim; la următoarea scanare continuăm cu magazinul următor
            bad.append(f"{n} ({e})")
            break
        got = r.get("products") or []
        rows += [(n, p) for p in (product(x, 0.21 if n in no_vat else 0, True) for x in got) if p]
        at[n] = 1 if page >= int(r.get("total_pages") or 0) else page + 1
        if not got:
            empty[n] = day
            live = [x for x in live if x != n] or live
        tick()
        time.sleep(1.5)                                    # sub limita lor de 60 de cereri pe minut
        if all(empty.get(x) == day for x in names):
            break
    return rows, bad
