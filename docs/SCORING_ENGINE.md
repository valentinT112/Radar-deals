# Profit, scor și clase

## Profit (`radar/profit.py`, determinist)

```
cost achiziție = preț + transport + livrare la cumpărare + reparații + accesorii + altele
costuri vânzare = revânzare × (comision% + plată%) + fix + livrare + ambalaj      (pe canal)
rezervă risc   = revânzare × rezerva_risc_pct
profit net     = revânzare prudentă − cost achiziție − costuri vânzare − rezervă risc
ROI            = profit net / cost achiziție × 100
```

- Transportul se socotește după distanța până la orașul tău (`radar/geo.py`), plafonat la curier pentru obiecte mici.
- Recondiționare: 3% din revânzare la folosite, 5% la stare necunoscută, 0 la nou.
- Bateria sub 80% la un telefon: se scade schimbarea ei (250 lei Apple, 180 lei restul, `profit.baterie_iphone` / `baterie_android`).
- Cursul EUR vine zilnic de la BNR, cu BCE ca rezervă.
- Se mai calculează pragul de rentabilitate, **prețul maxim de cumpărare** (respectă și ROI-ul, și profitul minim) și profitul ajustat la risc.

## Scorul (`radar/deals.py`, versiunea 2, 0–100)

| Componentă | Puncte | Maxim când |
|---|---|---|
| Profit net | 20 | 800 lei |
| Randament | 15 | 60% |
| Produs identificat | 15 | nimic neprecizat în titlu sau descriere |
| Încredere în preț | 15 | 0,85 |
| Cerere | 10 | viteza măsurată; fără măsurători, cererea căutării |
| Viteza de vânzare | 5 | jumătate din anunțuri dispar imediat |
| Starea produsului | 5 | nou, fără avertismente |
| Vânzător | 5 | niciun semn de risc |
| Costuri de drum | 5 | zero |
| Anunțuri comparate | 5 | 15 |

Fiecare alertă arată punctele pe componente. Ponderile pentru cerere și viteză folosesc `radar/survey.py`, când există destule verificări.

## Clasele

| Clasă | Ce înseamnă | Se trimite? |
|---|---|---|
| **A** excelentă | cel puțin 8 produse identice, încredere ≥60%, profit ≥200 lei, ROI ≥30%, pagina citită, fără avertismente | da, în timpul scanării |
| **B** bună | trece toate pragurile, cu cel puțin 5 produse identice în aceeași stare | da, în timpul scanării |
| **C** de verificat | merită, dar lipsește ceva important; alerta spune exact ce | da, la sfârșitul scanării, cu limită separată |
| **D** risc prea mare | două semne grele deodată (ex. neobișnuit de ieftin și vânzător nou) | nu, apare în tabloul de bord |
| **REJECT** | sub praguri, produs stricat, blocat, probabil copie, neidentificabil | nu |

Ce coboară o ofertă la C: capacitatea sau varianta nescrisă, sub 5 produse identice, peste 60% sub piață, anunț necitit,
contradicție între titlu și descriere, vânzător cu semne de risc, peste 5 zile nevândut la un preț cu 30% sub piață,
telefon sau consolă nouă cu peste 35% sub piață (50% la alte produse noi), consolă fără manetă sau dronă fără telecomandă.

Ce oprește alerta la citirea anunțului (`radar/adcheck.py`): stricat, blocat, ecran sau spate spart, copie, bani în avans, „s-a dat”,
și **alt preț în titlu sau în descriere** (pus cu 3.700 lei, dar în text scrie 7.500; pus cu 7.000 €, dar în titlu scrie 17.500 €).

Semnele de risc la vânzător se iau de pe pagina anunțului (vechimea contului, multe anunțuri noi pe un cont nou). Nu salvăm nume sau telefoane.

Mașinile, motocicletele și ATV-urile au regulile lor de comparare și au rămas pe scorul vechi (`radar/scoring.py`, prag 70).
O mașină e sigură doar după a doua verificare, cu aceeași cutie (vezi [PRICING_ENGINE.md](PRICING_ENGINE.md)). Ce n-a bifat vânzătorul în fișa Autovit („fără accident”, „carte service”) apare la riscuri.

