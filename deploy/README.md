# Mutarea pe un server propriu

**Recomandare la 1 ianuarie 2027: nu încă.** Pe GitHub botul rulează gratuit, iar viteza o dau pauzele cerute de site-uri, nu calculatorul.
Mutarea are sens doar dacă verificarea de mai jos arată un câștig. Totul e pregătit, cu întoarcere în câteva minute și fără pierderi.

## Ce ai câștiga și ce nu

| | GitHub Actions (acum) | Server propriu |
|---|---|---|
| Cost | 0 lei | 5–9 € pe lună, cu TVA |
| Citirea OLX, Autovit, licitații | merge | ar trebui să meargă; se verifică la pasul 1 |
| Magazine care refuză adresele GitHub | 18 nu răspund | nu știm până nu verificăm |
| Repornire | la ~6 ore, sub 2 minute fără bot | o dată pe zi, sub un minut |
| Jurnal | public, doar cu numere | privat |
| Alte proiecte | nu | da |
| Cine are grijă de el | nimeni | tu: actualizări, spațiu, parole |

## Servere potrivite (prețuri fără TVA, verificate la 1 ianuarie 2027)

| Server | Ce are | Pe lună | Cu TVA 21% |
|---|---|---|---|
| OVHcloud VPS-1 | 2 nuclee, 4 GB memorie, 40 GB disc | 4,49 € (3,81 € plătit pe un an) | 5,43 € (4,61 €) |
| Hetzner CX23 | 2 nuclee, 4 GB memorie, 40 GB disc, cu IPv4 | 5,99 €, plată pe oră | 7,25 € |

Surse: [OVHcloud](https://www.ovhcloud.com/en/vps/), [Hetzner, lista de prețuri din iunie 2026](https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/), [CX23 cu IPv4](https://www.vpsbenchmarks.com/hosters/hetzner/plans/cx23).

Botul folosește până la 0,8 GB de memorie. Pentru probă e mai bun Hetzner, dacă planul se poate comanda: se plătește pe oră, deci câteva ore costă câțiva cenți. În toamna lui 2026 planurile CX au fost o vreme [indisponibile](https://www.bitdoze.com/hetzner-cloud-cost-optimized-plans/).

## Pașii

Serverul îl comanzi și îl plătești tu. Nu trimite nimănui, nici lui Claude, parola de root sau tokenul.

1. **Verifică dacă merită.** Pe GitHub: Actions → „Verificare server” → Run workflow. Pe server, după pasul 2: `sudo -u radar /opt/radar/.venv/bin/python /opt/radar/tools/server_check.py`.
   De pe GitHub, la 1 ianuarie 2027, au răspuns 7 din 25: OLX, Autovit, UNPIR, ANABI, licitatii-insolventa, MyDealz și PCfun.
   Mergi mai departe doar dacă OLX și Autovit răspund și de acolo **și** apar cel puțin 5 magazine în plus, sau vrei serverul și pentru altceva.
   Un magazin care refuză și serverul rămâne necitit: nu folosim proxy-uri și nu schimbăm adrese ca să trecem de un refuz.
2. **Instalează.** `git clone https://github.com/valentinT112/Radar-deals.git && sudo bash Radar-deals/deploy/install.sh`. Prima rulare îți arată o cheie: pune-o pe GitHub la Settings → Deploy keys, cu „Allow write access”, apoi rulează din nou. La Settings → Branches, protejează `main`, ca serverul să poată scrie doar memoria.
3. **Completează** `/etc/radar.env` pe server (`sudo nano /etc/radar.env`) cu aceleași secrete ca pe GitHub. Fișierul e citit doar de root.
4. **Mută.** Pe GitHub: Actions → „Radar Deal-uri” → ⋯ → Disable workflow. Lasă rularea curentă să scrie „Gata”, apoi Cancel. Pe server: `sudo systemctl enable --now radar`.
   Serverul ia memoria criptată de pe ramura `data` și salvează tot acolo, deci nu se pierde nimic.
5. **Verifică 24 de ore.** `/status` în Telegram și `sudo journalctl -u radar -f` pe server. Trebuie să vezi „Memoria criptată a fost adusă” și, după prima scanare, „Gata”.

## Întoarcerea

1. Pe server: `sudo systemctl disable --now radar`.
2. Pe GitHub: Enable workflow, apoi Run workflow.

Memoria e deja pe GitHub, la ultima salvare a serverului. Dacă uiți unul pornit, botul observă că altcineva a scris în memorie și se oprește singur, fără să șteargă nimic.
Copiile zilnice și săptămânale merg la fel din ambele locuri.
