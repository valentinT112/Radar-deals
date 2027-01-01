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

## Mașini (`radar/vehicle.py`)

1. Se compară doar aceeași versiune: model, combustibil, putere ±12%, motor ±10%, cutie, tracțiune, versiune sportivă, volan. Cel mult doi ani mai vechi, niciuna mai nouă (poate fi altă generație).
2. Prețul fiecăreia se aduce la anul și kilometrii mașinii judecate: 6–10% pe an și 9–23% la 100.000 km, după vârstă. Coeficienții sunt măsurați pe 34.583 de mașini (`SLOPES`). Alerta arată și prețul cerut, și cel adus.
3. Intră cele mai apropiate 20. Sub 4, mașina așteaptă până apar destule.
4. **A doua verificare**, chiar înainte de trimitere (`car_second_look`): se citește fișa și se caută pe Autovit mașini cu aceeași cutie, aceeași caroserie și rulaj apropiat. Dacă față de ele nu mai e ieftină, alerta nu pleacă. Sub 5 rămâne „de verificat”.
5. Dacă Autovit îi trece prețul „în medie” sau „peste medie”, nu poate fi ofertă sigură.
6. „230 km” la o mașină din 2021 înseamnă 230.000. Un preț scris „+ TVA” se socotește cu TVA.

Motocicletele și ATV-urile au comparația lor (`radar/moto.py`).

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
