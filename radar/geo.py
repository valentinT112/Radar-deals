"""Distanța aproximativă pe șosea de la Mioveni (Argeș) și costul drumului (audit H5).

Valorile sunt aproximări rotunjite (km pe șosea), suficiente pentru a deosebi un anunț din Pitești de unul din Cluj.
Orașele necunoscute primesc costul implicit din config (profit.transport).
"""
from __future__ import annotations

from .models import norm_text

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


def distance_km(location: str) -> int | None:
    t = norm_text(location or "")
    if not t:
        return None
    for name in sorted(KM, key=len, reverse=True):   # cele mai lungi întâi: „curtea de arges” înainte de „arges”
        if f" {name} " in f" {t} ":
            return KM[name]
    return None


def transport_cost(location: str, pcfg: dict | None = None) -> float:
    """Dus-întors cu mașina (lei/km din config), plafonat la costul unei livrări prin curier pentru obiecte mici."""
    pcfg = pcfg or {}
    default = float(pcfg.get("transport", 50))
    km = distance_km(location)
    if km is None:
        return default
    per_km = float(pcfg.get("lei_pe_km", 0.8))
    drive = round(2 * km * per_km)
    courier = float(pcfg.get("curier", 0)) or None   # 0 = se merge mereu cu mașina (ex. mașini, ATV, mobilă)
    cost = min(drive, courier) if courier else drive
    return float(max(cost, 10))
