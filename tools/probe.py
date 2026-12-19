import re, json, requests
UA = {"User-Agent": "Mozilla/5.0 (compatible; RadarDeals/1.0; uz personal)"}
for host in ("www.vavato.com", "www.troostwijkauctions.com"):
    h = requests.get(f"https://{host}/en", headers=UA, timeout=30).text
    links = sorted(set(re.findall(r'href="(/en/[^"#?]{2,120})"', h)))
    terms = [l for l in links if re.search(r"term|condition|legal|voorwaard|use", l, re.I)]
    cats = [l for l in links if "/c/" in l][:15]
    print(host, "linkuri:", len(links), "\n termeni:", terms[:10], "\n categorii:", cats)
    nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    print(" __NEXT_DATA__:", bool(nd), len(nd.group(1)) if nd else 0)
    for t in terms[:4]:
        try:
            tx = re.sub(r"<[^>]+>", " ", requests.get(f"https://{host}{t}", headers=UA, timeout=30).text)
            tx = re.sub(r"\s+", " ", tx)
            hits = re.findall(r"[^.]{0,200}(?:robot|scrap|crawl|automat|spider|data min)[^.]{0,200}\.", tx, re.I)
            print(f"  {t}: {len(tx)} caractere, fraze relevante: {len(hits)}")
            for x in hits[:6]:
                print("   >>", x.strip()[:380])
        except Exception as e:
            print("  ", t, "ERR", e)
    if cats:
        c = requests.get(f"https://{host}{cats[0]}", headers=UA, timeout=30)
        nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', c.text, re.S)
        print(" categorie", cats[0], c.status_code, "NEXT_DATA:", bool(nd))
        if nd:
            d = json.loads(nd.group(1))
            def keys(o, p="", depth=0):
                if depth > 5: return
                if isinstance(o, dict):
                    for k, v in o.items():
                        if isinstance(v, list) and v and isinstance(v[0], dict):
                            print("   listă", p + "/" + k, len(v), "chei:", sorted(v[0].keys())[:25])
                        keys(v, p + "/" + k, depth + 1)
            keys(d)
