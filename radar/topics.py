"""Mesajele împărțite pe subiecte în chatul privat cu botul și alertele scurte, cu detaliile pliate."""
from __future__ import annotations

import re
from html import escape

from .models import ago, minutes_since, norm_text

# cheie: (nume, culoare) – culorile permise de Telegram pentru subiecte
TOPICS = {"masini": ("🚗 Mașini", 7322096), "moto": ("🏍 Moto și ATV", 16749490), "telefoane": ("📱 Telefoane și ceasuri", 13338331), "it": ("💻 Laptopuri, tablete, PC", 7322096),
          "console": ("🎮 Console și jocuri", 9367192), "scule": ("🛠 Scule și grădină", 16766590), "bici": ("🚲 Biciclete și trotinete", 9367192), "casa": ("🏠 Casă, TV, foto, audio", 16478047),
          "reparat": ("🔧 De reparat", 16749490), "magazine": ("🛒 Magazine și resigilate", 16766590), "imob": ("🏡 Imobiliare Argeș", 9367192), "licitatii": ("🏛 Licitații și executări", 13338331), "rezumat": ("📊 Rezumat și comenzi", 7322096)}
BY_TITLE = [("moto", r"\b(atv|quad|scuter|motocicl\w*|motoreta|snowmobil)\b"),
            ("bici", r"\b(biciclet\w*|bicla|trotinet\w*|kukirin|ninebot|mtb|e ?bike)\b"),
            ("console", r"\b(playstation|ps ?[345]|xbox|nintendo|switch|steam deck|consol\w*|rog ally|legion go)\b"),
            ("it", r"\b(laptop\w*|notebook\w*|macbook\w*|ipad\w*|tablet\w*|galaxy tab|rtx|gtx|radeon|placa video|procesor|ryzen|ssd|monitor\w*|calculator\w*|desktop|thinkpad|imprimant\w*|router\w*|imac|mac mini)\b"),
            ("telefoane", r"\b(iphone|telefon\w*|smartphone|galaxy|samsung s\d\d\w*|xiaomi|redmi|poco|pixel|oneplus|huawei|honor|oppo|apple watch|smartwatch|garmin|fenix|ceas\w*|airpods)\b"),
            ("scule", r"\b(bosch|makita|dewalt|milwaukee|hilti|stihl|husqvarna|metabo|festool|drujb\w*|bormasin\w*|polizor\w*|rotopercutor\w*|generator\w*|motocoas\w*|karcher|compresor\w*|sudur\w*|fierastrau\w*|scul\w*|insurubat\w*|flex)\b")]
BY_TITLE = [(k, re.compile(rx)) for k, rx in BY_TITLE]


def of(search: str, title: str = "") -> str:
    """Subiectul potrivit, după numele căutării (sigur) sau după titlu."""
    s, t = search or "", norm_text(title)
    if s.startswith("De reparat"):
        return "reparat"
    if s.startswith(("Mașini ", "OLX ", "Autovit ")):
        return "masini"
    if s.startswith("Moto "):
        return "moto"
    if s in ("Magazine",):
        return "magazine"
    if s.startswith(("Licitații", "Insolvență")):
        return "licitatii"
    for text in (t, norm_text(re.sub(r"^(Țintă|Categorie|Tu:|Urgent:)\s*", "", s))):
        for k, rx in BY_TITLE:
            if rx.search(text):
                return k
    return "casa"


N = r"([\d.]+)"


def card(text: str, meta: dict) -> str:
    """Alerta lungă → 5–7 rânduri de citit dintr-o privire; restul stă într-un citat care se deschide la atingere."""
    lines, url, title = [x for x in text.split("\n")], str(meta.get("u") or ""), ""
    f = lambda rx: (m[1] if (m := re.search(rx, text)) else "")
    key = str(meta.get("t") or "")[:40]
    used = set()
    for i, x in enumerate(lines):
        if key and x.startswith(key):
            title = x
            used.add(i)
            break
    if not title or not url:
        return ""
    price, med, top, profit, loc = f(rf"(?:Preț|Cere): {N} lei"), f(rf"mediană {N}"), f(rf"max\. de plătit {N} lei"), f(rf"Profit net ~{N} lei"), f(r"📍 (.+)")
    if not price:
        return ""
    fix = meta.get("v") == "reparat"
    g = re.search(r"([🟢🟡🔴]) ([^·\n]+?) · clasa ([ABCD]) · scor (\d+)/100", text)
    head = "🔧 <b>De reparat</b> · " + escape(f(r"DE REPARAT · (.+)")) if fix else f"🟠 <b>Sub piață cu {f(r'SUB PIAȚĂ CU ([0-9]+)%')}%</b> · marjă mică" if meta.get("v") == "aproape" else (
        ("📉 " if "PREȚ SCĂZUT" in text else "") + f"{g[1]} {escape(g[2])} · clasa <b>{g[3]}</b> · scor {g[4]}/100") if g else "🟡 De verificat" if meta.get("v") else "🟢 Bună"
    out = [head, f"<b>{escape(title)}</b>", f"💰 <b>{price} lei</b>" + (f" (era {f(rf'era {N} lei')})" if f(rf"era {N} lei") else "") + (f" · {'funcțional' if fix else 'pe piață'} ~{med}" if med else "")]
    if fix:
        out.append(f"🧰 Rămân ~{f(rf'Rămân ~{N}')} lei pentru piese, muncă și câștig")
    elif profit:
        roi, sell, conf = f(r"ROI (-?\d+)%"), f(rf"Revânzare prudentă: {N} lei"), f(r"Încredere (\d+)%")
        out.append(f"📈 Îți rămân ~{profit} lei" + (f" · ROI {roi}%" if g and roi else "") + (f" · revinzi cu ~{sell}" if g and sell else "") + (f" · plătește max. {top}" if top else "") + (f" · încredere {conf}%" if g and conf else ""))
    car = f(r"(?:🚗 Mașina|🏍 Vehicul): (.+)") or (f(r"🏍 (.+)") if fix else "")
    if car:
        out.append(("🏍 " if "🏍" in text else "🚗 ") + escape(car))
    for i, x in enumerate(lines):                      # ce trebuie citit înainte să suni rămâne la vedere
        if x.startswith(("⚠️ Din descriere", "🔧 Profitul", "ℹ️", "📝 Din anunț", "⚠️ Fără acte", "⚠️ Reparație", "🔁", "📉 Îl urmăream", "⚠️ Riscuri", "⏳", "🎲", "🤖", "✅ De ce", "📋 De lămurit")):
            out.append(escape(x))
            used.add(i)
        elif x.startswith(("📍", "🚗 Mașina", "🏍", "🔧 DE REPARAT", "💰", "🧰")) or x.strip() == url:
            used.add(i)
    shop, age = f(r"🏪 ([^·\n]+)").strip(), ago(minutes_since(meta.get("born")))
    out.append((f"🏪 {escape(shop)} · " if g and shop else "") + (f"📍 {escape(loc)} · " if loc else "") + (f"⏱ {age} · " if age else "") + f"<a href=\"{escape(url)}\"><b>Deschide anunțul</b></a>")
    rest, size = [], sum(map(len, out))
    for i, x in enumerate(lines):
        if i in used or not x.strip():
            continue
        x = escape(x)
        if size + len(x) > 3600:
            break
        rest.append(x)
        size += len(x) + 1
    return "\n".join(out) + ("\n<blockquote expandable>Cum am calculat\n" + "\n".join(rest) + "</blockquote>" if rest else "")
