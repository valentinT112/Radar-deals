"""Client 2Performant pentru afiliați. Endpoint-urile și autentificarea urmează biblioteca oficială 2Parale/2Performant-php.

Nu există cheie API fixă: se intră cu email + parolă (secrete GitHub), iar API-ul dă un token de sesiune, ținut doar în memorie."""
from __future__ import annotations

import time
from urllib.parse import quote, urlparse

import requests

BASE = "https://api.2performant.com"


class AuthError(RuntimeError):
    pass


class Client:
    def __init__(self, email, password, session=None, pause=0.4):
        self._cred, self.s, self.tok, self.unique, self.pause = (email, password), session or requests.Session(), None, "", pause

    def login(self):
        r = self.s.post(BASE + "/users/sign_in.json", json={"user": {"email": self._cred[0], "password": self._cred[1]}}, timeout=30)
        if r.status_code in (400, 401, 403, 422) or not r.headers.get("access-token"):
            raise AuthError(f"autentificare refuzată (HTTP {r.status_code})")     # fără corpul răspunsului: poate conține date personale
        self._keep(r)
        self.unique = str((r.json().get("user") or {}).get("unique_code") or "")

    def _keep(self, r):
        h = {k: r.headers.get(k) for k in ("access-token", "client", "uid")}
        if all(h.values()):
            self.tok = h                                                          # tokenul se poate schimba la fiecare răspuns

    def get(self, route, **params):
        for attempt in range(2):
            if not self.tok:
                self.login()
            r = self.s.get(f"{BASE}{route}.json", params=params, headers=self.tok, timeout=60)
            if r.status_code == 401 and not attempt:
                self.tok = None
                continue
            break
        if r.status_code == 401:
            raise AuthError("sesiune refuzată")
        r.raise_for_status()
        self._keep(r)
        time.sleep(self.pause)
        return r.json()

    def pages(self, route, key, max_pages=50, **params):
        """Toate rezultatele, pagină cu pagină; se oprește la pagina goală sau repetată."""
        out, seen = [], set()
        for p in range(1, max_pages + 1):
            rows = self.get(route, page=p, **params).get(key) or []
            new = [x for x in rows if x.get("id") not in seen]
            if not new:
                break
            seen |= {x.get("id") for x in new}
            out += new
        return out

    def accepted_programs(self):
        progs = self.pages("/affiliate/programs", "programs", **{"filter[relation]": "accepted"})
        ok = {}
        for p in progs:
            st = (p.get("affrequest") or {}).get("status")
            if st not in (None, "accepted") or p.get("status") not in (None, "active"):
                continue
            ok[str(p["id"])] = {"name": p.get("name") or p.get("slug") or str(p["id"]), "unique": p.get("unique_code") or "",
                                "host": host_of(p.get("main_url") or p.get("base_url") or ""), "tos": str(p.get("tos") or "")[:4000],
                                "cur": str(p.get("currency") or "RON").upper()}
        return ok

    def feeds(self):
        return [{"id": str(f["id"]), "prog": str((f.get("program") or {}).get("id") or ""), "name": f.get("name") or "",
                 "n": int(f.get("products_count") or 0)} for f in self.pages("/affiliate/product_feeds", "product_feeds")]

    def products(self, feed_id, page):
        return self.get(f"/affiliate/product_feeds/{feed_id}/products", page=page).get("products") or []


def host_of(url):
    h = (urlparse(url if "//" in url else "//" + url).netloc or "").lower()
    return h.removeprefix("www.").split(":")[0]


def quicklink(url, aff_code, unique):
    if "2performant.com" in host_of(url):
        return url
    return ("https://event.2performant.com/events/click?ad_type=quicklink"
            f"&aff_code={quote(aff_code, safe='')}&unique={quote(unique, safe='')}&redirect_to={quote(url, safe='')}")


SOCIAL = ("social", "telegram", "whatsapp", "mesagerie", "messaging")
FORBID = ("interzis", "nu este permis", "nu sunt permis", "nu se permite", "nu accept", "not allowed", "forbidden", "prohibited", "not permitted")


def social_doubt(tos):
    """True dacă termenii programului par să interzică promovarea pe rețele/mesagerie: atunci nu postăm în canal fără acordul omului."""
    import re
    for s in re.split(r"[.;\n]|<br|</li>|</p>", (tos or "").lower()):
        if any(w in s for w in SOCIAL) and any(w in s for w in FORBID):
            return True
    return False


def sync(cli, state, budget=30, every_s=6 * 3600, now=None):
    """Descoperă magazinele aprobate și citește `budget` pagini de produse, continuând de unde a rămas.
    Întoarce (produse, magazine noi, magazine dispărute)."""
    now = now or time.time()
    new, gone = [], []
    if now - state.get("synced", 0) >= every_s:
        progs = cli.accepted_programs()
        old = state.get("programs", {})
        new = [k for k in progs if k not in old]
        gone = [old[k]["name"] for k in old if k not in progs]
        for k, p in progs.items():
            p["public"] = old[k]["public"] if k in old else not social_doubt(p.pop("tos", ""))
            p.pop("tos", None)
        state["programs"] = progs
        state["feeds"] = [f for f in cli.feeds() if f["prog"] in progs]
        state["synced"] = int(now)
        if cli.unique:
            state["aff"] = cli.unique
    feeds, out, empty = state.get("feeds", []), [], 0
    while feeds and budget > 0 and empty < len(feeds):
        i, page = state.get("cur", [0, 1])
        i %= len(feeds)
        f = feeds[i]
        rows = cli.products(f["id"], page)
        budget -= 1
        first = rows[0].get("id") if rows else None
        if not rows or first == state.get("last_first"):          # sfârșit de feed (pagină goală sau repetată)
            state["cur"], state["last_first"] = [i + 1, 1], None
            empty += 1
            continue
        empty = 0
        state["cur"], state["last_first"] = [i, page + 1], first
        out += [{**r, "_prog": f["prog"]} for r in rows]
    return out, [state["programs"][k] for k in new], gone
