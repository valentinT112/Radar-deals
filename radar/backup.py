"""Copii de siguranță ale memoriei: 3 pe zile și 2 pe săptămâni, fiecare restaurată de probă imediat după ce e scrisă.

O copie e bună doar dacă se decriptează, baza trece verificarea de integritate și are la fel de multe date ca baza care rulează."""
from __future__ import annotations

import json
import sqlite3
import time

from .db import _unzip, decrypt

DAILY, WEEKLY = 3, 2
TABLES = ("listings", "listing_snapshots", "deal_analyses", "deal_feedback", "purchases", "sales", "cars", "motos", "shop_products", "scan_runs")
KEEP_ALL = ("deal_feedback", "purchases", "sales")        # scrise de om: nu au voie să scadă deloc


def slots(now=None, week_done=None) -> list:
    """Ramurile în care se scrie azi: una din cele 3 zilnice și, o dată pe săptămână, una din cele 2 săptămânale."""
    d = int((now or time.time()) + 7200) // 86400          # ziua, după ora României
    w = d // 7
    return [f"backup-zi-{d % DAILY}"] + ([f"backup-sapt-{w % WEEKLY}"] if week_done != w else [])


def week(now=None) -> int:
    return int((now or time.time()) + 7200) // 86400 // 7


def counts(c) -> dict:
    have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES if t in have}


def check(db_blob: bytes, state_blob: bytes, token: str) -> dict:
    """Restaurează copia într-o bază separată, în memorie, și spune ce conține. Nu atinge baza care rulează."""
    out = {"ok": False, "err": "", "counts": {}, "state": {}}
    try:
        c = sqlite3.connect(":memory:")
        c.deserialize(_unzip(decrypt(db_blob, token)))
        bad = c.execute("PRAGMA integrity_check").fetchone()[0]
        out["counts"] = counts(c)
        c.close()
        out["state"] = state_facts(json.loads(decrypt(state_blob, token)))
        out["err"] = "" if bad == "ok" else f"integritate: {bad[:80]}"
    except Exception as e:                                  # fără detalii: ar putea ajunge în jurnalul public
        out["err"] = type(e).__name__
    out["ok"] = not out["err"]
    return out


def state_facts(st: dict) -> dict:
    """Ce nu are voie să dispară din starea botului (doar numere, nu conținut)."""
    return {"owner": int(bool(st.get("owner"))), "custom": len(st.get("custom") or []), "settings": len(st.get("settings") or {}),
            "saved": len(st.get("watchlist") or []), "jurnal": len(st.get("jurnal") or []), "friends": len(st.get("friends") or {})}


def compare(copy: dict, live: dict) -> str:
    """Gol dacă în copie e tot ce e în baza care rulează; altfel, ce lipsește."""
    if not copy["ok"]:
        return copy["err"] or "nu se poate citi"
    for t, n in live.items():
        m = copy["counts"].get(t, 0)
        if (t in KEEP_ALL and m < n) or m < 0.9 * n:
            return f"{t}: {m} în copie, {n} în bază"
    return ""


def lost(before: dict, now: dict) -> str:
    """Pierdere de stare între pornire și salvare: proprietarul dispărut sau listele golite dintr-odată."""
    if before.get("owner") and not now.get("owner"):
        return "proprietarul"
    for k in ("custom", "settings", "saved", "jurnal"):
        if before.get(k, 0) >= 5 and now.get(k, 0) < 0.3 * before[k]:
            return k
    return ""
