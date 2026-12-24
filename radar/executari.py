"""Executări silite din registrul public al executorilor judecătorești (UNEJ, REPES): imobile din Argeș și vehicule din toată țara.

Interfața publică a site-ului, fără cont. Nu păstrăm și nu arătăm date despre debitori: doar bunul, prețul, data și publicația oficială."""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from html import escape

from .models import norm_text

API = "https://www.unejr.ro/repes/api/auctions/"
SITE = "https://www.unejr.ro/repes/"
SIZE = 16                                                   # atât dă o pagină; mai mult e refuzat
KIND = {"LND": "🌳 Teren", "APT": "🏢 Imobil", "HOU": "🏠 Casă", "COM": "🏬 Spațiu comercial", "HOT": "🏨 Pensiune", "CAR": "🚗 Mașină", "MOT": "🏍 Moto", "UTL": "🚚 Utilitară", "FAR": "🚜 Utilaj agricol"}
SHARE = re.compile(r"\b(cota(?: parte)?(?: indiviza)?(?: de)?(?: \d ?/ ?\d+)?|\d ?/ ?\d+ (?:din|parte)|nuda proprietate|uzufruct)\b")
# numele persoanelor apar uneori în descriere: nu le ducem mai departe
PEOPLE = re.compile(r"(?i)\b(debitor\w*|creditor\w*|proprietatea lui|apartin\w*|domiciliat\w*|cnp)\b.*")


def item(x: dict) -> dict | None:
    a = x.get("asset") or {}
    adr, price = a.get("address") or {}, (a.get("price") or {})
    name = " ".join(str(a.get("name") or "").split())
    if x.get("status") != "ACT" or not name or price.get("currency") != "RON" or not price.get("value"):
        return None
    try:
        when = datetime.fromisoformat(str(x["date"])).replace(tzinfo=timezone.utc).timestamp()
    except (KeyError, ValueError):
        return None
    desc = PEOPLE.sub("", " ".join(re.sub(r"<[^>]+>", " ", str(a.get("description") or "")).split()))
    prop = {p.get("propertyType"): str(p.get("value") or "") for p in a.get("properties") or []}
    g = (a.get("guarantee") or {}).get("value")
    return {"id": x["id"], "key": f"{x.get('fileNo')}|{norm_text(name)[:60]}", "name": PEOPLE.sub("", name)[:140], "desc": desc[:220] if norm_text(desc)[:40] != norm_text(name)[:40] else "", "type": a.get("type"), "cat": a.get("category"),
            "price": float(price["value"]), "guar": float(g) if g else None, "when": when, "city": adr.get("city") or "", "county": adr.get("county") or "", "m": prop.get("SUR", ""), "land": prop.get("LTY", ""),
            "share": bool(SHARE.search((name + " . " + desc[:200]).lower())), "url": f"{API}{x['caseId']}/{x['id']}/publication/"}


def wanted(i: dict, now=None) -> bool:
    """Cel puțin 2 zile până la licitație, ca să ai timp de garanție și verificări."""
    if i["when"] < (now or time.time()) + 2 * 86400:
        return False
    if i["type"] == "IMO":
        return norm_text(i["county"]) == "arges" and not i["share"]
    return i["cat"] in ("CAR", "MOT", "UTL") and i["price"] >= 1000


def line(i: dict, fmt, note="") -> str:
    from zoneinfo import ZoneInfo
    d = datetime.fromtimestamp(i["when"], ZoneInfo("Europe/Bucharest"))
    big = f" · {i['m']} m²" if re.fullmatch(r"\d+", i["m"]) else ""
    out = [f"<b>{KIND.get(i['cat'], '📦 Bun')}</b> · {escape(i['city'])}" + (f", {escape(i['county'])}" if norm_text(i["county"]) != "arges" else "") + big, f"<b>{escape(i['name'])}</b>"]
    if i["desc"]:
        out.append(escape(i["desc"]) + ("…" if len(i["desc"]) >= 220 else ""))
    out.append(f"💰 pornește de la <b>{fmt(i['price'])} lei</b>" + (f" (era {fmt(i['was'])})" if i.get("was") else "") + (f" · garanție {fmt(i['guar'])} lei" if i["guar"] else ""))
    if note:
        out.append(note)
    out.append(f"📅 {d:%d.%m.%Y, ora %H:%M} · <a href=\"{escape(i['url'])}\"><b>Publicația oficială</b></a>")
    return "\n".join(out)


def public(i: dict, now=None) -> bool:
    """Pentru canal: vehicule și imobile întregi din toată țara, cu cel puțin 3 zile până la licitație."""
    if i["when"] < (now or time.time()) + 3 * 86400 or i["share"]:
        return False
    return i["type"] == "IMO" and (i["cat"] in ("APT", "HOU", "COM", "HOT") or i["cat"] == "LND" and i["land"] == "URBAN") and i["price"] >= 5000 or i["cat"] in ("CAR", "MOT", "UTL", "FAR") and i["price"] >= 1000


def post(i: dict, fmt) -> tuple[str, str]:
    """(textul pentru canal, etichetele)."""
    tag = "#auto" if i["cat"] in ("CAR", "MOT", "UTL") else "#utilaje" if i["cat"] == "FAR" else "#imobiliare"
    where = re.sub(r"\W+", "", i["county"].title())
    return "⚖️ <b>Executare silită</b>\n\n" + line(i, fmt) + "\n\nPreț de pornire. Condițiile, sarcinile și contul pentru garanție sunt în publicația oficială.", f"#executari {tag}" + (f" #{where}" if where else "")
