# Deploy

**Producție (actual):** GitHub Actions, repo public.
- Workflow-ul `scan.yml` rulează daemonul 340 de minute, apoi se repornește singur.
- `schedule` la 30 de minute repornește lanțul dacă se oprește.
- `concurrency: radar` împiedică două instanțe simultane.
- Secrete: `TELEGRAM_TOKEN` (obligatoriu), `TELEGRAM_CHAT_ID` și `ANTHROPIC_API_KEY` (opționale).

**Server propriu (pregătit, nepornit):** [deploy/README.md](../deploy/README.md) – când merită, costuri, pași, întoarcere. Memoria rămâne pe aceeași ramură criptată.

**Persistență:**
- La pornire: `git fetch origin data`, apoi decriptarea în `data/`.
- După fiecare scanare: criptare și un commit nou, fără părinte, împins forțat pe `data`. Ramura are mereu un singur commit.
- La prima rulare: migrare automată din vechiul `state.json`, care e apoi scos din ramura principală.

- Dacă două copii ale botului rulează deodată, a doua care salvează observă și se oprește, fără să suprascrie.
- Copii de siguranță: 3 pe zile, 2 pe săptămâni, fiecare restaurată de probă. Revenire: Actions → „Restaurează memoria”, cu numele copiei.

**Între scanări:** la ~10 minute după ce categoriile au fost citite, încă o trecere prin prima pagină a fiecăreia; ofertele A și B pleacă atunci.

**Teste:** `tests.yml` rulează pytest la fiecare modificare de cod.

**Pe PC (alternativă):** `python scanner.py --loop 20`, cu `TELEGRAM_TOKEN` setat; memoria rămâne în `data/`, necriptată.

**Probleme frecvente:**
- **Nu primesc nimic.** Verifică `/status`, `/surse`, apoi `/setari`: pragurile pot fi prea stricte.
- **Mesajul „Nu pot decripta”.** Tokenul s-a schimbat. Istoricul pornește de la zero; setările se refac cu comenzi.
- **O sursă e TEMPORARILY_UNAVAILABLE.** Circuit breaker-ul o reia automat (backoff până la 24h).
