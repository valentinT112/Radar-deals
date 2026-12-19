# Identificare produs și AI

`radar/identify.py` (determinist):
- **marcă**, cu dicționar și aliasuri (iphone → apple, galaxy → samsung…);
- **model**: tokeni cu cifre, unități lipite („128 GB” → „128gb”) și variante (pro, max, plus, ultra…);
- EAN, dacă apare;
- **stare**: nou / ca nou / folosit / defect;
- **accesorii** prezente și lipsă;
- **riscuri**: piese/defect, blocat/cont, posibil fals, schimb, fără acte, închiriere/serviciu.

`match()` separă produsul *exact* de *similar* (altă configurație sau generație) și de *different*. Similar nu e tratat ca identic.

AI opțional (`ai.enabled: true` + secretul `ANTHROPIC_API_KEY`): un model verifică alerta și poate respinge „Evită”
(piese, defect, schimb). Nu calculează prețuri sau profit. Implicit e **oprit**.

Analiza imaginilor nu e implementată: imaginile anunțurilor OLX nu se descarcă, pentru a nu redistribui conținut.
