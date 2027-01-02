"""Registrul tranzacțiilor: de la ofertă văzută la bani încasați.

Totul se păstrează ca evenimente („la 10:42, pe web, prețul de vânzare a devenit 3.100”). Starea unei tranzacții iese din evenimentele ei,
iar pentru fiecare câmp contează ultimul scris. Botul și platforma web își păstrează fiecare evenimentele proprii și le primesc pe ale celuilalt:
unirea dă același rezultat în orice ordine, iar un eveniment primit de două ori nu se numără de două ori. Nimic nu se șterge.

Calculul banilor nu e aici: o tranzacție cumpărată devine un rând din jurnal, iar profitul îl socotește `capital.gain`, ca în bot."""
from __future__ import annotations

import json
import math
import time
import uuid

from . import capital

STATUSES = {"opportunity": "Oportunitate", "saved": "Salvată", "purchased": "Cumpărată", "listed": "Scoasă la vânzare", "negotiating": "În negociere", "sold": "Vândută", "cancelled": "Anulată", "lost": "Pierdută"}
OWNED = ("purchased", "listed", "negotiating", "sold", "lost")      # banii au ieșit din buzunar
OPEN = ("purchased", "listed", "negotiating")
KINDS = {"transport": "transport", "reparatii": "reparații", "altele": "alte costuri"}
MONEY = ("asked", "buy", "list_price", "sell", "fees", "est_profit", "est_resale")
TIMES = ("t_buy", "t_list", "t_sell")
TEXT = {"title": 120, "url": 500, "note": 1000, "cat": 40, "source": 80, "country": 4, "listing": 120}
FIELDS = {"status", "days_est", *MONEY, *TIMES, *TEXT}
SCHEMA = """CREATE TABLE IF NOT EXISTS ledger_events(id TEXT PRIMARY KEY, deal TEXT, ts REAL, origin TEXT, data TEXT);
CREATE INDEX IF NOT EXISTS ix_ledger_deal ON ledger_events(deal, ts);"""


class Bad(ValueError):
    """O schimbare care nu are sens; mesajul e pentru om."""


def new_id() -> str:
    return uuid.uuid4().hex[:16]


def event(deal: str, data: dict, origin: str, ts=None) -> dict:
    return {"id": uuid.uuid4().hex, "deal": deal, "ts": float(ts or time.time()), "origin": origin, "data": data}


def valid_event(e) -> bool:
    return (isinstance(e, dict) and isinstance(e.get("id"), str) and 0 < len(e["id"]) <= 40 and isinstance(e.get("deal"), str) and 0 < len(e["deal"]) <= 40 and isinstance(e.get("data"), dict)
            and isinstance(e.get("ts"), (int, float)) and math.isfinite(e["ts"]) and isinstance(e.get("origin"), str) and all(k in FIELDS or k.startswith("cost:") for k in e["data"]))


def fold(events) -> dict:
    """{uid: tranzacție}. Ordinea în care vin evenimentele nu contează."""
    out = {}
    for e in sorted(events, key=lambda e: (e["ts"], e["id"])):
        d = out.setdefault(e["deal"], {"uid": e["deal"], "status": "opportunity", "title": "", "costs": {}, "created": e["ts"]})
        d["updated"] = e["ts"]
        for k, v in e["data"].items():
            if k.startswith("cost:"):
                if v is None:
                    d["costs"].pop(k[5:], None)
                else:
                    d["costs"][k[5:]] = v
            else:
                d[k] = v
    return out


# ---------- verificarea a ceea ce scrie omul ----------
def _sum(v, name):
    if v in (None, ""):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Bad(f"{name}: scrie un număr") from None
    if not math.isfinite(x) or not 0 <= x <= 10_000_000:
        raise Bad(f"{name}: suma trebuie să fie între 0 și 10.000.000 lei")
    return round(x, 2)


