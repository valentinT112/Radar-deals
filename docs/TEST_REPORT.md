# Rezultatele testelor

Ultima actualizare: 1 ianuarie 2027. Cifrele sunt măsurate, nu estimate. Ce nu e dovedit încă e scris ca atare.

## Precizie, recall și alerte false, separat

| Ce s-a măsurat | Precizie | Recall | Greșite din ce a spus | Date noi? |
|---|---|---|---|---|
| Identificarea, prima măsurare (setul 8, 218 titluri, 3.0) | 87,8% | 89,7% | 12,2% | **da** |
| Identificarea, prima măsurare (setul 6, 299 de titluri, 2.0) | 80,6% | 75,1% | 19,4% | da |
| Identificarea, după reparații (120 de titluri ținute deoparte) | 93,3% (42 din 45) | 93,2% | 6,7% | da, dar puține |
| Predicția de revânzare (1.050 de anunțuri nefolosite la reglaj) | prezis 10·19·29·42·59·81%, real 10·15·19·37·53·76% | – | – | da |
| Potrivirea a două anunțuri (440 de perechi) | 100% (48 din 48) | 96% | 0% | nu, set de lucru |
| Oferte sigure, după citirea anunțului (26) | 88% (23 din 26) | nemăsurat aici | 12% | nu, set de lucru |
| Oferte sigure etichetate la audit (56, din care 27 bune) | 100% (17 din 17) | 63%; 78% cu cele „de verificat” | 0% | nu, set de lucru |

**Ținta de 90% la alertele sigure nu e dovedită.** Pe date complet noi au fost prea puține oferte A și B. Se măsoară pe alertele reale de după publicare.

## Teste automate

`python -m pytest -q tests`: **1682 trecute**. Cele 533 dinainte de versiunea 2.0 sunt toate aici; niciunul scos sau oprit.
Rulează la fiecare modificare, în `tests.yml`. Testele adăugate de la 2.0 încoace folosesc titluri inventate, nu anunțurile altor oameni.

Corectură: până la 3.0 scria aici 1313 și 539. Numărasem de două ori cele 6 teste de securitate. De acum numără `tools/count_tests.py`.

| Categorie | Teste |
|---|---|
| Identificare și potrivire | 397 |
| Regresie (greșeli găsite în anunțuri reale) | 386 |
| Integrare (de la anunț la mesaj) | 331 |
| Preț de piață | 191 |
| Contractul surselor | 175 |
| Profit, capital, import | 92 |
| Platforma web, extensia, registrul | 67 |
| Recuperare după erori | 20 |
| AI | 15 |
| Securitate | 6 |
| Viteză | 2 |

Benchmarkul cu titluri reale rulează separat, în `benchmark.yml`. Setul e criptat, iar jurnalul public arată doar procentele.

## Identificarea produsului, pe titluri reale

Fiecare set a fost etichetat de mână **înainte** de măsurare. După ce am văzut greșelile, setul devine set de lucru și nu mai dovedește nimic nou.

| Set, la prima măsurare | Titluri | Același produs: precizie / recall | Strict: precizie / recall |
|---|---|---|---|
| 3, motorul vechi | 315 | – | 37,9% / 23,9% |
| 4, motorul vechi | 254 | – | 45,5% / 28,7% |
| 3 | 315 | – | 80,2% / 53,9% |
| 4 | 254 | 91,3% / 58,7% | 70,7% / 52,4% |
| 5 | 294 | 80,9% / 71,7% | 59,1% / 56,6% |
| 6 | 299 | 80,6% / 75,1% | 59,7% / 60,1% |
| Ținute deoparte din setul 6, după reparații | 120 | 93,3% / 93,2% | 84,4% / 86,4% |
| 7, la începutul lui 3.0 | 300 | 86,1% / 89,1% | 75,6% / 78,9% |
| 8, după faza 2 | 218 | 87,8% / 89,7% | 74,5% / 76,8% |

