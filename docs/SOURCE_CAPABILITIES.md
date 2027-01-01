# Surse: capabilități și statut (verificat 19.12.2026, completat 1.01.2027)

Statutul vine din `radar/sources.py`. **ACTIVE** = a trecut un test real de colectare (vezi TEST_REPORT.md).
Nu se ocolesc CAPTCHA, autentificări, Cloudflare sau limite de acces.

| Sursă | Statut | Metodă | Public? | Observații |
|---|---|---|---|---|
| OLX România | ACTIVE | pagini publice de căutare permise de robots.txt | nu | API-ul oficial e doar pentru parteneri; termenii interzic redistribuirea → doar alerte private |
| Autovit | DISABLED (parser gata) | pagini publice permise de robots.txt | nu | nicio căutare configurată; mașinile se caută pe OLX (audit H4) |
| licitatii-insolventa.ro | ACTIVE | pagini publice | da | vânzări publice prin lege |
| Promoții magazine (Noriel, librarie.net) | ACTIVE | pagini publice de promoții | da | linkuri de afiliat 2Performant |
| licitatii-unpir.ro | ACTIVE | pagini publice, la 2 ore | da | licitații online din insolvență |
| anabi.just.ro | ACTIVE | pagini publice, la 6 ore | nu | bunuri confiscate, vândute de stat; verificat 1.01.2027: 14 licitații deschise, 0 erori |
| Comunități Pepper: mydealz, Dealabs, Preisjäger, Pepper PL/NL, Chollometro | ACTIVE | RSS public, o dată pe oră | nu | comparate cu piața din România, cu toate costurile ([ARBITRAGE.md](ARBITRAGE.md)) |
| Licitații UE: Vavato / Troostwijk / Surplex | ACTIVE | pagini publice de categorii (robots.txt permite /en/c/ și /en/l/) | nu | la 2 ore, loturi care se închid în 30 h, doar cu livrare în RO; comision și TVA estimate; test real 19.12.2026: 274 loturi, 0 erori |
| Feed-uri 2Performant (9 magazine, ~68k produse) | FEED_AVAILABLE | CSV oficial de afiliat | da | se activează cu `/feed <link>` în bot |
| eMAG | DISABLED | – | – | colectarea e interzisă; fără feed aprobat |
| Facebook Marketplace | AUTHORIZATION_REQUIRED | import manual | – | fără API public pentru Marketplace |
| Vinted | MANUAL_IMPORT | `/import PREȚ titlu` | – | fără API public; termenii interzic scraping-ul |
| Publi24, Okazii | DISABLED | import manual | – | termenii interzic colectarea automată |
| Storia | DISABLED | – | – | imobiliare, în afara scopului |
| Amazon / B-Stock | APPROVAL_REQUIRED | – | – | necesită firmă cu cod de TVA |
| Merkandi | TEMPORARILY_UNAVAILABLE | `/palet` | – | Cloudflare 403 pentru boți, testat 19.12.2026 |
| eLicitații ANAF | MANUAL_IMPORT | – | – | termenii nu permit monitorizare automată |

Alte 122 de surse din UE, testate una câte una: [MARKETPLACE_DISCOVERY.md](MARKETPLACE_DISCOVERY.md).

Orice sursă fără integrare automată se poate analiza cu `/import LINK` (doar sursele ACTIVE) sau `/import PREȚ titlu`.
