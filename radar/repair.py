"""Produse defecte care merită reparate: ce e stricat, cât cere vânzătorul și cât costă unul care merge."""
from __future__ import annotations

import re

from . import adcheck
from .models import norm_text

FIXABLE = {"nu funcționează", "pentru piese", "ecran spart", "ecran defect"}
TITLE = re.compile(adcheck.NEG + r"\b(defect\w*|de (?:reparat|inlocuit|schimbat)|(?:pentru|ptr|pt) (?:piese|reparat\w*|reparatii)|nu (?:porneste|merge|functioneaza|incarca|se aprinde)|spart[aei]?|crapat[aei]?|avariat[aei]?|cu probleme|motor (?:gripat|blocat|batut))\b")
# reclame de service, dezmembrări, piese la bucată, cereri de cumpărare
NOT_AD = re.compile(r"\b(reparam|service (?:trotinet\w*|scuter\w*|auto|gsm|rapid|complet|autorizat|specializat)|orice (?:marca|model|tip)|va oferim|oferim|vindem|cumpar|cumparam|dezmembr\w*|preturi avantajoase|comercializ\w*|"
                    r"la comanda|inchiriez|la bucata|se vand separat|magazin\w*)\b")
TITLE_NOT = re.compile(r"\b(reparatii|reparatie|service|vanzari|baterii|acumulatori|set|lot|piese|placa|incarcator|motoras|carcasa|display|telecomanda|controller|cutie|jante|roata|roti)\b(?! sau repar)")
FINE = re.compile(r"\b((?<!in rest )(?<!rest )functioneaza (?:perfect|impecabil|ireprosabil|foarte bine)(?! in rest)|fara (?:nici ?un |niciun )?defect\w*|niciun defect|stare perfecta|impecabil\w* fara)\b")
RISKY = [(n, re.compile(rx)) for n, rx in [("placă de bază", r"\bplaca (?:de baza|logica|electronica)|\bplaca \w* ?ars"), ("apă", r"\b(inecat\w*|inundat\w*|contact cu apa|cazut\w* in apa|oxidat\w*)\b"),
                                           ("motor", r"\bmotor\w* (?:e |este )?(?:gripat|batut|blocat|crapat)\b"), ("cadru sau șasiu", r"\b(cadru|sasiu)\w* (?:e |este )?(?:rupt|crapat|indoit|fisurat)\w*\b"), ("lipsesc piese", r"\blipse\w+\b")]]
NO_PAPERS = re.compile(r"\b(fara acte|nu are acte|fara talon)\b")
PHRASE = re.compile(r"\b(?:pentru|ptr|pt|de|ca) (?:piese|reparat\w*|reparatii)(?: (?:sau|si|ori) (?:pentru )?(?:piese|reparat\w*|reparatii))?\b|\b(?:display|ecran|sticla|carcasa)\w* (?:spart|crapat|fisurat|defect)\w*|\b(?:spart|crapat|fisurat)\w* (?:display|ecran|sticla|carcasa)\w*")
CLEAN = re.compile(r"\b(?:se vinde (?:ca )?|vand (?:ca )?|pentru |ptr |pt |de |cu )?(?:defect\w*|reparat\w*|piese|nu (?:porneste|merge|functioneaza|incarca|se aprinde)|spart\w*|crapat\w*|avariat\w*|problem\w*|ecran|display|sticla)\b(?: sau)?", re.I)


