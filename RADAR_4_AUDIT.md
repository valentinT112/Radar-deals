# Radar Deals 4.0 – auditul dinaintea platformei web

2 ianuarie 2027, pe codul real (commit `6d61b36`, 15.264 linii, 1.604 teste). Nimic nu s-a modificat în timpul auditului.

## Ce există și se refolosește

| Cerință 4.0 | Ce avem | Ce lipsește |
|---|---|---|
| Dashboard | `radar/dashboard.py`: `collect()` adună deja ofertele, prețurile, banii, sursele, laboratorul. Azi iese ca fișier HTML pe Telegram | un server care să dea aceleași date la cerere, autentificare, căutare vie |
| Product Matching | `identify`, `compare`, `variant`, `titles` | nimic: se cheamă direct |
| Price Intelligence | `pricing`, `analyze.market_prices`, `catalog`, `resale` | un răspuns structurat; `/pret` dă azi doar text |
| Import | `scanner.import_cmd`: link OLX/Autovit sau „preț + titlu” | text copiat, formular, poze, extensie; răspuns structurat |
| Tranzacții | `capital.py` (calcul) + jurnalul din starea botului (`/cumparat`, `/cost`, `/vandut`, `/pierdut`) | stările dinaintea cumpărării, prețul de listare, costuri pe feluri, editare |
| Watchlist | `st["watchlist"]`, urmărită zilnic de bot | adăugare din afara Telegramului |
| Cercetare | `opportunity`, `discover`, `catalog.moved`, `lab`, `reports` | rapoarte cu surse și încredere pe fiecare concluzie |
| Poze | nimic | tot |
| Notificări | Telegram | web push |
| Backup | `backup.py`: copii zilnice și săptămânale, verificate | datele introduse pe web |

## Datele

- `data/radar.db` (SQLite, ~70.000 de anunțuri) și `state.json` (setări, jurnal, urmărite). Botul e **singurul** care scrie în ele.
- La fiecare ~20 de minute, ambele pleacă **criptate** pe ramura `data`, ca un singur commit suprascris.
- Nu există niciun API HTTP. Botul nu ascultă pe niciun port.

## Ce limitează proiectul

1. **GitHub Actions nu poate găzdui un site.** Botul rulează gratuit acolo, dar platforma web are nevoie de un loc al ei.
2. **Două programe nu pot scrie în aceeași memorie.** Botul se oprește singur dacă vede că altcineva a scris pe ramura `data`. Un server care scrie direct acolo ar opri botul.
3. **Jurnalul folosește numărul de ordine** (`/vandut 1 3100`). Sincronizarea nu are voie să schimbe ordinea.
4. **OLX nu permite redistribuirea.** Platforma e privată, cu un singur proprietar; nimic din ea nu e public.
5. **Secretele GitHub nu se pot citi înapoi.** Pe server, tokenul îl pune proprietarul.

## Hotărâri

| Întrebare | Hotărâre | De ce |
|---|---|---|
| Unde stă motorul | rămâne unul singur; API-ul îl importă | fără cod dublat |
| Cum ajung datele la web | web-ul aduce **o copie** a memoriei de pe ramura `data` și doar o citește | botul poate rămâne gratuit pe GitHub |
| Cum ajung datele înapoi la bot | un **registru de evenimente** (`ledger`), pe ramura separată `app`, scrisă doar de web | fiecare parte scrie doar la ea; unirea nu poate pierde nimic |
| API | FastAPI | verifică datele primite; botul nu depinde de el |
| Interfață | module JavaScript fără pas de construire, nu React/Next | un singur utilizator, 12 ecrane; fără Node pe server și fără sute de pachete de actualizat. Se poate schimba mai târziu: interfața vorbește doar cu API-ul |
| Bază | SQLite, nu PostgreSQL | un utilizator, 70.000 de rânduri, interogări sub o secundă. PostgreSQL ar cere memorie și backup în plus, fără câștig |

## Riscuri

- Autentificarea e nouă: o greșeală acolo expune banii și căutările tale. Cere teste separate.
- Analiza pozelor și cercetarea cu AI costă la fiecare folosire. Rămân oprite până la aprobare.
- Fără server, platforma merge doar pe calculatorul pe care o pornești.
