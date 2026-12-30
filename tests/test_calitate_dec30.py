"""Greșeli găsite la verificarea zilnică din 30.12.2026."""
import pytest

from radar import adcheck, carcheck
from radar import identify as I


@pytest.mark.parametrize("t,d,why", [("Iphone 17 pro max 1/1", "telefon cu ecran negru", "copie"), ("Vand iphone 17 pro max", "colțuri rotunjite, 1:1", "copie"), ("Vând samsung s21", "Vand telefon samsun a21 fără defecte", "alt model"), ("iPhone 18 Pro Sigilat", "Telefon nou, sigilat. BLOCAT! 3 bucati", "blocat"),
                                     ("Samsung s25 Nou", "Telefonul functioneaza perfect/ nu suporta resetare sau update soft", "resetare"), ("Samsung S23 Ultra", "functional are doar geamu crăpat a fost scăpat", "spart"), ("iphone 15 pro max", "În afară de wifi se poate folosi", "wifi"), ("Vând iPhone 12 simplu", "Îl dau pentru pese sau la schimb", "piese")])
def test_opreste(t, d, why):
    assert why in adcheck.judge(d, t)[0]


@pytest.mark.parametrize("t,d", [("Samsung S21 Ultra", "Samsung S21 Ultra, il schimb si cu A54 plus diferenta"), ("iPhone 15", "Nu este blocat, liber de retea"), ("iPhone 13", "neblocat, wifi si retea perfecte"), ("Samsung S23", "folia ecran sparta, geamul impecabil"), ("iPhone 13", "raport 11/12, bateria 91%"), ("iPhone 13", "Schimb 1 la 1")])
def test_nu_opreste(t, d):
    assert not adcheck.judge(d, t)[0]


def test_titluri():
    i = I.identify
    assert not i("Amanet F28: Ceas Tissot (N)").identifiable and "t120417a" in i("Amanet F28: Ceas Tissot Seastar 1000 T120417A (L)").codes and i("Vand controler de xbox one albastru").accessory
    g = I.game_for
    assert g("DEADPOOL PS4 ps5 nou nout , 3 bucati") and not g("Vand PS5 Slim cu jocuri PS4") and not g("Consola PS5, compatibila PS4") and not g("Vand xbox one cu 2 controllere") and not i("Vand xbox one cu 2 controllere").accessory


def test_vehicule():
    j = carcheck.judge
    assert "TVA" in j("13.000 și 14.400 plus TVA 2730 euro")[1][0] and not j("TVA inclus, deductibil")[1]
    assert "cadru" in j("Kit athena 290 Cadru este de gasgas", "Yamaha wr250f")[0] and "cadru" in j("", "Yamaha wr250f cadru GasGas in stare foarte buna")[0] and not j("cadru yamaha, motor refacut", "Yamaha wr250f")[0] and not j("cadru fara fisuri", "Yamaha wr250f")[0]


def test_rezervat():
    assert carcheck.judge(" . . . REZERVATĂ . . Dacia Sandero", "Dacia Sandero")[0] == "rezervată" and adcheck.judge("Merge perfect", "iPhone 13 REZERVAT")[0] == "rezervat"
    assert not carcheck.judge("Nu este rezervată, se poate vedea", "Dacia")[0] and not adcheck.judge("Telefon perfect. Nu tin rezervat fara avans mic", "iPhone 13")[0]
