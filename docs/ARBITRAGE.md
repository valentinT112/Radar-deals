# Cumperi în altă parte, vinzi în România

Cod: `radar/landed.py` (costul până la tine), `radar/arbitrage.py` (compararea cu piața), comanda `/aduc`.

## Ce se calculează

`preț acolo → lei (curs BNR) + schimbul băncii + TVA + vamă + comision + transport + rezervă de retur și garanție = prețul la tine`

Abia prețul ăsta se compară cu anunțurile identice de pe OLX, cu aceleași reguli și clase ca la orice ofertă. Ce e estimare scrie „estimare” lângă sumă.

| Situație | TVA | Vamă | Altele |
|---|---|---|---|
| Magazin din UE | TVA-ul României, 21%; dacă acolo e mai mic, se adaugă diferența | nu | transport 15 / 25 / 70 € (mic / mediu / mare); 3% rezervă de retur |
| Particular din UE | nu se adaugă | nu | plată cu protecție; 3% rezervă |
| Licitație din UE | la preț și la comision | nu | comisionul casei; fără garanție și retur |
| Mașină din UE | nu, la mașini rulate | nu | 600 € platformă, 770 lei RAR, 116 lei certificat și plăcuțe, 150 lei ITP, 500 lei asigurare și traduceri |
| Colet din afara UE, până la 150 € | 21% | 3 € + 2 € pe fiecare articol | garanția e greu de folosit |
| Colet din afara UE, peste 150 € | 21% | după produs (0% telefoane, laptopuri, console; 14% biciclete) | ~60 lei vămuirea la curier |

Amazon livrează gratuit în România de la 49 €, doar la produsele livrate de Amazon. La orice alt magazin oferta rămâne clasa C, cu „verifică dacă livrează în România”.

## De unde sunt regulile (verificate la 1 ianuarie 2027)

- TVA 21% și taxele pe colete: [facetotibanii.ro](https://facetotibanii.ro/taxa-colete-din-afara-ue-temu-shein-aliexpress/), [cloudcart.com](https://cloudcart.com/ro/blog/taxa-colete-china-vama). Taxa românească de 25 de lei pe colet **nu se mai aplică** de la 1 noiembrie 2026.
- Costurile pentru o mașină din Germania: [folositor.ro](https://folositor.ro/ghid/rar-masina-germania), [import auto](https://folositor.ro/ghid/import-auto-germania).
- Livrarea Amazon: [mobilissimo.ro](https://www.mobilissimo.ro/stiri-diverse/amazon-de-ofera-livrare-gratuita-in-romania-pentru-orice-comanda-de-minim-49-de-euro).

Regulile se schimbă: se verifică din nou o dată la câteva luni. Data ultimei verificări apare în răspunsul la `/aduc`.

## Obligații când vinzi ca să câștigi

Asta nu e consultanță fiscală; întreabă un contabil înainte să crești.

- Cumpărarea repetată ca să revinzi e comerț, nu vânzare de lucruri personale: cere PFA sau firmă ([economedia.ro](https://economedia.ro/?p=294991), [financiarul.ro](https://financiarul.ro/economie/pragurile-dac7-pe-olx-si-vinted-sunt-30-de-vanzari-si-2-000-de-euro/)).
- Platformele raportează la ANAF vânzătorii cu cel puțin 30 de tranzacții sau peste 2.000 € pe an ([economedia.ro](https://economedia.ro/ey-romania-despre-vanzarea-bunurilor-personale-cand-devine-un-business.html)).
- Scutirea de TVA pentru firme mici merge până la 395.000 lei pe an ([ANAF, OG 22/2025](https://static.anaf.ro/static/10/Anaf/legislatie/OG_22_2025.pdf)).

## Ce am măsurat

| Traseu | Probă | Rezultat |
|---|---|---|
| UE → România, produse noi | 425 + 141 de oferte din 6–7 țări | 0 profitabile |
| Germania → România, laptopuri refurbished (afbshop) | 60 de produse, 10 comparate | 9 mai scumpe decât pe OLX, una la limită, pe minus după transport |
| Magazine second-hand din România → OLX | Used Products: 60 de produse, 6 comparate; refurbished.ro: 58, 15 comparate | 0 profitabile |
| Licitațiile statului → OLX / Autovit | 14 deschise, 2 mașini comparate | pornesc de la 25% și 50% din piață |
| Licitații UE (Vavato, Troostwijk, Surplex) | sursă activă din decembrie | doar loturi care trec pragurile, cu comision și TVA |

## Din România în Europa și între orașe (3.0)

- `/trimit 1200 300 eur germania iphone 14 128gb`: cumperi aici, vinzi acolo. Scade transportul (20 €, estimare), comisionul platformei (12%, estimare), schimbul valutar, rezerva de retur și banii blocați. Prețul de acolo îl dai tu: nu avem o sursă legală cu prețuri second-hand din alte țări.
- **Măsurat:** din 840 de oferte europene, 36 s-au putut compara cu piața de aici. În niciun sens nu a ieșit un câștig peste praguri. Singura excepție era o confuzie între două generații de Apple TV.
- **Costul timpului:** `/aduc` și `/trimit` socotesc 1% pe lună pentru banii blocați, pe durata măsurată a categoriei. Depozitarea e zero cât ții marfa acasă.
- **Între orașe** (`opportunity.regional`): unde se cere mai puțin, unde se cere mai mult, câți km sunt până acolo și linkurile celor mai ieftine.

## Între orașe din România (măsurat la 1 ianuarie 2027)

Pe 10.707 anunțuri cu produse folosite, comparate fiecare cu prețul obișnuit al aceluiași produs în toată țara:

| Zona | Față de restul țării |
|---|---|
| București și Ilfov, Argeș, Constanța, Brașov, Ploiești, Arad, Sibiu, Suceava | 0% |
| Oradea, Timiș, Cluj | +2–3% |
| Târgu Mureș | +6% (±2) |
| Iași, Galați, Buzău, Râmnicu Vâlcea, Bacău | −2–3% |

**Concluzia:** pe OLX prețul e național. Diferențele sunt mai mici decât transportul, deci nu există un arbitraj între orașe ca regulă, doar anunțuri ieftine, oriunde ar fi ele. De aceea `/oportunitati` cere acum dovezi mult mai tari înainte să propună un oraș. Pentru Argeș, prețul pieței folosit de bot e cel bun: 0% (±1,6).
