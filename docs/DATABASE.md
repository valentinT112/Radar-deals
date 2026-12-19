# Baza de date

SQLite (`data/radar.db`, ignorat de git). Se salvează criptat (Fernet, cheie derivată din `TELEGRAM_TOKEN`) pe ramura
`data`, ca un singur commit suprascris: repo-ul e public și nu trebuie să conțină anunțuri în clar, iar istoricul git nu crește.

| Tabel | Conținut | Indecși |
|---|---|---|
| `listings` | un rând per anunț: sursă, URL, titlu, preț primul/ultimul/minim, amprentă, marcă/model/stare, prețul la care s-a trimis alerta | id (PK), fingerprint, url, (search, last_seen), (brand, model) |
| `listing_snapshots` | istoricul prețului | (listing_id, ts) |
| `deal_analyses` | fiecare analiză: mediană, revânzare prudentă, comparabile, încredere, tipul dovezii, profit, ROI, scor, versiunea scorului, motive de respingere, **dovezile** (max. 10 URL-uri + prețuri), ipotezele de cost | (score, ts), listing_id |
| `deal_feedback` | good / false / false_reason / save / bought / ignore | (action, ts) |
| `purchases`, `sales` | cumpărări și vânzări reale; profitul estimat e păstrat separat de cel realizat | – |
| `scan_runs` | per scanare: căutări, anunțuri, noi, scăderi de preț, analize, alerte, erori | – |

Datele vânzătorilor (nume, telefon) nu se colectează. Curățare automată: anunțurile fără alertă și snapshoturile mai vechi
de 120 de zile se șterg.

Sănătatea surselor, setările și lista de salvate stau în `state.json` (tot criptat pe ramura `data`).
