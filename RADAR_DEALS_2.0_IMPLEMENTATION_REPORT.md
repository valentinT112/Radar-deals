# Radar Deals 2.0 – raport de implementare

1 ianuarie 2027. Publicat pe `main` în zece pași („Radar 2.0, pasul 1–10”). Înainte de 2.0 rula versiunea `2380268`.

## Pe scurt

- **Botul a fost evoluat, nu rescris.** Comenzile și datele vechi merg la fel. Nicio funcție nu a fost scoasă, în afară de verdictul AI vechi, care nu era chemat de nicăieri.
- **Ce s-a schimbat cel mai mult:** cum recunoaște produsul, cum află prețul de piață, clasele A, B, C, D și REJECT, costul complet la import, banii tăi, tabloul de bord, copiile de siguranță.
- **Prețurile chiar sunt bune:** 75% din ofertele sigure au dispărut de pe OLX în cel mult 12 zile, față de 31% la anunțurile cu preț obișnuit de aceeași vechime.
- **La ce să te aștepți:** pe anunțurile din decembrie ar fi ieșit cam 8–16 oferte sigure și vreo 10 de verificat pe zi. E o estimare, nu o promisiune. Regula de randament flexibil, pornită la 1 ianuarie, ar mai aduce cam 5 pe zi; o oprești cu `/setari flexibil nu`.
- **Ce nu e dovedit încă:** precizia de 90% la alertele sigure. Am măsurat 88% pe 26 de oferte. Cifra reală o dau alertele din zilele următoare.
- **Cost:** rularea e gratuită; AI-ul costă sub 1 $ pe lună.

| Ținta ta | Rezultat măsurat | Atinsă? |
|---|---|---|
| Minimum 90% identificare corectă | 93% pe 120 de titluri noi, după reparații (42 din 45 corecte). La prima măsurare, pe titluri nevăzute: 81% | **Parțial**, eșantion mic |
| Minimum 90% precizie la alertele sigure | 88% (23 din 26), după citirea anunțului. Greșelile sunt reparate | **Nedovedită** |
| 100% corectitudine la calculele de bani | toate cazurile calculate de mână ies identic | Da, în teste |
| Zero variante incompatibile în alertele sigure | 2 găsite din 229 citite, ambele reparate; 0 acum pe același set | Da, pe setul citit |

## 1. Auditul tehnic

Auditul complet a fost făcut înainte de orice modificare. Aici e fiecare problemă și ce s-a întâmplat cu ea.

| # | Problema | Stare |
|---|---|---|
| **CRITICAL** | | |
| C1 | „iPhone 14 + husă” citit ca „iPhone 14 Plus” | Reparat |
| C2 | Piese auto comparate cu mașini întregi | Reparat |
| C3 | Praguri care lasă țepele și taie ofertele bune | Parțial: clasele noi opresc reducerile suspecte. Regula care primește ROI 15–25% la câștig mare e pornită din 1 ianuarie, cu acordul tău |
| C4 | O singură copie de siguranță, netestată | Reparat: 3 copii zilnice și 2 săptămânale, fiecare deschisă de probă |
| **HIGH** | | |
| H1 | Capacitatea necunoscută tratată ca oricare | Reparat: se socotește varianta cea mai ieftină, iar oferta rămâne „de verificat” |
| H2 | RAM amestecat cu stocarea | Reparat |
| H3 | Numere fără legătură luate drept model | Reparat în mare parte |
| H4 | Variante apropiate confundate | Reparat |
| H5 | 15% perechi greșite printre cele „identice” | Reparat: 0 greșite din 48, pe setul etichetat |
| H6 | Alertă verde și când anunțul nu se putea citi | Reparat: devine „de verificat” |
| H7 | „Profit realizat” fără toate costurile | Reparat: transport, reparații, comisioane |
| H8 | AI-ul primea rol de stabilit prețul | Reparat: AI-ul nu vede și nu dă prețuri |
| H9 | Istoric de preț care se pierdea | Reparat: arhivă lunară criptată, fără ștergere |
| H10 | Alertele plecau la sfârșitul scanării | Reparat: pleacă pe loc; plus o trecere rapidă între scanări |
| **MEDIUM** | | |
| M1 | Trei voturi 👎 schimbau singure un prag | Reparat: devin propuneri cu buton de aprobare |
| M2 | Topul zilei lua ofertele doar din unele căutări | Reparat: toate ofertele trimise, din orice sursă |
| M3 | Euro fix la 5 lei, scumpirile sub 15% neluate în calcul | Reparat: curs BNR și recalculare cu prețul de pe pagină |
| M4 | Ofertele peste limita pe oră se pierdeau | Reparat: cele sigure așteaptă la rând 6 ore. Cele „de verificat” se pierdeau în continuare; am văzut asta abia în funcționare și am reparat la pasul 10 (12 ore) |
| M5 | Puține anunțuri ajungeau evaluate | Reparat: acum 61% din anunțuri au produsul recunoscut și 44% au cel puțin 5 identice (la audit: ~31% și ~4%) |
| M6 | O funcție de 271 de linii | Parțial: 221 de linii |
| M7 | Anunțuri duplicate | Reparat la alerte: repostările nu se trimit din nou |
| **LOW** | | |
| L1 | Primul care scrie botului putea deveni proprietar | Reparat |
| L2 | `robots.txt` cu răspuns 401 sau 403 citit ca „fără reguli” | Reparat: înseamnă interzis |
| L3 | Căutările tale apăreau în jurnalul public | Reparat |
| L4 | Istoricul mașinilor și motocicletelor se ștergea | Reparat: trece în arhivă |

