# Motorul de preț

## Ce se compară

1. `radar/identify.py` scoate din titlu și descriere marca, codurile, varianta, memoria, mărimea, generația, starea și ce lipsește.
2. `radar/catalog.py` ține un index în memorie (marcă + cod) cu toate anunțurile din ultimele 45 de zile, plus căutarea dedicată a modelului.
3. `identify.match` păstrează doar produsele **identice**. Nimic nu se compară dacă se contrazice un detaliu (Pro cu simplu, 128 cu 256 GB, corp cu kit, lemn cu electric).
4. Nou cu nou, resigilat cu resigilat, folosit cu folosit. Dacă sunt sub 4 în aceeași stare, se coboară doar spre stări mai slabe.
5. Un vânzător contează o singură dată pentru același produs: trei culori ale aceluiași magazin nu sunt trei dovezi.
6. Dacă titlul nu spune capacitatea, prețul se ia de la **cea mai ieftină** variantă întâlnită clar în cel puțin 5 anunțuri, iar alerta spune asta.
7. Copiile (`radar/fakes.py`): AirPods, Dyson Airwrap, ceasuri și altele au prețuri separate pentru original și copie. „Probabil copie” nu se trimite.

## Cele cinci prețuri

| Preț | De unde vine | Tip |
|---|---|---|
| Cerut de obicei | mediana anunțurilor identice active | citit |
| La cât se vinde | anunțuri identice dispărute (ultimul preț cerut −5%), altfel mediana −10% | estimare |
| Revânzare prudentă | media dintre p25 și mediană, −10%; niciodată peste prețul de nou din magazin | estimare |
| Sub care pierzi | calculat din costuri | calcul |
| Maxim de cumpărare | respectă și ROI-ul minim, și profitul minim | calcul |

Un anunț dispărut înseamnă **„vândut sau retras”**, nu o tranzacție confirmată. Nicio sursă legală nu ne dă vânzări încheiate.

## Curățare și încredere

- Outlieri: regula IQR 1,5×, apoi 10% din capete dacă sunt peste 10 valori.
- Încredere (0–1) = (0,4 × număr/12 + 0,35 × (1 − dispersie/0,8) + 0,25 × potrivire medie) × 0,85 pentru prețuri cerute; × 0,8 când stările sunt amestecate.
- Fiecare analiză păstrează până la 10 dovezi (link, preț, potrivire).

## Viteza și cererea (`radar/survey.py`)

La fiecare scanare se verifică 12 anunțuri obișnuite, la preț normal. Din câte au dispărut și după cât timp iese „jumătate din anunțuri dispar în ~N zile”,
pe produs (minimum 8 verificări), apoi pe marcă sau categorie (minimum 25). Fără destule verificări nu afișăm nimic.

## Istoric

`product_prices` notează zilnic p25, mediana și p75 pentru fiecare produs cu cel puțin 3 anunțuri. Tendința apare după 4 zile notate și cel puțin 7 zile distanță.
LLM-ul nu stabilește niciodată prețuri.
