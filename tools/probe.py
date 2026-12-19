import requests, re, json
from bs4 import BeautifulSoup
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
out={}
for u in ["https://merkandi.us/brands/amazon/liquidation-auctions","https://merkandi.us/products/pre-sale-wholesale-mixed-amazon-returns-untested-75-below-retail-220-items-5-36-item-p23024/1648034"]:
    try:
        r=requests.get(u,headers={"User-Agent":UA},timeout=30)
        s=BeautifulSoup(r.text,"html.parser")
        links=[a for a in s.find_all("a",href=True) if re.search(r"/products/[^/]+/\d+",a["href"])]
        card=None
        if links:
            el=links[0]
            for _ in range(8):
                el=el.parent
                if el and len(el.get_text(" ",strip=True))>80: card=el;break
        out[u]={"status":r.status_code,"len":len(r.text),"nlinks":len(links),
          "first_links":[(a["href"],a.get_text(" ",strip=True)[:80]) for a in links[:6]],
          "card_html":str(card)[:3000] if card else None,
          "text_sample":s.get_text(" ",strip=True)[:3000]}
    except Exception as e: out[u]={"err":str(e)}
open("probe_out.json","w").write(json.dumps(out,indent=1,ensure_ascii=False))
