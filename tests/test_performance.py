"""Viteza motorului, cu limite largi (de câteva ori peste cât durează azi), ca o schimbare să nu facă scanarea de zece ori mai lentă fără să se vadă."""
import random
import time

from radar import analyze, catalog, identify as I
from radar.db import DB
from radar.models import normalize

BRANDS = ["iPhone {n}", "iPhone {n} Pro Max", "Samsung Galaxy S{n} Ultra", "Xiaomi {n}T Pro", "Bosch GSR {n}V-55", "Makita DHP{n}4", "Dell Latitude 54{n}", "Garmin Fenix {n}", "PlayStation {n} Slim"]
EXTRA = ["128GB, stare foarte buna, baterie 89%", "256 GB negru, garantie", "ca nou, la cutie, accept verificare", "folosit putin, pret negociabil", "512GB 12GB RAM, factura"]


def titles(n, seed=1):
    r = random.Random(seed)
    return [f"{r.choice(['Vand ', '', 'Ofertă '])}{r.choice(BRANDS).format(n=r.randint(5, 24))} {r.choice(EXTRA)}" for _ in range(n)]


def timed(fn):
    t = time.perf_counter()
    out = fn()
    return out, time.perf_counter() - t


def test_reading_titles_is_fast():
    ids, s = timed(lambda: [I.identify(t) for t in titles(2000)])
    assert s < 8, f"{s:.1f} s pentru 2.000 de titluri"                       # azi: ~1 s
    pairs, s = timed(lambda: sum(I.match(a, b)[0] == "exact" for a in ids[:200] for b in ids[:1000]))
    assert pairs and s < 4, f"{s:.1f} s pentru 200.000 de potriviri"           # azi: ~0,3 s


def test_judging_an_ad_stays_fast_with_a_big_memory(tmp_path):
    db, now = DB(tmp_path / "p.db"), int(time.time())
    r = random.Random(2)
    db.c.executemany("INSERT INTO listings(id, source, url, title, last_price, first_seen, last_seen, condition) VALUES(?,?,?,?,?,?,?,?)",
                     [(f"olx.ro:{i}", "olx.ro", f"https://www.olx.ro/{i}", t, r.randint(300, 4000), now, now, "folosit") for i, t in enumerate(titles(8000, 3))])
    _, s = timed(lambda: setattr(db, "index", catalog.Index(db)))
    assert s < 25, f"{s:.1f} s pentru indexul a 8.000 de anunțuri"             # azi: ~4 s
    lst = normalize({"url": "https://www.olx.ro/x", "title": "iPhone 13 Pro Max 128GB", "price": 900, "location": "Pitesti"}, "t")
    idt = I.identify(lst.title)
    _, s = timed(lambda: [analyze.analyze(lst, db.similar(idt), cfg={}, identity=idt) for _ in range(20)])
    assert s / 20 < 0.5, f"{s / 20:.2f} s pe anunț"                            # azi: ~0,03 s
