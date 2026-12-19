import time, yaml, collections
import scanner as s
from radar import eu_auctions as reu
cfg = yaml.safe_load(open("config.yaml"))
s.TOKEN = None
out = []
s.send = lambda st, text, buttons=None: out.append(text)
orig = reu.parse_lot_delivery
dl = collections.Counter()
def spy(nd):
    r = orig(nd); dl["RO" if "RO" in r["delivery"] else ("ridicare" if r["pickup_only"] else "alte țări")] += 1; return r
reu.parse_lot_delivery = spy
scores = []
orig_an = s.ranalyze.analyze
def an_spy(*a, **k):
    r = orig_an(*a, **k)
    if r.score: scores.append((r.score.total, round(r.estimate.confidence, 2), round(r.profit.profit_net), r.passed))
    return r
s.ranalyze.analyze = an_spy
oc = s.olx_comparables
def oc_spy(cfg, q):
    c, u = oc(cfg, q); print(f"  q={q!r} -> {len(c)} anunțuri OLX"); return c, u
s.olx_comparables = oc_spy
st = {"settings": {}}
t = time.time(); n = s.scan_eu_auctions(cfg, st); print(f"durată {time.time()-t:.0f}s, alerte {n}")
print("livrare la loturile care au trecut filtrele:", dict(dl))
print("analize (scor, încredere, profit, trece):", sorted(scores, reverse=True)[:15])
print("sănătate:", st.get("source_health", {}).get("tbauctions"))
