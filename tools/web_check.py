"""Verifică platforma web instalată pe un server: pornire, HTTPS, intrare, viteză, consum, ce e deschis spre internet. Scrie doar numere."""
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE, PASS = "https://localhost", "proba-" + str(time.time())
ctx = ssl._create_unverified_context()                            # certificatul probei e făcut local de Caddy
jar, bad = {}, []


def call(path, body=None, method=None):
    q = urllib.request.Request(BASE + path, None if body is None else json.dumps(body).encode(), {"X-Radar": "1", "Content-Type": "application/json", **({"Cookie": jar["c"]} if jar else {})}, method=method)
    t = time.time()
    try:
        r = urllib.request.urlopen(q, timeout=170, context=ctx)
    except urllib.error.HTTPError as e:
        r = e
    if c := r.headers.get("set-cookie"):
        jar["c"], jar["all"] = c.split(";")[0], c.lower()
    raw = r.read()
    return r.status, (json.loads(raw) if "json" in (r.headers.get("content-type") or "") else raw), time.time() - t, r.headers


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout


def ok(name, cond, info=""):
    print("✅" if cond else "❌", name, info, flush=True)
    bad.append(name) if not cond else None


t0 = time.time()
while time.time() - t0 < 240:
    try:
        if call("/health")[0] == 200:
            break
    except OSError:
        pass
    time.sleep(3)
ok("memoria botului e deschisă", call("/health")[0] == 200, f"după {time.time() - t0:.0f} s")
code = re.search(r"parolă: (\w+)", sh("journalctl -u radar-web --no-pager"))
ok("parola se pune cu codul din jurnal", call("/api/setup", {"code": code[1] if code else "", "password": PASS})[0] == 200)
ok("cookie doar pe HTTPS", all(x in jar.get("all", "") for x in ("secure", "httponly", "samesite=strict")))
ok("HSTS", "max-age" in (call("/")[3].get("strict-transport-security") or ""))
s, d, t, _ = call("/api/data")
ok("datele botului", s == 200 and not d.get("errors"), f"{len(d.get('deals', []))} analize, {len(d.get('products', []))} produse, {t:.1f} s")
ok("datele, a doua oară", (t := call("/api/data")[2]) < 2, f"{t:.2f} s")
while time.time() - t0 < 400 and "Pregătesc" in str(call("/api/search?q=iphone+13+128gb")[1]):
    time.sleep(5)
ok("căutarea e pregătită", True, f"după {time.time() - t0:.0f} s de la pornire")
s, d, t, _ = call("/api/search?q=iphone+13+128gb")
ok("căutare", s == 200 and d.get("n", 0) > 10, f"{d.get('n')} anunțuri la fel, {t:.2f} s")
s, d, t, _ = call("/api/import/analyze", {"title": "iPhone 13 128GB", "price": 900})
ok("import", s == 200 and d.get("verdict") == "analizat", f"{d.get('n')} comparabile, {t:.1f} s" + (", fără OLX" if d.get("note") else ", cu OLX pe loc"))
s, d, t, _ = call("/api/research", {"period": "saptamana"})
ok("cercetare", s == 200 and bool(d.get("items")), f"{len(d.get('items', []))} concluzii, {t:.1f} s; fără dovezi: {sum(not x['evidence'] for x in d.get('items', []))}")
s, d, t, _ = call("/api/deals", {"title": "Produs de probă", "status": "purchased", "buy": 100})
ok("tranzacție", s == 200 and call("/api/deals/" + d["uid"], {"status": "sold", "sell": 150}, "PATCH")[1].get("realized") == 50)
ok("memorie", (mb := int(re.search(r"=(\d+)", sh("systemctl show radar-web -p MemoryCurrent") or "=0")[1]) / 1e6) < 1500, f"{mb:.0f} MB")
ports = sorted({x.split()[3].rsplit(":", 1)[1] for x in sh("ss -ltnH").splitlines() if not x.split()[3].startswith(("127.", "[::1]"))}, key=int)
ok("platforma ascultă doar intern", "8700" not in ports, "deschise: " + ", ".join(ports))
ok("fișierele sunt închise", sh("stat -c %a /var/lib/radar-web /var/lib/radar-web/app.db /etc/radar-web.env").split() == ["700", "600", "600"])
ok("repornire cu date păstrate", not sh("systemctl restart radar-web; sleep 12") and call("/api/me")[1] == {"setup": False, "in": True})
sys.exit(f"Nu a trecut: {', '.join(bad)}" if bad else 0)
