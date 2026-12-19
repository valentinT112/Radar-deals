"""E1 + E2 (doar citire): măsoară calibrarea botului și caută modelele care aduc oportunități repetate.
Citește memoria criptată de pe ramura „data” DOAR în runner, nu scrie și nu publică nimic înapoi.
În jurnalul public apar doar cifre agregate; lista de modele (cu prețuri) se criptează cu cheia PoC."""
import base64
import json
import os
import re
import statistics
import subprocess
import sys
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "poc" / "marketplace_discovery"))
from radar.db import DB  # noqa: E402
from radar.identify import identify  # noqa: E402
from matching import prepare  # noqa: E402

MARGIN = 0.20          # marja cerută din metaprompt
COURIER = 35
RECOND = 0.03
GONE_AFTER_DAYS = 3    # nevăzut 3 zile = dispărut din căutare (vândut SAU retras SAU ieșit din prima pagină)


def load_db(token):
    work = Path("/tmp/radar_ro.db")
    if subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "data"]).returncode:
        sys.exit("nu pot aduce ramura data")
    blob = subprocess.run(["git", "show", "FETCH_HEAD:radar.db.enc"], capture_output=True).stdout
    enc = Path("/tmp/radar.db.enc")
    enc.write_bytes(blob)
    return DB.load_encrypted(enc, work, token)


def key_of(title):
    idt = identify(prepare(title))
    if not idt.brand or idt.accessory or idt.broken or not (idt.codes or idt.variants):
        return None, idt
    codes = sorted(c for c in idt.codes if not re.fullmatch(r"\d{3,}", c))[:4]
    return (idt.brand, " ".join(codes), " ".join(sorted(idt.variants)), " ".join(sorted(idt.storage))), idt


def pct(vals, p):
    v = sorted(vals)
    return v[min(len(v) - 1, int(p * (len(v) - 1) + 0.5))]


def main():
    token = os.environ["TELEGRAM_TOKEN"]
    db = load_db(token)
    c = db.c
    now = time.time()
    first, last = c.execute("SELECT MIN(first_seen), MAX(last_seen) FROM listings").fetchone()

    # ---------------- E1: calibrare
    e1 = {"zile_de_date": round((last - first) / 86400, 1) if first else 0}
    for d in (7, 30):
        s = db.stats(days=d)
        e1[f"{d}z"] = {k: s[k] for k in ("listings", "analize", "alerte", "feedback", "precizie", "cumparate",
                                         "vandute", "profit_realizat", "profit_estimat_vandute")}
    e1["alerte_total"] = c.execute("SELECT COUNT(*) FROM deal_analyses WHERE alerted=1").fetchone()[0]
    e1["alerte_cu_feedback"] = c.execute(
        "SELECT COUNT(DISTINCT analysis_id) FROM deal_feedback WHERE action IN ('good','false')").fetchone()[0]
    e1["motive_feedback"] = dict(Counter(r[0] for r in c.execute(
        "SELECT reason FROM deal_feedback WHERE reason<>''")))

    # ---------------- E2: modele cu oportunități repetate
    groups = defaultdict(list)
    for r in c.execute("SELECT title, last_price, min_price, first_seen, last_seen, condition, search FROM listings "
                       "WHERE source LIKE 'olx%' AND last_price>=150"):
        k, idt = key_of(r["title"])
        if k:
            groups[k].append({**dict(r), "cond": idt.condition, "query": idt.query})
    rows = []
    for k, items in groups.items():
        used = [i for i in items if i["cond"] != "nou"]
        if len(used) < 12:
            continue
        prices = [i["last_price"] for i in used]
        med = statistics.median(prices)
        lo, hi = pct(prices, 0.25), pct(prices, 0.75)
        if med < 300 or (hi - lo) / med > 0.9:          # ieftin sau prea amestecat (grup neomogen)
            continue
        buy_max = med * (1 - MARGIN) - COURIER - RECOND * med
        days_span = max(1.0, (max(i["last_seen"] for i in used) - min(i["first_seen"] for i in used)) / 86400)
        under = [i for i in used if i["min_price"] <= buy_max]
        gone = [i for i in used if now - i["last_seen"] > GONE_AFTER_DAYS * 86400]
        dom = [(i["last_seen"] - i["first_seen"]) / 86400 for i in gone]
        label = Counter(i["query"] for i in used if i["query"]).most_common(1)
        rows.append({
            "model": (label[0][0] if label else " ".join(k[:3])) + (f" {k[3]}" if k[3] else ""),
            "cheie": list(k), "cautare": Counter(i["search"] for i in used).most_common(1)[0][0],
            "n_folosite": len(used), "pe_luna": round(len(used) / days_span * 30, 1),
            "mediana": round(med), "p25": round(lo), "p75": round(hi), "pret_max_cumparare": round(buy_max),
            "sub_pret_max": len(under), "oportunitati_pe_luna": round(len(under) / days_span * 30, 1),
            "profit_tinta": round(med * 0.9 - buy_max - COURIER - RECOND * med),
            "zile_pe_piata_median": round(statistics.median(dom), 1) if dom else None,
            "disparute_pct": round(100 * len(gone) / len(used)),
        })
    for r in rows:   # scor = câți bani pe lună ar putea ieși, penalizat de vânzarea lentă
        speed = 1.0 if (r["zile_pe_piata_median"] or 30) <= 10 else 0.6
        r["scor"] = round(r["oportunitati_pe_luna"] * max(r["profit_tinta"], 0) * speed)
    rows.sort(key=lambda r: r["scor"], reverse=True)

    print("E1 (agregat):", json.dumps(e1, ensure_ascii=False))
    print(f"E2: {len(groups)} grupuri de produse identificate; {len(rows)} cu ≥12 anunțuri folosite; "
          f"{sum(1 for r in rows if r['oportunitati_pe_luna'] >= 1)} cu ≥1 oportunitate pe lună")

    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    pub = serialization.load_pem_public_key(
        (ROOT / "poc" / "marketplace_discovery" / "poc_public_key.pem").read_bytes())
    k = Fernet.generate_key()
    wrapped = pub.encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    blob = json.dumps({"k": base64.b64encode(wrapped).decode(), "d": Fernet(k).encrypt(
        zlib.compress(json.dumps({"e1": e1, "models": rows[:120]}, ensure_ascii=False).encode(), 9)).decode()})
    for i in range(0, len(blob), 4000):
        print("ENC:" + blob[i:i + 4000])


if __name__ == "__main__":
    main()
