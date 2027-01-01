# Radar Deals 3.0 – ce s-a făcut și ce s-a măsurat

1 ianuarie 2027. Pornește de la [auditul](RADAR_DEALS_3.0_AUDIT.md) și [foaia de parcurs](RADAR_DEALS_3.0_ROADMAP.md).

## Pe scurt

- **Botul spune acum și cât de ușor revinzi, nu doar cât de ieftin e.** Predicția a fost verificată pe 1.050 de anunțuri pe care nu le văzuse: când zice 42%, dispar 37%; când zice 81%, dispar 76%.
- **Prețul la care vinzi hotărăște viteza.** Cu 5% sub prețul obișnuit, un anunț pleacă de ~2,6 ori mai repede decât cu 5% peste. Vehiculele stau luni, la orice preț.
- **Fiecare ofertă are trei scenarii și cinci riscuri**, cu motivul scris lângă fiecare.
- **Recunoașterea a crescut pe titluri nevăzute:** precizie 87,8% (era 80,6% la 2.0), recall 89,7% (era 75,1%). Ținta de 90% la precizie nu e atinsă.
- **Ofertele alese dispar de trei ori mai des decât anunțurile obișnuite:** 75% în 3–7 zile, față de 23%. Nu dovedește că s-au vândut, dar arată că nu le vede bine doar botul.
- **Am găsit de ce se pierdeau oferte:** un anunț se judeca o singură dată, la prima vedere, când în memorie erau prea puține la fel. În memoria de azi erau 27 de vehicule și cel puțin 12 produse încă active și bune, netrimise niciodată. Acum se compară din nou, vehiculele la opt ore, produsele o dată pe zi.
- **Ce nu a ieșit:** magazinele second-hand găsite automat nu au prețuri bune de revânzare, arbitrajul cu Europa tot nu dă profit, iar între orașele din țară prețurile diferă cu 0–3%, mai puțin decât transportul. Scriu asta ca să nu le mai căutăm degeaba.

## Fazele

| Faza | Ce e nou | Rezultat măsurat |
|---|---|---|
| 1. Audit | 11 greșeli găsite în cod, toate reparate | drumul era greșit la 22% din mașini și 43% din motociclete |
| 2. Product Intelligence | nume lipite, coduri de bare, familii noi, trei runde de greșeli reale | 87,8% / 89,7% pe 218 titluri nevăzute; zero perechi greșite din 48 |
| 3. Market Price | șapte prețuri, istoricul refăcut, tendințe doar peste zgomot, garanția scoasă din preț la telefoane (+10% la cele de la amanet) | din 85 de „mișcări” de preț au rămas 2 reale |
| 4. Resale Predictor | șansă, zile, concurență, trei scenarii cu câștig net | vezi mai sus; calibrarea se reface zilnic pe verificări noi |
| 5. Marketplace Discovery | caută singur surse, citește termenii în 8 limbi, compară prețurile cu OLX, propune | 97 de site-uri verificate: 16 se pot citi, 0 cu câștig acum |
| 6. Arbitraj | România → UE, costul timpului, diferențe între orașe cu linkuri | 840 de oferte europene, 0 profitabile în ambele sensuri |
| 7. Opportunity Hunter | piață de cumpărare și de vânzare, concurență, dificultate; reparații rentabile | 4 modele de telefon cu loc de reparație; nicio diferență între orașe cu destule dovezi |
| 8. Strategy Lab | 8 strategii pe istoric și pe hârtie, fără date din viitor | „produse rapide, marjă mică” pune banii la treabă de 1,5 ori mai bine pe istoric; verdictul, după rezultatele pe hârtie |
| 9. Capital Optimizer | `/alege` compară ofertele după cât lucrează banii | exemplul tău: A folosește banii de 8 ori mai bine decât B; cu 5.000 lei încap amândouă |
| 10. Deal Verification | cinci riscuri, descriere schimbată, distanță, felul predării | – |
| 11. Profit Intelligence | `/bilant` pe categorii, surse și țări, raport lunar, estimat față de real | așteaptă prima ta cumpărare notată |
| 12. Telegram și tablou | alertă cu timp, scenarii și riscuri; 14 secțiuni, 11 filtre | pagina verificată pe telefon și calculator, fără erori |
| 13. Performanță și costuri | funcția de scanare: 221 → 122 de linii; costuri măsurate | sub 1 $ pe lună |