- „Același produs”: un om ar spune că e produsul corect. „Strict”: fiecare detaliu din etichetă trebuie să apară.
- Seturile 5 și 6 sunt luate la întâmplare din toate categoriile, deci sunt mai grele: multe obiecte rare.
- Greșeli care puteau duce la comparația cu alt produs: 6 din 115 (setul 5) și 9 din 124 (setul 6). Restul erau detalii lipsă.
- **Setul 8 e măsurătoarea cinstită de acum:** titluri apărute după ce motorul fusese terminat, etichetate înainte de măsurare. Față de setul 6: +7 puncte la precizie, +15 la recall. Ținta de 90% la precizie nu e atinsă pe titluri nevăzute.
- Multe dintre „greșeli” nu strică o comparație: „cod vs5100” în loc de „concept vs5100” e tot un singur produs. Din 24, cinci puteau duce la alt produs; toate sunt reparate și au teste.
- Ca seturi de lucru, azi: precizie între 87,9% și 96,9%, recall între 74,1% și 98,3%.

### Nume la fel, produse diferite

Am căutat, în cele 43.958 de produse recunoscute din memorie, numele sub care prețurile erau prea împrăștiate. Așa au ieșit confuzii pe care seturile etichetate nu le prinseseră. Toate sunt reparate și au teste (`test_confuzii.py`).

| Ajungeau sub același nume | De ce conta |
|---|---|
| Redmi 13 și Xiaomi 13 | 600 și 1.500 lei |
| Honor 600 Smart și Honor 600 | 950 și 1.700 lei |
| Xiaomi 13T Pro și 13 Pro, Galaxy S25 Edge și S25, Motorola Edge 50 Fusion și Edge 50 | alt telefon |
| Bose QuietComfort Earbuds și căștile QuietComfort | 375 și 1.000 lei |
| DJI Mic Mini 2 și drona Mini 2 | microfon și dronă |
| Bosch GBH 18V-22 și 18V-34, Razer DeathAdder V2 și BlackShark V2 | alt model |
| Laptopuri întregi trecute la „memorie RAM” | 200 și 3.000 lei |

618 produse și-au schimbat numele (1,4%). Pe cele 12 zile, 10 oferte false nu ar mai fi plecat, iar 13 noi ar fi apărut, aproape toate „de verificat”.

## 12 zile de anunțuri reale (20–31 decembrie, 56.715 anunțuri OLX, fără mașini și moto)

| Pas | Anunțuri |
|---|---|
| Produs recunoscut | 34.759 (61%) |
| Cu cel puțin 5 anunțuri identice | 24.788 (44%) |
| Destul de ieftine cât să fie judecate | 4.986 |
| Clasa B (sigure, înainte de citirea paginii) | ~19 pe zi |
| Clasa C (de verificat) | ~13 pe zi |

Motorul vechi trimisese 363 din aceleași anunțuri (30 pe zi), cu ~77% bune.

**Sunt chiar chilipiruri?** Am deschis din nou paginile, la 0–12 zile după publicare:

| Grup | Dispărute |
|---|---|
| Clasa B | 166 din 222 (75%) |
| Randament 15–25%, câștig de cel puțin 250 lei (regulă pornită la 1 ianuarie) | 30 din 44 (68%) |
| Clasa C | 73 din 153 (48%) |
| Anunțuri la prețul pieței, cu aceeași vechime | 69 din 222 (31%) |

Un anunț dispărut înseamnă „vândut sau retras”, nu o vânzare dovedită. Diferența de 75% față de 31% arată însă că prețul era într-adevăr bun.

**Variante incompatibile:** am citit cele 229 de oferte B una câte una. Două erau comparate cu altă variantă (un PC cu altă placă video și un Garmin Instinct 2 Solar). Ambele sunt reparate, iar pe același set au rămas 0.

**Ce greșeli mai erau:** anunț de cumpărare, anunț deja vândut, „aproape nouă” comparată cu nou, ecran cu dungă, accesoriu citit drept consolă, preț momeală (în descriere scrie alt preț). Toate au acum teste.

## Oferte găsite, dar netrimise (1 ianuarie)

Am comparat ce vede motorul în memorie cu ce a trimis botul. Concluzia: ofertele „de verificat” care nu încăpeau în limita de 4 pe oră **se pierdeau**. Doar cele sigure așteptau la rând.

