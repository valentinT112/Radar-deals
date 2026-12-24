"""Greșeli găsite la verificarea zilnică din 24.12.2026."""
import scanner
from radar import identify as I


def m(a, b):
    return I.match(I.identify(a), I.identify(b))[0]


def test_bicicleta_electrica_nu_e_cea_obisnuita():
    assert m("Bicicletă Cube Reaction Pro", "Bicicleta electrica mountain bike Cube Reaction Hybrid Pro") != "exact"
    assert m("Bicicletă Cube Reaction Pro", "Vand Cube Reaction Pro") == "exact"


def test_dyson_fara_model_nu_ia_pretul_hd16():
    assert m("Uscator profesional pentru par dyson supersonic", "Uscator Dyson Supersonic HD16 Jasper Plum") != "exact"
    assert m("Dyson Supersonic HD16", "Dyson Supersonic Nural HD16 sigilat") == "exact"


def test_pret_fictiv():
    j = lambda p: scanner.is_junk({"title": "Iphone 16 Pro Max", "price": p, "promoted": False}, {}, {}, False)
    assert j(1111) and j(1234) and j(2222) and not j(1100) and not j(999) and not j(1500)
