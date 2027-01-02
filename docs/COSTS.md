# Costurile de funcționare

Măsurate la 1 ianuarie 2027. Ținta ta: cel mult 10 € pe lună. Acum: **sub 1 $ pe lună.**

| Ce | Pe lună | De ce așa |
|---|---|---|
| Rulare 24/7 (GitHub Actions) | 0 | Repo-ul e public, deci minutele sunt gratuite. Botul se repornește singur la ~6 ore |
| Baza de date (SQLite, un fișier) | 0 | Un singur proces scrie. Postgres ar cere un server și n-ar face nimic mai repede |
| Coadă, Redis | 0 | Nu există două procese care să-și dea de lucru unul altuia |
| Stocare (memoria criptată, ~52 MB) | 0 | Stă pe o ramură a repo-ului. Botul taie singur de la 70 MB; limita GitHub e 100 |
| AI (Claude Haiku 5.5, citește descrierea ofertelor bune) | ~0,25 $ | 0,0002 $ pe anunț, ~40 pe zi. Se oprește la limita din setări |
| Telegram | 0 | – |
| Monitorizare | 0 | Botul anunță singur sursele căzute, iar GitHub trimite e-mail când pică testele |
| Localități și coordonate (GeoNames) | 0 | Fișier local, licență CC BY 4.0 |

## Ce ar schimba suma

| Dacă | Pe lună în plus |
|---|---|
| Server propriu, când merită (vezi [deploy/README.md](../deploy/README.md)) | 5–7 € |
| AI-ul s-ar uita și la poza principală a ofertelor bune (propunere, nepornită) | sub 1 $, ipoteză |
| Limba, prietenii invitați, mai multe căutări | 0 |

Nimic din tabelul al doilea nu pornește fără acordul tău.

## Platforma web (4.0)

| Ce | Pe lună |
|---|---|
| Pe calculatorul tău | 0 |
| Server OVHcloud VPS-1 sau Hetzner CX23, cu TVA | 5,43 € sau 7,25 € |
| Adresă și certificat HTTPS (sslip.io, Let's Encrypt) | 0 |
| Notificări, copii de siguranță | 0 |
| Analiza pozelor | oprită; se plătește la folosire |

Botul poate rămâne gratuit pe GitHub; serverul îi trebuie doar site-ului.
