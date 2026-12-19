"""Calibrare pe date reale: rulează căutările reale, analizează TOATE anunțurile și afișează DOAR statistici agregate
(logurile GitHub Actions sunt publice, deci nu tipărim anunțuri)."""
import random
import statistics
import time

import yaml

import scanner as s
from radar import analyze as ra
from radar.models import normalize

cfg = yaml.safe_load(open("config.yaml"))
cfg2 = cfg
searches = [x for x in cfg["autopilot"]]
random.seed(1)
pick = random.sample(searches, 24)
rows, srch_ok, srch_err = [], 0, 0
for sr in pick:
    sr = {**sr, "name": sr.get("name") or sr.get("q") or sr.get("autovit")}
    url = s.build_url(sr, {"zona": ""})
    if not s.allowed_by_robots(url):
        continue
    try:
        ads = s.get_listings(s.fetch(url), url, 5.0)
        srch_ok += 1
    except Exception:
        srch_err += 1
        continue
    good = [a for a in ads if not s.is_junk(a, sr, cfg["defaults"], False)]
    comps = [{"url": a["url"], "title": a["title"], "price": a["price"]} for a in good]
    for a in good:
        l = normalize(a, sr["name"])
        if not l:
            continue
        an = ra.analyze(l, comps, liquidity=sr.get("cerere", "medie"), cfg=cfg2, query=sr.get("q") or sr["name"],
                        history_prices=[c["price"] for c in comps] * 2)
        susp = any("posibil alt produs" in m for m in (an.score.motive_respins if an.score else []))
        if an.profit:
            rows.append((an.score.total, an.profit.profit_net, an.profit.roi, an.estimate.confidence, an.below_pct,
                         an.estimate.used, an.identity.high_risk, sr.get("min_profit", 0), an.passed, susp))
    time.sleep(2.5)
print("ALERTE cu regulile noi:", sum(1 for r in rows if r[8]), "· blocate ca posibil alt produs:", sum(1 for r in rows if r[9]))
print(f"căutări OK {srch_ok}, erori {srch_err}, anunțuri analizate {len(rows)}")
if rows:
    sc = sorted(r[0] for r in rows)
    print("scor percentile 50/90/95/99/max:", [sc[int(len(sc) * q) - 1] for q in (0.5, 0.9, 0.95, 0.99)] + [sc[-1]])
    cf = [r[3] for r in rows]
    print("încredere mediană", statistics.median(cf), "p90", sorted(cf)[int(len(cf) * .9)])
    print("comparabile mediane", statistics.median(r[5] for r in rows))
    for smin in (60, 65, 70, 75, 80):
        for cmin in (0.5, 0.6, 0.7):
            n = sum(1 for r in rows if r[0] >= smin and r[3] >= cmin and r[1] >= max(100, r[7] or 0) and r[2] >= 25 and not r[6])
            print(f"scor≥{smin} încredere≥{cmin}: {n} anunțuri ({n / len(rows) * 100:.1f}%)")
    deals = [r for r in rows if r[4] >= 30 and r[1] >= 200]
    print(f"criteriul vechi (≥30% sub, profit≥200): {len(deals)}; scor median al lor:",
          statistics.median([r[0] for r in deals]) if deals else None)