| 1 ianuarie, 03–10 UTC | Câte |
|---|---|
| Vehicule „de verificat” găsite | 29 |
| Netrimise | 26 |
| … din care încă active și bune la o nouă citire | 16 |
| … dispărute între timp | 7 |
| … oprite la citire (leasing de preluat, avariată) | 3 |

**Reparat:** ce nu încape rămâne la rând până la 12 ore, cele mai bune întâi. O mașină care după citirea fișei e doar „sub piață” nu mai ocupă un loc „de verificat”.

**Încercat pe memoria reală, fără trimitere:** ultimele 48 de ore, judecate din nou, ar da în patru ore 1 ofertă sigură, 16 de verificat și 9 „sub piață”. Le-am citit una câte una și am găsit încă patru greșeli, reparate și ele: un VW Arteon trecut de vânzător la Audi A6, un laptop cu RTX 3050 comparat cu unul scris doar „5060”, o consolă Wii afișată „Nintendo Switch” și un aparat foto cu 173.000 de cadre fără avertisment.

## Mașini

Măsurat la 1 ianuarie pe tabelul de 38.627 de mașini, pe 3.136 de etichete de preț de pe Autovit și pe 647 de anunțuri din ultimele zile, deschise din nou.

| | Înainte | Acum |
|---|---|---|
| Mașini care pot fi judecate | 62% | 67% |
| Din cele noi, din ultimele 5,6 zile | 52% | 58% |
| Eroarea medie a prețului | 13,6% | 11,0% |
| Potrivirea cu eticheta Autovit „sub medie” (1 = perfectă, 0,5 = la întâmplare) | 0,79 | 0,84 |
| Cu cel puțin 30% sub preț, dispărute în 5 zile | 7 din 31 | 11 din 57 |
| La prețul pieței, dispărute în 5 zile | 17 din 338 | 12 din 245 |

**Ce înseamnă:** o mașină mult sub preț dispare de ~4 ori mai des decât una la prețul pieței, dar cele mai multe rămân. Acolo prețul mic are de obicei un motiv, așa că semnul e mai slab decât la telefoane.

**Drumul complet**, încercat fără trimitere pe cele 58 de mașini care treceau pragurile la prima vedere:

| Ce s-a întâmplat | Câte |
|---|---|
| Dispăruseră deja | 8 |
| Oprite la citirea anunțului (leasing de preluat, bătaie la motor, avariate, rezervate, alt kilometraj) | 8 |
| Nu mai erau ieftine față de mașini cu aceeași cutie și caroserie | 9 |
| Rămân „de verificat” | 28 |
| Sigure | 5 |

Avertismentele din descriere apăreau la 23% din mașini, aproape toate false (schimb de ulei făcut, „acceptăm schimb”, scuze pentru greșeli de scriere). Acum apar la 8%.

### Anii cu două generații

La verificarea alertelor trimise, un Audi Q5 din 2017 (8R) fusese comparat cu generația nouă (FY). Plecase doar ca „sub piață”, nu ca ofertă sigură, dar prețul pieței era greșit.

Pe 25.984 de mașini judecate, 18% sunt din ani cu două generații, iar printre cele cu cel puțin 25% sub preț, 20%. Am trecut prin drumul nou, fără trimitere, toate cele 69 de candidate din asemenea ani, din ultimele 7 zile:

| Ce știm despre generație | Câte |
|---|---|
| Scrie în fișa Autovit | 30 |
| Scrie în titlu sau descriere | 9 |
| Nu scrie: comparată întâi cu cea veche | 30 |

La sfârșit: una sigură, 11 de verificat, 37 „sub piață”, 9 oprite sau dispărute. Alte 11 nu mai erau ieftine la a doua verificare. Filtrul Autovit pe generație a fost verificat deschizând 33 de fișe: toate erau din generația cerută.

## Motociclete, scutere, ATV-uri

Pe 6.537 de anunțuri, la 1 ianuarie. Apoi am deschis din nou 424 dintre ele.

| | Înainte | Acum |
|---|---|---|
| Care pot fi judecate | 33% | 42% |
| Eroarea medie a prețului | 17,3% | 13,1% |
| Prețul pieței, față de cel real | cu ~10% mai mic | fără abatere |
| Cu cel puțin 20% sub piață | 96 | 238 |

