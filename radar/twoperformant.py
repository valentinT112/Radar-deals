"""Client 2Performant pentru afiliați. Endpoint-urile și autentificarea urmează biblioteca oficială 2Parale/2Performant-php.

Nu există cheie API fixă: se intră cu email + parolă (secrete GitHub), iar API-ul dă un token de sesiune, ținut doar în memorie."""
from __future__ import annotations

import time
from urllib.parse import quote, urlparse

import requests

BASE = "https://api.2performant.com"
TOTAL = 60000          # produse urmărite zilnic, împărțite între magazine (sub limita memoriei de prețuri)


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
            d = self.get(route, page=p, **params) or self.get(route, page=p, **params)      # API-ul întoarce uneori un răspuns gol
            rows = (d.get(key) or []) if isinstance(d, dict) else []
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
            ok[str(p["id"])] = {"name": str(p.get("name") or p.get("slug") or p["id"]).strip().rstrip("/"), "unique": p.get("unique_code") or "",
                                "host": host_of(p.get("main_url") or p.get("base_url") or ""), "tos": str(p.get("tos") or "")[:4000],
                                "cur": str(p.get("currency") or "RON").upper(), "social": social_rule(p), "cat": category(p)}
        return ok

    def suggestions(self):
        """Magazine de profil la care nu ești înscris: cu feed, cu „Other socials” acceptat și fără problemă de plată semnalată."""
        out = []
        for p in self.pages("/affiliate/programs", "programs", max_pages=150):
            n = int(p.get("products_count") or 0)
            if (p.get("affrequest") or p.get("status") != "active" or n < 100 or not on_profile(p) or social_rule(p) != "yes"
                    or p.get("balance_indicator") == "red" or social_doubt(p.get("tos"))):
                continue
            out.append({"name": str(p.get("name") or "").strip().rstrip("/"), "cat": category(p), "n": n, "com": float(p.get("default_sale_commission_rate") or 0),
                        "ok": float(p.get("approved_commission_count_rate") or 0), "auto": bool(p.get("auto_approve_affiliates"))})
        return sorted(out, key=lambda x: (-x["auto"], -x["com"] * x["ok"]))

    def open_programs(self) -> list:
        """[(site, categorie)] – magazinele de profil la care nu ești înscris, pentru căutătorul de surse."""
        return [(host_of(p.get("main_url") or p.get("base_url") or ""), category(p)) for p in self.pages("/affiliate/programs", "programs", max_pages=150)
                if not p.get("affrequest") and p.get("status") == "active" and on_profile(p)]

    def feeds(self):
        return [{"id": str(f["id"]), "prog": str((f.get("program") or {}).get("id") or ""), "name": f.get("name") or "",
                 "n": int(f.get("products_count") or 0)} for f in self.pages("/affiliate/product_feeds", "product_feeds")]

    def promotions(self):
        """Campaniile active ale magazinelor unde ești aprobat."""
        out = []
        for x in self.pages("/affiliate/advertiser_promotions", "advertiser_promotions", max_pages=5, **{"filter[affrequest_status]": "accepted"}):
            out.append({"id": str(x.get("id")), "name": str(x.get("name") or "")[:140], "from": str(x.get("promotion_start") or "")[:10],
                        "to": str(x.get("promotion_end") or "")[:10], "url": str(x.get("landing_page_link") or ""),
                        "prog": str((x.get("program") or {}).get("id") or "")})
        return out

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
    for s in re.split(r"[.;\n]|<br|</li>|</p>", str(tos or "").lower()):
        if any(w in s for w in SOCIAL) and any(w in s for w in FORBID):
            return True
    return False


PROFILE = ("Electronics", "Automotive", "Sports & outdoors", "Online Mall", "Home & Garden", "Games", "Watches")


def category(p):
    c = p.get("category")
    return str(c.get("name") if isinstance(c, dict) else c or "")


def on_profile(p):
    """Scule, electronice, auto-moto, sport, jocuri; din „casă și grădină” doar bricolaj, unelte și electrocasnice."""
    c, sub = category(p), p.get("subcategory")
    sub = str(sub.get("name") if isinstance(sub, dict) else sub or "").lower()
    if c == "Home & Garden":
        return any(w in sub for w in ("diy", "tool", "appliance", "electr"))
    return c in PROFILE


def social_rule(p):
    """„Other socials” din regulile de trafic ale programului (acolo intră Telegram): yes, maybe sau no; None dacă programul nu spune."""
    for t in p.get("advertiser_traffic_sources") or []:
        if t.get("name") == "Other socials" and t.get("status") == "active":
            return t.get("usage")
    return None


def may_post(p):
    return p.get("social") in (None, "yes") and not social_doubt(p.get("tos"))


def quotas(feeds, progs, total=None):
    """Câte produse pe zi din fiecare feed: magazinele de profil primesc de trei ori mai mult decât restul."""
    w = {f["id"]: 3 if progs.get(f["prog"], {}).get("cat") in PROFILE + ("", None) else 1 for f in feeds}
    return {k: max(400, int((total or TOTAL) * v / max(1, sum(w.values())))) for k, v in w.items()}


