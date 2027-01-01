# Radar Deals 3.0 – foaia de parcurs

1 ianuarie 2027. Pornește de la `RADAR_DEALS_3.0_AUDIT.md`. Fiecare fază se închide cu teste și o măsurătoare. Ce nu e măsurat rămâne scris „ipoteză”.

**Stadiu:** toate cele 13 faze au prima versiune în cod. Ce a ieșit la fiecare, cu cifre, e în [raport](RADAR_DEALS_3.0_REPORT.md). De aici înainte contează dovezile: zilele 15–90 de mai jos.

## Cum lucrez

- **Nu rescriu.** Fiecare fază completează un modul existent; un modul nou apare doar unde nu era nimic (drumul, predicția de revânzare, descoperirea de surse, laboratorul).
- **Regulile de bani rămân cum sunt:** minimum 100 lei câștig, ROI 25% (sau 15% cu câștig de cel puțin 250 lei și 8 produse identice). Nimic din 3.0 nu le schimbă singur.
- **Întoarcere:** fiecare pas e un commit separat pe `main`; întoarcerea înseamnă `git revert` și repornirea botului. Memoria are copie de dinainte (`data-pre-2.0`, `data-inainte-de-2.0b`) și copii săptămânale.
- **Întreb înainte** de costuri noi, servicii plătite, ștergeri, schimbări ireversibile, reguli de bani și orice trimite ceva în numele tău.

## Fazele

| Faza | Ce se adaugă | Cum știu că e bună |
|---|---|---|
| 1. Audit și stabilizare | auditul codului real, greșelile găsite | testele trec, botul pornit fără erori |
| 2. Product Intelligence | nume lipite, familii noi, coduri EAN, goluri numite („nu se știe dacă are cititor de discuri”) | set nou de titluri, etichetat înainte de măsurare; zero perechi greșite |
| 3. Market Price | șapte prețuri separate, istoricul refăcut, tendința doar când nu e zgomot | calcul verificat de mână; tendințele fără schimbare reală nu se mai arată |
| 4. Resale Predictor | șansa și timpul de revânzare, concurența, trei scenarii cu câștig net | pe anunțuri nefolosite la reglare, mai bun decât media simplă |
| 5. Marketplace Discovery | un modul care caută surse, le verifică accesul și le propune | surse noi verificate prin citire reală |
| 6. Arbitraj | România → UE, oraș → oraș, costul timpului și al depozitării | niciun rând fără toate costurile |
| 7. Opportunity Hunter | concurență, dificultate, piața de cumpărare și cea de vânzare, recomandare | fiecare rând are dovada și sursa |
| 8. Strategy Lab | ipoteze testate pe istoric, apoi pe hârtie | fără date din viitor; test care pică dacă apar |
| 9. Capital Optimizer | care ofertă folosește mai bine banii tăi, portofoliu, pierderi posibile | exemplul tău cu A și B, calculat și explicat |
| 10. Deal Verification | cinci riscuri separate: produs, vânzător, tranzacție, logistică, piață | fiecare risc are motivul scris |
| 11. Profit Intelligence | câștig pe categorie, sursă și țară, raport lunar | estimat și realizat nu se amestecă niciodată |
| 12. Telegram și dashboard | timp, distanță și riscuri în alertă; secțiuni și filtre noi | alerta rămâne scurtă; pagina merge pe telefon |
| 13. Performanță și costuri | funcția de scanare împărțită, costuri, plan de mutare cu întoarcere | durata unei scanări, memoria, 0 lei pe lună în plus |

## 90 de zile

**Zilele 1–14 (până pe 14 ianuarie): pornirea.** Fazele 1–13 publicate pe rând. Botul strânge singur: viteza de vânzare (~800 de verificări pe zi), prețul pe zile, strategiile pe hârtie.

**Zilele 15–30 (până pe 31 ianuarie): primele dovezi.**
- Prima măsurătoare a predicției pe anunțuri noi, nu pe cele din reglaj.
- Strategiile pe hârtie au două săptămâni: cele care pierd se opresc, restul continuă.
- Ai nevoie de minimum 10 cumpărări sau vânzări notate (`/cumparat`, `/vandut`) ca să compar câștigul estimat cu cel real. Fără ele, punctul ăsta nu se poate face.

**Zilele 31–60 (februarie): mai multe surse bune.**
- Sursele propuse de modulul de descoperire, câte una, după ce le aprobi.
- Magazinele care cer acord scris: îți dau textul, îl trimiți tu.
- Decizia despre server, pe cifre: doar dacă GitHub devine prea lent sau pierde scanări.

**Zilele 61–90 (martie): spre produs.**
- Precizia ofertelor sigure pe cel puțin 100 de cazuri (ținta: 90%). Sub atât, nu declar ținta atinsă.
- Sezonul: prima comparație iarnă–primăvară la biciclete, motociclete și ATV-uri.
- Abia apoi are sens întrebarea „îl vindem și altora”: atunci trebuie conturi separate, termenii platformelor pentru uz comercial și un jurist.

## Ce depinde de tine

| Ce | De ce |
|---|---|
| 👍 / 👎 la alerte | singurul fel în care botul află unde greșește |
| `/cumparat` și `/vandut` | fără ele, câștigul rămâne doar estimat |
| Conturi la magazine noi din 2Performant | deschid fluxuri autorizate |
| Server (dacă va fi cazul) | ~4–5 € pe lună, doar cu acordul tău |