| Grup | Dispărute |
|---|---|
| Cu cel puțin 20% sub piață | 60 din 234 (26%) |
| Cu cel puțin 30% sub piață | 27 din 91 (30%) |
| La prețul pieței, aceeași vechime | 25 din 170 (15%) |

**Ce înseamnă:** semnul există, dar e slab. Iarna motocicletele se vând greu, deci și cele ieftine rămân în listă.

Din anunțurile noi ale ultimelor 6,5 zile: o ofertă sigură și 4 de verificat (înainte 1 și 2), plus 14 „sub piață” cu marjă mică (înainte 5).

## AI-ul, cu cheie reală

79 de anunțuri nevăzute, etichetate înainte: 23 din 24 de probleme găsite, o alarmă falsă la 45 de anunțuri curate, un citat inventat (aruncat), 0 erori. Detalii și comparația cu regulile: [AI_ENGINE.md](AI_ENGINE.md).

## Bani

Formulele de profit, ROI, prag de rentabilitate, preț maxim, capital, import și flux de bani: toate cazurile din teste dau rezultatul calculat de mână (`test_engines`, `test_capital`, `test_learning`, `test_landed`).

## Viteză

- 2.000 de titluri citite în ~1 s, 200.000 de potriviri în ~0,3 s, un anunț judecat în ~0,03 s. Testele pică dacă durează de câteva ori mai mult.
- Repetiție cu baza reală, pe GitHub Actions: două scanări complete, 0 erori, 15,5 și 9,7 minute.
- Repetiție la pasul 10, tot cu baza reală: două scanări complete, 0 erori.
- În funcționare, la 1 ianuarie între 03:52 și 11:00 UTC: 22 de cicluri și 13 treceri rapide (114–145 s), maximum 803 MB de memorie (înainte de 2.0: ~290 MB). O singură eroare: un flux RSS care nu a răspuns la timp.
- **O greșeală a mea, în funcționare:** între 10:42 și 11:01 UTC, pasul 10 a oprit mașinile de pe OLX. Două liste din același fișier aveau același nume, iar testele de atunci nu treceau pe drumul acela. L-am găsit la verificarea de după publicare. Acum două teste îl prind, botul te anunță dacă mașinile vin fără marcă, iar paginile din intervalul acela au fost recitite.
- **Lista de așteptare, verificată în botul pornit:** o mașină găsită la 08:02 UTC și pierdută atunci a fost găsită din nou după pasul 10, a stat la rând și a plecat la 11:53. La fel o consolă, la 11:52.
- **Primele două alerte sigure reale**, ambele clasa B și ambele corecte la deschiderea anunțurilor: un telefon cu 41% sub șase identice și un kit de memorie cu 50% sub opt identice. A doua a plecat la 4 minute după ce a apărut anunțul la noi. Două alerte nu dovedesc încă precizia.
- AI-ul în botul pornit: 13 anunțuri citite, 0 erori, probleme găsite la 5.

### Alertele din 1 ianuarie, citite una câte una

Între 03:00 și 13:18 UTC au plecat 36: una de clasa A, 3 de clasa B, 14 „de verificat” și 18 „sub piață”. Am deschis din nou anunțurile.

- **Clasele A și B: 4 din 4 corecte** (un Mercedes, două telefoane, un kit de memorie).
- **„De verificat”: o greșeală din 9 produse.** Un disc cu Minecraft pentru PS4 fusese luat drept consolă.
- **Un telefon cu ecranul fisurat** a ajuns „de verificat”, cu defectul scris în alertă de AI. Trebuia oprit.

Reparate, cu teste: discurile și camerele pentru console, „corpul principal” de aspirator, două iPad-uri într-un anunț, fisura spusă cu alte cuvinte. Nou: un anunț cu mult sub piață care stă nevândut de peste trei săptămâni nu mai pleacă deloc. Pe anunțurile din decembrie, reparațiile scot 3 oferte greșite din 407.

**Regula de randament flexibil, verificată în botul pornit** la 13:30 UTC: din anunțurile ultimelor zile, judecate din nou, au plecat trei oferte în plus (două console și un telefon). Toate trei erau încă active și recunoscute corect; la telefon, AI-ul a găsit un defect estetic, trecut în alertă. Una dintre console stătea de 5 zile la același preț, iar alerta nu spunea asta; reparat.

