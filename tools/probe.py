import sys,re,requests,collections,urllib.robotparser
from urllib.parse import urlparse
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
for u in sys.argv[1:]:
    p=urlparse(u); base=f"{p.scheme}://{p.netloc}"
    try:
        rt=requests.get(base+"/robots.txt",headers={"User-Agent":UA},timeout=20)
        rp=urllib.robotparser.RobotFileParser(); rp.parse(rt.text.splitlines() if rt.status_code==200 else [])
        print("==",u,"robots",rt.status_code,"allowed",rp.can_fetch("*",u))
        if rt.status_code==200: print("  ROBOTS:", " | ".join(l.strip() for l in rt.text.splitlines() if l.strip() and not l.startswith("#"))[:600])
        r=requests.get(u,headers={"User-Agent":UA,"Accept-Language":"ro-RO"},timeout=30)
        print("  page",r.status_code,len(r.text),r.url, "json-ish:", "application/json" in r.headers.get("content-type",""))
        s=BeautifulSoup(r.text,"html.parser")
        print("  title:", (s.title.string if s.title else "")[:80])
        hrefs=[a["href"] for a in s.find_all("a",href=True)]
        pat=collections.Counter(re.sub(r"\d+","N",re.sub(r"https?://[^/]+","",h))[:70] for h in hrefs)
        for q,c in pat.most_common(10): print("   ",c,q)
        print("  prices:",re.findall(r"\d[\d .,]*\s*(?:lei|Lei|LEI|RON|€|EUR)",s.get_text(" "))[:6])
        apis=set(re.findall(r"https?://[^\"' ]+/api/[^\"' ]{0,60}",r.text))
        print("  api refs:",list(apis)[:5])
    except Exception as e: print("ERR",u,e)

def grep_terms(u):
    try:
        t=BeautifulSoup(requests.get(u,headers={"User-Agent":UA},timeout=30).text,"html.parser").get_text(" ")
        hits=[m.group(0) for m in re.finditer(r"[^.]{0,120}(automat|robot|crawler|scrap|extrage)[^.]{0,120}",t,re.I)]
        print("TERMS",u,len(t),hits[:6])
    except Exception as e: print("ERR terms",u,e)
import os
for u in os.environ.get("TERMS","").split():
    grep_terms(u)
