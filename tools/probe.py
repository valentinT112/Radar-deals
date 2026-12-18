import sys,re,requests,urllib.robotparser
from urllib.parse import urlparse
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
PR=re.compile(r"\d{1,3}(?:[.\s]\d{3})*(?:,\d{2})?\s*(?:lei|Lei|LEI|RON)")
for u in sys.argv[1:]:
    p=urlparse(u); base=f"{p.scheme}://{p.netloc}"
    try:
        rt=requests.get(base+"/robots.txt",headers={"User-Agent":UA},timeout=15)
        rp=urllib.robotparser.RobotFileParser(); rp.parse(rt.text.splitlines() if rt.status_code==200 else [])
        ok=rp.can_fetch("*",u)
        r=requests.get(u,headers={"User-Agent":UA,"Accept-Language":"ro-RO"},timeout=20)
        s=BeautifulSoup(r.text,"html.parser"); t=s.get_text(" ")
        n=len(PR.findall(t)); dels=len(s.find_all(["del","s"]))
        print(f"RES {r.status_code} robots_ok={ok} prices={n} del={dels} len={len(r.text)} {u} -> {r.url[:80]}")
    except Exception as e: print("RES ERR",u,str(e)[:80])