### Repetiția pe date reale, înainte de publicarea lui 3.0 (1 ianuarie, seara)

Trei scanări complete cu memoria reală, fără trimitere și fără salvare. Am citit fiecare text pe care l-ar fi primit omul. Testele treceau toate, dar textele arătau altceva:

| Ce se vedea | De ce | Acum |
|---|---|---|
| `/alege 5000` punea pe primul loc o consolă Wii și un disc de Minecraft | o ofertă „de verificat”, cu prețul pieței poate greșit, pare mereu cea mai bună | banii merg întâi la clasele A și B; restul apar separat, cu ce e de lămurit |
| `/simulare` promitea 9.853 lei câștig din 5.000 lei, în 14 zile | folosea și alertele din decembrie, dinaintea regulilor de acum: câștig median 750–3.500 lei, până la 9 din 24 cu randament peste 100% | doar ofertele A și B judecate cu regulile de acum; sub 10 oferte sau sub 5 zile nu simulează nimic |
| `/oportunitati` propunea un telefon cu 60 lei câștig (4%) și o „diferență între orașe” din 5 anunțuri | praguri prea mici | minimum 100 lei și 10%; diferența trebuie să fie de trei ori mai mare decât greșeala posibilă |
| „Prețul a scăzut cu 36% în 8 zile” la un monitor cu 7 anunțuri | se schimbaseră anunțurile, nu piața | minimum 10 anunțuri la ambele capete |
| `/laborator` arăta „100% pe plus” din 3 rezultate | eșantion prea mic | fără cifre până la 30 de rezultate |
| Mesajele peste 4.000 de semne își pierdeau sfârșitul | erau tăiate | se trimit în bucăți |
| Același telefon, „de verificat” la prima scanare (cont făcut acum 10 zile) și „sigur” la a doua | un anunț reluat din memorie nu mai știa vechimea contului | contul și data publicării se citesc de pe pagina anunțului, înainte de trimitere (13 pagini din 13 le au) |
| Un Land Cruiser „cu 47% sub piață”, cu „PRET: 17.500 euro” în titlu și 7.000 € în câmpul de preț | citeam prețul doar în descriere, și doar în lei | prețul scris în titlu sau în descriere, în lei ori în euro, oprește oferta dacă e cu peste 25% mai mare (pe 68.181 de titluri, 27 scriu unul mai mare) |
| Un telefon cu 59% sub piață, de pe un cont făcut în ziua aceea | pleca „de verificat”, cu avertisment | contul de cel mult 7 zile la jumătate de preț nu mai pleacă deloc |
| O trotinetă care merge, trimisă ca „nu funcționează” | „stopul spate nu merge” | stopul, farul, claxonul sunt defecte mărunte; rămân scrise în alertă |
| O bicicletă de 750 lei, la 405 km, cu predare personală | după drum rămâneau −21 lei | când drumul mănâncă tot câștigul, oferta nu pleacă |

### Ofertele trimise, recitite una câte una (1 ianuarie, noaptea)

Cele 10 alerte plecate în prima oră și jumătate după publicarea lui 3.0, cu pagina anunțului și cu anunțurile cu care au fost comparate. Plus cele „de verificat” care așteptau la rând. Ce nu era în regulă:

| Ce am găsit | Cât de des | Acum |
|---|---|---|
| Un Mercedes de pe OLX se compara și cu el însuși, pus de același om pe Autovit | la 288 din 5.653 de mașini judecate (5%); pe ambele site-uri sunt 1.673 de mașini cu același an, rulaj rotund, putere și preț | mașina nu se mai compară cu ea însăși și nu se mai numără de două ori; 28 din 5.653 rămân cu sub cinci comparabile |
| Un Audi trecut în fișă 2.0 TDI, cu „2.5 TDI” în descriere | 2 din 451 de descrieri | oferta nu pleacă: am fi comparat-o cu alte mașini |
| „Stă nevândut de 246 de zile la prețul ăsta”, deși prețul îl văzusem prima dată azi | la orice anunț vechi văzut acum prima dată | spune de când e anunțul; „la prețul ăsta” doar dacă am văzut prețul stând pe loc |
| Un iPhone la jumătate de preț, la 450 km, „trimit doar la achitarea unui avans” | 12 din 4.439 de descrieri cer banii înainte; 17 cer doar transportul | fără predare personală nu pleacă; de la peste 80 km, la 40% sub piață, nici atât; aproape sau la preț firesc rămâne „de verificat”. Transportul plătit înainte nu se pune la socoteală |
| Un Tissot PRX „bun”, la 1.500 din 2.500 lei, fără nicio vorbă despre acte | pe OLX sunt PRX-uri „noi” la 400–500 lei, adică copii | „de verificat”, cu factura și seria |

