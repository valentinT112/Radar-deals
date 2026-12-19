"""Calibrare pe date reale, cu fluxul din producție (prefiltru, identificare, căutare dedicată, potrivire strictă).
Afișează DOAR cifre agregate: logurile GitHub Actions sunt publice."""
import collections
import random
import statistics
import time

import yaml

import scanner as s
from radar import analyze as ra
from radar import identify as ri
from radar.db import DB
from radar.models import normalize

cfg = yaml.safe_load(open("config.yaml"))
s.DBX = DB()
random.seed(int(time.time()) // 86400)
pick = random.sample(cfg["autopilot"], 25)
pct = int(cfg["defaults"].get("deal_pct", 20))
stats = collections.Counter()
reasons = collections.Counter()
exact_counts, scores = [], []
budget = {"left": 250}
with_ded, page_only = [], []
for sr in pick:
    name = sr.get("name") or sr.get("q")
    url = s.build_url(sr, {"zona": ""})
    if not s.allowed_by_robots(url):
        continue
    try:
        ads = s.get_listings(s.fetch(url), url, 5.0)
    except Exception:
        stats["erori citire"] += 1
        continue
    good = [a for a in ads if not s.is_junk(a, sr, cfg["defaults"], False)]
    stats["anunțuri"] += len(good)
    if len(good) < 3:
        continue
    med = statistics.median(a["price"] for a in good)
    page = [{"url": a["url"], "title": a["title"], "price": a["price"]} for a in good]
    for a in good:
        idt = ri.identify(a["title"])
        stats["identificabile" if idt.identifiable and not idt.broken else ("stricate" if idt.broken else "neidentificabile")] += 1
        below = (med - a["price"]) / med * 100
        if below < pct:
            continue
        stats["candidați (≥%d%% sub mediana paginii)" % pct] += 1
        l = normalize(a, name)
        if not l or idt.broken or not idt.identifiable:
            reasons["stricat" if idt.broken else "neidentificabil"] += 1
            continue
        ded = s.model_comparables(cfg, idt.query, budget) if idt.query else []
        comps = page + ded
        page_only.append(ra.analyze(l, page, category=name, cfg=cfg).estimate.used)
        acfg = cfg
        if s.needs_pickup(sr, name):
            acfg = {**cfg, "profit": {**cfg["profit"], "curier": 0}}
        an = ra.analyze(l, comps, liquidity=sr.get("cerere", "medie"), category=name, cfg=acfg)
        exact_counts.append(an.estimate.used)
        with_ded.append(an.estimate.used)
        if not an.profit:
            reasons["prea puține identice"] += 1
            continue
        scores.append(an.score.total)
        if an.passed:
            stats["ALERTE"] += 1
        else:
            for m in an.score.motive_respins:
                reasons[m.split("(")[0].strip()] += 1
    time.sleep(2.5)
print("REZULTAT", dict(stats))
print("MOTIVE", reasons.most_common(12))
if exact_counts:
    z = sum(1 for x in exact_counts if x < 3)
    print(f"COMPARABILE identice la candidați: mediană {statistics.median(exact_counts)}, fără suficiente (<3): {z}/{len(exact_counts)} = {z * 100 // len(exact_counts)}%")
if scores:
    sc = sorted(scores)
    print("SCOR candidați p50/p90/max:", sc[len(sc) // 2], sc[int(len(sc) * .9) - 1 if len(sc) > 1 else 0], sc[-1])
print("căutări dedicate folosite:", 250 - budget["left"])
if page_only:
    print(f"IDENTICE: doar din pagina largă mediană {statistics.median(page_only)} (≥5: {sum(x >= 5 for x in page_only)}/{len(page_only)}); "
          f"cu căutare dedicată mediană {statistics.median(with_ded)} (≥5: {sum(x >= 5 for x in with_ded)}/{len(with_ded)})")
