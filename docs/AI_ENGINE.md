# Identificarea produsului și AI

## `radar/identify.py` (reguli, fără AI)

Titlul trece întâi prin `radar/titles.py`: greșeli de scriere, unități lipite, zgomot („ca nou”, „livrare gratuită”), zecimale, liste de modele.
Apoi se scot:

- **marca** (dicționar în `identify.py`, plus `radar/brands.py` pentru mărci rare, recunoscute doar în context);
- **codurile** modelului (`dhp484`, `s23`, `5490`) și varianta (pro, max, ultra, slim, digital, disc…);
- **memoria, mărimea, generația, anul, tensiunea**, kit sau doar corp, cu sau fără acumulator;
- **starea**: nou / ca nou / resigilat / folosit / defect;
- **riscuri**: piese, blocat, schimb, fără acte, posibil fals, bateria sub 80%;
- **ce lipsește** (`gaps`): „capacitatea”, „generația”, „dacă are și obiectiv”… Lipsurile coboară oferta la clasa C.

Un produs cu marcă necunoscută, dar cu un cod de fabricant clar (`AP400X2`), se compară doar cu anunțuri care au același cod.

`radar/details.py` completează din **descriere** ce lipsește în titlu și semnalează contradicțiile („titlul spune 256 GB, descrierea 128 GB”).
`radar/adcheck.py` oprește anunțurile cu defecte ascunse (blocat, MDM, ecran ciobit, fără Face ID, doar Wi-Fi), dar nu se sperie de „nu are ecranul spart”.

`match()` e strict: două anunțuri sunt „exact” același produs doar dacă nimic din semnătura lor nu se contrazice.

## Măsurat

Seturile de titluri reale sunt etichetate de mână **înainte** de măsurare. În depozit stau doar criptate (`tests/data/benchmark.bin`), fiindcă sunt anunțuri ale altor oameni. Cifrele sunt în `docs/TEST_REPORT.md`.

## AI-ul (`radar/ai.py`)

Pornit de la 1 ianuarie 2027, cu secretul `ANTHROPIC_API_KEY` (model Haiku 5.5). Citește descrierea înainte ca oferta să plece, la produse și la mașini.
Poate doar să **coboare** o ofertă la „de verificat”. Nu vede și nu dă prețuri, nu calculează profit, iar ce spune trebuie să se regăsească în textul anunțului. Un citat inventat e aruncat.
Dacă cheia lipsește, creditul s-a terminat sau sunt trei erori la rând, botul merge mai departe fără el.

| Măsurat pe 79 de anunțuri nevăzute, etichetate înainte (24 cu probleme, 45 curate, 10 neclare) | AI | Regulile din `adcheck.py` și `carcheck.py` |
|---|---|---|
| Probleme găsite | 23 din 24 | 23 din 24 |
| Alarme false la cele curate | 1 din 45 | 5 din 45, patru reparate după măsurare |
| Citate inventate, aruncate | 1 | – |

Cost: ~0,0002 $ pe anunț. Limita e `ai.max_pe_zi: 120`, adică cel mult ~0,8 $ pe lună. Cât s-a cheltuit apare în raportul săptămânal și în `/dashboard`.
