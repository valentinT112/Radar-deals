# Descoperirea de surse noi (Marketplace Discovery)

Testat la 1 ianuarie 2027 de pe GitHub Actions, cu identitatea botului și cel mult 6 cereri pe site: robots.txt, prima pagină, sitemap, RSS, linkuri de API și termenii.
Fără CAPTCHA, conturi sau ocolirea vreunui blocaj. „Nu am găsit” înseamnă că nu se vede pe pagina principală, nu că nu există.

**122 de surse din 23 de țări. 84 răspund, 38 refuză roboții sau nu răspund. Integrate: ANABI și 6 comunități de oferte. Testate și respinse pe cifre: Used Products, afbshop, lapstore.**

Se adaugă la cele 110 magazine și 70 de site-uri de licitații testate în decembrie (vezi [SOURCE_INTEGRATIONS.md](SOURCE_INTEGRATIONS.md)).

## Căutătorul automat (3.0, `radar/discover.py`)

De la 3.0 botul caută singur: un site nou între două scanări, cel mult 10 cereri pe el.

1. **De unde află:** magazinele care își scriu site-ul în titlurile de pe OLX, programele 2Performant la care nu ești înscris și lista din `radar/surse.txt`.
2. **Ce verifică:** robots.txt, termenii (în română, engleză, germană, franceză, italiană, spaniolă, polonă, olandeză), sitemap, RSS, API, prețul pe pagină, codul de bare.
3. **Ce compară:** la magazinele din România, până la 12 produse cu prețul cerut pe OLX. Un magazin mai scump decât OLX nu se propune.
4. **Ce face cu rezultatul:** îl propune cel mult o dată la trei zile, cu butoane. Fără ✅ nu citește nimic. `/surse_noi` arată tot.

Se oprește la 401/403/429, la verificări anti-robot și la prima interdicție din termeni.

**Prima rulare reală (1 ianuarie 2027):** 97 de site-uri în două minute. 16 se pot citi, 60 cer un cititor scris special, 12 refuză roboții, 6 nu răspund, 2 interzic și 1 cere acord scris.
Din titlurile OLX au ieșit 14 magazine, din care 6 se pot citi. Am citit 326 de produse de la ele: 70 s-au putut compara, **niciunul nu aduce câștig**. Doar globalcash.ro (amanet) are prețuri sub OLX, 8 din 9, dar cu marjă prea mică.

## Ce am învățat

1. **Licitațiile statului român (ANABI) sunt cea mai bună sursă nouă.** La test erau 14 licitații deschise, 7 între 300 și 150.000 de lei. Cele 2 mașini cu piață cunoscută porneau de la 25% și 50% din prețul cerut pe OLX și Autovit. Atenție: unele nu au acte sau au kilometrii dați înapoi; botul arată ce a găsit inspecția.
2. **Produsele noi din Germania, Franța, Spania, Polonia, Austria și Olanda nu se revând azi cu profit.** În două probe, cu 425 și 141 de oferte, niciuna nu a trecut pragurile după TVA, curs, transport și rezerva de retur. Puține au piață aici: 12 din ultimele 141 se puteau compara. Motorul rămâne pornit: costă câteva cereri pe oră și scrie doar când găsește ceva.
3. **Laptopurile refurbished din Germania sunt mai scumpe decât pe OLX** (9 din 10 comparate, cu 37–96% peste).
4. **Magazinele second-hand cu garanție vând peste OLX.** Pot fi loc de vânzare rapidă, nu de cumpărare.
5. **Paleții de retururi** (Stocklear) sunt publici, dar vând doar firmelor. Merită reluat dacă îți faci firmă.

## Cum devine o sursă „integrată”

Un link găsit nu e o integrare. O sursă trece la „integrată” doar după: citire reală, produse identificate, fără dubluri, comparate cu piața, apoi teste automate pentru formatul paginii.

## Raportul pe surse

