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
  GA[GitHub Actions<br/>scan.yml, daemon 5h40m] --> SC[scanner.py<br/>planificare, colectare, bot]
  SC -->|pagini publice, robots.txt| SRC[(OLX · Autovit · insolvență · magazine · feed-uri)]
  SC --> N[radar/models.py<br/>normalizare, id, amprentă]
  N --> DB[(radar/db.py<br/>SQLite)]
  SC --> AN[radar/analyze.py]
  AN --> ID[identify.py<br/>marcă, model, stare, riscuri]
  AN --> PR[pricing.py<br/>comparabile, outlieri, încredere]
  AN --> PF[profit.py<br/>cost, comisioane pe canal, ROI]
  AN --> SCO[scoring.py<br/>Deal Score 0-100]
  SC --> TG[Telegram<br/>alerte, butoane, comenzi]
  SC --> DASH[dashboard.py<br/>HTML privat prin /dashboard]
  DB -->|criptat Fernet| BR[(ramura git „data”)]
  SC --> HL[sources.py<br/>registru + sănătate + circuit breaker]
```

## Fluxul unei scanări

1. `plan_searches`: căutările tale, plus pilotul automat prin rotație.
2. Circuit breaker: o sursă cu 3 erori la rând e pusă pe pauză (1h, 2h, 4h… max 24h), iar celelalte continuă.
3. Colectare: doar pagini permise de robots.txt, la 2–3,5 s între cereri.
4. Normalizare și validare (`models.normalize`), apoi `upsert_listing`:
   - anunț nou;
   - **duplicat** (aceeași amprentă: titlu + preț + oraș, cu alt link);
   - **scădere de preț** ≥5%, care repune anunțul în analiză.
5. Analiză: identificare → comparabile potrivite (exact/similar, cele „different” se elimină) → estimare → profit → scor.
6. Filtre: Deal Score, profit net, ROI, încredere, risc ridicat; plus limitele pe scanare, pe oră și pe produs.
7. Alerta se trimite o singură dată pentru același preț (`already_alerted`).
8. Salvare: SQLite și starea, criptate, ca un singur commit suprascris pe ramura `data`.

## Ce nu există (încă)

- API HTTP și dashboard live: dashboard-ul e un fișier HTML generat la cerere și trimis privat pe Telegram.
- Mai mulți utilizatori: botul răspunde doar proprietarului (`TELEGRAM_CHAT_ID`).
- Vânzări încheiate: nicio sursă accesibilă legal nu le oferă, deci estimările se bazează pe prețuri cerute.
