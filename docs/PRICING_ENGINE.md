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
   Aparatul foto la care **nu scrie de obiectiv** se compară doar cu cele fără obiectiv: costă la fel cu „body” (raport 0,99), iar cele cu obiectiv se cer de 1,26 ori mai scump (19 modele).
   Cele cu obiectiv se compară doar cu aceleași obiective: R7 cu 18-150 nu e R7 cu trei obiective. „Sony A6500 și Sigma 30mm” e un aparat cu obiectiv, nu un obiectiv. Ceasul sau tableta la care nu scrie de SIM se compară cu cele fără SIM (raport 1,00 pe 19 produse; cu SIM 1,14).
7. Un telefon folosit „cu garanție” vine de obicei de la un amanet sau un magazin și se cere cu ~10% mai scump (1.658 de anunțuri, 292 de modele; +7% și +10% pe două jumătăți separate de modele). Tu vinzi fără garanție, deci prețul lui se aduce la unul fără (÷1,09). Corectura doar coboară.
   La alte categorii diferența e sub 4% și nu o atingem. Cutia (+1,5%) și factura (+2,6%) contează prea puțin.
   Efectul, pe 1.765 de telefoane ieftine din memorie: 125 de oferte în loc de 139; cele 14 pierdute erau la limită.
8. Copiile (`radar/fakes.py`): AirPods, Dyson Airwrap, ceasuri și altele au prețuri separate pentru original și copie. „Probabil copie” nu se trimite.

## Cele șapte prețuri

| Preț | De unde vine | Tip |
|---|---|---|
| Minim observat | cel mai mic preț cerut, fără valorile aberante (regula IQR, 1,5×) | citit |
| Median („de obicei”) | mediana anunțurilor identice active | citit |
| Mediu | media aceluiași grup | citit |
| La cât se vinde | anunțuri identice dispărute (ultimul preț cerut −5%), altfel mediana −10% | estimare |
| Revânzare prudentă | media dintre p25 și mediană, −10%; niciodată peste prețul de nou din magazin | estimare |
| Lichidare rapidă | 80% din mediană, −5% negociere. Sub 80%, un preț și mai mic aproape că nu mai grăbește vânzarea (măsurat) | estimare |
| Maxim de cumpărare | respectă și ROI-ul minim, și profitul minim | calcul |

Pe lângă ele: pragul sub care pierzi. Comanda `/pret iphone 13 128gb` le arată pe toate, cu viteza de vânzare și tendința.

Un anunț dispărut înseamnă **„vândut sau retras”**, nu o tranzacție confirmată. Nicio sursă legală nu ne dă vânzări încheiate.

## Predicția de revânzare (`radar/resale.py`)

Modelul: `H(t) = 0,0584 · categoria · prețul · t^0,58`, iar șansa ca un anunț să fi dispărut până în ziua t e `1 − e^(−H)`.

**De unde vine.** 1.554 de anunțuri obișnuite, verificate dacă mai sunt active, la 1 ianuarie 2027. Reglat pe 504, verificat pe celelalte 1.050, pe care nu le văzuse:

| Prezis | 10% | 19% | 29% | 42% | 59% | 81% |
|---|---|---|---|---|---|---|
| Real | 10% | 15% | 19% | 37% | 53% | 76% |

**Ce am aflat:**
- **Prețul hotărăște aproape tot.** Cu 5% sub prețul obișnuit, un anunț dispare de ~2,6 ori mai repede decât cu 5% peste. Mai jos de 80% nu mai câștigi aproape nimic în viteză.
- Consolele merg cel mai repede, apoi telefoanele și laptopurile. Bicicletele, de trei ori mai încet decât telefoanele.
- Produsele din aceeași categorie diferă puțin între ele (±15%). De aceea 8 verificări la un produs nu mai schimbă aproape nimic; înainte, botul le credea prea mult.
- **Vehiculele stau luni.** Din 407, doar 16% dispăruseră după ~8 zile, și cele ieftine, și cele scumpe. Jumătate sunt încă la vânzare după ~2–3 luni. Ce stă în spatele dispariției nu putem spune, deci la ele nu scriem o șansă.

**Șansa e mereu un interval.** Sus: toate cele dispărute s-au vândut. Jos: scădem ritmul în care dispar și anunțurile cu 5–50% peste piață, care de obicei se retrag.

**Trei scenarii**, cu aceleași costuri ca în alertă:

| Scenariu | Prețul | Rezerva de risc |
|---|---|---|
| bun | sfertul de sus al prețurilor cerute, −10% | fără |
| normal | revânzarea prudentă: chiar câștigul din alertă | 5% |
| rău | lichidare rapidă; dacă piața scade, mai puțin | 10% |

Zilnic se reface ritmul fiecărei categorii din verificările ultimelor 45 de zile, iar `calibration` compară ce a prezis cu ce s-a întâmplat.

## Mașini (`radar/vehicle.py`)

1. Se compară doar aceeași versiune: model, combustibil, putere ±12%, motor ±10%, cutie, tracțiune, versiune sportivă, volan. Cel mult doi ani mai vechi, niciuna mai nouă.
2. Prețul fiecăreia se aduce la anul și kilometrii mașinii judecate: 6–10% pe an și 9–23% la 100.000 km, după vârstă. Coeficienții sunt măsurați pe 34.583 de mașini (`SLOPES`). Alerta arată și prețul cerut, și cel adus.
3. Intră cele mai apropiate 20. Sub 4, mașina așteaptă până apar destule.
   Aceeași mașină pusă și pe OLX, și pe Autovit (același an și rulaj, preț la cel mult 3%) nu e comparabilă cu ea însăși și nu se numără de două ori.
   **Duba și microbuzul poartă același nume** (Vito, Transporter, Trafic, Caddy, Dokker…), dar un Tourer se cere cu 30–50% mai mult. Tipul se ia din titlu și din descriere („8+1”, „mixt”, „3 locuri”).
   Microbuzul nu se compară cu dube; duba, doar cu dube și cu jumătatea mai ieftină a celor la care nu scrie. Când nu scrie la ea, se compară cu jumătatea mai ieftină din toate și rămâne „de verificat”: „întreabă câte locuri are”.
4. **A doua verificare**, chiar înainte de trimitere (`car_second_look`): se citește fișa și se caută pe Autovit mașini cu aceeași cutie, aceeași caroserie și rulaj apropiat. Dacă față de ele nu mai e ieftină, alerta nu pleacă. Sub 5 rămâne „de verificat”.
   Dacă descrierea spune alt motor decât fișa („2.5 TDI” la 1.968 cmc), nu pleacă deloc.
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

La fiecare scanare se verifică 12 anunțuri, din care trei sferturi la preț normal și un sfert mai scumpe (până la dublu), plus câteva vehicule.
Cele scumpe arată cât de des se retrage un anunț fără să se vândă. Sub 25 de verificări pe categorie nu afișăm nimic.

## Istoric

`product_prices` notează zilnic p25, mediana și p75 pentru fiecare produs cu cel puțin 3 anunțuri. Tendința apare după 4 zile notate și cel puțin 7 zile distanță, și doar dacă mișcarea e mai mare decât împrăștierea prețurilor: la 7 anunțuri, mediana sare ușor cu 30% fără ca piața să se fi mișcat. Pe datele reale, din 85 de „mișcări” au rămas 11. Laptopurile nu au tendință: prețul lor ține de configurație.
Istoricul dintre 24 și 31 decembrie a fost refăcut din anunțurile păstrate.
LLM-ul nu stabilește niciodată prețuri.