PAGE = 20


def explore(cli, state, feeds, quota, budget, today_, errors):
    """După ce s-a recitit partea urmărită zilnic, cererile rămase caută reduceri mai departe în listele mari.
    Produsele de aici nu intră în istoricul de prețuri (ar umple memoria); listele fără prețuri vechi se sar 3 zile."""
    cur, out, bad = state.setdefault("pos", {}), [], 0
    deep = [f for f in feeds if f["n"] > quota[f["id"]]]
    i, idle = state.get("xr", 0), 0
    while deep and budget > 0 and idle < len(deep) and bad < 5:
        f = deep[i % len(deep)]
        i += 1
        c = cur.setdefault(f["id"], {"page": 1, "n": 0, "first": None, "done": -1})
        if c.get("xskip", -1) >= today_:
            idle += 1
            continue
        budget, idle = budget - 1, 0
        page = c.get("xpage") or quota[f["id"]] // PAGE + 1
        try:
            rows = cli.products(f["id"], page)
            bad = 0
        except requests.RequestException as e:
            code = getattr(getattr(e, "response", None), "status_code", None) or type(e).__name__
            errors[str(code)] = errors.get(str(code), 0) + 1
            bad += 1
            if isinstance(code, int) and 400 <= code < 500 and code != 429:
                c.update(xpage=None, xskip=today_)
            continue
        first = rows[0].get("id") if rows else None
        if not rows or first == c.get("xfirst"):                  # capătul listei: data viitoare o luăm de la început
            c.update(xpage=None, xfirst=None, xskip=today_)
            continue
        old = sum(1 for r in rows if r.get("old_price") not in (None, "", "None", "0", "0.0", 0))
        dry = 0 if old else c.get("xdry", 0) + 1
        c.update(xpage=page + 1, xfirst=first, xdry=0 if dry >= 8 else dry, xskip=today_ + 2 if dry >= 8 else -1)
        out += [{**r, "_prog": f["prog"], "_feed": f["name"], "_explore": True} for r in rows]
    state["xr"] = i % len(deep) if deep else 0
    return out


def sync(cli, state, budget=30, every_s=2 * 3600, now=None):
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
            o = old.get(k) or {}
            p["public"] = may_post(p) and o.get("public", True)       # dacă regula programului se schimbă, oprim singuri postarea
            p.pop("tos", None)
        state["programs"] = progs
        state["feeds"] = [f for f in cli.feeds() if f["prog"] in progs]
        state["synced"] = int(now)
        if cli.unique:
            state["aff"] = cli.unique
    # pe rând, câte o pagină din fiecare feed, ca magazinele mari să nu le blocheze pe cele mici.
    # Fiecare feed are o cotă, ca aceleași produse să fie recitite zilnic (altfel nu se strânge istoric de preț).
    feeds, out = state.get("feeds", []), []
    cur, today_ = state.setdefault("pos", {}), int(now // 86400)
    quota = quotas(feeds, state.get("programs", {}))
    for k in [k for k in cur if k not in {f["id"] for f in feeds}]:
        cur.pop(k)
    start, idle, bad, errors = state.get("rr", 0), 0, 0, {}
    while feeds and budget > 0 and idle < len(feeds):
        f = feeds[start % len(feeds)]
        start += 1
        c = cur.setdefault(f["id"], {"page": 1, "n": 0, "first": None, "done": -1})
        if c["done"] == today_:
            idle += 1
            continue
        budget -= 1
        idle = 0
        try:
            rows = cli.products(f["id"], c["page"])
            bad = 0
        except requests.RequestException as e:                    # un feed stricat nu le oprește pe celelalte
            code = getattr(getattr(e, "response", None), "status_code", None) or type(e).__name__
            errors[str(code)] = errors.get(str(code), 0) + 1
            if isinstance(code, int) and 400 <= code < 500 and code != 429:   # refuz clar: nu mai încercăm azi feedul; restul e trecător
                c.update(page=1, n=0, first=None, done=today_)
            bad += 1
            if bad >= 5:                                          # cinci la rând: problema e la API, nu la un feed
                break
            continue
        first = rows[0].get("id") if rows else None
        if not rows or first == c["first"]:                       # sfârșit de feed: pagină goală sau repetată
            c.update(page=1, n=0, first=None, done=today_)
            continue
        out += [{**r, "_prog": f["prog"], "_feed": f["name"]} for r in rows]
        c.update(page=c["page"] + 1, n=c["n"] + len(rows), first=first)
        if c["n"] >= quota[f["id"]]:
            c.update(page=1, n=0, first=None, done=today_)
    state["rr"] = start % len(feeds) if feeds else 0
    if budget > 0 and bad < 5:
        out += explore(cli, state, feeds, quota, budget, today_, errors)
    state["errors"] = errors
    return out, [state["programs"][k] for k in new], gone
