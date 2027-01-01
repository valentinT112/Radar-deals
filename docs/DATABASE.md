# Baza de date

SQLite (`data/radar.db`, ignorat de git). Se salvează criptat (Fernet, cheie derivată din `TELEGRAM_TOKEN`) pe ramura
`data`, ca un singur commit suprascris: repo-ul e public și nu trebuie să conțină anunțuri în clar, iar istoricul git nu crește.

| Tabel | Conținut | Indecși |
|---|---|---|
| `listings` | un rând per anunț: sursă, URL, titlu, preț primul/ultimul/minim, amprentă, marcă/model/stare, prețul la care s-a trimis alerta | id (PK), fingerprint, url, (search, last_seen), (brand, model) |
| `listing_snapshots` | istoricul prețului | (listing_id, ts) |
| `deal_analyses` | fiecare analiză: mediană, revânzare prudentă, comparabile, încredere, tipul dovezii, profit, ROI, scor, versiunea scorului, motive de respingere, clasa și scorul nou, **dovezile** (max. 10 URL-uri + prețuri), ipotezele de cost | (score, ts), listing_id |
| `deal_feedback` | good / false / false_reason / save / bought / ignore | (action, ts) |
| `purchases`, `sales` | cumpărări și vânzări reale, cu costuri și comisioane; profitul estimat e păstrat separat de cel realizat | – |
| `products`, `product_prices` | catalogul: fiecare produs și prețul lui pe zile (p25, mediană, p75), pe stări | fp |
| `survey` | anunțuri verificate dacă mai sunt active: de aici vine viteza de vânzare | fp |
| `product_flow` | câte anunțuri la fel sunt active și câte apar pe săptămână | fp |
| `follow` | anunțurile cărora le lipsește puțin până la prag: când le-am recitit și dacă au dispărut | id |
| `paper` | cumpărările pe hârtie ale laboratorului și rezultatul lor | (strategy, listing_id), (closed, day) |
| `source_finds` | site-urile găsite de căutător, ce am aflat și ce ai hotărât | domain |
| `sellers` | vânzătorii marcați de tine ca falși: un semn fără nume (HMAC), din care nu se poate afla contul | k |
| `ai_log` | ce a răspuns AI-ul, citatele inventate și costul | ts |
| `decizii` | propunerile botului și ce ai hotărât | (status, ts) |
| `scan_runs` | per scanare: căutări, anunțuri, noi, scăderi de preț, analize, alerte, erori | – |

Datele vânzătorilor (nume, telefon) nu se colectează. Rândurile vechi nu se șterg, trec în arhivă
(`radar/archive.py`), pe ramuri `arhiva-*` criptate.

Sănătatea surselor, setările și lista de salvate stau în `state.json` (tot criptat pe ramura `data`).