| Un iPhone 14 Pro la 800 din 1.990 lei aștepta dimineața, iar locul lui îl lua o ofertă mai slabă, dar mai nouă | noaptea, cele „de verificat” intrate la rând stăteau toate pe loc | cele care așteaptă de sub 2 ore pleacă la primul loc liber |
| 42 de oferte „de verificat” și „de reparat” așteptau la miezul nopții; una găsită la 20:00 expira la 8, exact când putea pleca | cele 12 ore de așteptare curgeau și noaptea, când nu pleacă nimic | se numără doar orele de zi |
| Un Canon R7 „cu 47% sub piață” la 4.990 lei; nou, cu garanție, costa 4.500 | dintre cele 12 „oferte” la 676 de aparate foto, 10 comparau un corp cu seturi de două-trei obiective | fără obiectiv scris = doar corpul; cu obiectiv, doar cu aceleași obiective. Rămân 2 din 12 |

| Un Vito „cu 44% sub piață”, cu 20.886 lei câștig estimat | jumătate din comparabile erau Vito Tourer, cu 50% mai scumpe; 51 din 460 de dube și microbuze păreau oferte | tipul contează la comparație; rămân 14, iar câștigul la acel Vito e estimat la 11.791 lei |
| O motocicletă pusă acum 124 de zile, trecută drept proaspătă | era în euro, iar cursul i-a mutat prețul cu 2 lei; botul a citit asta ca pe o ieftinire | o ieftinire înseamnă cel puțin 2%, iar o scumpire nu face anunțul proaspăt |

Aceleași reguli, pe cele 330 de oferte trimise în ultimele opt zile (248 mai erau de citit):

- 6 erau telefoane la jumătate de preț de pe conturi făcute de cel mult 7 zile, toate încă active. Acum nu mai pleacă.
- 1 cerea banii înainte fără altă cale.
- 11 mașini aveau între comparabile propriul anunț de pe celălalt site.

La final am rejudecat cu regulile noi toate cele 110 oferte trimise în ultimele 36 de ore:

| | Câte |
|---|---|
| Rămân ofertă (A, B, C sau „sub piață”) | 68 |
| Dispărute între timp | 21 |
| Oprite: calculul de acum nu mai iese (6), preț crescut (2), a doua verificare la mașini (4), risc (6), altele (3) | 21 |

Cele oprite pentru risc, citite una câte una: un iPhone 17 Pro la 1.700 lei de pe un cont făcut în ziua aceea, căști „sigilate” la 800 din 1.350 lei, un avans cerut de la 450 km, un aparat de păr cu multe copii și nevândut de opt luni, o consolă la un sfert din preț. Despre a șasea, o sculă DeWalt cu doar trei anunțuri la fel, nu pot spune dacă era bună.

### Vehicule judecate prea devreme

O mașină se judeca o singură dată, la prima vedere. Dacă atunci erau în memorie doar patru la fel, rămânea respinsă pentru totdeauna, chiar dacă a doua zi erau zece.

| Din 37.240 de mașini și 6.478 de motociclete din memorie | Mașini | Moto |
|---|---|---|
| Trec pragurile acum, dar nu au fost niciodată candidate | 45 | 6 |
| … dispărute sau oprite la citirea anunțului | 15 | 4 |
| … rămân bune (una de clasa B, restul „de verificat”) | 25 | 2 |
| … rămân doar „sub piață” | 5 | 0 |

**Reparat:** fiecare vehicul se compară din nou cam la opt ore, cu ce s-a strâns între timp. Alerta spune de când e anunțul la vânzare.

