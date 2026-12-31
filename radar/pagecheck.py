"""Prețul de pe pagina magazinului, citit chiar înainte de alertă.

Listele de produse (2Performant, Profitshare) pot avea prețuri vechi sau fără TVA: fără pagina citită, prețul nu se trimite nimănui.
Dacă magazinul nu permite citirea, nu ocolim nimic: spunem „necitibil” și nu mai încercăm o săptămână."""
from __future__ import annotations

import re
import time
from urllib.parse import parse_qs, urlparse

import requests

from . import crawler

# magazine ale căror termeni nu permit citirea automată sau care refuză roboții
NO_READ = {"emag.ro", "evomag.ro", "pcgarage.ro", "altex.ro", "decathlon.ro", "dedeman.ro", "bikestylish.ro", "biciclop.eu", "compari.ro", "trendyol.com"}
META = [re.compile(r'(?:product|og):price:amount["\'][^>]*?content=["\']([\d.,]+)', re.I), re.compile(r'content=["\']([\d.,]+)["\'][^>]*?(?:product|og):price:amount', re.I)]
WAIT = 7 * 86400


def real_url(link: str) -> str:
    """Adresa din magazin, scoasă din linkul de afiliat."""
    return (parse_qs(urlparse(link).query).get("redirect_to") or [link])[0] if "2performant.com" in crawler.host(link) else link


def closed(state: dict, link: str, now=None) -> bool:
    """Știm deja că magazinul nu se lasă citit."""
    h = crawler.host(real_url(link))
    return h in NO_READ or state.get(h, 0) > (now or time.time())


def read(html: str) -> tuple[float | None, bool]:
    """(prețul în lei, e în stoc?)."""
    p = crawler.product(html) or {}
    if p.get("price"):
        return (p["price"] if p["currency"] in ("RON", "LEI") else None), p["stock"]
    m = next((m for rx in META if (m := rx.search(html))), None)
    return (crawler._num(m[1]) if m else None), not re.search(r'availability["\'][^>]*content=["\'][^"\']*(?:out ?of ?stock|oos)', html, re.I)


def check(state: dict, link: str, price: float, session=requests, now=None) -> str:
    """„ok”, „alt preț”, „epuizat” sau „necitibil”."""
    now, url = now or time.time(), real_url(link)
    h = crawler.host(url)
    if closed(state, link, now):
        return "necitibil"
    try:
        if not crawler.allowed(crawler.load_robots(h, session)["rules"], url):
            state[h] = now + WAIT
            return "necitibil"
        code, html = crawler.get(url, h, session)
    except crawler.Blocked as e:
        state[h] = now + (3600 if "429" in str(e) else WAIT)
        return "necitibil"
    except (requests.RequestException, ValueError):
        return "necitibil"
    if code in (404, 410):
        return "epuizat"
    got, stock = read(html) if code == 200 else (None, True)
    if not got:
        return "necitibil"
    return "epuizat" if not stock else "ok" if abs(got - price) <= max(1.0, 0.01 * price) else "alt preț"
