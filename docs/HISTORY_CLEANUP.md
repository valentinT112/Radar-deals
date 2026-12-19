# Curățarea istoricului git (19.12.2026)

## Ce s-a eliminat

Fișierul `state.json` (memoria botului în clar), din **toate** commiturile ramurii `main`, cu `git filter-repo --path state.json --invert-paths`.

- 32 de versiuni eliminate. Commiturile automate care modificau doar acest fișier au dispărut: `main` are acum 41 de commituri, față de 71.
- Arborele actual al aplicației e identic bit cu bit (tree `b12dc7d…`). Toate cele 104 versiuni istorice ale celorlalte fișiere sunt păstrate.
- Ramura `data` (memoria criptată) nu a fost atinsă.

## Ce conținea state.json

| Informație | Sensibilitate |
|---|---|
| Linkuri, titluri, prețuri și orașe din anunțuri OLX/Autovit (`seen`, `prices`, `top`, `fb_ctx`) | conținut terț; termenii OLX interzic redistribuirea |
| 3 numere de telefon ale unor vânzători, incluse de ei în titlul (și deci în linkul) anunțului | date personale ale unor terți (publice pe OLX) |
| ID-ul de utilizator Telegram al proprietarului | identificator personal, nu e o credențială |
| Zona de căutare inițială (Pitești + 50 km) | date de localizare aproximativă |
| ID-ul și numele canalului public @oferte_radar_ro | public oricum |
| `tg_offset`, contoare, stare internă | nesensibile |

**Nu** s-au găsit tokenuri Telegram, chei GitHub/Anthropic/AWS, chei private, parole, adrese de email sau linkuri de feed cu chei,
nici în `state.json`, nici în celelalte fișiere din istoric (scanare completă a tuturor obiectelor git).
Rotirea credențialelor nu e necesară.

## Verificări

- Backup complet: `git clone --mirror` plus bundle `backup-radar-deals-20261219-0218.bundle`
  (sha256 `a61ff8bb…52a`, 2,0 MB). Verificat cu `git fsck` și prin restaurare de test.
- Înainte de push: fără forkuri, PR-uri, taguri sau protecții de ramură; `main` remote = backup.
  Rularea activă a botului nu avea `state.json` și scrie doar pe `data`.
- Push: `git push --force-with-lease=main:33960b4`, doar pe `main`.
- După push: o clonă publică nouă are 0 commituri cu `state.json`. Cele 37 de teste trec. Botul a continuat să salveze pe `data`.

## Riscuri reziduale

1. **Commiturile vechi rămân accesibile pe GitHub după SHA** (ex. `/commit/ab71277`), până când GitHub le șterge din cache.
   Ca să fie eliminate definitiv, proprietarul trebuie să ceară GitHub Support eliminarea datelor sensibile (cached views),
   indicând repo-ul și SHA-urile vechi.
2. Oricine a clonat repo-ul înainte de 19.12.2026 păstrează local istoricul vechi. Forkuri: 0 la momentul curățării.
3. Logurile GitHub Actions rămân, dar conțin doar numele căutărilor și numere, nu anunțuri.
4. Numele autorului din commituri („Tacu Valentin”) e metadată git normală; nu a fost modificat.
