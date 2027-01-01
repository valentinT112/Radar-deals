# Motorul de preț

## Ce se compară

1. `radar/identify.py` scoate din titlu și descriere marca, codurile, varianta, memoria, mărimea, generația, starea și ce lipsește.
2. `radar/catalog.py` ține un index în memorie (marcă + cod) cu toate anunțurile din ultimele 45 de zile, plus căutarea dedicată a modelului.
3. `identify.match` păstrează doar produsele **identice**. Nimic nu se compară dacă se contrazice un detaliu (Pro cu simplu, corp cu kit, lemn cu electric).
   - **Singura excepție: memoria telefoanelor și tabletelor**, doar când sunt sub 5 anunțuri cu aceeași memorie. Prețul celorlalte se aduce la memoria anunțului: +7% la o dublare, −10% la o înjumătățire. Pe 180 de produse verificate, prețul obținut așa diferă cu 6,9% de cel real. Alerta scrie câte sunt aduse și cât cereau.
4. Nou cu nou, resigilat cu resigilat, folosit cu folosit. Dacă sunt sub 4 în aceeași stare, se coboară doar spre stări mai slabe.
5. Un vânzător contează o singură dată pentru același produs: trei culori ale aceluiași magazin nu sunt trei dovezi.
6. Dacă titlul nu spune capacitatea, prețul se ia de la **cea mai ieftină** variantă întâlnită clar în cel puțin 5 anunțuri, iar alerta spune asta.
   La o bicicletă fără an se compară cu jumătatea mai ieftină: poate fi din 2012 sau din 2025.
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

1. Se compară doar aceeași versiune: model, combustibil, putere ±12%, motor ±10%, cutie, tracțiune, versiune sportivă, volan. Cel mult doi ani mai vechi, niciuna mai nouă.
2. Prețul fiecăreia se aduce la anul și kilometrii mașinii judecate: 6–10% pe an și 9–23% la 100.000 km, după vârstă. Coeficienții sunt măsurați pe 34.583 de mașini (`SLOPES`). Alerta arată și prețul cerut, și cel adus.
3. Intră cele mai apropiate 20. Sub 4, mașina așteaptă până apar destule.
4. **A doua verificare**, chiar înainte de trimitere (`car_second_look`): se citește fișa și se caută pe Autovit mașini cu aceeași cutie, aceeași caroserie și rulaj apropiat. Dacă față de ele nu mai e ieftină, alerta nu pleacă. Sub 5 rămâne „de verificat”.
5. Dacă Autovit îi trece prețul „în medie” sau „peste medie”, nu poate fi ofertă sigură.
6. „230 km” la o mașină din 2021 înseamnă 230.000. Un preț scris „+ TVA” se socotește cu TVA.
   Dacă titlul spune altă mașină decât câmpurile („VW Arteon” trecut la Audi A6), nu se compară cu nimic.
7. **Generația** (`radar/generation.py`). În unii ani s-au vândut două generații: un Audi Q5 din 2017 poate fi 8R sau FY. Lista vine din filtrele Autovit (320 de modele) și se recitește la 20 de zile.
   - Dacă fișa, titlul sau descrierea spune generația, mașina se compară doar cu a ei.
   - Dacă nu, se compară întâi cu cea veche. E sub piață și așa? Poate fi ofertă sigură. Altfel rămâne „de verificat”, cu nota că trebuie întrebat ce generație e.

## Motociclete, scutere, ATV-uri (`radar/moto.py`)

1. Același model, motor ±8%, putere ±15%; numărul modelului trebuie să fie același (R 1200 RT nu e R 1250 RT). O dotare care ridică prețul (Max, Adventure, Touring) se compară doar cu una care o are.
2. De la cinci ani mai vechi la doi mai noi, cu prețul adus la același an și rulaj: 3,6–5,6% pe an, 24–100% la 100.000 km, după fel. Intră cele mai apropiate 15.
3. Sigură e doar dacă sunt scriși kilometrii și cel puțin trei dintre cele comparate sunt la fel de vechi sau mai vechi.
4. Înainte de trimitere se judecă încă o dată, cu prețul de pe pagină și cu ce recunoaște vânzătorul („curge o furcă”, „ITP expirat”).

## „Sub piață” (mașini și motociclete)

Cu cel puțin 20% sub piață, dar cu marjă mică sau nesigură. Nu pleacă dacă, după costuri, ieși pe pierdere.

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