def clean(data: dict) -> dict:
    """Doar câmpurile cunoscute, cu tipurile lor. Ce nu recunoaște refuză, nu ignoră în tăcere."""
    out = {}
    names = {"buy": "Prețul de cumpărare", "sell": "Prețul de vânzare", "list_price": "Prețul de listare", "fees": "Comisionul", "asked": "Prețul cerut"}
    for k, v in data.items():
        if k == "status":
            if v not in STATUSES:
                raise Bad("Stare necunoscută")
            out[k] = v
        elif k in ("est_profit",):
            out[k] = None if v is None else round(float(v), 2)
        elif k in MONEY:
            out[k] = _sum(v, names.get(k, k))
        elif k in TIMES:
            if v is not None and not (isinstance(v, (int, float)) and 946684800 <= v <= time.time() + 2 * 86400):
                raise Bad("Data nu e bună: nu poate fi în viitor")
            out[k] = v
        elif k in TEXT:
            out[k] = " ".join(str(v or "").split())[:TEXT[k]] if k != "note" else str(v or "").strip()[:TEXT[k]]
        elif k == "days_est":
            out[k] = [float(x) for x in v][:2] if v else None
        else:
            raise Bad(f"Câmp necunoscut: {k[:30]}")
    if out.get("url") and not out["url"].startswith(("https://", "http://")):
        raise Bad("Linkul trebuie să înceapă cu https://")
    return out


def change(deal: dict | None, data: dict, now=None) -> dict:
    """Ce se scrie când omul schimbă o tranzacție, după ce verificăm că are sens. Completează singur datele calendaristice."""
    now, old = float(now or time.time()), deal or {}
    new = clean(data)
    after = {**old, **new}
    if not after.get("title"):
        raise Bad("Scrie numele produsului")
    s = after.get("status", "opportunity")
    if s in ("purchased", "listed", "negotiating", "sold") and not after.get("buy"):
        raise Bad("Scrie cu cât ai cumpărat")
    if s == "sold" and after.get("sell") is None:
        raise Bad("Scrie cu cât ai vândut")
    if s == "cancelled" and old.get("status") in OWNED and old.get("buy"):
        raise Bad("Produsul e deja cumpărat. Dacă nu-l mai poți vinde, trece-l la „Pierdută”; dacă l-ai notat din greșeală, întoarce-l la „Salvată”")
    if s in OWNED and after.get("buy") and not after.get("t_buy"):
        new["t_buy"] = now
    if s in ("listed", "negotiating") and not after.get("t_list"):
        new["t_list"] = now
    if s in ("sold", "lost") and not after.get("t_sell"):
        new["t_sell"] = now
    if s not in ("sold", "lost") and old.get("status") in ("sold", "lost"):        # întors din „vândută”: vânzarea nu mai există
        new.update(sell=None, t_sell=None, fees=None)
    if s in ("opportunity", "saved") and old.get("status") in OWNED:               # notat din greșeală ca fiind cumpărat
        new.update(buy=None, t_buy=None, list_price=None, t_list=None, sell=None, t_sell=None, fees=None)
    t = {**after, **new}
    if t.get("t_buy") and t.get("t_sell") and t["t_sell"] < t["t_buy"]:
        raise Bad("Vânzarea nu poate fi înaintea cumpărării")
    return {k: v for k, v in new.items() if old.get(k) != v}


def cost(amount, kind="altele", note="", now=None) -> tuple[str, dict]:
    x = _sum(amount, "Costul")
    if not x:
        raise Bad("Costul: scrie o sumă mai mare ca zero")
    if kind not in KINDS:
        raise Bad("Fel de cost necunoscut")
    return "cost:" + new_id(), {"suma": x, "fel": kind, "ce": " ".join(str(note or "").split())[:60] or KINDS[kind], "ts": float(now or time.time())}


# ---------- legătura cu jurnalul botului ----------
def owned(d: dict) -> bool:
    return d.get("status") in OWNED and d.get("buy") is not None


def to_item(d: dict) -> dict:
    """Rândul din jurnal al unei tranzacții cumpărate, exact în forma pe care o folosesc comenzile și `capital`."""
    out = {"ce": (d.get("title") or "produs")[:60], "cumparat": d["buy"], "t_cumparat": d.get("t_buy") or d["created"], "uid": d["uid"]}
    if d.get("costs"):
        out["costuri"] = sorted(({"suma": c["suma"], "ce": c.get("ce") or "cost", "ts": c.get("ts") or 0, "fel": c.get("fel") or "altele", "id": k} for k, c in d["costs"].items()), key=lambda c: (c["ts"], c["id"]))
    for k, name in (("est_profit", "estimat"), ("cat", "cat"), ("source", "sursa"), ("country", "tara"), ("days_est", "zile_est"), ("list_price", "listat"), ("t_list", "t_listat")):
        if d.get(k):
            out[name] = d[k]
    if d["status"] == "sold" and d.get("sell") is not None:
        out.update(vandut=d["sell"], t_vandut=d.get("t_sell") or d["updated"], taxe=d.get("fees") or 0)
    elif d["status"] == "lost":
        out.update(pierdut=True, t_vandut=d.get("t_sell") or d["updated"])
    return out