### Produse judecate prea devreme, și o dovadă că ofertele sunt reale

Aceeași întrebare la produse: din 46.799 de anunțuri nevăzute de peste 30 de ore, 261 treceau pragurile abia acum. Le-am deschis pe primele 140:

| | Câte |
|---|---|
| Dispăruseră | 106 (76%) |
| Oprite la citire (ecran ars, blocat, cere bani în avans, altă variantă) | 22 |
| Încă active și bune | 12: 3 de clasa B, 9 „de verificat” |

**Reparat:** anunțurile de până la 14 zile se compară din nou, cam o dată pe zi. Cele oprite la citire nu se mai redeschid, iar cele dispărute ies din calcul.

Dispariția nu dovedește o vânzare, dar diferența spune ceva despre alegerea ofertelor:

| Dispărute după 3–7 zile | Anunțuri | Dispărute |
|---|---|---|
| Cele care trec pragurile botului | 69 | 75% |
| Orice anunț sub 75% din prețul obișnuit | 45 | 62% |
| La prețul obișnuit (95–110%) | 57 | 23% |

Ce trece pragurile dispare de trei ori mai des decât un anunț la preț normal. De aceea contează minutele, nu orele, de la publicare la alertă.

**De ce nu putem fi mult mai rapizi.** Cele mai noi anunțuri din lista OLX au deja 7–17 minute: atât ține verificarea lor. Jumătate din alertele noastre pleacă în 28 de minute de la publicare, iar categoriile se citesc la fiecare 10 minute. Nouă din zece apariții din capul listei sunt anunțuri vechi, reactualizate (197 din 217 în șase minute).

**Scăderile de preț la vehicule** sunt rare: din 430 de anunțuri aproape de prag, recitite după 2–9 zile, 9 scăzuseră cu cel puțin 2%, iar 2 deveniseră oferte. Nu merită citite special; în schimb, orice pagină recitită pentru alt motiv aduce acum și prețul nou.

### Idei măsurate, dar neconstruite

| Ideea | Ce am măsurat | Cât ar aduce |
|---|---|---|
| Urmărirea anunțurilor aproape de prag, până scade prețul | 330 deschise după 1–9 zile: 8 coborâseră sub prag și erau active, 187 dispăruseră | cam o ofertă pe zi. **Construită în 3.0** |
| Categorii OLX în plus: routere și servere, imprimante, ceasuri sport, vânătoare | 110 categorii necitite, câte o pagină; apoi 1.596 de anunțuri din cele mai promițătoare patru: 44 noi pe zi, un singur produs cu cinci anunțuri la fel | aproape nimic; nu le adaug |
| Calculatoare de gaming, după prețul pieselor | 580 de anunțuri: prețul calculat greșește cu 18%; cu peste 30% sub el au dispărut 13 din 32, față de 24% la celelalte | 1–2 pe zi, doar „de verificat” |

## Platforma web pe un server curat (2 ianuarie)

Ubuntu 24.04 cu memoria reală a botului, `web_server.yml`. Toate verificările au trecut:

| Ce | Măsurat |
|---|---|
| Memoria botului deschisă după pornire | 4–6 s |
| Primul tablou, chiar după pornire | 34–36 s; apoi 0,02 s |
| Căutarea pregătită după pornire | 40 s; apoi 0,06 s |
| Un import, cu OLX citit pe loc | 2,7–3,5 s, 63 de anunțuri la fel |
| Memorie folosită | 672–679 MB |
| Porturi deschise | 22, 80, 443 |
| Versiune stricată | a revenit singură la cea bună |

Nedovedit încă: o săptămână de mers neîntrerupt, scrierea pe ramura `app` de pe un server adevărat, notificările pe un telefon, extensia pe Facebook și Vinted, pozele reale.
La a doua încercare din patru, Caddy nu a pornit din prima; cauza nu e știută. Instalarea reîncearcă acum și scrie motivul.

## Ce nu e dovedit

- Precizia de 90% la alertele sigure, pe date noi.
- Instalarea pe un server: scriptul nu a rulat pe unul real.
- Viteza de vânzare, tendința și oportunitățile: au nevoie de câteva zile sau săptămâni de date.
