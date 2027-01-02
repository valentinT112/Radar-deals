# Integrări de surse

Cum adaugi o sursă: o intrare în `REGISTRY` (radar/sources.py), un model de link în `AD_LINK` și un parser în `get_listings` (scanner.py). Sursa primește automat sănătate, circuit breaker, deduplicare și analiză.


Statutul vine din `radar/sources.py`. **ACTIVE** = a trecut un test real de colectare (vezi TEST_REPORT.md).
Nu se ocolesc CAPTCHA, autentificări, Cloudflare sau limite de acces.

| Sursă | Statut | Metodă | Public? | Observații |
|---|---|---|---|---|
| OLX România | ACTIVE | pagini publice de căutare permise de robots.txt | nu | API-ul oficial e doar pentru parteneri; termenii interzic redistribuirea → doar alerte private |
| Autovit | ACTIVE | pagini publice permise de robots.txt | nu | idem |
| licitatii-insolventa.ro | ACTIVE | pagini publice | da | vânzări publice prin lege |
| Promoții magazine (Noriel, librarie.net) | ACTIVE | pagini publice de promoții | da | linkuri de afiliat 2Performant |
| Feed-uri 2Performant (9 magazine, ~68k produse) | FEED_AVAILABLE | CSV oficial de afiliat | da | se activează cu `/feed <link>` în bot |
| eMAG | DISABLED | – | – | colectarea e interzisă; fără feed aprobat |
| Facebook Marketplace | AUTHORIZATION_REQUIRED | import manual | – | fără API public pentru Marketplace |
| Vinted | MANUAL_IMPORT | `/import PREȚ titlu` | – | fără API public; termenii interzic scraping-ul |
| Publi24, Okazii | DISABLED | import manual | – | termenii interzic colectarea automată |
| Storia | DISABLED | – | – | imobiliare, în afara scopului |
| Amazon / B-Stock | APPROVAL_REQUIRED | – | – | necesită firmă cu cod de TVA |
| Merkandi | TEMPORARILY_UNAVAILABLE | `/palet` | – | Cloudflare 403 pentru boți, testat 19.12.2026 |
| eLicitații ANAF | MANUAL_IMPORT | – | – | termenii nu permit monitorizare automată |

Orice sursă fără integrare automată se poate analiza cu `/import LINK` (doar sursele ACTIVE) sau `/import PREȚ titlu`.

## Surse automate (23.12.2026)
- **2Performant** (`radar/twoperformant.py`): email + parolă din secretele `TWOP_EMAIL`, `TWOP_PASSWORD`; tokenul stă doar în memorie. La 6 ore caută magazine aprobate noi; citește 30 de pagini de produse pe scanare și continuă de unde a rămas.
- **Crawler** (`radar/crawler.py`): `/site domeniu`. robots.txt → sitemap → JSON-LD/microdata. Se oprește la 401/403/429 și la verificări anti-robot, cu pauză crescătoare. Rezultatele sunt private, în afară de magazinele afiliate.
- **RSS public** (`radar/public_feeds.py`): Gadget.ro, Fly4free, GamerPower, mydealz, Dealabs. Doar în botul privat. API-urile GamerPower și CheapShark nu sunt folosite: robots.txt interzice `/api`.
- **Memoria de prețuri** (`radar/shopdb.py`): o reducere se anunță doar cu minimum 7 zile de istoric, sub minimul pe 30 de zile și cu minimum 20% sub mediană.

## Newslettere (opțional)
O căsuță de email făcută doar pentru magazine, citită prin IMAP numai în citire, o dată pe oră. Se citesc doar mesajele cu dezabonare (newslettere); linkurile din ele nu se deschid.
Secrete GitHub: `MAIL_USER` (adresa) și `MAIL_PASS` (parola pentru aplicații, nu parola contului). Fără ele, funcția e oprită. Rezultatele merg doar în botul privat.

