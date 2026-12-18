import sys,re,requests,urllib.robotparser,collections
from urllib.parse import urlparse
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
PR=re.compile(r"(\d{1,3}(?:[.\s]\d{3})*(?:,\d{2})?|\d+\.\d{2})\s*(?:lei|Lei|LEI|RON)")
for u in sys.argv[1:]:
    p=urlparse(u); base=f"{p.scheme}://{p.netloc}"
    try:
        rt=requests.get(base+"/robots.txt",headers={"User-Agent":UA},timeout=15)
        rp=urllib.robotparser.RobotFileParser(); rp.parse(rt.text.splitlines() if rt.status_code==200 else [])
        r=requests.get(u,headers={"User-Agent":UA,"Accept-Language":"ro-RO"},timeout=20)
        s=BeautifulSoup(r.text,"html.parser")
        cards=0;ex=None
        for el in s.find_all(["div","li","article"]):
            t=el.get_text(" ",strip=True)
            ps=PR.findall(t)
            if len(ps)==2 and len(t)<350 and el.find("a",href=True):
                cards+=1
                if not ex: ex=(t[:160], el.find("a",href=True)["href"][:100])
        print(f"RES {r.status_code} robots_ok={rp.can_fetch('*',u)} 2price_cards={cards} {u} -> {r.url[:70]}")
        if ex: print("   EX:",ex)
    except Exception as e: print("RES ERR",u,str(e)[:80])