„Ipoteză” = nu am măsurat profitul, e doar o presupunere după tipul sursei.

| Sursă | Țară | Tip | Categorii | Potențial de profit | Disponibilitate | API | Feed / RSS | Sitemap | robots.txt | Termeni | Cere acord | Cost | Dificultate | Risc juridic | Concluzie |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| preisjaeger.at | AT | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** în arbitraj |
| mydealz.de | DE | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** în arbitraj |
| chollometro.com | ES | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** în arbitraj |
| dealabs.com | FR | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** în arbitraj |
| nl.pepper.com | NL | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** în arbitraj |
| pepper.pl | PL | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** în arbitraj |
| anabi.just.ro | RO | licitații publice | auto, electronice | mare la ANABI, în rest ipoteză | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | **INTEGRATĂ** (1.01.2027) |
| 1000ps.at | AT | anunțuri moto | moto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | candidată pentru moto din Austria; costul adus în țară trebuie măsurat |
| mobile.bg | BG | anunțuri auto | auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | candidată pentru mașini din Bulgaria; de verificat codificarea paginilor și actele |
| sales.bcpea.org | BG | executări | general, auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | candidată: executări din Bulgaria; ridicare personală |
| ebay.de | DE | marketplace | general | mic (ipoteză) | refuză roboții (HTTP 403) | da (Browse API, cont de dezvoltator și aprobare) | — | da | permite | — | — | gratuit în limita API | mare | mare | candidată: are nevoie de contul tău de dezvoltator |
| vebeg.de | DE | licitații publice | auto, echipamente | mare la ANABI, în rest ipoteză | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | candidată: mașini ale statului german; ofertele se fac închis, fără preț afișat |
| stocklear.eu | FR | lichidări B2B | retururi, paleți | mare, dar cere firmă și depozit (ipoteză) | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | candidată doar cu firmă: paleți de retururi, vânzare către comercianți |
| bazos.cz | CZ | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| afbshop.de | DE | refurbished | laptopuri | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | da, blog | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | testată: 60 de produse citite, 9 din 10 comparate mai scumpe decât pe OLX |
| harlander.com | DE | refurbished | laptopuri | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| itsco.de | DE | refurbished | laptopuri | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| lapstore.de | DE | refurbished | laptopuri | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | testată: din 60 de pagini, niciun laptop comparabil |
| maschinensucher.de | DE | anunțuri utilaje | utilaje, scule | mic pentru tine | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| mein-deal.com | DE | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | de testat, prioritate mică |
| moniteurdesventes.com | FR | licitații | general, auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| automobile.it | IT | anunțuri auto | auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| industrial-auctions.com | NL | licitații | echipamente | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| werktuigen.com | NL | anunțuri utilaje | utilaje | mic pentru tine | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| sprzedajemy.pl | PL | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| insolventa.ro | RO | insolvențe | general | mediu (ipoteză) | pagini publice | nu am găsit | da, blog | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| usedproducts.ro | RO | second-hand | general | mic: măsurat la Used Products | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | testată: 60 de produse citite, niciunul profitabil față de OLX |
| klaravik.se | SE | licitații | utilaje | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| wholesaleclearance.co.uk | UK | lichidări | stocuri | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | de testat, prioritate mică |
| olx.bg | BG | anunțuri | general | mediu (ipoteză) | pagini publice | doar pentru partenerii care publică | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | se citește la fel ca OLX România; termenii nu i-am putut citi, deci nu o folosim |
| stocklear.fr | FR | lichidări B2B | retururi, paleți | mare, dar cere firmă și depozit (ipoteză) | pagini publice | nu am găsit | nu | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | medie | mic | același site ca stocklear.eu |
| licytacje.komornik.pl | PL | executări | general, auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | permisă pe riscul tău, dar în poloneză și cu ridicare din Polonia |
| olx.pl | PL | anunțuri | general | mediu (ipoteză) | pagini publice | doar pentru partenerii care publică | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | se citește, dar termenii nu i-am putut verifica complet |
| hotukdeals.com | UK | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | fără clauză găsită despre citirea automată | nu se vede | gratuit | mică | mic | merge, dar din UK se plătesc vamă și TVA: nu merită |
| aurena.at | AT | licitații | echipamente, lichidări | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| sparhamster.at | AT | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da | da | permite | nu i-am putut verifica complet | de aflat | gratuit | mică | necunoscut | nu acum: întâi termenii |
| 2dehands.be | BE | anunțuri | general | mediu (ipoteză) | pagini publice | doar pentru parteneri | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| auctelia.com | BE | lichidări | echipamente | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| bazar.bg | BG | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| exdrazby.cz | CZ | executări | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| portaldrazeb.cz | CZ | executări | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| backmarket.de | DE | refurbished | telefoane, laptopuri | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| dealbunny.de | DE | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| hood.de | DE | marketplace | general | mic (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| markt.de | DE | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | interzic citirea cu programe fără acord scris | da | gratuit | mare | mare | nu: termenii interzic |
| monsterdealz.de | DE | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | da, blog | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| netbid.com | DE | licitații | echipamente | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| notebooksbilliger.de | DE | magazin, B-Ware | electronice | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| restposten.de | DE | lichidări B2B | stocuri | mare, dar cere firmă și depozit (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| shpock.com | DE/AT | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| zentrada.com | DE/UE | angro | stocuri | mic (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| escrapalia.com | ES | licitații | utilaje, auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| huutokaupat.com | FI | licitații | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| tori.fi | FI | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| swappie.com | FI/UE | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| agorastore.fr | FR | licitații publice | auto, echipamente | mare la ANABI, în rest ipoteză | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| certideal.com | FR | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| encheres-domaine.gouv.fr | FR | licitații publice | auto, electronice | mare la ANABI, în rest ipoteză | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| njuskalo.hr | HR | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| arveres.mbvk.hu | HU | executări | general, auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| hardverapro.hu | HU | anunțuri | electronice, PC | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| astegiudiziarie.it | IT | licitații judiciare | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | interzic descărcarea automată în masă | da | gratuit | mare | mare | nu: termenii interzic |
| pepper.it | IT | comunitate de oferte | produse noi | mic azi: 0 din 425 profitabile | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| pvp.giustizia.it | IT | licitații judiciare | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| ss.com | LV | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| gaspedaal.nl | NL | anunțuri auto | auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| marktplaats.nl | NL | anunțuri | general | mediu (ipoteză) | pagini publice | doar pentru parteneri | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| toolnation.nl | NL | magazin | scule | mic (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| allegrolokalnie.pl | PL | anunțuri | general | mediu (ipoteză) | pagini publice | doar pentru vânzători | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| amanet.ro | RO | amanet | general | mediu (ipoteză) | pagini publice | nu am găsit | da, blog | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| buyback.ro | RO | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | da, blog | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| lichidaristoc.ro | RO | lichidări | stocuri | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| posta-romana.ro | RO | licitații | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | interzic extragerea automată fără acord scris | da | gratuit | mare | mare | nu: termenii interzic |
| resigilate.ro | RO | resigilate | electronice | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| rewise.ro | RO | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| yellowstore.ro | RO | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | pagini publice | nu am găsit | nu | nu | permite | interzic orice mijloc automat | da | gratuit | mare | mare | nu: termenii interzic |
| blocket.se | SE | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| kvd.se | SE | licitații | auto | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| psauction.se | SE | licitații | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| bolha.com | SI | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| autobazar.eu | SK | anunțuri auto | auto | mediu (ipoteză) | pagini publice | nu am găsit | da, blog | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| bazos.sk | SK | anunțuri | general | mediu (ipoteză) | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| autoline.ro | UE | anunțuri utilaje | utilaje | mic pentru tine | pagini publice | nu am găsit | nu | da | permite | interzic programele automate fără acord scris | da | gratuit | mare | mare | nu: termenii interzic |
| jobalots.com | UK | lichidări | loturi, retururi | mediu (ipoteză) | pagini publice | nu am găsit | nu | da | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| webuy.com | UK/UE | second-hand | telefoane, console | mic: măsurat la Used Products | pagini publice | nu am găsit | nu | nu | permite | nu i-am putut verifica complet | de aflat | gratuit | medie | necunoscut | nu acum: întâi termenii |
| willhaben.at | AT | anunțuri | general | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| cars.bg | BG | anunțuri auto | auto | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| sales.nra.bg | BG | licitații fiscale | general, auto | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| aukro.cz | CZ | licitații C2C | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| sauto.cz | CZ | anunțuri auto | auto | mediu (ipoteză) | robots.txt interzice | nu am găsit | — | nu | interzice | — | — | — | mare | mare | nu: blocată |
| sbazar.cz | CZ | anunțuri | general | mediu (ipoteză) | robots.txt interzice | nu am găsit | — | da | interzice | — | — | — | mare | mare | nu: blocată |
| asgoodasnew.de | DE | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| clevertronic.de | DE | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| contorion.de | DE | magazin | scule | mic (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| dechow.de | DE | licitații | echipamente | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| fixami.de | DE | magazin | scule | mic (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| green-panda.de | DE | refurbished | laptopuri | mic: măsurat la afbshop, peste OLX | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| quoka.de | DE | anunțuri | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | da | permite | — | — | — | mare | mare | nu: blocată |
| rebuy.de | DE | refurbished | telefoane, console | mic: măsurat la afbshop, peste OLX | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| svh24.de | DE | magazin | scule | mic (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| justiz-auktion.de | DE/AT | licitații publice | general, auto | mare la ANABI, în rest ipoteză | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| zentrada.ro | DE/UE | angro | stocuri | mic (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| osta.ee | EE | licitații C2C | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| milanuncios.com | ES | anunțuri | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | nu | permite | — | — | — | mare | mare | nu: blocată |
| subastas.boe.es | ES | licitații publice | general | mare la ANABI, în rest ipoteză | robots.txt interzice | nu am găsit | — | nu | interzice | — | — | — | mare | mare | nu: blocată |
| interencheres.com | FR | licitații | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| recommerce.com | FR | refurbished | telefoane | mic: măsurat la afbshop, peste OLX | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| hasznaltauto.hu | HU | anunțuri auto | auto | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | da | permite | — | — | — | mare | mare | nu: blocată |
| jofogas.hu | HU | anunțuri | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | da | permite | — | — | — | mare | mare | nu: blocată |
| adverts.ie | IE | anunțuri | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| gobid.it | IT | licitații | echipamente, auto | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| industrialdiscount.it | IT | licitații | echipamente | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| subito.it | IT | anunțuri | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| skelbiu.lt | LT | anunțuri | general | mediu (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| otomoto.pl | PL | anunțuri auto | auto | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| bucharestairports.ro | RO | obiecte pierdute | general | mic (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| executari.ro | RO | executări | general | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| licitatii-executari.ro | RO | executări | general | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| paletiretur.ro | RO | lichidări | paleți | mediu (ipoteză) | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| secondgsm.ro | RO | second-hand | telefoane | mic: măsurat la Used Products | nu răspunde | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
| bstock.com | US/UE | lichidări B2B | retururi, paleți | mare, dar cere firmă și depozit (ipoteză) | refuză roboții (HTTP 403) | nu am găsit | — | da | permite | — | — | — | mare | mare | nu: blocată |
| machinio.com | US/UE | anunțuri utilaje | utilaje | mic pentru tine | refuză roboții (HTTP 403) | nu am găsit | — | — | necitit | — | — | — | mare | mare | nu: blocată |
