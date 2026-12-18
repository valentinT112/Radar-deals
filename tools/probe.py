import sys, re, requests, collections
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
for u in sys.argv[1:]:
    try:
        r=requests.get(u,headers={"User-Agent":UA,"Accept-Language":"ro-RO"},timeout=30)
        print("==",u,r.status_code,len(r.text),r.url)
        s=BeautifulSoup(r.text,"html.parser")
        hrefs=[a["href"] for a in s.find_all("a",href=True)]
        pat=collections.Counter(re.sub(r"\d+","N",re.sub(r"https?://[^/]+","",h))[:60] for h in hrefs)
        for p,c in pat.most_common(12): print("  ",c,p)
        prices=re.findall(r"\d[\d .]*\s*(?:lei|RON|€)",s.get_text(" "))[:8]; print("  prices:",prices)
        ex=[h for h in hrefs if re.search(r"\d{6,}",h)][:5]; print("  ex:",ex)
    except Exception as e: print("ERR",u,e)
