"""Ce învață botul din voturile, cumpărările și vânzările tale.

Botul doar PROPUNE: un prag se schimbă numai după ce apeși ✅. Fiecare propunere și fiecare decizie rămân în istoric, cu cifrele
pe care s-au bazat (`/propuneri`, `/decizii`)."""
from __future__ import annotations

import json
import statistics
import time

SCHEMA = """CREATE TABLE IF NOT EXISTS decizii(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, kind TEXT, key TEXT, text TEXT, old TEXT, new TEXT, basis TEXT, status TEXT, decided INTEGER);
CREATE INDEX IF NOT EXISTS ix_decizii ON decizii(status, ts);"""
WAIT = 14 * 86400                                # o propunere respinsă nu revine mai devreme de două săptămâni
ICON = {"propus": "⏳", "aprobat": "✅", "respins": "❌", "anulat": "↩️"}


def propose(db, kind, key, text, old, new, basis, now=None):
    """Id-ul propunerii noi; None dacă una la fel așteaptă deja sau a fost respinsă de curând."""
    now = int(now or time.time())
    r = db.c.execute("SELECT status, ts, decided FROM decizii WHERE kind=? AND key=? ORDER BY id DESC LIMIT 1", (kind, key)).fetchone()
    if r and (r["status"] == "propus" or r["status"] == "respins" and now - (r["decided"] or r["ts"]) < WAIT):
        return None
    return db.c.execute("INSERT INTO decizii(ts, kind, key, text, old, new, basis, status) VALUES(?,?,?,?,?,?,?,'propus')", (now, kind, key, text, json.dumps(old), json.dumps(new), basis)).lastrowid


def get(db, pid):
    return db.c.execute("SELECT * FROM decizii WHERE id=?", (pid,)).fetchone()


def pending(db) -> list:
    return db.c.execute("SELECT * FROM decizii WHERE status='propus' ORDER BY id").fetchall()


def history(db, n=15) -> list:
    return db.c.execute("SELECT * FROM decizii WHERE status<>'propus' ORDER BY decided DESC LIMIT ?", (n,)).fetchall()


def decide(db, settings: dict, pid: int, yes: bool, now=None):
    """Aplică sau respinge o propunere. Întoarce rândul; None dacă era deja hotărâtă."""
    r = get(db, pid)
    if not r or r["status"] != "propus":
        return None
    if yes:
        apply(settings, r["kind"], r["key"], json.loads(r["new"]))
    db.c.execute("UPDATE decizii SET status=?, decided=? WHERE id=?", ("aprobat" if yes else "respins", int(now or time.time()), pid))
    return get(db, pid)


def undo(db, settings: dict, pid: int, now=None):
    """Întoarce o schimbare aprobată la valoarea de dinainte."""
    r = get(db, pid)
    if not r or r["status"] != "aprobat":
        return None
    apply(settings, r["kind"], r["key"], json.loads(r["old"]))
    db.c.execute("UPDATE decizii SET status='anulat', decided=? WHERE id=?", (int(now or time.time()), pid))
    return get(db, pid)


def apply(settings: dict, kind: str, key: str, value):
    """Unde se scrie fiecare fel de schimbare. None = revine la valoarea din configurare."""
    group = settings.setdefault({"reducere": "pct_adj", "prag": "praguri", "cost": "profit", "regula": "reguli"}[kind], {})
    if value is None:
        group.pop(key, None)
    else:
        group[key] = value


# ---------- de unde vin propunerile ----------
def from_votes(db, settings, name: str, votes: dict):
    """Același fel de alertă marcat de cel puțin 3 ori 👎 (și cel puțin 60% din voturi): cerem o reducere mai mare acolo."""
    tot = votes["up"] + votes["down"]
    now = settings.get("pct_adj", {}).get(name, 0)
    if votes["down"] < 3 or votes["down"] / tot < 0.6 or now >= 20:
        return None
    return propose(db, "reducere", name, f"La „{name}” ai marcat {votes['down']} alerte false din {tot}. Propun să cer acolo o reducere cu 5 puncte mai mare.", now, now + 5, f"{votes['down']} 👎 și {votes['up']} 👍")


