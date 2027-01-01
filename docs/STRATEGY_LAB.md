# Laboratorul de strategii (`radar/lab.py`)

Încearcă reguli noi de cumpărare pe anunțuri reale, fără bani și fără alerte. `/laborator` arată rezultatele.

## Cum e corect

- **Hotărârea nu vede viitorul.** Regula primește doar prețul anunțului din ziua lui și prețul pieței din zilele **dinainte**. Un test schimbă toate prețurile de după și verifică că hotărârea rămâne aceeași.
- **Rezultatul vine din altă parte:** prețul cerut pe piață după o săptămână, minus 10% și costuri. Fără un preț nou, încercarea rămâne fără rezultat, nu „câștigată”.
- **Un anunț dispărut nu e o vânzare.** Nu intră în socoteală.
- Zilele dinainte de pornire sunt „istoric”; cele de după, „pe hârtie”. Viteza categoriilor e cea măsurată acum, și pentru istoric.
- Sub 30 de încercări cu rezultat nu tragem nicio concluzie.

## Strategiile

| Strategie | Ipoteza |
|---|---|
| Regulile de azi | câștig de cel puțin 100 lei și randament de 25%. Termenul de comparație |
| Sub 60% din piață | diferența mare acoperă surprizele |
| Produse rapide, marjă mică | la ce se vinde în câteva zile ajunge 12%, pentru că banii se învârt |
| Randament mare | peste 50%, chiar la câștig mic în lei |
| Produse scumpe | peste 2.500 lei, 12% înseamnă sute de lei |
| Anunțuri care au scăzut prețul | cine a tăiat 10% se grăbește. Încercarea începe în ziua scăderii |
| Piață foarte clară | cu 20 de anunțuri la fel ajunge 18% |
| Noi și resigilate | un produs nou se vinde mai ușor |

## Primul rezultat, pe istoric (24–31 decembrie, preț citit după 3 zile)

| Strategie | Cu rezultat | Pe plus | Câștig la mijloc | Banii lucrează, față de azi |
|---|---|---|---|---|
| Randament mare | 44 | 100% | 616 lei | ×1,9 |
| Produse rapide, marjă mică | 57 | 93% | 198 lei | ×1,5 |
| Sub 60% din piață | 101 | 91% | 248 lei | ×1,1 |
| Piață foarte clară | 59 | 100% | 468 lei | ×1,0 |
| Regulile de azi | 93 | 94% | 377 lei | 1 |
| Noi și resigilate | 34 | 97% | 302 lei | ×0,5 |

Arată care regulă merită urmărită, nu cât ai câștiga: pe hârtie prinzi fiecare anunț, iar titlurile singure lasă să treacă și anunțuri care pică la citire.
Opt zile din preajma Crăciunului nu sunt o dovadă. Verdictul vine din rezultatele pe hârtie, după ~1 februarie.

Nicio strategie nu intră singură în alerte. O regulă nouă de bani cere acordul tău.

## Ce ai cerut și nu se poate încerca încă

| Strategia | Ce lipsește |
|---|---|
| Produse defecte cu reparații rentabile | prețul pieselor și al manoperei. Nicio sursă legală nu le dă pe modele. Până atunci, `/oportunitati` spune doar cât rămâne pentru reparație |
| Loturi împărțite în bucăți | liste de loturi cu conținut. Platformele mari (Merkandi) refuză citirea automată; pentru un lot găsit de tine există `/palet` |
| Arbitraj între țări | încercat separat: 840 de oferte europene, niciuna nu acoperă costurile |
| Arbitraj între orașe | măsurat: prețurile diferă cu 0–3%, mai puțin decât transportul |
| Produse sezoniere | un an de prețuri. Le strângem din 24 decembrie |
| Lichidări și licitații | prețul la care se adjudecă; sursele publică doar prețul de pornire |
