# Telegram

Configurare: tokenul de la @BotFather devine secretul `TELEGRAM_TOKEN`. Botul răspunde doar proprietarului.

**Alertă** (scurtă, cu detaliile pliate sub „Cum am calculat”):
- clasa (🟢 A/B, 🟡 C) și scorul; produsul; sursa și linkul;
- prețul, la cât se revinde prudent, profitul net, ROI;
- încrederea și câte produse identice au fost comparate;
- de ce e o oportunitate;
- ⏳ cât de ușor se vinde: șansa în 30 de zile, câți vând mai ieftin;
- 🎲 câștigul dacă merge bine, normal și dacă stă;
- ⚠️ riscul pe cinci părți: produs, vânzător, tranzacție, drum, piață;
- 📉 „Îl urmăream”: era prea scump cu puțin, iar vânzătorul tocmai a lăsat prețul;
- la clasa C: ce ai de lămurit cu vânzătorul.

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
| /dashboard | tabloul de bord, trimis ca fișier: 14 secțiuni, 11 filtre, grafice; se deschide în browser, fără internet |
| /import | analiză manuală |
| /pret PRODUS | cele șapte prețuri, în câte zile pleacă și tendința |
| /palet | calculatorul de paleți; merge și cu coduri de bare |
| /cauta, /lista, /sterge | căutările tale |
| /prag, /zona, /pilot | reducere minimă, zonă, pilot automat |
| /cumparat, /vandut N PREȚ [COMISION], /profit | jurnalul de profit, cu câștigul net |
| /cost N LEI ce, /pierdut N | cheltuieli pe produs; produs pierdut sau de aruncat |
| /stoc, /capital [SUMA] | ce ai nevândut; bani liberi, investiți, câștigați |
| /simulare [SUMA] | ce ar fi adus alertele trecute cu 1.000, 5.000, 10.000 lei (estimare) |
| /aduc 300 eur germania iphone 14 128gb | cât te costă până la tine din altă țară și la cât s-ar vinde aici |
| /trimit 1200 300 eur germania iphone 14 | invers: cumperi aici, vinzi acolo, cu toate costurile |
| /alege 5000 | pe ce oferte de acum să pui banii; /alege 5000 1000/250/10 3000/600/60 compară ce scrii tu |
| /bilant | câștigul real pe categorii, surse și țări; estimat față de realizat |
| /laborator | strategii noi încercate pe hârtie |
| /surse_noi | site-urile găsite și verificate singur, cu ✅ și ❌ |
| /evolutie PRODUS | cum s-a mișcat prețul, zi cu zi |
| /subevaluate, /oportunitati | ce apare des sub piață; idei noi, cu dovezi |
| /propuneri, /decizii [anuleaza N] | ce propune botul și ce ai hotărât |
| /feed | adaugi un feed 2Performant |
| /status | ultima scanare |

**Mesaje programate:** dimineața (ce s-a găsit peste noapte), seara (cele mai bune 3, cu vot), duminica după 18 raportul săptămânii: alerte pe clase, precizie, bani, ce a învățat botul, oportunități noi.

**Oferte trimise:** la 24 și la 72 de ore verific dacă mai sunt active. Dacă vânzătorul a lăsat prețul cu cel puțin 5%, primești un mesaj, o singură dată; nu și la cele marcate 👎, 🙈 sau 🛒.

**Produse salvate (⭐):** verificate de două ori pe zi; primești un mesaj când prețul scade cu cel puțin 3% (minimum 30 de lei). `/salvate` arată și care nu mai sunt active.

**Licitații UE:** alertă 🇪🇺 cu oferta curentă, ora de închidere, costul total estimat (comision + TVA + transport), revânzarea pe OLX și oferta maximă recomandată.

**Limite:**
- max. 15 alerte pe scanare, 2 pe același produs și 20 pe oră (`/setari ora 10`);
- din ele, cel mult 4 pe oră „de verificat” și 3 „de reparat”; restul așteaptă la rând, cele mai bune întâi; noaptea pleacă doar cele care așteaptă de cel mult 2 ore, celelalte dimineața, după ce le recitesc;
- canalul public primește doar surse care permit publicarea (insolvență, magazine, feed-uri), niciodată OLX/Autovit.

## Categorii în chatul privat (24.12.2026)
Botul folosește subiectele Telegram (topics) din chatul privat: 12 categorii, create singure la pornire (`radar/topics.py`). Alertele sunt scurte, iar calculul stă pliat sub „Cum am calculat”.
Între 23 și 8 mesajele vin fără sunet. Dacă subiectele sunt oprite din BotFather, mesajele merg toate la un loc, ca înainte.

## Prieteni invitați
`/invita` dă un link valabil o singură dată, 48 de ore (`radar/friends.py`). Maximum 3 prieteni. Primesc aceleași alerte pe categorii, dar nu rezumatul, avertismentele tehnice sau setările. Pot folosi doar `/pret`, `/compar` (20 pe zi) și `/iesi`. Butonul „🙋 O iau eu” apare la alertele cu un singur produs, doar când există cel puțin un prieten.
