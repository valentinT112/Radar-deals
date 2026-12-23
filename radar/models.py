"""Model normalizat pentru un anunț, indiferent de sursă."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field, asdict
from urllib.parse import urlparse

_ID_PATTERNS = [
    re.compile(r"-ID([A-Za-z0-9]+)\.html"),          # OLX
    re.compile(r"-ID([A-Za-z0-9]+)(?:$|[/?#])"),     # Autovit / Storia
    re.compile(r"/(\d{5,})(?:[/?#.-]|$)"),          # id numeric generic
]


def norm_text(s: str) -> str:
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
    extra: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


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
                promoted=bool(raw.get("promoted")), search=search)
    if raw.get("state"):
        l.extra["state"] = str(raw["state"])[:40]
    l.source = source_of(url)
    l.id = listing_id(url)
    # amprentă pentru același produs repostat cu alt link (titlu + preț rotunjit + oraș)
    city = norm_text(loc.split(",")[0].split("-")[0]) if loc else ""
    l.fingerprint = hashlib.sha1(f"{norm_text(title)}|{round(price, -1)}|{city}".encode()).hexdigest()[:20]
    return l
