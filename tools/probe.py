import re, json, requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; RadarDeals/1.0; uz personal)"}
for host in ("www.vavato.com", "www.troostwijkauctions.com"):
    h = requests.get(f"https://{host}/en", headers=UA, timeout=30).text
    nd = json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S).group(1))
    legal = nd["props"]["pageProps"]["appSettings"]["appData"].get("footerLegalLinks", [])
    print(" structura:", json.dumps(legal[0])[:400])
    links = []
    for l in legal:
        found = re.findall(r'"(?:url|href|path|slug)"\s*:\s*"([^"]+)"', json.dumps(l))
        links.append((l.get("title"), found[0] if found else None))
    print(host, "linkuri legale:", links)
    for title, url in links:
        if not url: continue
        u = url if url.startswith("http") else f"https://{host}/en/" + url.lstrip("/")
        tx = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", requests.get(u, headers=UA, timeout=30).text))
        tx = re.sub(r"\{.*", "", tx[tx.find("Article") if "Article" in tx else 0:]) if False else tx
        hits = re.findall(r"[^.]{0,250}(?:robot|scrap|crawl|spider|data[- ]min|harvest|extract|systematic|bot\b|automated (?:means|tools|systems|access))[^.]{0,250}\.", tx, re.I)
        hits = [x for x in hits if "autobid" not in x.lower() and "robot vacuum" not in x.lower() and "robot clean" not in x.lower() and '"@type"' not in x]
        print(f"  {title}: {u} · {len(tx)} car · clauze: {len(hits)}")
        for x in hits[:10]:
            print("   >>", x.strip()[:500])
