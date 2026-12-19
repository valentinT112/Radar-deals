# Securitate

- **Secrete:** stau doar în GitHub Secrets. Nu sunt în cod și nu se loghează. `.env.example` nu conține valori.
- **Date colectate:** salvate criptat (Fernet/AES-128 + HMAC), pe ramura `data`.
  - Repo-ul e public, iar termenii OLX interzic redistribuirea, deci nimic nu apare în clar.
  - Logurile Actions (publice) conțin doar numele căutărilor și numere.
  - Limitare: commiturile vechi ale lui `state.json`, de dinainte de 19.12.2026, rămân în istoricul git. Se pot șterge doar prin rescrierea istoricului (force-push pe `main`), care cere acordul proprietarului.
- **Telegram:** comenzile și butoanele sunt acceptate doar de la proprietar (`TELEGRAM_CHAT_ID` sau primul chat).
- **Validare:** prețurile, URL-urile și titlurile sunt validate la normalizare. Comenzile numerice sunt parsate defensiv.
- **Acces la site-uri:** robots.txt verificat la fiecare URL, ritm lent, User-Agent declarat.
  - Fără proxy-uri, fără browser „stealth”, fără ocolirea CAPTCHA/Cloudflare, fără conturi automatizate.
- **Datele vânzătorilor:** nu se colectează nume sau telefoane.