## Greșeli vechi găsite pe drum

Nu erau în niciun document. Toate au teste.

- **Mașinile active de pe Autovit ieșeau „nu știm”** la verificarea de după alertă. Deci nici nu aflam dacă s-au vândut.
- **Mașinile salvate cu ⭐ de pe Autovit** nu aveau prețul urmărit.
- **`/magazine idei`** chema o funcție care nu exista și răspundea mereu „nu am putut citi”. Un test nou prinde orice astfel de greșeală.
- **Prețurile afișate se tăiau** în loc să se rotunjească.
- **Viteza unui produs** era socotită din 8 verificări, deși produsele din aceeași categorie diferă doar cu ±15%: era mai mult zgomot.
- **`/simulare` promitea câștiguri de două ori mai mari decât banii puși**, fiindcă folosea și alertele din decembrie, cu prețuri greșite. Acum folosește doar ofertele judecate cu regulile de azi.
- **Mesajele lungi își pierdeau sfârșitul**, fără niciun semn.
- **Un anunț reluat din memorie scăpa de verificarea contului.** Un telefon la jumătate de preț, vândut de pe un cont făcut acum zece zile, ieșea „sigur”. Acum contul se citește de pe pagina anunțului.
- **O mașină pusă și pe OLX, și pe Autovit se compara cu ea însăși** (5% din mașinile judecate), iar **un aparat foto fără obiectiv se compara cu seturi de trei obiective** (10 din 12 „oferte” la aparate foto erau false).
- **Dubele se comparau cu microbuze** (un Vito cu un Vito Tourer), iar la anunțurile în euro **cursul trecea drept ieftinire**, deci un anunț vechi de patru luni părea proaspăt.
- **Prețul adevărat scris în titlu** („17.500 euro”, pus cu 7.000) și **banii ceruți înainte** în alte cuvinte decât cele știute treceau neobservate. La fel, telefoanele la jumătate de preț de pe conturi făcute în aceeași săptămână: 6 din ultimele 248 de oferte trimise.
- **Două teste cădeau în anumite zile** (duminica sau după o săptămână). Le-am rulat pe patru date viitoare; acum trec oricând.

## Livrabilele cerute

| # | Livrabil | Unde |
|---|---|---|
| 1 | Raport de audit | `RADAR_DEALS_3.0_AUDIT.md` |
| 2 | Arhitectura actualizată | `docs/ARCHITECTURE.md`, `docs/DATABASE.md` |
| 3 | Module noi | `geo`, `resale`, `lab`, `discover`; restul sunt completate, nu dublate |
| 4 | Surse noi verificate | `docs/MARKETPLACE_DISCOVERY.md`, `/surse_noi` |
| 5 | Rezultate benchmark | `docs/TEST_REPORT.md` |
| 6 | Teste automate | `tests/`, numărate de `tools/count_tests.py` |
| 7 | Documentație | `docs/` |
| 8 | Costuri | `docs/COSTS.md` |
| 9 | Instrucțiuni de deploy | `docs/DEPLOYMENT.md`, `deploy/README.md` |
| 10 | Roadmap pe 90 de zile | `RADAR_DEALS_3.0_ROADMAP.md` |

## Ce nu e dovedit încă

- **90% precizie la ofertele sigure.** Avem 23 din 26 pe cazuri de lucru și 9 din 9 în funcționare. Prea puțin pentru o concluzie.
- **Câștigul real.** Zero cumpărări notate. Până atunci, tot ce scrie „câștig” e estimat din prețuri cerute.
- **Strategiile.** Opt zile de istoric în preajma Crăciunului nu sunt o dovadă.
- **Sezonul.** Cere un an de date.

## Întoarcerea la versiunea dinainte

Fiecare pas e un commit separat. `git revert <commit>`, apoi Actions → „Radar Deal-uri” → Run workflow. Tabelele noi din bază nu o încurcă pe versiunea veche.