def closed(db) -> list:
    """Vânzările notate care au și o estimare la cumpărare: (estimat, obținut)."""
    return [(r[0], r[1]) for r in db.c.execute("SELECT p.est_resale, s.price FROM sales s JOIN purchases p ON p.id=s.purchase_id WHERE p.est_resale>0 AND s.price>0")]


def from_sales(db, settings, discount: float):
    """Cu cel puțin 5 vânzări reale putem compara estimarea cu realitatea și corecta reducerea aplicată prețurilor cerute."""
    v = closed(db)
    if len(v) < 5:
        return None
    ratio = statistics.median(got / est for est, got in v)
    if 0.95 <= ratio <= 1.08:
        return None
    new = round(min(0.25, max(0.0, 1 - (1 - discount) * ratio)), 2)
    if abs(new - discount) < 0.02:
        return None
    what = "mai puțin" if ratio < 1 else "mai mult"
    return propose(db, "cost", "reducere_preturi_cerute", f"În {len(v)} vânzări notate ai luat cu {abs(1 - ratio) * 100:.0f}% {what} decât am estimat. Propun să scad {new * 100:.0f}% din prețurile cerute, nu {discount * 100:.0f}%.",
                   settings.get("profit", {}).get("reducere_preturi_cerute"), new, f"{len(v)} vânzări, raport median {ratio:.2f}")


FLEX = {"roi": 15, "profit": 250, "sigure": 8, "incredere": 0.6}


def flexible_roi(an, rule) -> bool:
    """Regula opțională: la produsele scumpe, un câștig mare în lei ajunge și la un randament mai mic, dacă dovezile sunt bune."""
    r = {**FLEX, **(rule if isinstance(rule, dict) else {})}
    return bool(rule) and an.profit.profit_net >= r["profit"] and an.profit.roi >= r["roi"] and an.estimate.sure >= r["sigure"] and an.estimate.confidence >= r["incredere"]


def from_rejections(db, settings, now=None, on=False):
    """Oferte respinse doar pentru randament sub prag, dar care dispar la fel de repede ca acelea bune. Nu se mai propune dacă regula e pornită sau ai oprit-o tu."""
    if on or "roi_flexibil" in settings.get("reguli", {}):
        return None
    now = int(now or time.time())
    rows = db.c.execute("""SELECT COUNT(DISTINCT a.listing_id) n, AVG(a.profit_net) p FROM deal_analyses a WHERE a.ts>? AND a.passed=0 AND a.roi>=? AND a.roi<25 AND a.profit_net>=? AND a.confidence>=? AND a.n_comparables>=?
        AND a.reasons LIKE '%ROI sub%' AND a.grade='REJECT'""", (now - 7 * 86400, FLEX["roi"], FLEX["profit"], FLEX["incredere"], FLEX["sigure"])).fetchone()
    if not rows or rows["n"] < 10:
        return None
    return propose(db, "regula", "roi_flexibil", f"În ultimele 7 zile am respins {rows['n']} oferte cu profit estimat de cel puțin {FLEX['profit']} lei (în medie {rows['p']:.0f} lei), doar pentru că randamentul era între {FLEX['roi']}% și 25%. "
                   f"Propun să ți le trimit și pe ele, când am cel puțin {FLEX['sigure']} anunțuri identice. Blochezi mai mulți bani pentru același câștig.", None, FLEX, f"{rows['n']} oferte în 7 zile")


def line(r) -> str:
    """Un rând de istoric, pe înțelesul tuturor."""
    return f"{ICON.get(r['status'], '')} {time.strftime('%d.%m', time.gmtime((r['decided'] or r['ts']) + 7200))} · {r['text']} ({r['basis']})"
