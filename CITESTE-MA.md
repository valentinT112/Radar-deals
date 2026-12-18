# Radar Deal-uri: ghid de pornire

Scannerul verifică singur, o dată pe oră, căutările tale de pe OLX și Autovit. Pe Telegram îți trimite **doar** anunțurile noi care sunt mult sub prețul obișnuit (implicit, cu 25% sub mediana căutării).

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

## Pasul 3: căutările tale

Deschide `config.yaml` (pe GitHub, apasă creionul ca să-l editezi):

- Fă căutarea pe olx.ro sau autovit.ro cu filtrele tale: oraș și rază (de exemplu Pitești + 50 km), preț, stare.
- Sortează rezultatele după **„Cele mai noi”**.
- Copiază linkul din bara de adrese și pune-l la `url:`.
- `deal_pct` stabilește cât de sub piață trebuie să fie un anunț ca să primești alertă. Cu 25 primești mai multe alerte, cu 40 doar chilipirurile mari.
- `exclude` elimină anunțurile care au în titlu cuvinte ca piese, defect, schimb.

Cu cât rulează mai mult, cu atât mediana e mai precisă, pentru că scannerul ține minte prețurile văzute.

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