def check(title: str, desc: str) -> dict | None:
    """{why, risk, papers} dacă anunțul e un produs întreg, defect, vândut ca atare; altfel None."""
    t, d = norm_text(title), adcheck.whole(desc)
    if NOT_AD.search(t) or NOT_AD.search(d[:1500]) or TITLE_NOT.search(PHRASE.sub(" ", t)) or FINE.search(t) or FINE.search(d):
        return None
    found = [n for n, rx in adcheck.HARD if rx.search(d) or rx.search(t)]
    if set(found) - FIXABLE:                           # blocat, copie, doar cutia: nu se repară
        return None
    m = TITLE.search(t)
    if not found and not m:
        return None
    why = next((n for n in ("ecran spart", "ecran defect", "nu funcționează", "pentru piese") if n in found), "") or "defect declarat în titlu"
    if why.startswith("ecran") and re.search(r"\b(tv|televizor\w*|oled|qled|monitor)\b", t):
        return None                                    # panoul costă aproape cât aparatul
    return {"why": why, "risk": [n for n, rx in RISKY if rx.search(t + " . " + d)], "papers": not NO_PAPERS.search(t + " " + d), "say": say(desc)}


def say(desc: str, n=2) -> list:
    """Propozițiile în care vânzătorul spune ce are produsul: întâi cele care numesc un defect, apoi cele care doar îl sugerează („trebuie”, „probleme”), în ordinea din anunț."""
    strong = re.compile(r"\b(defect\w*|nu (?:mai )?(?:porneste|merge|functioneaza|incarca|citeste|tine|se aprinde)|spart\w*|crapat\w*|arse?|gripat\w*|stricat\w*|piese)\b")
    weak = re.compile(r"\b(nu stiu|trebuie\w*|necesita|are nevoie|schimbat\w*|(?<!fara )(?<!nu aveti )(?<!nu are )(?<!nu sunt )problem\w*|lipse\w+)\b")
    hits = []
    for s in re.split(r"(?<=[.!?;])\s+|\n+|•", re.sub(r"<[^>]+>", " ", desc or "")):
        s = " ".join(s.split())
        t = norm_text(s)
        if len(s) > 8 and (strong.search(t) or weak.search(t)):
            hits.append((not strong.search(t), len(hits), s[:140] + ("…" if len(s) > 140 else "")))
    return [s for _, _, s in sorted(sorted(hits)[:n], key=lambda x: x[1])]


def clean_title(title: str) -> str:
    """Titlul fără cuvintele despre defect, ca să putem recunoaște produsul."""
    return re.sub(r"\s{2,}", " ", re.sub(r"[-–,/|(]+\s*(?=$|[-–,/|)])", " ", CLEAN.sub(" ", title))).strip(" -–,./|!()") or title


def worth(price: float, working: float, room: float, room_min=250, share=0.5) -> bool:
    """Merită doar la cel mult jumătate din prețul unuia funcțional și cu destul loc pentru piese și muncă."""
    return bool(working) and 0.04 * working <= price <= share * working and room >= room_min


def text(title, price, chk, working, median, n, room, fmt, url, location="", what="", comps=()) -> str:
    out = [f"🔧 DE REPARAT · {chk['why']}", title[:150], f"💰 Cere: {fmt(price)} lei",
           f"✅ Unul funcțional: ~{fmt(working)} lei prudent (mediană {fmt(median)}, {n} anunțuri la fel)",
           f"🧰 Rămân ~{fmt(room)} lei pentru piese, munca ta și câștig, după transport și rezerva de risc"]
    if what:
        out.append(f"🏍 {what}")
    if chk.get("say"):
        out.append("📝 Din anunț: „" + "” · „".join(chk["say"]) + "”")
    if chk.get("risk"):
        out.append("⚠️ Reparație riscantă: " + ", ".join(chk["risk"]))
    if not chk.get("papers", True):
        out.append("⚠️ Fără acte: se vinde greu și nu se poate înmatricula ușor.")
    out.append("Costul reparației nu e calculat: întreabă exact ce are și află prețul piesei înainte să cumperi.")
    if location:
        out.append(f"📍 {location}")
    out.append(url)
    if comps:
        out.append("🔗 Funcționale, la fel:")
        out += [f"• {fmt(c['price'])} lei – {c['url']}" for c in comps[:3]]
    return "\n".join(out)
