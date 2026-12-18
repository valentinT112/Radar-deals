import sys,re,json,requests
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 RadarDeals/2.0 (uz personal)"
u=sys.argv[1]
h=requests.get(u,headers={"User-Agent":UA},timeout=30).text
s=BeautifulSoup(h,"html.parser")
nd=s.find("script",id="__NEXT_DATA__")
print("next_data:",bool(nd), len(nd.string or "") if nd else 0)
if nd:
    d=json.loads(nd.string)
    def walk(o,p="",depth=0):
        if depth>9: return
        if isinstance(o,dict):
            for k,v in o.items():
                if k in("edges","advertSearch","urqlState"): print("KEY",p+"/"+k,type(v).__name__)
                walk(v,p+"/"+k,depth+1)
    walk(d)
    us=d.get("props",{}).get("pageProps",{}).get("urqlState",{})
    for k,v in list(us.items())[:3]:
        dd=v.get("data")
        if isinstance(dd,str):
            j=json.loads(dd); txt=json.dumps(j)[:200]; print("URQL",k,txt)
            try:
                e=j["advertSearch"]["edges"]; print("EDGES",len(e)); n=e[0]["node"]; print(json.dumps(n,ensure_ascii=False)[:1500])
            except Exception as ex: print("noedges",ex)
