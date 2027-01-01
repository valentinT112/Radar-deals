"""Model normalizat pentru un anunț, indiferent de sursă."""
from __future__ import annotations

import datetime
import hashlib
import re
import time
import unicodedata
from dataclasses import dataclass, field, asdict
from urllib.parse import urlparse

_ID_PATTERNS = [
    re.compile(r"-ID([A-Za-z0-9]+)\.html"),          # OLX
    re.compile(r"-ID([A-Za-z0-9]+)(?:$|[/?#])"),     # Autovit / Storia
    re.compile(r"/(\d{5,})(?:[/?#.-]|$)"),          # id numeric generic
]


SIGNS = str.maketrans({c: " " for c in "•·│¦●▪★–—―‑‐−″”“„’‘′`´™®©…\u00a0"} | {"×": "x"})


def norm_text(s: str) -> str:
    s = (s or "").translate(SIGNS)
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def source_of(url: str) -> str:
    host = urlparse(url or "").netloc.lower().removeprefix("www.").removeprefix("m.")
    return host.split(":")[0]


def listing_id(url: str) -> str:
    """Identificator stabil: sursă + id-ul anunțului (sau hash-ul căii, dacă nu are id)."""
    src = source_of(url)
    path = urlparse(url or "").path
    for p in _ID_PATTERNS:
        m = p.search(path)
        if m:
            return f"{src}:{m.group(1)}"
    return f"{src}:" + hashlib.sha1(path.rstrip('/').encode()).hexdigest()[:16]


@dataclass
class Listing:
    url: str
    title: str
    price: float
    currency: str = "RON"
    location: str = ""
    year: str = ""
    km: str = ""
    promoted: bool = False
    search: str = ""
    source: str = ""
    id: str = ""
    fingerprint: str = ""
    facts: str = ""                 # detalii aflate din descriere, care lipsesc din titlu („256gb”, „45mm lte”)
    extra: dict = field(default_factory=dict)

    @property
    def full(self) -> str:
        """Titlul plus detaliile din descriere: după el se identifică produsul."""
        return f"{self.title} {self.facts}" if self.facts else self.title

    def to_dict(self):
        return asdict(self)


def minutes_since(born: str, now=None):
    """Câte minute au trecut de la publicare („2027-01-01T02:31:00+02:00”); None dacă nu știm."""
    try:
        d = datetime.datetime.fromisoformat(str(born).replace("Z", "+00:00"))
    except ValueError:
        return None
    m = ((now or time.time()) - (d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)).timestamp()) / 60
    return max(0, round(m)) if m > -180 else None


def ago(minutes) -> str:
    """„acum 25 de minute”, „acum 3 ore”, „acum 2 zile”."""
    if minutes is None:
        return ""
    n, one, many = (minutes, "un minut", "minute") if minutes < 60 else (minutes // 60, "o oră", "ore") if minutes < 1440 else (minutes // 1440, "o zi", "zile")
    return "acum " + (one if n == 1 else polish(f"{n} {many}")) if n else "chiar acum"


ONE = {"anunțuri": "anunț", "zile": "zi", "ore": "oră", "minute": "minut", "secunde": "secundă", "săptămâni": "săptămână", "luni": "lună", "ani": "an", "oferte": "ofertă", "alerte": "alertă", "produse": "produs", "mașini": "mașină",
       "vehicule": "vehicul", "telefoane": "telefon", "defecte": "defect", "magazine": "magazin", "site-uri": "site", "citate": "citat", "pagini": "pagină", "vânzări": "vânzare", "cumpărări": "cumpărare", "încercări": "încercare", "căutări": "căutare",
       "licitații": "licitație", "verificări": "verificare", "orașe": "oraș", "modele": "model", "programe": "program", "puncte": "punct", "scanări": "scanare", "sesizări": "sesizare", "bucăți": "bucată"}
COUNTED = re.compile(r"„[^”]*”|https?://\S+|(?<![\w.,/:-])(\d{1,3}(?:\.\d{3})+|\d+) (" + "|".join(ONE) + r")\b|(?<![\w.,])(\d{1,3})\.(\d{1,2})(?=%| ori\b|/(?:5|10|15|20)\b)")


def polish(text: str) -> str:
    """Numerele, scrise cum se vorbește: „65 de anunțuri”, „1 zi”, „1,5%”. Ce e între ghilimele (din anunț) și linkurile rămân neatinse."""
    def fix(m):
        if m[3]:
            return f"{m[3]},{m[4]}"
        if not m[1]:
            return m[0]
        n = int(m[1].replace(".", ""))
        return f"{m[1]} {ONE[m[2]]}" if n == 1 else f"{m[1]} de {m[2]}" if n and (n % 100 == 0 or n % 100 >= 20) else m[0]
    return COUNTED.sub(fix, text or "")


def normalize(raw: dict, search: str = "") -> Listing | None:
    """Validează și normalizează un anunț brut. Întoarce None dacă lipsesc câmpuri esențiale."""
    url = (raw.get("url") or "").strip()
    title = " ".join((raw.get("title") or "").split())
    try:
        price = float(raw.get("price"))
    except (TypeError, ValueError):
        return None
    if not url.startswith("http") or len(title) < 3 or not (0 < price < 50_000_000):
        return None
    loc = " ".join((raw.get("location") or "").split())
    l = Listing(url=url, title=title[:300], price=round(price, 2), location=loc[:120],
                year=str(raw.get("year") or ""), km=str(raw.get("km") or ""),
                promoted=bool(raw.get("promoted")), search=search, facts=str(raw.get("facts") or "")[:80])
    if raw.get("state"):
        l.extra["state"] = str(raw["state"])[:40]
    if raw.get("born"):
        l.extra["born"] = str(raw["born"])[:40]
    if raw.get("bat"):
        l.extra["bat"] = int(raw["bat"])                     # sănătatea bateriei, din descriere
    if raw.get("acc_days") is not None:
        l.extra["acc"] = raw["acc_days"]                     # vechimea contului care vinde, în zile
    if raw.get("sk"):
        l.extra["sk"] = str(raw["sk"])[:12]                  # semnul vânzătorului, fără nume (details.seller_key)
    if raw.get("km_to") is not None:
        l.extra["km_to"] = int(raw["km_to"])                 # kilometrii pe șosea până la vânzător, din harta anunțului
    if raw.get("ships") is not None:
        l.extra["ships"] = bool(raw["ships"])                # False: predă doar personal (adcheck.handover)
    l.source = source_of(url)
    l.id = listing_id(url)
    # amprentă pentru același produs repostat cu alt link (titlu + preț rotunjit + oraș)
    city = norm_text(loc.split(",")[0].split("-")[0]) if loc else ""
    l.fingerprint = hashlib.sha1(f"{norm_text(title)}|{round(price, -1)}|{city}".encode()).hexdigest()[:20]
    return l
