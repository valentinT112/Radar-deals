"""Scăpări găsite la citirea a 60 de descrieri reale (1.01.2027); textele de aici sunt inventate pe același tipar."""
import pytest

from radar import adcheck as A, details as D


@pytest.mark.parametrize("text,why", [("Merge foarte bine, fara defecte fizice, este crapat in spate, iar in fata nu este spart", "spate"), ("Nu are probleme, are ecranul spart", "ecran"), ("fara zgarieturi, este spart in spate", "spate")])
def test_a_new_statement_ends_the_denial(text, why):
    assert why in A.judge(text, "iPhone 12 64GB", 900)[0]


@pytest.mark.parametrize("text", ["Nu este crapat sau spart", "Nu prezinta zgarieturi, nu are ecranul spart", "Fara zgarieturi sau fisuri, este ca nou", "Nu are defecte, este impecabil, fara fisuri"])
def test_denials_still_hold(text):
    assert A.judge(text, "iPhone 12 64GB", 900) == ("", [])


def test_bad_state_is_a_warning():
    assert A.judge("Cum se vede, este intr-o stare cam rea, dar merge", "iPhone 15", 1600)[1] and not A.judge("Nu este intr-o stare rea", "iPhone 15", 1600)[1]


def test_ps5_without_a_disc_drive():
    assert D.facts("PS5 Slim 1TB", "Consola nu are unitate de disc", {})[0] == "digital" and D.facts("PS5 Slim 1TB", "cu unitate de disc", {})[0] == "disc"
    assert D.facts("PS5 Slim cu disc", "fara unitate optica", {})[1]


def test_spare_parts_given_as_a_gift():
    assert A.judge("Trotineta intretinuta, motor nou. Bonus: ofer la pachet si motorul vechi, bun pentru piese de schimb. Baterie buna.", "Trotineta Kukirin G4", 2300)[0] == ""
    assert A.judge("Vand trotineta pentru piese. Bonus o casca.", "Trotineta Kukirin G4", 2300)[0] == "pentru piese" and A.judge("Se vinde pentru piese", "Trotineta", 300)[0] == "pentru piese"


@pytest.mark.parametrize("text,warns", [("Posibilitate de achizitionare in rate prin TBI", False), ("Se vinde si in rate, cu buletinul", False), ("Mai sunt 14 rate de platit la operator", True), ("Are rate ramase 10 luni", True),
                                        ("Buna pentru trasee de munte sau teren accidentat", False), ("Masina a fost accidentata in fata", True), ("Ne gasiti pe strada Spartacus 1", False), ("Un colt spart", True)])
def test_shop_ads_and_place_names_are_not_problems(text, warns):
    assert bool(A.soft(text)) is warns


@pytest.mark.parametrize("text,warns", [("Menționez că mașina prezintă un sunet la pornire", True), ("Se aude un zgomot la rulare", True), ("Are un zgomot la motor când e rece", True), ("Face un zgomot ciudat", True), ("Trosnește la bracaj", True),
                                        ("Se aude un huruit din spate", True), ("Fără zgomote, motor silențios", False), ("Nu face zgomote ciudate", False), ("Nu se aude niciun zgomot la rulare", False), ("Nu mai face zgomot la pornire", False),
                                        ("Nu scârțâie", False), ("Sistem de sunet Harman Kardon", False), ("Toba are un sunet superb", False), ("Sunet premium cu 12 difuzoare", False), ("Pornește la sfert, fără sunete ciudate", False)])
def test_noises_are_read(text, warns):
    """O mașină cu „un sunet la pornire” a plecat fără avertisment (1.01.2027)."""
    assert bool(A.soft(text)) is warns
