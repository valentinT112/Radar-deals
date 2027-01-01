"""Registrul surselor: statut de integrare, capabilități, politica de acces, sănătate și circuit breaker.

Statut verificat = a trecut un test real (vezi docs/SOURCE_CAPABILITIES.md pentru data și rezultat).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

ACTIVE = "ACTIVE"                         # extensie: integrare automată verificată prin test real
API_AVAILABLE = "API_AVAILABLE"
APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
AUTHORIZATION_REQUIRED = "AUTHORIZATION_REQUIRED"
FEED_AVAILABLE = "FEED_AVAILABLE"
MANUAL_IMPORT = "MANUAL_IMPORT"
DISABLED = "DISABLED"
TEMPORARILY_UNAVAILABLE = "TEMPORARILY_UNAVAILABLE"

ICON = {ACTIVE: "🟢", FEED_AVAILABLE: "🟡", APPROVAL_REQUIRED: "🟠", AUTHORIZATION_REQUIRED: "🟠",
        API_AVAILABLE: "🟡", MANUAL_IMPORT: "✋", DISABLED: "⛔", TEMPORARILY_UNAVAILABLE: "🔴"}


@dataclass
class Source:
    id: str
    name: str
    status: str
    capabilities: list = field(default_factory=list)
    access: str = ""
    public_ok: bool = False     # poate fi postat în canalul public?
    hosts: tuple = ()


REGISTRY = {s.id: s for s in [
    Source("olx", "OLX România", ACTIVE, ["search", "new_listings", "price_drop", "comparables"],
           "Pagini publice de căutare permise de robots.txt, ritm lent, doar uz privat (termenii interzic redistribuirea).",
           False, ("olx.ro",)),
    Source("autovit", "Autovit", ACTIVE, ["search", "new_listings", "price_drop", "comparables"],
           "Pagini publice de căutare permise de robots.txt; 12 modele de mașini, comparate pe an; doar uz privat.",
           False, ("autovit.ro",)),
    Source("insolventa", "licitatii-insolventa.ro", ACTIVE, ["new_listings"],
           "Pagini publice; anunțurile de lichidare sunt publice prin lege.", True, ("licitatii-insolventa.ro",)),
    Source("unpir", "licitatii-unpir.ro (licitații online UNPIR)", ACTIVE, ["new_listings"],
           "Pagini publice fără cont; robots.txt permite, termenii nu interzic citirea (31.12.2026).", True, ("licitatii-unpir.ro",)),
    Source("anabi", "anabi.just.ro (licitațiile statului: bunuri confiscate)", ACTIVE, ["new_listings"],
           "Pagini publice ale unei instituții, fără cont; robots.txt permite, regulile nu interzic citirea (1.01.2027).", False, ("anabi.just.ro",)),
    Source("tbauctions", "Licitații UE (Vavato/Troostwijk/Surplex)", ACTIVE, ["new_listings", "ending_soon"],
           "Pagini publice de categorii permise de robots.txt; termenii nu interzic accesul automat; doar alerte private.",
           False, ("vavato.com", "troostwijkauctions.com", "surplex.com")),
    Source("2performant", "2Performant (toate magazinele aprobate)", API_AVAILABLE, ["feed", "price_drop"],
           "API oficial de afiliat; pornește singur după secretele TWOP_EMAIL și TWOP_PASSWORD. /magazine arată lista.", True, ()),
    Source("crawler", "Crawler universal (/site domeniu)", ACTIVE, ["price_drop"],
           "Sitemap + date schema.org, doar unde permite robots.txt; se oprește la blocaje. Alerte private.", False, ()),
    Source("rss", "Fluxuri RSS publice (9)", ACTIVE, ["new_listings"],
           "RSS public, fără cont; doar în botul privat, cu link la sursă.", False, ()),
    Source("magazine", "Promoții magazine afiliate (Noriel, librarie.net)", ACTIVE, ["new_listings", "price_drop"],
           "Pagini publice de promoții, linkuri de afiliat.", True, ("noriel.ro", "librarie.net")),
    Source("storia", "Storia (imobiliare)", DISABLED, [], "În afara scopului: imobiliare.", False, ("storia.ro",)),
    Source("emag", "eMAG", DISABLED, [], "robots.txt/termenii interzic colectarea; fără feed de afiliat aprobat.", False, ("emag.ro",)),
    Source("facebook", "Facebook Marketplace", AUTHORIZATION_REQUIRED, ["manual_import"],
           "Fără API public pentru Marketplace; automatizarea contului e interzisă. Import manual.", False, ("facebook.com",)),
    Source("vinted", "Vinted", MANUAL_IMPORT, ["manual_import"],
           "Fără API public; termenii interzic scraping-ul. Import manual.", False, ("vinted.ro",)),
    Source("publi24", "Publi24", DISABLED, ["manual_import"], "Termenii interzic colectarea automată.", False, ("publi24.ro",)),
    Source("okazii", "Okazii", DISABLED, ["manual_import"], "Termenii interzic colectarea automată.", False, ("okazii.ro",)),
    Source("amazon", "Amazon (retururi B-Stock)", APPROVAL_REQUIRED, [],
           "Necesită firmă cu cod de TVA și aprobare B-Stock.", False, ("amazon.de", "bstock.com")),
    Source("merkandi", "Merkandi (paleți)", TEMPORARILY_UNAVAILABLE, ["manual_import"],
           "Cloudflare 403 pentru boți; nu ocolim. Lista paletului se trece prin /palet.", False, ("merkandi.ro", "merkandi.com")),
    Source("elicitatii", "eLicitații ANAF", MANUAL_IMPORT, ["manual_import"],
           "Termenii nu permit monitorizare automată.", False, ("elicitatii.anaf.ro",)),
]}


def by_host(host: str) -> Source | None:
    host = (host or "").lower().removeprefix("www.")
    for s in REGISTRY.values():
        if any(host == h or host.endswith("." + h) for h in s.hosts):
            return s
    return None


class Health:
    """Sănătatea surselor + circuit breaker: după N erori la rând sursa e pusă pe pauză, fără să le oprească pe celelalte."""

    def __init__(self, state: dict, fail_limit: int = 3, cooldown_s: int = 3600):
        self.h = state.setdefault("source_health", {})
        self.fail_limit, self.cooldown = fail_limit, cooldown_s

    def _g(self, sid):
        return self.h.setdefault(sid, {"ok": 0, "err": 0, "consec": 0, "last_ok": 0, "last_err": 0,
                                       "last_msg": "", "open_until": 0, "items": 0})

    def allowed(self, sid, now=None) -> bool:
        return (now or time.time()) >= self._g(sid)["open_until"]

    def success(self, sid, items=0, now=None):
        g = self._g(sid)
        g.update(ok=g["ok"] + 1, consec=0, last_ok=int(now or time.time()), open_until=0, items=g["items"] + items,
                 zero=0 if items else g.get("zero", 0) + 1)

    def blind(self, sid, limit=8) -> bool:
        """Pagina răspunde, dar nu mai găsim niciun anunț în mai multe căutări la rând: probabil s-a schimbat structura."""
        return self._g(sid).get("zero", 0) >= limit

    def failure(self, sid, msg="", now=None):
        now = now or time.time()
        g = self._g(sid)
        g.update(err=g["err"] + 1, consec=g["consec"] + 1, last_err=int(now), last_msg=str(msg)[:160])
        if g["consec"] >= self.fail_limit:
            # backoff exponențial: 1h, 2h, 4h... max 24h
            g["open_until"] = int(now + min(86400, self.cooldown * 2 ** (g["consec"] - self.fail_limit)))

    def report(self, now=None) -> str:
        now = now or time.time()
        lines = ["📡 SURSE"]
        for s in REGISTRY.values():
            g = self.h.get(s.id)
            st = s.status
            if g and g.get("open_until", 0) > now:
                st = TEMPORARILY_UNAVAILABLE
            extra = ""
            if g and g.get("last_ok"):
                extra = f" · ultima OK acum {max(0, int((now - g['last_ok']) // 60))} min · {g['items']} anunțuri"
            if g and g.get("consec"):
                extra += f" · {g['consec']} erori la rând"
            lines.append(f"{ICON.get(st, '•')} {s.name}: {st}{extra}")
        return "\n".join(lines)