## 2. Arhitectura actualizată

```
surse (OLX, Autovit, licitații, magazine, fluxuri UE)
   → citire cu pauze, robots.txt, oprire automată la erori
   → identificare (titlu + descriere) → amprentă și catalog
   → preț de piață din anunțuri identice → cinci prețuri + încredere
   → costuri și profit net → scor → clasa A / B / C / D / REJECT
   → citirea anunțului chiar înainte de trimitere → Telegram
   → butoanele tale → propuneri de praguri, aprobate de tine
memoria criptată: ramura „data” · copii pe zile și săptămâni · arhivă lunară
```

Un singur proces Python, fără dependențe noi. Detaliile sunt în [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| Ce | Unde | Teste |
|---|---|---|
| Identificare, catalog, detalii din descriere | `radar/titles.py`, `identify.py`, `brands.py`, `details.py`, `catalog.py`, `names.py` | `test_product_intel`, `test_matching_sets`, `test_confuzii`, `test_wide` |
| Preț, viteză de vânzare, copii suspecte | `radar/analyze.py`, `compare.py`, `survey.py`, `fakes.py` | `test_price_intel`, `test_marketprice` |
| Mașini | `radar/vehicle.py`, `wide.py`, `carcheck.py`, `generation.py` | `test_car_market`, `test_generatie`, `test_vehicle`, `test_wide`, `test_carcheck` |
| Motociclete, ATV | `radar/moto.py` | `test_moto_repair`, `test_moto` |
| Scor și clase | `radar/deals.py`, `scoring.py`, `adcheck.py` | `test_deals`, `test_alert_quality`, `test_rand` |
| Învățare și AI | `radar/learning.py`, `ai.py` | `test_learning`, `test_ai` |
| Surse noi | `radar/anabi.py`, `public_feeds.py` | `test_contracts`, `test_anabi` |
| Import și arbitraj | `radar/landed.py`, `arbitrage.py` | `test_landed`, `test_arbitrage` |
| Bani, rapoarte, tablou, oportunități | `radar/capital.py`, `reports.py`, `dashboard.py`, `opportunity.py` | `test_capital`, `test_reports`, `test_dashboard` |
| Copii, arhivă, recuperare | `radar/backup.py`, `archive.py`, `guard.py` | `test_backup`, `test_guard`, `test_pulse` |
| Măsurare, viteză, securitate | `radar/benchmark.py` | `test_benchmark`, `test_performance`, `test_security` |

**Compatibilitate:** baza de date a primit doar tabele și coloane noi. Scorul vechi a rămas la mașini și motociclete.

## 3. Ce e nou, pe faze

### Faza 3 – Product Intelligence

- **Problema:** 53% din titluri înțelese corect până la capăt. 15% din perechile „identice” erau alt produs.
- **Soluția:** titlul se curăță întâi (coduri de amanet, garanții, baterie, RAM separat de stocare). Apoi se află marca, modelul, varianta, generația și ce lipsește. Fiecare produs are o amprentă, iar contradicțiile dintre titlu și descriere coboară oferta.
- **Riscuri:** o regulă prea strictă pierde produse bune; se vede la recall.
- **Verificat:** pe cinci seturi de titluri reale, etichetate înainte de măsurare (secțiunea 5).
- **Găsit pe urmă, în datele reale:** Redmi 13 ajungea sub același nume cu Xiaomi 13, Honor 600 Smart cu Honor 600, căștile Bose Earbuds cu cele mari. 618 produse din 43.958 aveau numele greșit; sunt reparate și au teste.

### Faza 4 – Market Price Intelligence

- **Problema:** prețul venea și din produse apropiate, iar un singur număr ținea loc de tot.
- **Soluția:** doar produse identice, în aceeași stare. Cinci prețuri separate: cerut, probabil de tranzacție, de revânzare, minim acceptabil, maxim de cumpărare. Mediană, percentile, valorile aberante scoase. Viteza de vânzare se află revăzând anunțurile și numărând câte au dispărut.
- **Riscuri:** un anunț dispărut nu e sigur vândut. De aceea scrie „vândut sau retras”.
- **Verificat:** formulele refăcute de mână în teste. Nu există date publice cu prețuri de vânzare efectivă pe OLX, deci prețul de tranzacție e estimat.

**Mașinile**, unde mi-ai spus că vin prea puține:

- **Problema:** o mașină se compara doar cu altele din același an și cu rulaj apropiat. Aproape jumătate din cele noi rămâneau nejudecate.
- **Soluția:** prețul fiecărei mașini comparate se aduce la anul și kilometrii celei judecate. Apoi, chiar înainte de trimitere, se citește fișa și se caută pe Autovit mașini cu aceeași cutie, caroserie și rulaj apropiat.
- **Rezultat:** cam de două ori mai multe mașini trec de prima vedere (~10 pe zi), iar eroarea prețului scade de la 13,6% la 11%. După a doua verificare rămân cam 5 de verificat și una sigură pe zi.
- **Exemplu de greșeală oprită:** un BMW 320d break din 2019 părea cu 48% sub piață, față de toate Seria 3 la fel de puternice. Față de alte break-uri automate era cu 21% sub, deci nu mai pleacă drept ofertă sigură.
- **Cât de sigur e semnul:** în 5 zile au dispărut 19% din mașinile cu 30% sub preț, față de 5% din celelalte. La telefoane diferența e mult mai mare, deci la mașini verifică mereu de ce e ieftină.
- **Generația:** în anii în care s-au vândut două (Audi Q5 2017: 8R și FY), mașina se compară doar cu a ei. Dacă anunțul nu spune care e, nu poate fi ofertă sigură decât dacă e ieftină și ca generație veche.

**Motocicletele și ATV-urile** au primit aceeași comparație, la același an și rulaj. Se pot judeca 42% din ele, față de 33%, iar eroarea prețului scade de la 17% la 13%. Semnul e mai slab: 26% din cele sub piață au dispărut, față de 15% din celelalte.

### Faza 5 – scor, clase, învățare, AI

- **Problema:** scorul nu spunea ce lipsește, iar trei voturi schimbau singure un prag.
- **Soluția:** scor din 10 componente, cu punctele scrise în alertă. A și B se trimit imediat, C merge la „de verificat”, D se vede doar în tablou. Voturile, cumpărările și vânzările tale devin propuneri, pe care le aprobi sau le respingi din buton. Istoricul se păstrează.
- **Riscuri:** praguri prea stricte pierd oferte; se vede în cele 6 pierdute din secțiunea 5.
- **Verificat:** 56 de oferte reale judecate din nou și 229 citite una câte una.
- **AI-ul:** citește descrierea și caută probleme. Orice problemă trebuie să aibă un citat care chiar există în anunț, altfel e ignorată. Nu vede prețuri și poate doar să coboare o ofertă. **Pornit la 1 ianuarie, cu cheia ta.** Pe 79 de anunțuri nevăzute a găsit 23 din 24 de probleme și a dat o alarmă falsă la 45 de anunțuri curate.

### Faza 6 – surse noi

- **Problema:** aproape toate ofertele veneau de pe OLX.
- **Soluția:** 122 de surse din 23 de țări cercetate, cu 16 informații fiecare, în [docs/MARKETPLACE_DISCOVERY.md](docs/MARKETPLACE_DISCOVERY.md). 84 răspund, 38 refuză sau nu răspund.
- **Riscuri:** o sursă își schimbă pagina și tace. Botul te anunță singur, o dată pe zi.
- **Integrate, după citire reală:** vezi secțiunea 4.

### Faza 7 – arbitraj între piețe

- **Soluția:** costul complet până la tine: preț, curs BNR, TVA, vamă, comision, transport, rezervă de retur. Comanda `/aduc 300 eur germania iphone 14 128gb` îl calculează pe loc.
- **Ce am aflat:** din 566 de oferte noi din UE, **niciuna** nu era profitabilă la revânzare în România. Nici laptopurile recondiționate din Germania: 9 din 10 erau mai scumpe decât pe OLX.
- **Riscuri:** retur greu, garanție în altă țară, curs. De aceea nimic din UE nu se trimite fără toate costurile calculate.
- **Concluzie:** pentru produse noi, UE → România nu merge acum. Locul unde merită căutat sunt licitațiile și anunțurile locale.

### Faza 8 – bani

- **Soluția:** capital disponibil și investit, stoc, profit brut și net, ROI real, durata medie de vânzare, pierderi, flux de bani pe luni. `/simulare 5000` arată câștigul posibil dacă vinzi la preț sau cu 10%, 15% și 20% mai jos.
- **Regula păstrată:** profitul estimat și cel realizat apar mereu separat.
- **Riscuri:** cifrele sunt corecte doar dacă notezi cumpărările și vânzările. Simularea folosește prețuri estimate și scrie asta.
- **Verificat:** calculele refăcute de mână în teste.

### Faza 9 – Telegram 2.0

- Fiecare alertă are toate cele 11 informații cerute. Detaliile lungi sunt pliate.
- **Limită contra aglomerării:** cel mult 20 de mesaje pe oră, din care 4 „de verificat”. Ce nu încape așteaptă la rând, cele mai bune întâi: 6 ore cele sigure, 12 cele „de verificat”.
- **Ce am găsit în funcționare:** pe 1 ianuarie, 26 de vehicule „de verificat” din 29 nu plecaseră, pentru că limita era atinsă și nu așteptau la rând. 16 erau încă active și bune. Acum așteaptă la rând; verificat în botul pornit, unde o mașină pierdută la 08:02 a plecat la 11:53.
- Noi: `/oportunitati`, `/evolutie`, `/subevaluate`, `/aduc`, `/capital`, `/simulare`, raport săptămânal duminica, alertă când scade prețul la un produs salvat cu ⭐, avertizare când o sursă tace.

### Faza 10 – tabloul de bord

- Un singur fișier HTML, trimis de `/dashboard`. Fără server și fără cost. 12 secțiuni, 9 filtre, temă închisă și deschisă.
- **Verificat:** în browser, la lățime de telefon și de calculator. Nu e public, pentru că are banii și setările tale.

### Faza 11 – viteză și infrastructură

- Trecere rapidă prin categorii între scanări, comparația pe regiuni calculată o dată pe zi, arhivă, paznic care oprește botul dacă două copii scriu deodată.
- **Citirea în paralel nu aduce nimic:** timpul îl dau pauzele cerute de site-uri, nu calculatorul.
- Mutarea pe server e pregătită, cu întoarcere în câteva minute, dar **nu o recomand încă**. Motivele și costurile sunt în [deploy/README.md](deploy/README.md).

## 4. Surse noi verificate

| Sursa | Ce aduce | Dovada |
|---|---|---|
| ANABI, licitațiile statului | mașini și bunuri confiscate, cu starea din fișă | în botul pornit: 14 licitații, 5 bune de trimis. Un Audi A6 din 2007 pornește de la 6.213 lei, iar pe piață se cer ~24.900 |
| Preisjäger (Austria), Pepper (Polonia), Chollometro (Spania), Pepper (Olanda) | oferte noi, comparate cu piața de aici | 566 de oferte citite împreună cu mydealz și Dealabs, 0 profitabile. Nu te deranjează cu mesaje |

**Cercetate și lăsate deoparte:**

- Interzis prin termeni: markt.de, yellowstore.ro, autoline.ro, astegiudiziarie.it, posta-romana.ro.
- Citite, dar fără câștig: Used Products (0 profitabile din 6 comparate), refurbished.ro (0 din 15), afbshop.de (0 din 10).
- Facebook, Vinted, Publi24, Lajumate, Okazii și celelalte care interzic citirea automată rămân neatinse.

## 5. Rezultatele benchmark-urilor

Fiecare set a fost etichetat de mână **înainte** de măsurare. După măsurare devine set de lucru și nu mai dovedește nimic nou. De aceea contează doar prima măsurare.

### Identificarea produsului

| Set, la prima măsurare | Titluri | Precizie | Recall | Greșite din ce a spus |
|---|---|---|---|---|
| Motorul vechi, cel mai bun rezultat* | 254 | 45,5% | 28,7% | 54,5% |
| Setul 4 | 254 | 91,3% | 58,7% | 8,7% |
| Setul 5 | 294 | 80,9% | 71,7% | 19,1% |
| Setul 6 | 299 | 80,6% | 75,1% | 19,4% |
| **Ținute deoparte din setul 6, după reparații** | 120 | **93,3%** | **93,2%** | **6,7%** |

*Motorul vechi a fost măsurat strict, cu fiecare detaliu din etichetă. Pe aceeași regulă, motorul nou a avut 70,7% / 52,4% pe același set.

### Potrivirea a două anunțuri

440 de perechi: precizie 100% (48 din 48), recall 96%, 0 greșite. Înainte: 84,4% și 54%. E set de lucru, folosit și la reparații.

### Ofertele, pe 12 zile reale

Am trecut prin motorul nou toate cele 56.715 anunțuri OLX din 20–31 decembrie, fără mașini și moto, apoi am deschis paginile.

| Grup | Dispărute în 0–12 zile |
|---|---|
| Oferte sigure (clasa B) | 166 din 222 (**75%**) |
| Randament 15–25%, câștig de cel puțin 250 lei (regula pornită la 1 ianuarie) | 30 din 44 (**68%**) |
| De verificat (clasa C) | 73 din 153 (48%) |
| Anunțuri la prețul pieței, aceeași vechime | 69 din 222 (**31%**) |

„Dispărut” înseamnă vândut sau retras, nu vânzare dovedită.

- **Câștigul estimat** la ofertele sigure: 443 lei la jumătatea listei, 639 lei în medie. E estimat din prețuri cerute, nu realizat.
- **Precizia ofertelor sigure:** 23 bune din 26 care ar fi plecat după citirea anunțului. Cele 3 greșite: două cu alt preț în descriere și o consolă care era altă versiune. Acum sunt oprite toate trei.
- **Recall-ul ofertelor**, pe 56 etichetate la audit, din care 27 bune: 17 pleacă ca sigure, 4 ca „de verificat”, 6 se pierd. Niciuna greșită nu mai pleacă.

Rezultatele complete sunt în [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## 6. Rezultatele testelor

`1297` de teste trec. Cele 539 inițiale sunt toate acolo; niciunul scos sau oprit.

| Categorie | Teste |
|---|---|
| Unitare | 81 |
| Integrare | 286 |
| Regresie | 222 |
| Contractul surselor | 125 |
| Identificare și potrivire | 317 |
| Preț de piață | 133 |
| Profit, capital, import | 90 |
| AI fără prețuri și dovezi inventate | 15 |
| Securitate | 6 |
| Viteză | 2 |
| Recuperare după erori | 20 |

În plus, pe GitHub: două scanări complete cu baza reală, fără trimitere, apoi șapte ore de funcționare reală (22 de cicluri și 13 treceri rapide). O singură eroare: un flux RSS care nu a răspuns la timp.

**O greșeală a mea:** pasul 10 a oprit mașinile de pe OLX timp de 19 minute. Am văzut-o la verificarea de după publicare, am reparat-o, iar paginile au fost recitite. Acum un test o prinde, iar botul te anunță dacă se mai întâmplă.

## 7. Probleme rămase

1. **Doar două alerte B reale până acum.** Un telefon cu 41% sub șase identice și un kit de memorie cu 50% sub opt. Am deschis anunțurile: ambele sunt corecte. Două nu dovedesc precizia; următoarele trebuie verificate la fel. Versiunea nouă a pornit în noaptea de Anul Nou, cu puține anunțuri.
2. **Precizia de 90% nu e dovedită pe date noi.** Cele 26 de oferte provin în mare parte din zile folosite și la reparații.
3. **Recall-ul e mai mic decât precizia.** Multe titluri nu spun modelul; acolo oferta se pierde sau ajunge la „de verificat”.
4. **Prețurile sunt cerute, nu de vânzare.** Nicio sursă legală nu arată vânzările încheiate. Corectăm cu vânzările tale, după ce notezi cel puțin 5.
5. **Viteza de vânzare, tendința și oportunitățile** au nevoie de zile sau săptămâni de urmărire. Sezonul rămâne ipoteză.
6. **Scriptul de server** nu a rulat pe un server real.
7. **18 magazine nu răspund** la adresele GitHub. Nu ocolim refuzul.
8. **O funcție de 221 de linii** (scanarea) trebuie împărțită; merge corect, dar se modifică greu.

## 8. Costuri lunare

| Ce | Acum | Opțional |
|---|---|---|
| Rulare (GitHub Actions, depozit public) | 0 lei | server propriu: 4,49–5,99 € fără TVA ([OVHcloud](https://www.ovhcloud.com/en/vps/), [Hetzner](https://www.vpsbenchmarks.com/hosters/hetzner/plans/cx23)) |
| Telegram | 0 lei | – |
| AI pentru descrieri | cel mult ~0,8 $ pe lună, din creditul tău (0,0002 $ pe anunț, măsurat) | – |
| **Total** | **sub 1 $ pe lună** | **sub 10 € pe lună**, cu server |

## 9. Instalare și deploy

**Acum:** GitHub Actions. Orice modificare pe `main` rulează testele. Botul ia versiunea nouă la următoarea repornire, cel târziu în 6 ore, sau imediat din Actions → „Radar Deal-uri” → Run workflow.

**De la zero:** pașii sunt în [CITESTE-MA.md](CITESTE-MA.md). Secretele se pun doar în GitHub Secrets; singurul obligatoriu e `TELEGRAM_TOKEN`.

**Dacă memoria se strică:** botul ia singur cea mai nouă copie bună. Manual: Actions → „Restaurează memoria”.

**Înapoi la versiunea de dinainte de 2.0:** memoria de atunci e pe ramura `data-inainte-de-2.0b`. Versiunea veche poate citi și baza nouă; am verificat.

**Server propriu:** [deploy/README.md](deploy/README.md).

## 10. Planul pe 90 de zile

| Când | Ce | Cum știm că a mers |
|---|---|---|
| 1–7 ianuarie | Verific fiecare alertă A și B reală | precizia pe cel puțin 30 de alerte |
| 8–21 ianuarie | Repar greșelile găsite; văd cum merge regula ROI 15–25% | precizie de cel puțin 90% |
| 22–31 ianuarie | Primele propuneri de praguri din voturile tale | măcar o propunere cu dovezi |
| Februarie | Viteza de vânzare pe produs, după 30 de zile de urmărire; cât de des a avut dreptate AI-ul | zile până la dispariție pentru 50 de produse |
| Martie | Recalibrarea prețului de revânzare cu vânzările tale reale | diferența dintre estimat și realizat sub 10% |
| Ianuarie–februarie | Urmărirea anunțurilor aproape de prag, până scade prețul (măsurat: cam o ofertă pe zi) | oferte găsite așa, pe zi |
| Oricând | Surse care cer acordul tău sau al magazinului | fiecare citită real înainte de pornire |

## 11. Ce așteaptă decizia ta

1. **Serverul.** Îl iei doar dacă îl vrei și pentru alte proiecte.
2. **ANABI pe canalul public.** Acum apare doar la tine.
3. **PFA sau firmă.** Cumpărarea repetată ca să revinzi e activitate comercială. Întreabă un contabil înainte să crești. Sursele sunt în [docs/ARBITRAGE.md](docs/ARBITRAGE.md).