def from_item(x: dict, old: dict | None = None) -> dict:
    """Invers: ce spune jurnalul despre o tranzacție. Starea „scoasă la vânzare” o știe doar registrul, deci nu se pierde când botul scrie altceva."""
    was = (old or {}).get("status")
    status = "lost" if x.get("pierdut") else "sold" if x.get("vandut") is not None else was if was in OPEN else "purchased"
    out = {"title": x["ce"], "status": status, "buy": x["cumparat"], "t_buy": x["t_cumparat"]}
    for k, name in (("est_profit", "estimat"), ("cat", "cat"), ("source", "sursa"), ("country", "tara"), ("days_est", "zile_est")):
        if x.get(name):
            out[k] = x[name]
    done = status in ("sold", "lost")
    out.update(sell=x.get("vandut") if status == "sold" else None, t_sell=x.get("t_vandut") if done else None, fees=(x.get("taxe") or None) if status == "sold" else None)
    for c in x.get("costuri") or []:
        c.setdefault("id", new_id())
        out["cost:" + c["id"]] = {"suma": c["suma"], "ce": c.get("ce") or "cost", "ts": c.get("ts") or 0, "fel": c.get("fel") or guess(c.get("ce"))}
    return out


def guess(what) -> str:
    t = str(what or "").lower()
    return "transport" if any(w in t for w in ("drum", "transport", "curier", "benzin", "motorin", "livr")) else "reparatii" if any(w in t for w in ("repar", "pies", "service", "ecran", "bater", "schimb")) else "altele"


def view(d: dict, now=None) -> dict:
    """Tranzacția cu banii socotiți. Estimatul și realizatul stau în câmpuri diferite și nu se adună niciodată."""
    now = now or time.time()
    by = {k: round(sum(c["suma"] for c in d["costs"].values() if (c.get("fel") or "altele") == k), 2) for k in KINDS}
    x = to_item(d) if owned(d) else None
    net = capital.gain(x) if x else None
    spent = x["cumparat"] + capital.costs(x) if x else None
    end = d.get("t_sell") if d["status"] in ("sold", "lost") else now
    return {**{k: d.get(k) for k in ("uid", "status", "created", "updated", "days_est", *MONEY, *TIMES, *TEXT)}, "label": STATUSES[d["status"]], "costs": [{"id": k, **c} for k, c in sorted(d["costs"].items(), key=lambda i: i[1].get("ts") or 0)],
            "cost_by": by, "cost_total": round(sum(by.values()), 2), "invested": None if spent is None else round(spent, 2), "realized": None if net is None else round(net, 2),
            "realized_roi": round(100 * net / spent, 1) if net is not None and spent else None, "estimated": d.get("est_profit"), "days": round(max(0.0, end - d["t_buy"]) / 86400, 1) if x and d.get("t_buy") else None}


# ---------- păstrarea evenimentelor ----------
def setup(c):
    c.executescript(SCHEMA)


def put(c, events) -> int:
    """Adaugă evenimentele noi; cele știute deja se sar."""
    good = [e for e in events if valid_event(e)]
    before = c.total_changes
    c.executemany("INSERT OR IGNORE INTO ledger_events VALUES(?,?,?,?,?)", [(e["id"], e["deal"], e["ts"], e["origin"], json.dumps(e["data"], ensure_ascii=False)) for e in good])
    return c.total_changes - before


def get(c, origin=None) -> list:
    q, a = ("SELECT * FROM ledger_events WHERE origin=? ORDER BY ts", (origin,)) if origin else ("SELECT * FROM ledger_events ORDER BY ts", ())
    return [{"id": r[0], "deal": r[1], "ts": r[2], "origin": r[3], "data": json.loads(r[4])} for r in c.execute(q, a)]


