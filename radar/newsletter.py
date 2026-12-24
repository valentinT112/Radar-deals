"""Newslettere de la magazine, dintr-o căsuță de email făcută doar pentru asta. Doar citire; linkurile nu se deschid niciodată.

Conținutul emailurilor e tratat ca date: luăm nume, prețuri și coduri de reducere, nimic altceva."""
from __future__ import annotations

import email
import email.policy
import imaplib
import re
from email.utils import parseaddr

from bs4 import BeautifulSoup

PRICE = re.compile(r"(?<![\d.,])(\d{1,3}(?:[. \u00a0]\d{3})+|\d{1,6})(?:[.,](\d{2}))?\s*(?:lei|ron)\b", re.I)
CODE = re.compile(r"\b(?:cod(?:ul)?|voucher(?:ul)?|cupon(?:ul)?)\b(?:\s+(?:de|promo\w*|promotional|reducere|discount|voucher|tau|este|e))*\s*[:=„\"“'\-–]*\s*([A-Z][A-Z0-9]{3,14}|[0-9]+[A-Z][A-Z0-9]{2,13})\b", re.I)
CTA = re.compile(r"^(vezi|cumpara|adauga|comanda|descopera|afla|click|shop|detalii|pret|prp|economisesti|reducere|livrare|in stoc|stoc|oferta|nou|redus|acum|profita|transport|dezabon)\b", re.I)
RATE = re.compile(r"\b(?:rate?|luna|lunar|x \d+|livrare|transport|comenzi|minim\w*|peste|voucher|cadou)\b", re.I)


def amount(m) -> float:
    return float(re.sub(r"\D", "", m[1]) + "." + (m[2] or "00"))


def is_newsletter(msg) -> bool:
    """Doar mesaje trimise în masă, cu dezabonare; corespondența personală nu se citește."""
    return bool(msg.get("List-Unsubscribe"))


def body(msg) -> str:
    part = msg.get_body(preferencelist=("html",)) if hasattr(msg, "get_body") else None
    try:
        return part.get_content() if part else ""
    except (LookupError, UnicodeError, KeyError):
        return ""


def products(html: str, min_pct=20) -> list:
    """[{name, old, new, pct}]: un nume urmat imediat de două prețuri diferite. Un singur preț nu dovedește o reducere."""
    soup = BeautifulSoup(html or "", "html.parser")
    for x in soup(["style", "script", "title"]):
        x.decompose()
    out, seen, name, since, prices = [], set(), "", 99, []

    def flush():
        nonlocal prices, name
        if name and len(set(prices)) == 2:
            old, new = max(prices), min(prices)
            pct = round((old - new) / old * 100)
            if min_pct <= pct <= 85 and new >= 20 and (name.lower(), new) not in seen:
                seen.add((name.lower(), new))
                out.append({"name": name[:140], "old": old, "new": new, "pct": pct})
        if prices:
            name = ""
        prices = []
    for s in soup.stripped_strings:
        s = " ".join(s.split())
        found = [amount(m) for m in PRICE.finditer(s)]
        if found and not RATE.search(s):
            if since <= 6 and len(prices) + len(found) <= 3:
                prices += found
            rest = PRICE.sub("", s).strip(" -–:|")
            if not name and len(rest) >= 12:
                name = rest
            since = 0 if name else 99
            continue
        since += 1
        if len(s) >= 12 and re.search(r"[A-Za-z]{3}", s) and not CTA.search(s) and not found:
            flush()
            name, since = s, 0
    flush()
    return out


def codes(html: str) -> list:
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    out = []
    for m in CODE.finditer(text):
        c = m[1]
        if c == c.upper() and c not in out and not re.fullmatch(r"(REDUCERE|PROMO|VOUCHER|CADOU|TVA|LEI|RON|SI|PENTRU)", c):
            out.append(c)
    return out[:3]


def parse(raw: bytes) -> dict | None:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    if not is_newsletter(msg):
        return None
    nm, addr = parseaddr(str(msg.get("From") or ""))
    html = body(msg)
    return {"shop": (nm or addr.split("@")[-1])[:40], "domain": addr.split("@")[-1].lower(), "subject": " ".join(str(msg.get("Subject") or "").split())[:120], "products": products(html), "codes": codes(html)}


def fetch(user: str, password: str, last_uid: int, host="imap.gmail.com", limit=25, imap=imaplib.IMAP4_SSL):
    """(mesaje noi citite, ultimul uid). Căsuța e deschisă doar pentru citire: nimic nu se marchează și nu se șterge."""
    box = imap(host, timeout=20)
    try:
        box.login(user, password)
        box.select("INBOX", readonly=True)
        _, data = box.uid("search", None, f"UID {last_uid + 1}:*")
        uids = [int(u) for u in (data[0] or b"").split() if int(u) > last_uid]
        if last_uid == 0:
            uids = uids[-limit:]
        out, top = [], last_uid
        for u in uids[:limit]:
            _, d = box.uid("fetch", str(u), "(BODY.PEEK[])")
            raw = next((x[1] for x in d or [] if isinstance(x, tuple)), None)
            top = u
            try:
                n = parse(raw) if raw else None
            except Exception:                                   # un email stricat nu le oprește pe celelalte
                n = None
            if n:
                out.append(n)
        return out, top
    finally:
        try:
            box.logout()
        except Exception:
            pass
