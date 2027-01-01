# Radar Deals 3.0 – auditul codului

1 ianuarie 2027, pe versiunea `1f9bc89`. Am citit codul, am rulat testele și am măsurat pe baza reală. Documentele au fost doar punctul de plecare.

## Pe scurt

- **Baza e bună.** Motorul de identificare, prețul, clasele, costul la import, banii, copiile de siguranță și cele 21 de fluxuri există și merg. Nu e nevoie de rescriere.
- **Am găsit 11 greșeli care nu erau în niciun document.** Cea mai importantă: drumul până la vânzător era socotit 50 de lei la 22% din mașini și 43% din motociclete, pentru că localitatea nu era cunoscută. De la Lugoj, drumul real costă ~560 de lei.
- **Lipsesc patru lucruri mari** din ce ai cerut: predicția de revânzare, laboratorul de strategii, optimizatorul de capital și descoperirea automată de surse.
- **Cel mai bun loc pentru mai multe oferte reale** nu e o sursă nouă, ci titlurile pe care botul nu le citește: ~4.900 de anunțuri în 13 zile au marcă și model, dar rămân nerecunoscute.

## 1. Documentația față de cod

| Ce scrie | Ce e de fapt |
|---|---|
| 1.313 teste, din care 539 inițiale | **1.307**, din care 533 inițiale. Numărasem de două ori testele de securitate. Niciun test nu lipsește: toate cele 324 de funcții de test inițiale sunt acolo |
| 56.715 anunțuri, 382 de oferte | Corect, dar e o recalculare pe 12 zile din decembrie, nu alerte trimise |
| 88% precizie pe 26 de oferte | Corect, dar pe zile folosite și la reparații. În funcționare: 9 din 9 alerte sigure cu produs și preț corecte, la una lipsea drumul |
| Câștigul are toate costurile incluse | Fals la localitățile necunoscute și când vânzătorul nu trimite prin curier (16% din ofertele reale active) |
| Licitațiile UE sunt active | Da, dar o singură pagină necitită oprea toată verificarea lor |
| Cost AI sub 1 $ pe lună | Corect: 0,0002 $ pe anunț |
| Viteza de vânzare se măsoară | Da, din 1 ianuarie: 504 verificări. Un anunț dispărut nu dovedește o vânzare |

## 2. Ce există și ce lipsește, pe fazele 3.0

| Faza | Există | Lipsește |
|---|---|---|
| 2. Product Intelligence | marcă, model, variantă, generație, capacitate, stare, defecte, accesorii, contradicții, amprentă, catalog pe zile | nume lipite („iPhone15Plus”), familii necunoscute (Garmin Fenix 7X, Sony Xperia, Osmo Nano), garanția, legătura cu codurile EAN din magazine |
| 3. Market Price | median, tranzacționare, revânzare, prag de pierdere, maxim de cumpărare, încredere | minim observat, medie, lichidare rapidă, istoricul dinainte de 1 ianuarie (deci tendința nu se vede încă), regiunea |
| 4. Resale Predictor | timpul până dispar jumătate din anunțuri | totul în rest: probabilități, trei scenarii, concurență, depreciere |
| 5. Marketplace Discovery | 122 de surse cercetate de mână, un cititor universal de magazine | un modul care caută și verifică singur, apoi propune |
| 6. Arbitraj | UE → România cu toate costurile, diferențe între zone | România → UE, costul timpului și al depozitării, drumul între orașe |
| 7. Opportunity Hunter | 7 feluri de oportunități, cu dovezi | concurența, dificultatea, piața de cumpărare și cea de vânzare, recomandarea clară |
| 8. Strategy Lab | o simulare de capital pe alertele trecute | ipoteze, backtest fără privit în viitor, Paper Mode |
| 9. Capital Optimizer | capital, stoc, rotație, simulare | compararea ofertelor între ele, portofoliu, concentrare, scenarii de pierdere |
| 10. Deal Verification | existența anunțului, preț, titlu schimbat, defecte, copii, avans, cont nou | distanța exactă, felul predării, cele cinci riscuri separate |
| 11. Profit Intelligence | brut, net, ROI, flux pe luni, estimat separat de realizat | pe categorie, sursă și țară; raportul lunar |
| 12. Telegram, Dashboard | 40 de comenzi, 12 secțiuni, 9 filtre | timpul de revânzare, distanța și riscurile în alertă; filtre de risc, lichiditate și capital |
| 13. Infrastructură | GitHub Actions gratuit, plan de server cu întoarcere | funcția de scanare are 221 de linii |