def _mirror(db, x: dict):
    """Tabelele folosite de statistici spun același lucru ca jurnalul."""
    if not x.get("pid"):
        x["pid"] = db.add_purchase(None, x["ce"], x["cumparat"], None, x.get("estimat"), x["t_cumparat"])
    db.c.execute("UPDATE purchases SET title=?, price=?, costs=?, fees=? WHERE id=?", (x["ce"], x["cumparat"], capital.costs(x), x.get("taxe") or 0, x["pid"]))
    db.c.execute("DELETE FROM sales WHERE purchase_id=?", (x["pid"],))
    if capital.gain(x) is not None:
        db.c.execute("INSERT INTO sales(purchase_id, price, ts) VALUES(?,?,?)", (x["pid"], x.get("vandut") or 0, int(x.get("t_vandut") or time.time())))


def bot_sync(st: dict, db, remote=(), now=None) -> dict:
    """Partea botului: ce s-a schimbat prin comenzi devine evenimente, apoi intră ce a venit de pe web. Ordinea din jurnal (numerele din /profit) nu se schimbă."""
    now = float(now or time.time())
    setup(db.c)
    known, journal, saved = st.setdefault("ledger", {}), st.setdefault("jurnal", []), st.setdefault("watchlist", [])
    deals, mine = fold(get(db.c)), []
    urls = {w["u"]: w["uid"] for w in saved if w.get("u") and w.get("uid")}

    def note(uid, fields):
        last = known.get(uid) or {}
        diff = {k: v for k, v in fields.items() if last.get(k) != v}
        diff.update({k: None for k in last if k.startswith("cost:") and k not in fields and last[k] is not None})
        if diff:
            mine.append(event(uid, diff, "bot", now))

    for w in saved:
        if w.get("u") and not w.get("uid"):
            w["uid"] = new_id()
            urls[w["u"]] = w["uid"]
            note(w["uid"], {"status": "saved", "title": str(w.get("t") or "produs")[:120], "url": w["u"], "asked": w.get("p"), "est_profit": w.get("pr"), "est_resale": w.get("r"), "listing": w.get("l") or ""})
    for x in journal:
        if not x.get("uid"):
            x["uid"] = urls.get(x.get("url")) if x.get("url") in urls and urls[x["url"]] not in {y.get("uid") for y in journal} else new_id()
        note(x["uid"], {**from_item(x, deals.get(x["uid"])), **({"url": x["url"]} if x.get("url") else {})})
    if not saved:                                              # /salvate gol
        for uid, d in deals.items():
            if d["status"] == "saved" and known.get(uid, {}).get("status") == "saved":
                mine.append(event(uid, {"status": "cancelled"}, "bot", now))
    sent, got = put(db.c, mine), put(db.c, [e for e in remote if isinstance(e, dict) and e.get("origin") != "bot"])
    deals = fold(get(db.c))

    at = {x["uid"]: i for i, x in enumerate(journal)}
    for uid, d in sorted(deals.items(), key=lambda i: i[1].get("t_buy") or i[1]["created"]):
        if owned(d):
            new = to_item(d)
            if uid in at:
                x = journal[at[uid]]
                for k in ("vandut", "t_vandut", "taxe", "pierdut", "costuri", "listat", "t_listat"):
                    x.pop(k, None)
                x.update(new)
            else:
                journal.append(new)
                x = new
            _mirror(db, x)
    for x in [x for x in journal if x["uid"] in deals and not owned(deals[x["uid"]])]:      # întors la „salvată”: nu a fost cumpărat de fapt
        journal.remove(x)
        if x.get("pid"):
            db.c.execute("DELETE FROM sales WHERE purchase_id=?", (x["pid"],))
            db.c.execute("DELETE FROM purchases WHERE id=?", (x["pid"],))
    have = {w.get("uid") for w in saved}
    for uid, d in deals.items():
        if d["status"] == "saved" and d.get("url") and uid not in have:
            saved.append({"uid": uid, "u": d["url"], "t": (d["title"] or "produs")[:60], "p": d.get("asked") or 0, "r": d.get("est_resale"), "pr": d.get("est_profit"), "l": d.get("listing") or "", "n": "web", "ts": int(d["created"])})
    st["watchlist"] = [w for w in saved if not w.get("uid") or deals.get(w["uid"], {}).get("status") == "saved"][-50:]
    kept = {w.get("uid") for w in st["watchlist"]}
    st["ledger"] = {**{x["uid"]: from_item(x, deals.get(x["uid"])) for x in journal}, **{uid: {"status": "saved"} for uid in kept if uid}}
    db.c.commit()
    return {"trimise": sent, "primite": got, "tranzactii": len(deals)}
