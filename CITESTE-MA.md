# Radar Deal-uri: ghid de pornire

Botul citește singur OLX, Autovit, licitații și magazine, la fiecare 20 de minute. Pe Telegram îți trimite doar ce merită: produse recunoscute sigur, sub prețul la care se vând aici, cu câștigul socotit după toate costurile.

Merge gratuit, în cloud, cu GitHub Actions. Calculatorul tău nu trebuie să stea pornit.

---

## Pasul 1: botul de Telegram (5 minute)

1. Instalează Telegram pe telefon.
2. Caută **@BotFather** și scrie `/newbot`.
3. Alege un nume (de exemplu „Radar Deal-uri”) și un username care să se termine în `bot`.
4. BotFather îți dă un **token**, de forma `123456:ABC...`. Păstrează-l secret.
5. Deschide botul tău nou și apasă **Start**. Primul care îi scrie, cât e nou, devine proprietarul lui.

## Pasul 2: GitHub (10 minute)

1. Fă-ți cont pe **github.com** și creează un repository nou (butonul **New**), **Public**: acolo minutele sunt nelimitate, iar botul merge non-stop. Anunțurile, banii și căutările tale rămân criptate.
2. Încarcă toate fișierele din arhivă (**Add file → Upload files**), inclusiv folderul `.github`.
   Dacă folderul `.github` nu se încarcă (fiind ascuns), creează fișierul manual: **Add file → Create new file**, cu numele `.github/workflows/scan.yml`, și lipește în el conținutul fișierului `scan.yml`.
3. Mergi la **Settings → Secrets and variables → Actions → New repository secret** și adaugă:
   - `TELEGRAM_TOKEN`: tokenul de la BotFather;
   - `TELEGRAM_CHAT_ID` (opțional): numărul chatului tău. Dacă îl lași gol, botul îl află singur după ce ai apăsat Start.
4. Mergi la **Actions**, activează workflow-urile dacă ți se cere, apoi intră pe **Radar Deal-uri → Run workflow**.

Primele zile botul **învață prețurile**, deci alertele cresc treptat.

## Ce primești

| Clasă | Ce înseamnă |
|---|---|
| 🟢 A, excelentă | produs sigur, cel puțin 8 anunțuri identice, câștig de minimum 200 lei și 30% |
| 🟢 B, bună | trece toate pragurile, cu cel puțin 5 anunțuri identice |
| 🟡 C, de verificat | merită, dar lipsește ceva; alerta îți spune exact ce |
| 🔧 De reparat | produs stricat care se poate vinde cu câștig după reparație |

Sub fiecare alertă ai butoane: 👍 bun, 👎 fals, ⭐ salvez, 🛒 cumpărat, 🙈 ignor. Din ele botul învață și îți **propune** schimbări; nimic nu se schimbă fără acordul tău.

## Comenzile cele mai folosite

| Comandă | Ce face |
|---|---|
| `/ajutor` | toate comenzile |
| `/top` | cele mai bune 10 oferte de azi |
| `/dashboard` | tabloul complet, un fișier care se deschide în browser |
| `/cauta bicicleta cube max 3000` | adaugă o căutare a ta |
| `/setari` | pragurile: profit, randament, scor, încredere, transport |
| `/setari flexibil nu` | oprește ofertele cu randament de 15–25% (le primești doar la un câștig de cel puțin 250 lei) |
| `/pret iphone 13 128gb` | la cât se cere acum |
| `/import LINK` | analizează un anunț găsit de tine |
| `/aduc 300 eur germania iphone 14 128gb` | cât te costă adus de acolo |
| `/cumparat 2500 iPhone 15 Pro`, `/vandut 1 3100` | jurnalul tău de bani |
| `/capital 5000`, `/simulare 5000` | bani liberi, bani blocați, ce ar fi adus |
| `/oportunitati`, `/propuneri` | idei cu dovezi; schimbări pe care le aprobi |
| `/pauza`, `/porneste` | oprește sau pornește alertele |

## Opțional: verificarea descrierii cu AI

Merge doar dacă pui secretul `ANTHROPIC_API_KEY` pe GitHub (cheie de pe [platform.claude.com](https://platform.claude.com/keys/api-keys), credit de minimum 5 $). AI-ul citește descrierea și semnalează problemele, cu citat din anunț. Nu vede și nu dă prețuri, și poate doar să coboare o ofertă. Costă cel mult ~0,8 $ pe lună. Detalii: [docs/AI_ENGINE.md](docs/AI_ENGINE.md).

## Pe calculator, în loc de GitHub

```
pip install -r requirements.txt
set TELEGRAM_TOKEN=...        (pe Mac sau Linux: export TELEGRAM_TOKEN=...)
python scanner.py --test      (verifică dacă vine mesajul pe Telegram)
python scanner.py --loop 20   (scanează la fiecare 20 de minute)
```

Pe un server al tău: [deploy/README.md](deploy/README.md).

## Dacă nu merge

- **Nu vine nimic pe Telegram:** scrie `/status`. Dacă nu răspunde, uită-te la GitHub → Actions → „Radar Deal-uri”.
- **Vin prea puține:** `/setari` arată pragurile. Dacă le cobori, vin mai multe, dar cu câștig mai mic.
- **O sursă tace:** botul îți scrie singur, o dată pe zi, ce nu mai poate citi. `/surse` arată starea fiecăreia.
- **Memoria s-a stricat:** botul ia singur copia cea mai nouă. Manual: Actions → „Restaurează memoria”.

## Cum socotește prețul

- Compară doar produse identice: același model, aceeași variantă, aceeași capacitate, aceeași stare.
- Scoate prețurile extreme și ia mediana. Sunt prețuri **cerute**, nu vânzări, deci scade 10% la revânzare.
- Scade drumul, recondiționarea, bateria de schimbat și o rezervă de risc de 5%.
- Citește anunțul chiar înainte de trimitere. Ce e stricat, blocat, vândut sau cere bani în avans nu pleacă.

## Reguli de bun-simț

- Botul respectă `robots.txt` și termenii site-urilor, citește rar, cu pauze, și nu trece de CAPTCHA sau de conturi.
- Anunțurile OLX și Autovit rămân la tine: nu le republica și nu le vinde.
- Facebook, Vinted, Publi24, Lajumate, Okazii, Kleinanzeigen, mobile.de și eLicitații ANAF nu se citesc automat: regulile lor nu permit. Un anunț de acolo îl poți analiza cu `/import 2500 iPhone 14 Pro`.
- Dacă vinzi des ca să câștigi, legea cere PFA sau firmă. Detalii: [docs/ARBITRAGE.md](docs/ARBITRAGE.md).

Sursele citite sunt în [docs/SOURCE_CAPABILITIES.md](docs/SOURCE_CAPABILITIES.md).