## 3. Greșeli găsite acum

| # | Gravitate | Ce e greșit | Dovada | Stare |
|---|---|---|---|---|
| 1 | **Mare** | Localitate necunoscută = drum de 50 lei | 8.362 din 38.747 mașini, 2.823 din 6.612 motociclete | Reparat: 8.700 de nume cu coordonate, plus harta din anunț |
| 2 | **Mare** | „Câmpulung Moldovenesc” citit drept Câmpulung Argeș: 50 km în loc de ~440 | test | Reparat |
| 3 | **Mare** | Predarea doar personală nu conta | 27 din 165 de oferte active; un Xbox „sigur” la Lugoj | Reparat: se scade drumul, iar dacă nu mai rămâne câștig devine întrebare pentru vânzător |
| 4 | Medie | Licitațiile UE cădeau la prima pagină necitită (un nume folosit de două ori) | analiză statică | Reparat; testul static prinde de acum felul ăsta de greșeală |
| 5 | Medie | Un răspuns AI prea lung se pierdea cu totul | 1 din 39 de citiri | Reparat: se păstrează problemele scrise întregi |
| 6 | Medie | Consolă cu cititorul de discuri stricat trimisă „de verificat” | alerta din 1 ianuarie, 15:44 | Reparat |
| 7 | Medie | Un lanț de magazine cu „Service” în nume era luat drept reparații, deci prețurile lui nu intrau la comparație | zeci de anunțuri | Faza 2 |
| 8 | Medie | Nume lipite sau titluri cu „Bat. 83%” rămân nerecunoscute | „iPhone12Pro_128”, „iPhone 12 / 128 GB / Bat. 85%” | Faza 2 |
| 9 | Mică | O cheie de dicționar scrisă de două ori: două greșeli de scriere pentru „watch” nu erau corectate | analiză statică | Reparat |
| 10 | Mică | AI-ul a luat „vând motor Honda” drept piesă lipsă | 1 alertă | Reparat |
| 11 | Mică | Istoricul de preț pe zile începe la 1 ianuarie, deși anunțurile sunt din 19 decembrie | 762 de rânduri | Faza 3: îl refac din anunțurile păstrate |

## 4. Sănătatea codului

- 13.281 de linii, 57 de module. `scanner.py` are 4.926 de linii și funcția cea mai complicată (`scan_once`, complexitate 139).
- Testele acoperă 89% din cod: 88–100% în module, 79% în `scanner.py`.
- Analiza statică e curată după reparații.

## 5. Datele

- 70.668 de anunțuri OLX, 39.701 de mașini, 6.705 motociclete, 57.194 de produse din magazine, 140.632 de prețuri notate.
- Memoria criptată are 52 MB. GitHub refuză peste 100 MB; botul taie singur de la 70 MB.
- Zero cumpărări și zero vânzări notate. Până le notezi, botul nu poate compara câștigul estimat cu cel real.

## 6. Ce nu se poate, oricât cod aș scrie

- **Prețurile de vânzare efective** nu sunt publice pe nicio platformă pe care o putem citi legal. Estimăm din prețurile cerute și scriem asta.
- **Dispariția unui anunț nu e vânzare.** O folosesc doar ca semn de cerere, cu o limită de jos pentru anunțurile retrase fără vânzare.
- **Numărul de cumpărători** nu e public. Arăt în schimb câte anunțuri la fel concurează și câte apar pe zi.
- **Sezonul** cere un an de date. Avem două săptămâni.
