"""Distanța pe șosea de la Mioveni (Argeș) și costul drumului (audit H5; refăcut la 3.0).

Localitățile au coordonate (radar/localitati.txt, GeoNames, CC BY 4.0). Linia dreaptă devine șosea cu raportul măsurat la cele mai
apropiate orașe dintre cele de mai jos, unde știm kilometrii. E o aproximare (±10%), bună cât să deosebească Piteștiul de Cluj.
Până la 3.0, 22% din mașini și 43% din motociclete erau în localități necunoscute și primeau un drum de doar 50 de lei.
Când anunțul e deschis, îi folosim coordonatele, deci nu mai contează că sunt mai multe sate cu același nume."""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path

from .models import norm_text

HOME = (44.96, 24.94)                       # Mioveni
KM = {
    "mioveni": 0, "pitesti": 12, "stefanesti": 15, "bascov": 18, "costesti": 40, "topoloveni": 30, "curtea de arges": 45,
    "campulung": 50, "dragasani": 75, "ramnicu valcea": 80, "valcea": 80, "targoviste": 70, "slatina": 80,
    "bucuresti": 125, "ilfov": 125, "voluntari": 130, "otopeni": 135, "chiajna": 120, "bragadiru": 125, "popesti leordeni": 130,
    "ploiesti": 120, "craiova": 130, "brasov": 130, "alexandria": 120, "giurgiu": 150, "sibiu": 160, "fagaras": 120,
    "targu jiu": 190, "ramnicu sarat": 230, "buzau": 190, "slobozia": 260, "calarasi": 250, "drobeta turnu severin": 230,
    "severin": 230, "alba iulia": 230, "deva": 280, "hunedoara": 290, "focsani": 270, "sfantu gheorghe": 160,
    "miercurea ciuc": 230, "targu mures": 270, "cluj": 330, "cluj napoca": 330, "constanta": 340, "braila": 270,
    "galati": 290, "tulcea": 360, "bacau": 330, "piatra neamt": 380, "iasi": 450, "vaslui": 410, "suceava": 470,
    "botosani": 490, "timisoara": 400, "arad": 410, "oradea": 470, "resita": 340, "bistrita": 380, "baia mare": 450,
    "satu mare": 510, "zalau": 410, "medias": 200, "sighisoara": 230, "turda": 300, "mangalia": 380,
}


def straight(a, b) -> float:
    """Kilometri în linie dreaptă între două puncte (latitudine, longitudine)."""
    la, lo, lb, lp = map(math.radians, (*a, *b))
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((lp - lo) / 2) ** 2
    return 12742 * math.asin(math.sqrt(min(1.0, h)))


@lru_cache(maxsize=1)
def places() -> dict:
    """Numele localității → coordonatele tuturor celor care îl poartă, de la cea mai mare la cea mai mică."""
    out = {}
    for line in (Path(__file__).parent / "localitati.txt").read_text(encoding="utf-8").splitlines():
        name, tab, spots = line.partition("\t")
        if tab:
            out[name] = [tuple(map(float, s.split(","))) for s in spots.split()]
    return out


@lru_cache(maxsize=1)
def _ratios() -> list:
    """Orașele cu kilometri cunoscuți: (coordonate, șosea / linie dreaptă)."""
    out = []
    for name, km in KM.items():
        for p in places().get(name, []) if km >= 30 else []:
            if 1.0 <= km / max(1.0, straight(HOME, p)) <= 1.75:         # un sat cu același nume, în altă parte, nu se potrivește
                out.append((p, km / straight(HOME, p)))
                break
    return out


@lru_cache(maxsize=20000)
def road_km(lat: float, lon: float) -> int | None:
    """Kilometrii pe șosea până la un punct; None dacă punctul nu e în România."""
    if not (43.5 <= lat <= 48.5 and 20.0 <= lon <= 30.0):
        return None
    near = sorted((straight((lat, lon), p), r) for p, r in _ratios())[:4]
    ratio = sum(r / (d + 8) for d, r in near) / sum(1 / (d + 8) for d, _ in near) if near else 1.35
    return round(straight(HOME, (lat, lon)) * ratio)


def distance_km(location: str) -> int | None:
    """După nume, la prima vedere: dacă sunt mai multe localități la fel numite, cea mai apropiată. Coordonatele din anunț hotărăsc înainte de trimitere."""
    t = norm_text(location or "")
    for name in dict.fromkeys([t] + [norm_text(x) for x in (location or "").split(",")]):
        if name in KM:
            return KM[name]
        if name in places():
            return min((d for d in (road_km(*p) for p in places()[name]) if d is not None), default=None)
    for name in sorted(KM, key=len, reverse=True) if t else ():   # „Bucuresti Sectorul 3”; cele mai lungi întâi: „curtea de arges” înainte de „arges”
        if f" {name} " in f" {t} ":
            return KM[name]
    return None


def drive_cost(km: float, pcfg: dict | None = None) -> float:
    """Dus-întors cu mașina."""
    return float(max(10, round(2 * km * float((pcfg or {}).get("lei_pe_km", 0.8)))))


def transport_cost(location: str, pcfg: dict | None = None, km: float | None = None, ships=None) -> float:
    """Drumul dus-întors, plafonat la costul unui curier când obiectul se poate trimite. km: distanța știută din coordonatele anunțului.
    ships=False: vânzătorul predă doar personal, deci curierul nu e o variantă."""
    pcfg = pcfg or {}
    km = distance_km(location) if km is None else km
    if km is None:
        return float(pcfg.get("transport", 50))
    drive, courier = drive_cost(km, pcfg), float(pcfg.get("curier", 0)) or None   # 0 = se merge mereu cu mașina (mașini, ATV, mobilă)
    return max(min(drive, courier), 10.0) if courier and ships is not False else drive
