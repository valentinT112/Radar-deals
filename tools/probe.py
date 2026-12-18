import sys, re, requests, collections, urllib.robotparser
from urllib.parse import urlparse
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
for u in sys.argv[1:]:
    p=urlparse(u); base=f"{p.scheme}://{p.netloc}"
    try:
        rt=requests.get(base+"/robots.txt",headers={"User-Agent":UA},timeout=20)
        rp=urllib.robotparser.RobotFileParser(); rp.parse(rt.text.splitlines())
        ok=rp.can_fetch("*",u)
        r=requests.get(u,headers={"User-Agent":UA,"Accept-Language":"ro-RO"},timeout=30)
        print("==",u,"robots:",rt.status_code,"allowed:",ok,"page:",r.status_code,len(r.text))
        s=BeautifulSoup(r.text,"html.parser")
        hrefs=[a["href"] for a in s.find_all("a",href=True)]
        pat=collections.Counter(re.sub(r"\d+","N",re.sub(r"https?://[^/]+","",h))[:70] for h in hrefs)
        for q,c in pat.most_common(8): print("  ",c,q)
        print("  prices:",re.findall(r"\d[\d .,]*\s*(?:lei|Lei|RON|€)",s.get_text(" "))[:6])
    except Exception as e: print("ERR",u,e)
