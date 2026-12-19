import re, requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; RadarDeals/1.0; uz personal)"}
for host in ("www.vavato.com", "www.troostwijkauctions.com"):
    for slug in ("auction-platform-user-terms-and-conditions", "terms-and-conditions", "disclaimer"):
        u = f"https://{host}/en/{slug}"
        r = requests.get(u, headers=UA, timeout=30)
        tx = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", " ", r.text, flags=re.S)))
        hits = re.findall(r"[^.]{0,250}(?:robot|scrap|crawl|spider|data[- ]min|harvest|extract|systematic|\bbots?\b|automated (?:means|tools|systems|access|programs?))[^.]{0,250}\.", tx, re.I)
        hits = [x for x in hits if "autobid" not in x.lower()]
        print(f"{u} -> {r.status_code} · {len(tx)} car · clauze: {len(hits)}")
        for x in hits[:10]:
            print("   >>", x.strip()[:500])
