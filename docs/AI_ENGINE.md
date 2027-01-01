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

## AI opțional

`ai.enabled: true` + secretul `ANTHROPIC_API_KEY`: un model mai citește o dată anunțul. Poate doar să **coboare** o ofertă. Nu dă prețuri, nu calculează profit,
iar ce spune trebuie să se regăsească în textul anunțului. Implicit e **oprit**.
