# Telegram

Configurare: tokenul de la @BotFather devine secretul `TELEGRAM_TOKEN`. Botul răspunde doar proprietarului.

**Alertă:**
- clasa și scorul; titlul; sursa și căutarea;
- prețul (și cel vechi, la scăderi);
- revânzarea prudentă, mediana și pragul de sus;
- profitul net, ROI și prețul maxim de plătit;
- încrederea și numărul de comparabile; produsul identificat, starea și accesoriile;
- locația, costurile incluse, riscurile și linkul.

**Butoane:**
- 👍 Bun;
- 👎 Fals, apoi motivul: preț greșit, fals/suspect, cerere slabă, deteriorat, duplicat, profit mic, identificare greșită, altul;
- ⭐ Salvez (`/salvate`);
- 🛒 Cumpărat: intră în jurnal cu profitul estimat; `/vandut N PREȚ` înregistrează profitul realizat;
- 🙈 Ignor.

**Comenzi:**

| Comandă | Ce face |
|---|---|
| /start, /ajutor, /help | ajutor |
| /top | top 10 al zilei |
| /stats | statistici |
| /surse, /sources | starea surselor |
| /salvate, /watchlist | ofertele salvate |
| /pauza, /pause · /porneste, /resume | oprești sau pornești alertele |
| /setari, /settings | pragurile alertelor |
| /dashboard | raportul HTML, trimis ca fișier |
| /import | analiză manuală |
| /pret, /palet | calculatorul de prețuri și paleți |
| /cauta, /lista, /sterge | căutările tale |
| /prag, /zona, /pilot | reducere minimă, zonă, pilot automat |
| /cumparat, /vandut, /profit | jurnalul de profit |
| /feed | adaugi un feed 2Performant |
| /status | ultima scanare |

**Licitații UE:** alertă 🇪🇺 cu oferta curentă, ora de închidere, costul total estimat (comision + TVA + transport), revânzarea pe OLX și oferta maximă recomandată.

**Limite:**
- max. 15 alerte pe scanare, 2 pe același produs și 20 pe oră (`/setari ora 10`);
- canalul public primește doar surse care permit publicarea (insolvență, magazine, feed-uri), niciodată OLX/Autovit.

## Categorii în chatul privat (24.12.2026)
Botul folosește subiectele Telegram (topics) din chatul privat: 12 categorii, create singure la pornire (`radar/topics.py`). Alertele sunt scurte, iar calculul stă pliat sub „Cum am calculat”.
Între 23 și 8 mesajele vin fără sunet. Dacă subiectele sunt oprite din BotFather, mesajele merg toate la un loc, ca înainte.

## Prieteni invitați
`/invita` dă un link valabil o singură dată, 48 de ore (`radar/friends.py`). Maximum 3 prieteni. Primesc aceleași alerte pe categorii, dar nu rezumatul, avertismentele tehnice sau setările. Pot folosi doar `/pret`, `/compar` (20 pe zi) și `/iesi`. Butonul „🙋 O iau eu” apare la alertele cu un singur produs, doar când există cel puțin un prieten.