## dealster.ro și chilipiri.ro (verificate 24.12.2026)
- **dealster.ro: ACTIVE, doar privat.** RSS public (`/rss.xml`), robots.txt permite `/deal/…` și interzice `/api`; termenii nu au clauze despre citire automată. O dată pe oră, cel mult 10 pagini.
- **chilipiri.ro: nefolosit.** Citirea e permisă, dar cele mai noi oferte aveau 2 luni.
- **Surse auto verificate (28.12.2026):** MasterBid – termenii interzic extragerea automată, iar persoanele fizice nu pot licita. Das WeltAuto – termenii interzic copierea cu roboți. Autonom, BT Leasing, Renew, Autoklass – acces blocat (403). Direktcar – robots.txt nu ne permite termenii. Auto Rulate Leasing – permis, dar 186 din 236 de mașini erau deja pe OLX/Autovit, iar prețurile erau cu ~5% peste piață: nu se integrează.
- **scade.ro (24.12.2026): ACTIVE, doar privat.** robots.txt nu interzice nimic; termenii limitează doar accesul automat abuziv, iar structura bazei de date e a lor. Citim 3 pagini pe oră, nu le arhivăm lista și trimitem linkul lor.
- **Profitshare (24.12.2026): ACTIVE, doar privat.** Interfața oficială pentru afiliați, doar citire; 40 de pagini pe scanare. Secrete: `PROFITSHARE_USER`, `PROFITSHARE_KEY`. eMAG refuză produsele prin API. Nimic din Profitshare nu merge în canal până nu există acordul lor pentru Telegram.
- **Executări silite, unejr.ro/repes (24.12.2026): ACTIVE, doar privat.** Interfața publică a registrului executorilor judecătorești, fără cont. robots.txt permite; termenii nu au clauze despre citire automată. 8 pagini pe scanare. Nu se păstrează date despre debitori.
- **Imobiliare OLX Argeș (24.12.2026): ACTIVE, doar privat.** Apartamente și terenuri intravilane, comparate pe metru pătrat.

## Audit de prețuri, 31.12.2026

- Prețurile din listele de produse (2Performant, Profitshare) se verifică pe pagina magazinului înainte de orice alertă (`radar/pagecheck.py`). Fără pagină citită, nu se trimite nimic.
- 111 din 112 prețuri citite din 12 magazine corespundeau cu pagina. 17 magazine nu se lasă citite de pe serverul de acum; produsele lor nu mai ajung în alerte de reduceri.
- PCMadd trimite prețul fără TVA și fiecare produs de două ori (rând vechi și rând nou). `price_discounted` din Profitshare e fără TVA; cu TVA corespunde cu pagina (19 din 21 de produse, 02.01.2027), deci se folosește din 02.01.2027, în afară de PCMadd. 56 de magazine apar în cont; 27 dau produse prin API. Cele nelegate (modă, cosmetice, alimente, cadouri, decorațiuni) nu au piață de revânzare măsurabilă pe OLX.
- Cursul BNR vine de la `curs.bnr.ro`, cu BCE ca rezervă.
- Site-uri în afara rețelelor de afiliere, 110 testate: Lensun răspundea la probă, dar a cerut verificare anti-robot la citirea reală, deci a fost scos. Flip (6.2.1 v) interzice citirea în scop comercial neautorizat; Interlink, PowerLaptop, BricoMix, ATVRom, Moto24, ElectronicMarket cer acord scris pentru folosirea conținutului; Anunțul.ro (7.4) interzice preluarea anunțurilor.
- Licitații, 70 de site-uri testate: Zoll-Auktion (§ 8) nu permite refolosirea conținutului fără acord; Autobid, OPENLANE, Ayvens Carmarket, eCarsTrade sunt doar pentru comercianți auto. Rămân active: licitatii-insolventa.ro, registrul UNEJ, Vavato/Troostwijk/Surplex.
- **licitatii-unpir.ro** integrat (`radar/unpir.py`): 7 categorii la 2 ore, doar licitații programate, cu pornirea la cel mult 80% din ce se cere pe OLX/Autovit când piața e cunoscută.
- Paznic (`watch_sources`): scrie în privat când o sursă tace, cursul e vechi sau memoria nu se salvează. Memoria se taie singură peste 70 MB (GitHub refuză peste 100 MB).

## Adăugate la 1 ianuarie 2027

- **ANABI** (`radar/anabi.py`): prima pagină și 5 categorii la 6 ore, plus pagina fiecărei licitații noi (an, kilometri, TVA, garanție, acte, observațiile inspecției). Mașinile se compară cu OLX/Autovit, întâi cu rulaj apropiat. Doar în privat.
- **Fluxurile Pepper** din Germania, Franța, Austria, Polonia, Spania, Olanda (`radar/arbitrage.py`): toate ofertele cu preț, evaluate cu prețul ajuns la tine. Austria, Polonia, Spania și Olanda nu apar în rezumatul zilnic.
- Testate și nefolosite: Used Products, refurbished.ro, afbshop.de (prețuri peste OLX), lapstore.de (doar accesorii în probă), toolnation.nl (429 la citire).
