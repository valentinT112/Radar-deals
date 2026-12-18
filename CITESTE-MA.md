# Radar Deal-uri: ghid de pornire

Scannerul verifică singur, la fiecare 20 de minute, căutările tale de pe OLX și Autovit. Pe Telegram îți trimite **doar** anunțurile noi care sunt mult sub prețul obișnuit (implicit, cu 25% sub mediana căutării).

Merge gratuit, în cloud, cu GitHub Actions. Calculatorul tău nu trebuie să stea pornit.

---

## Pasul 1: botul de Telegram (5 minute)

1. Instalează Telegram pe telefon.
2. Caută **@BotFather** și scrie `/newbot`.
3. Alege un nume (de exemplu „Radar Deal-uri”) și un username care să se termine în `bot`.
4. BotFather îți dă un **token**, de forma `123456:ABC...`. Păstrează-l secret.
5. Deschide botul tău nou și scrie-i orice, de exemplu „salut”.
6. Deschide în browser adresa de mai jos, cu tokenul tău în loc de `TOKEN`:
   `https://api.telegram.org/botTOKEN/getUpdates`
   În textul care apare, caută `"chat":{"id":` și notează numărul de după el. Acela e **chat id**-ul tău.

## Pasul 2: GitHub (10 minute)

1. Fă-ți cont pe **github.com** și creează un repository nou (butonul **New**).
   - Dacă îl faci **Private**, ai 2.000 de minute gratuite pe lună. Ajung pentru o scanare pe oră (o rulare consumă cam 2 minute).
   - Dacă îl faci **Public**, minutele sunt nelimitate, dar căutările tale se văd. Tokenurile rămân secrete oricum.
2. Încarcă toate fișierele din arhivă (**Add file → Upload files**), inclusiv folderul `.github`.
   Dacă folderul `.github` nu se încarcă (fiind ascuns), creează fișierul manual: **Add file → Create new file**, cu numele `.github/workflows/scan.yml`, și lipește în el conținutul fișierului `scan.yml`.
3. Mergi la **Settings → Secrets and variables → Actions → New repository secret** și adaugă:
   - `TELEGRAM_TOKEN`: tokenul de la BotFather;
   - `TELEGRAM_CHAT_ID` (opțional): numărul de la pasul 1.6. Dacă îl lași gol, scannerul îl află singur, cu condiția să fi apăsat Start în bot.
4. Mergi la **Actions**, activează workflow-urile dacă ți se cere, apoi intră pe **Radar Deal-uri → Run workflow**.

Prima rulare doar **învață prețurile** și nu trimite nimic. De la a doua rulare primești alerte pentru anunțurile noi care sunt chilipiruri.

## Pasul 3: controlul din Telegram

Nu trebuie să cauți nimic. **Pilotul automat** verifică singur, pe rând, 67 de produse care se revând ușor (telefoane, console, laptopuri, foto, scule, electrocasnice de valoare, anvelope, 12 modele de mașini, biciclete, trotinete, ATV-uri, moto, monede, ceasuri, artă și anticariat), **în toată România**. Primești doar **super deal-uri** (cel puțin 30% sub piață și 200 lei profit posibil), iar seara pe la 20:00 un **TOP 10** al zilei.

Comenzile se scriu în chatul cu botul:

| Comandă | Ce face |
|---|---|
| `/ajutor` | arată toate comenzile |
| `/lista` | ce caută acum |
| `/cauta bicicleta cube max 3000` | adaugă o căutare a ta (prețul maxim e opțional) |
| `/sterge 2` | șterge căutarea nr. 2 |
| `/prag 30` | alertă doar la 30%+ sub piață |
| `/zona pitesti 50` sau `/zona tara` | zona de căutare |
| `/pilot off` sau `/pilot on` | oprește sau pornește căutările automate |
| `/pauza` sau `/porneste` | oprește sau pornește alertele |
| `/top` | top 10 oferte de azi |
| `/status` | ultima scanare |

Comenzile se aplică la următoarea scanare, în cel mult 20 de minute. Lista pilotului automat se poate schimba în `config.yaml`, la `autopilot`.

## Opțional: verdict AI pe fiecare alertă

Adaugă secretul `ANTHROPIC_API_KEY` (cheie de pe console.anthropic.com, plătită separat, câțiva bani pe alertă) și pune `enabled: true` la `ai:` în `config.yaml`. Fiecare alertă vine apoi cu prețul estimat de revânzare, un scor și verdictul, iar anunțurile slabe sunt filtrate.

## Varianta pe calculator (în loc de GitHub)

```
pip install -r requirements.txt
set TELEGRAM_TOKEN=...        (pe Mac/Linux: export TELEGRAM_TOKEN=...)
set TELEGRAM_CHAT_ID=...
python scanner.py --test      (verifică dacă vine mesajul pe Telegram)
python scanner.py --loop 15   (scanează la fiecare 15 minute)
```

## Dacă nu merge

- **„0 anunțuri citite”**: site-ul și-a schimbat pagina. Rulează cu variabila `RADAR_DEBUG=1`, trimite-mi fișierul `debug_*.html` care apare și îl adaptez.
- **Nu vine nimic pe Telegram**: rulează `python scanner.py --test` și verifică tokenul și chat id-ul.

## Reguli de bun-simț

- Scannerul respectă `robots.txt` al fiecărui site, face o singură cerere pe căutare, cu pauze între ele, și e **doar pentru uz personal**.
- Nu republica și nu revinde datele colectate: condițiile OLX interzic redistribuirea lor.
- Facebook Marketplace nu e inclus, pentru că regulile Facebook interzic scanarea automată.

## Cum calculează prețul corect

- Compară doar produse de același fel: un iPhone 15 Pro Max doar cu alte Pro Max, un MacBook Air M2 doar cu alte Air M2, o mașină doar cu altele din același an.
- Scoate din calcul prețurile extreme (accesorii, prețuri puse din greșeală).
- Ignoră anunțurile promovate, cele cu piese sau defecte și pe cele de peste 85% sub piață, care de obicei sunt țepe.
- Ține minte prețurile văzute, așa că după câteva zile estimarea devine mai precisă.

## Surse

| Sursă | Ce aduce | Stare |
|---|---|---|
| OLX | anunțuri second-hand, comparate cu prețul pieței | automat |
| Autovit | mașini, comparate pe an | automat |
| licitatii-insolventa.ro (UNPIR) | bunuri din insolvență: auto, IT, utilaje, stocuri | automat, anunțuri noi |
| Magazine (eMAG, Altex etc.) | prin feed-uri oficiale de afiliat 2Performant | după aprobarea contului de afiliat |
| eBay (API oficial gratuit) | import și arbitraj | opțional, cu cont de developer |
| eLicitații ANAF, Vinted, Facebook, Publi24, Lajumate, Okazii, Kleinanzeigen, mobile.de | — | nu se scanează: regulile lor interzic sau blochează accesul automat |
