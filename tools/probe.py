import sys,re,requests,collections,json
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
for u in sys.argv[1:]:
    try:
        r=requests.get(u,headers={"User-Agent":UA,"Accept-Language":"ro-RO"},timeout=30)
        print("==",u,r.status_code,len(r.text),r.url)
        s=BeautifulSoup(r.text,"html.parser")
        hrefs=[a["href"] for a in s.find_all("a",href=True)]
        pat=collections.Counter(re.sub(r"\d+","N",re.sub(r"https?://[^/]+","",h))[:60] for h in hrefs)
        for q,c in pat.most_common(10): print("   ",c,q)
        print("  prices:",re.findall(r"\d[\d .,]*\s*(?:lei|Lei|LEI)",s.get_text(" "))[:10])
        # find an element containing 2 prices
        for el in s.find_all(["div","li","article"]):
            t=el.get_text(" ",strip=True)
            if len(re.findall(r"\d[\d .,]*\s*(?:lei|Lei)",t))==2 and len(t)<400 and el.find("a",href=True):
                print("  CARD:",el.name,el.get("class"),"|",t[:250]); print("   link:",el.find("a",href=True)["href"][:120]); break
        for sc in s.find_all("script",type="application/ld+json")[:2]: print("  LD:",(sc.string or "")[:300])
    except Exception as e: print("ERR",u,e)
