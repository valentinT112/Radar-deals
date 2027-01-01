# Securitate

- **Secrete:** stau doar în GitHub Secrets. Nu sunt în cod și nu se loghează. `.env.example` nu conține valori.
- **Date colectate:** salvate criptat (Fernet/AES-128 + HMAC), pe ramura `data`.
  - Repo-ul e public, iar termenii OLX interzic redistribuirea, deci nimic nu apare în clar.
  - Logurile Actions (publice) conțin doar numele căutărilor și numere.
  - Istoricul vechi al lui `state.json` a fost eliminat cu git filter-repo pe 19.12.2026; detalii și riscuri reziduale în [HISTORY_CLEANUP.md](HISTORY_CLEANUP.md).
- **Telegram:** comenzile și butoanele sunt acceptate doar de la proprietar (`TELEGRAM_CHAT_ID` sau primul chat).
- **Validare:** prețurile, URL-urile și titlurile sunt validate la normalizare. Comenzile numerice sunt parsate defensiv.
- **Acces la site-uri:** robots.txt verificat la fiecare URL, ritm lent, User-Agent declarat.
  - Fără proxy-uri, fără browser „stealth”, fără ocolirea CAPTCHA/Cloudflare, fără conturi automatizate.
- **Datele vânzătorilor:** nu se colectează nume sau telefoane. Pentru vânzătorii marcați de tine ca falși se păstrează doar un cod din care contul nu se poate afla.
- **Titlurile reale din benchmark** stau criptate în `tests/data/benchmark.bin`; se deschid doar cu tokenul botului.
- **Workflow-uri:** fiecare are scris ce drepturi are; doar `scan.yml` și `restore.yml` pot scrie în depozit.
- **Teste:** `tests/test_security.py` verifică toate regulile de mai sus: comenzi de la străini, jurnalul public, secrete în fișiere, drepturile workflow-urilor, text periculos în tabloul de bord.
