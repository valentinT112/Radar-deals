# Identificare produs și AI

`radar/identify.py` (determinist):
- **marcă**, cu dicționar și aliasuri (iphone → apple, galaxy → samsung…);
- **model**: tokeni cu cifre, unități lipite („128 GB” → „128gb”) și variante (pro, max, plus, ultra…);
- EAN, dacă apare;
- **stare**: nou / ca nou / folosit / defect;
- **accesorii** prezente și lipsă;
- **riscuri**: piese/defect, blocat/cont, posibil fals, schimb, fără acte, închiriere/serviciu.

`match()` e **strict** (corectat după auditul din 19.12.2026): două anunțuri sunt „exact” același produs doar dacă nimic din semnătura lor nu se contrazice:
marcă, coduri și numere de model (`ms251`, `dhp484`, `mini3`, `s23`, `series8`), variante (pro, max, ultra, lite, oled, slim, digital, disc…),
generație (Mark II, gen 2), memorie (128GB), tensiune (18V), mărime (41mm), accesoriu vs produs, doar corp vs kit și stricat vs funcțional.
Doar potrivirile „exact” intră în calculul prețului. Seturile de test (107 perechi) sunt în `tests/data/` și rulează la fiecare modificare.

AI opțional (`ai.enabled: true` + secretul `ANTHROPIC_API_KEY`): un model verifică alerta și poate respinge „Evită”.
Nu calculează prețuri sau profit. Implicit e **oprit**.
