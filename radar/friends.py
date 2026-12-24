"""Prieteni invitați: link valabil o singură dată, aceleași alerte ca proprietarul și butonul „🙋 O iau eu”.

Fără apeluri de rețea aici: scanner.py trimite, modulul ține doar evidența în state (criptat)."""
from __future__ import annotations

import re
import secrets
import time

MAX = 3                       # câțiva apropiați; pentru mai mulți ar deveni republicare de anunțuri
INVITE_HOURS = 48
PRICE_PER_DAY = 20            # /pret și /compar citesc OLX: limită pe prieten
KEEP_TAKES = 300
SKIP_TOPICS = ("rezumat",)    # rezumatul și avertismentele tehnice rămân la proprietar

HELP = ("📘 Radar Deals – ce poți face\n\nPrimești singur ofertele, împărțite pe categorii. Sub cele cu buton apasă „🙋 O iau eu” dacă te ocupi tu, ca să nu sunați amândoi.\n\n"
        "/pret bormasina bosch gsr 18v – cât se cere pe OLX\n/compar iphone 15 pro 128gb – nou, resigilat, folosit\n/iesi – nu mai primești nimic\n\n"
        "Poți opri sunetul la orice categorie: ții apăsat pe ea și alegi Mute. Prețurile sunt cele cerute în anunțuri: verifică singur înainte să cumperi.")
ONLY_OWNER = "Comanda asta e doar pentru proprietarul botului. Tu poți folosi /pret, /compar și /iesi."


def all_of(st) -> dict:
    return st.get("friends") or {}


def new_invite(st, now=None) -> str:
    """Cod nou; gol când lista e plină. Un singur link activ: cel vechi se anulează."""
    if len(all_of(st)) >= MAX:
        return ""
    code = secrets.token_urlsafe(12)
    st["invites"] = {code: int(now or time.time())}
    return code


def join(st, chat: str, name: str, code: str, now=None) -> str:
    """ok | already | bad | full"""
    now = now or time.time()
    if chat in all_of(st):
        return "already"
    ts = (st.get("invites") or {}).get(code)
    if ts is None or now - ts > INVITE_HOURS * 3600:
        return "bad"
    if len(all_of(st)) >= MAX:
        return "full"
    st["invites"].pop(code)
    st.setdefault("friends", {})[chat] = {"name": re.sub(r"\s+", " ", name or "").strip()[:30] or "Prieten", "since": int(now), "topics": {}}
    return "ok"


def remove(st, chat: str):
    return all_of(st).pop(chat, None)


def may_price(st, chat: str, day: str) -> bool:
    u = all_of(st)[chat].setdefault("price", {})
    if u.get("day") != day:
        u.update(day=day, n=0)
    if u["n"] >= PRICE_PER_DAY:
        return False
    u["n"] += 1
    return True


# ---------- „O iau eu” ----------
def new_take(st) -> str:
    gid = str(st.get("take_seq", 0) + 1)
    st["take_seq"] = int(gid)
    t = st.setdefault("takes", {})
    t[gid] = {"by": "", "name": "", "msgs": []}
    for k in list(t)[:-KEEP_TAKES]:
        t.pop(k)
    return gid


def button(gid: str, take: dict, chat: str) -> list:
    if not take.get("by"):
        text = "🙋 O iau eu"
    elif take["by"] == chat:
        text = "✅ Te ocupi tu · apasă ca să renunți"
    else:
        text = f"🔒 Se ocupă {take['name']}"
    return [{"text": text, "callback_data": f"tk|x|{gid}"}]


def toggle(st, gid: str, chat: str, name: str) -> str:
    """taken | freed | busy | gone"""
    t = (st.get("takes") or {}).get(gid)
    if not t:
        return "gone"
    if t["by"] and t["by"] != chat:
        return "busy"
    t["by"], t["name"] = ("", "") if t["by"] else (chat, name)
    return "taken" if t["by"] else "freed"
