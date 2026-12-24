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


def test_jocul_nu_e_consola():
    acc = lambda t: I.identify(t).accessory
    for t in ("Injustice 3 (Nintendo Switch 2) nou sigilat", "CLUTCH (PS5)", "EXODUS (Xbox Series X)", "FIFA 23 (PS4)", "GTA 6 PS5 sigilat", "Mario Kart World Nintendo Switch 2", "Resident Evil 9 PS5"):
        assert acc(t), t
    for t in ("Consola PlayStation 5 (PS5) Slim", "Playstation 5 Pro (2TB)", "PlayStation 5 cu GTA 6", "Set PS5 + FC26", "Vand Nintendo Switch 2 + Mario Kart", "Nintendo Switch 2 (nou)", "Bundle Xbox Series X (1TB)", "Xbox Series S 512gb ideala Gta VI",
              "Vand PS5 Slim", "Consola Nintendo Switch 2"):
        assert not acc(t), t
    assert m("Injustice 3 (Nintendo Switch 2)", "Consola Nintendo Switch 2 noua") != "exact"
