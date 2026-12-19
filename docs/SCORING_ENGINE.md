# Profit și Deal Score

## Profit (`radar/profit.py`, determinist)

```
cost achiziție = preț + transport + livrare la cumpărare + reparații + accesorii + altele
costuri vânzare = revânzare × (comision% + plată%) + fix + livrare + ambalaj      (pe canal)
rezervă risc   = revânzare × rezerva_risc_pct
profit net     = revânzare prudentă − cost achiziție − costuri vânzare − rezervă risc
ROI            = profit net / cost achiziție × 100
```

Costuri realiste (după audit): transportul se calculează după distanța aproximativă până la Mioveni (`radar/geo.py`, 0,8 lei/km dus-întors), plafonat la curier (35 lei) pentru obiecte mici; mașinile, ATV-urile și obiectele mari se ridică mereu cu mașina. Recondiționarea: 3% din revânzare pentru folosite, 5% pentru stare necunoscută. Cursul EUR vine zilnic de la BNR.

Se mai calculează:
- pragul de rentabilitate, rezolvat exact pentru costurile procentuale;
- **prețul maxim recomandat**, care respectă atât ROI-ul minim, cât și profitul minim;
- marja;
- profitul ajustat la risc (profit × încredere).

Canalele (`olx`, `olx_livrare`, `facebook`, `vinted`, `emag_marketplace`) au modele de cost diferite, configurabile în `profit.canale`.

## Scor (`radar/scoring.py`)

| Componentă | Puncte | Saturează la |
|---|---|---|
| Profit net | 30 | 1.500 lei |
| ROI | 20 | 100% |
| Încredere preț | 15 | 1,0 |
| Lichiditate (cererea căutării: mare/medie/mică) | 15 | „mare” |
| Avantaj față de mediană | 10 | 50% |
| Stare și riscuri | 10 | nou, fără riscuri |

Clase: 90+ excepțional, 80+ foarte bun, 70+ de verificat.

Produsele cu **risc ridicat** sunt excluse indiferent de scor: posibil fals, blocat/cont, închiriere/serviciu.

### Praguri implicite și calibrare

Măsurat pe 447 de anunțuri reale, 19.12.2026:
- percentilele scorului: p50 = 30, p90 = 56, p95 = 71, p99 = 87;
- încrederea mediană: 0,46.

Cu pragurile din specificație (scor 80, încredere 70%) nu trecea niciun anunț. Implicit, acum:
- **scor 70, încredere 50%, profit net 100 lei, ROI 25%**, cam 1% din anunțuri;
- se schimbă din Telegram cu `/setari`, iar pragul de profit al unei căutări (ex. mașini) se poate seta separat.

Configurația are câmpul `versiune`, salvat la fiecare analiză. Feedback-ul nu modifică ponderile după un vot. Singura ajustare
automată (+5% reducere cerută) se face după un tipar de min. 3 voturi 👎 la ≥60% pe aceeași căutare.
