"""Sondă temporară: robots.txt + statutul HTTP (fără conținut de anunțuri în log)."""
import requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; RadarDeals/1.0; uz personal)"}
for host in ("www.vavato.com", "www.troostwijkauctions.com", "www.surplex.com"):
    for path in ("/robots.txt", "/", "/ro", "/en"):
        try:
            r = requests.get(f"https://{host}{path}", headers=UA, timeout=20, allow_redirects=True)
            srv = r.headers.get("server", "") + " " + ("cf-ray" if "cf-ray" in r.headers else "")
            print(f"{host}{path} -> {r.status_code} {r.url[:80]} [{srv.strip()}] {len(r.text)}B")
            if path == "/robots.txt" and r.ok:
                print("\n".join("   " + l for l in r.text.splitlines()[:60]))
            if path != "/robots.txt" and r.ok:
                import re
                print("   api/next hints:", sorted(set(re.findall(r'(?:https?:)?//[a-z0-9.-]*(?:api|graphql)[a-z0-9./-]*', r.text)))[:8])
        except Exception as e:
            print(host, path, "ERR", e)
