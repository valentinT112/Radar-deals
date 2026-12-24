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