„Nevândut de N zile” se numără de la publicare sau de la ultima ieftinire de cel puțin 2%. Schimbările mici vin din cursul euro, iar o scumpire nu face anunțul proaspăt.
Un cont făcut de cel mult 7 zile care vinde cu cel puțin 45% sub piață ajunge direct la clasa D: e semnul clasic de țeapă.
La fel, cine **cere bani înainte** de la peste 80 km, la cel puțin 40% sub piață. Transportul plătit înainte sau un avans de cel mult 60 de lei e ceva obișnuit și nu schimbă nimic.
Două semne grele deodată duc tot la clasa D, care nu se trimite: se vând multe copii la produsul ăsta, neobișnuit de ieftin, dovezi puține, vânzător cu risc, produs nesigur, anunț necitit, titlu și descriere care se contrazic sau **nevândut de peste 21 de zile la un preț cu 30% sub piață**.

## Praguri

`config.yaml` → `scor.praguri`: profit net 100 lei, ROI 25%, încredere 50%, scor 55 (pe scorul nou). Se schimbă cu `/setari`.
Un prag de scor pus de tine înainte de versiunea 2 rămâne salvat, dar nu se aplică, fiindcă era pe altă scară.

**Randament flexibil** (`reguli.roi_flexibil`), pornit la 1 ianuarie 2027 cu acordul tău. Un randament de 15–25% ajunge dacă:

- profitul estimat e de cel puțin 250 lei;
- avem minimum 8 anunțuri identice;
- încrederea în preț e de cel puțin 60%.

Alerta spune „câștig mare în lei, la randament de 18%”, iar „cel mult cât merită să dai” ține cont de regulă. Nu se aplică la mașini, motociclete, magazine și licitații. Pe anunțurile din 20–31 decembrie ar fi adus cam 5 oferte în plus pe zi, cu un câștig estimat de 420 lei la jumătatea listei. Se oprește cu `/setari flexibil nu`.

## Ce învață (`radar/learning.py`)

Botul **propune**, tu hotărăști cu ✅ sau ❌. Nicio regulă de bani nu se schimbă singură.

| De unde | Când propune | Ce propune |
|---|---|---|
| Voturi | cel puțin 3 👎 și 60% din voturi la același fel de alertă | reducere cerută cu 5 puncte mai mare acolo |
| Vânzările tale | cel puțin 5 vânzări notate | corectarea reducerii aplicate prețurilor cerute |
| Respinse | cel puțin 10 pe săptămână, doar pentru ROI 15–25%, cu profit ≥250 lei și 8 anunțuri identice | regula de randament flexibil (aprobată; nu se mai propune) |

`/propuneri` arată ce așteaptă, `/decizii` istoricul, `/decizii anuleaza N` întoarce o schimbare. O propunere refuzată nu revine 14 zile.

## Cele cinci riscuri (3.0)

O ofertă ieftină nu e o tranzacție sigură. Fiecare parte are nivelul ei (mic, mediu, mare) și motivul scris:

| Parte | Ce o ridică |
|---|---|
| Produs | lipsuri din titlu, titlu și descriere care se contrazic, baterie sub 80%, posibilă copie, semne de uzură, anunț necitit |
| Vânzător | cont nou, cont marcat de tine ca fals. Dacă nu se vede vechimea contului scrie **„necunoscut”**, nu „mic” |
| Tranzacție | mult sub piață (poate fi țeapă), nevândut de multe zile la un preț bun |
| Drum | predă doar personal, peste 150 km, drumul mănâncă din câștig |
| Piață | puține anunțuri la fel, prețuri împrăștiate, preț în scădere, se vinde încet, multe anunțuri mai ieftine |

Ce găsește AI-ul sau pagina anunțului se adaugă la partea ei. Riscurile nu schimbă pragurile; clasele rămân ca înainte.
