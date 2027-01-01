# Arhitectură

## Decizie: Python + GitHub Actions, nu monorepo TypeScript

Specificația propunea TypeScript, Postgres, Redis/BullMQ, Next.js și Docker. Am evaluat migrarea (spec. §3 permite asta) și
am păstrat Python, pentru că:

1. Sistemul existent funcționa deja: colectare OLX/Autovit/insolvență, feed-uri, bot Telegram, canal public.
2. Rulează **gratuit**, 24/7, pe GitHub Actions. Postgres + Redis + un dashboard Next.js cer un server plătit și administrat.
3. O coadă BullMQ nu aduce nimic la volumul actual (~80 de căutări la 20 de minute, un singur proces).
   Fiabilitatea vine din circuit breaker pe sursă, izolarea erorilor, deduplicare idempotentă și repornire automată.

Când volumul o va cere (mai mulți utilizatori, zeci de surse), pachetul `radar/` se poate muta ca atare în spatele unui API.

## Componente

```mermaid
flowchart LR
  GA[GitHub Actions<br/>scan.yml, 5h40m, se repornește singur] --> SC[scanner.py<br/>planificare, citire, bot]
  SRC[(OLX · Autovit · insolvență · UNPIR · ANABI<br/>licitații UE · magazine · RSS UE)] -->|pagini publice, robots.txt| SC
  SC --> ID[identify · titles · brands · details<br/>ce produs e, ce lipsește, contradicții]
  ID --> IX[catalog.py<br/>index în memorie, istoric de preț]
  IX --> PR[analyze · pricing · fakes<br/>șapte prețuri, comparabile identice]
  UE[landed · arbitrage<br/>costul adus din altă țară] --> PR
  PR --> DE[deals.py<br/>scor pe componente, clasa A–D sau REJECT]
  SV[survey · resale<br/>cât de repede se vinde, trei scenarii] --> DE
  DE --> PG[pagina anunțului citită<br/>adcheck, ai opțional]
  PG --> TG[Telegram<br/>alerte, comenzi, butoane]
  TG -->|voturi, cumpărări, vânzări| LE[learning.py<br/>propuneri, doar cu ✅]
  LE --> DE
  SC --> DB[(SQLite, criptat<br/>ramura „data”, copii și arhive)]
  DB --> RE[reports · opportunity · capital · dashboard]
  RE --> TG
```

| Modul | Ce face |
|---|---|
| `identify`, `titles`, `brands`, `details`, `names` | produsul exact din titlu și descriere, amprenta și numele de citit |
| `catalog`, `survey` | index rapid, prețul pe zile, viteza cu care dispar anunțurile |
| `resale` | predicția de revânzare: șansă, zile, concurență, trei scenarii cu câștig net |
| `lab` | strategii noi încercate pe istoric și pe hârtie, fără date din viitor |
| `discover` | caută surse noi, verifică accesul, termenii și prețurile, apoi propune |
| `geo` | localitățile României cu coordonate și costul real al drumului |
| `analyze`, `pricing`, `profit`, `fakes` | comparabile identice, șapte prețuri, costuri, copii |
| `deals`, `scoring` | scorul nou și clasele; scorul vechi a rămas la vehicule |
| `adcheck`, `carcheck`, `ai` | ce ascunde descrierea; AI opțional, doar cu citate dovedite |
| `landed`, `arbitrage` | costul real al unui produs din altă țară |
| `learning`, `capital`, `opportunity`, `reports`, `dashboard` | învățare cu aprobare, bani, idei, rapoarte, tablou |
| `unpir`, `anabi`, `eu_auctions`, `executari`, `imob`, `moto`, `wide`, `public_feeds`, `twoperformant`, `profitshare`, `crawler` | câte un cititor pentru fiecare sursă |
| `backup`, `archive`, `guard`, `sources` | copii verificate, arhivă, memorie, sănătatea surselor |
| `benchmark` | precizia și recall-ul pe titluri reale; setul e criptat, rulează în `benchmark.yml` |

## Fluxul unei scanări

1. Căutările tale, plus cele automate, prin rotație; căutările dedicate merg întâi la ce pare mai ieftin.
2. O sursă cu 3 erori la rând stă pe pauză (1 h, 2 h… cel mult 24 h); celelalte continuă.
3. Citire doar unde permite robots.txt, cu pauză între cereri.
4. Anunț nou, dublură sau preț scăzut? Doar acestea se judecă. Nouă din zece anunțuri din capul listei OLX sunt vechi, „reactualizate”; dacă au reapărut cu cel puțin 3% mai ieftine, se judecă pe loc.
5. Produs → anunțuri identice → șapte prețuri → profit, trei scenarii → scor, clasă și cinci riscuri.
6. Ofertele A și B pleacă **în timpul scanării**: se deschide anunțul, se citește descrierea și se refac toate calculele. C pleacă la sfârșit, cu limită separată.
7. Se trimite o singură dată la același preț. Ce nu încape în limita pe oră rămâne la rând: cele sigure cel mult 6 ore, cele „de verificat” și „de reparat” 12 ore de zi. Noaptea timpul lor nu curge și pleacă doar cele care așteaptă de sub 2 ore; celelalte dimineața, după ce le recitesc. Cu fiecare oră trec mai în spate.
   Când se schimbă regulile (`RULES` din `scanner.py`), anunțurile netrimise din ultimele 48 de ore se judecă din nou, din memorie.
8. La final: 5 anunțuri cărora le lipsește cel mult 15% din preț ca să fie bune se recitesc (fiecare o dată pe zi); dacă vânzătorul a lăsat prețul, se judecă din nou. Apoi catalogul zilei, 12 anunțuri și câteva vehicule verificate pentru viteza de vânzare, laboratorul, propuneri, rapoarte, salvare criptată.
9. Vehiculele respinse la prima vedere se compară din nou cam la opt ore (`wide.second`): între timp s-au strâns altele la fel. Orice pagină recitită aduce și prețul de acum; dacă a scăzut, anunțul se judecă din nou.
   La mașini, înainte de trimitere, o a doua comparație: doar mașini de pe Autovit cu aceeași cutie, caroserie și rulaj apropiat.
10. **Între scanări**, la ~10 minute după citirea categoriilor: încă o trecere prin prima pagină a fiecăreia. Ofertele A și B pleacă atunci, nu după încă 10 minute. Tot atunci se verifică și un site nou (`discover`).

## Ce nu există (încă)

- API HTTP și tablou de bord pe o adresă web: tabloul e un fișier trimis privat, fiindcă are datele tale de bani.
- Mai mulți utilizatori cu setări proprii: prietenii invitați (cel mult 3) primesc aceleași oferte.
- Vânzări încheiate: nicio sursă accesibilă legal nu le oferă, deci estimările se bazează pe prețuri cerute.
