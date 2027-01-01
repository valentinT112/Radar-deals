# Rezultatele testelor

Ultima actualizare: 1 ianuarie 2027. Cifrele sunt măsurate, nu estimate. Ce nu e dovedit încă e scris ca atare.

## Teste automate

`python -m pytest -q tests`: **880 trecute** (539 înainte de versiunea 2.0; niciunul scos sau oprit). Rulează la fiecare modificare, în `tests.yml`.
Toate folosesc titluri inventate: anunțurile reale ale altor oameni nu se pun în depozitul public.

## Identificarea produsului, pe titluri reale

Fiecare set a fost etichetat de mână **înainte** de măsurare. După ce am văzut greșelile, setul devine set de lucru și nu mai dovedește nimic nou.

| Set (titluri nemaivăzute) | Motorul vechi: corecte din ce spune / din tot | Motorul nou, la prima măsurare |
|---|---|---|
| 3 | 37,9% / 23,9% | 80,2% / 53,9% |
| 4 (254 de titluri) | 45,5% / 28,7% | 70,7% / 52,4% strict; 91,3% / 58,7% ca „același produs” |

„Strict” înseamnă că fiecare detaliu din etichetă trebuie să apară; „același produs” înseamnă că un om ar spune că e produsul corect.
Ținta de 90% e atinsă doar pe a doua măsură. Recall-ul rămâne mic: multe titluri reale nu spun modelul.

## Potrivirea a două anunțuri (440 de perechi etichetate)

| | Precizie | Recall |
|---|---|---|
| Înainte | 84,4% | 54% |
| Acum | 100% (48 din 48) | 96% |

Setul a fost folosit și la reparații, deci e o verificare că nu stricăm ceva, nu o dovadă pe date noi.

## Alertele

- Înainte de 2.0: 77% bune, după verificarea pe 7 zile.
- 56 de oferte reale din clasele A/B, citite una câte una: 27 bune înainte de reparații. După reparații, pe aceleași oferte: 18 trimise, toate 18 bune, 9 bune pierdute.
- Pe date noi am avut doar 2 oferte A/B, ambele bune. **Ținta de 90% nu e dovedită**; se măsoară pe alertele reale de după publicare.

## Bani

Formulele de profit, ROI, prag de rentabilitate, preț maxim, capital și flux de bani: toate cazurile din teste dau rezultatul calculat de mână (`tests/test_engines.py`, `tests/test_capital.py`, `tests/test_learning.py`).

## Repetiție cu baza reală

1 ianuarie 2027, pe GitHub Actions: două scanări complete cu baza de anunțuri reală, fără trimitere și fără salvare.
0 erori, 15,5 și 9,7 minute, maximum 688 MB de memorie.
