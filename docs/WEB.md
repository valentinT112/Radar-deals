# Platforma web

Un singur motor, mai multe interfețe: site-ul importă `scanner.py` și nu are reguli proprii de preț, profit sau risc.

```
bot (GitHub Actions) ──memoria criptată, ramura „data”──▶ server web ──▶ browser, telefon, extensie
        ▲                                                     │
        └────────registrul criptat, ramura „app”──────────────┘
```

- Botul scrie numai pe `data`, site-ul numai pe `app`. Dacă unul cade, celălalt merge mai departe.
- Site-ul verifică memoria la fiecare minut; botul citește registrul la cel mult 4 minute. O cumpărare notată pe site apare în `/profit`, iar una notată cu 🛒 în Telegram apare pe site.
- Dacă memoria nouă nu se deschide, rămâne ultima bună, iar sus scrie de când sunt datele.

## Pornire

**Pe calculatorul tău, gratuit** (se vede doar de pe el):

```
pip install -r requirements-web.txt
TELEGRAM_TOKEN=... python -m radar.web
```

Deschide http://localhost:8700. Codul pentru prima parolă e scris în fereastra în care ai pornit.

**Pe un server, ca să intri de oriunde:** `sudo bash deploy/install-web.sh`. Fără domeniu propriu folosește `<ip>.sslip.io`, gratuit. Scriptul pune HTTPS, lasă deschise doar SSH, 80 și 443, și actualizează în fiecare noapte; dacă versiunea nouă nu pornește, revine singur la cea dinainte.

Parolă uitată: `sudo -u radar RADAR_WEB_DIR=/var/lib/radar-web /opt/radar-web/.venv/bin/python -m radar.web parola-noua`.

## Pe telefon

Android, Chrome: meniu → Instalează aplicația. Apoi orice anunț se trimite cu Partajează → Radar Deals.
iPhone, Safari: Partajează → Adaugă pe ecranul principal. Notificările merg pe iPhone doar după acest pas.

## Extensia (Chrome, Edge)

Se descarcă din Setări și se încarcă neîmpachetată. Citește pagina doar când apeși pe ea: titlu, preț, descriere, stare, localitate. Textul îl vezi înainte să plece, iar telefoanele și emailurile sunt șterse din el. Nu are acces permanent la niciun site în afară de serverul tău. Cheia ei poate doar să analizeze și să salveze.

Merge și pe site-urile pe care botul nu are voie să le citească singur (Facebook, Vinted, eMAG), fiindcă omul deschide pagina și apasă.

## Ce vede fiecare cifră

- **Câștig estimat** vine din prețuri cerute. **Câștig realizat** vine numai din ce ai notat că ai plătit și ai încasat. Nu se adună niciodată.
- „Cercetare” scrie doar concluzii cu dovezi, surse și încredere. Încrederea nu trece de 80%, fiindcă nicio cifră nu e o vânzare dovedită. Sezonul e numit ipoteză.
- „Poze” e oprit (`vision.enabled: false`). Pornit, separă ce se vede clar, ce e posibil și ce nu se poate afla din poze.

## Copii și recuperare

Registrul, importurile și rapoartele sunt pe ramura `app`, criptate, iar baza serverului are 7 copii locale. Un server nou le ia singur înapoi la prima pornire. Parola, sesiunile și cheile extensiei nu pleacă de pe server: după o mutare pui parolă nouă și faci chei noi.

## Monitorizare

`/health` răspunde 200 cât memoria botului e mai nouă de 6 ore și 503 altfel; nu spune nimic despre conținut.
