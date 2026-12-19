# Motorul de preț (`radar/pricing.py`)

1. **Comparabile (după audit):** anunțurile din pagina căutării + o **căutare OLX dedicată modelului identificat** (cache 3 zile în baza de date, max. 30 pe scanare). Intră doar potrivirile „exact”; istoricul de prețuri fără titlu nu mai e folosit. Când există cel puțin 5 produse identice în aceeași stare (nou / folosit), se folosesc doar acelea.

   Varianta veche: anunțurile aceleiași căutări (și aceluiași grup an/variantă, dacă e cazul), plus istoricul căutării.
   Fiecare primește o potrivire din `identify.match`:
   - *exact* (≥0,8);
   - *similar* (ex. aceeași generație, altă configurație: 0,35–0,4);
   - *different*: eliminat.
2. Se elimină observațiile mai vechi de 60 de zile și cele cu potrivire sub 0,3.
3. Dacă există cel puțin 5 vânzări încheiate, se folosesc doar ele. Azi nicio sursă nu le oferă legal, deci dovada e **active_listing**.
4. Outlieri: regula IQR 1,5×, apoi se taie 10% la capete dacă sunt peste 10 valori.
5. Rezultate:
   - **mediană**;
   - **revânzare prudentă** = media dintre p25 și mediană × (1 − 10% reducere pentru prețuri cerute);
   - **sus** = p75.
6. **Încredere** (0–1) = (0,4 × număr/12 + 0,35 × (1 − dispersie/0,8) + 0,25 × potrivire medie), × 0,85 pentru prețuri cerute.
   Plafonul practic pe OLX e 0,85.
7. `low_confidence` dacă sunt sub 5 comparabile sau încrederea e sub prag; alerta afișează atunci „⚠️ ESTIMARE NESIGURĂ”.

Fiecare analiză păstrează în DB până la 10 dovezi (URL, preț, tip, potrivire). LLM-ul nu stabilește niciodată prețuri.
