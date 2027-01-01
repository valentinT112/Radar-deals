"""Securitate: cine poate comanda botul, ce ajunge în jurnalul public și ce are voie fiecare workflow."""
import re
import subprocess
from pathlib import Path

import requests

import scanner
from radar import dashboard
from tests.test_bot_pipeline import CFG, bot  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
SECRET = re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b|\bgh[pousr]_[A-Za-z0-9]{30,}\b|\bsk-ant-[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|\bRO\d{2}[A-Z]{4}[A-Z0-9]{16}\b")


def updates(monkeypatch, *msgs):
    sent = []
    monkeypatch.setattr(scanner, "TOKEN", "x")
    monkeypatch.setattr(scanner, "set_menu", lambda *a: True)
    monkeypatch.setattr(scanner, "tg", lambda m, **d: {"ok": True, "result": [{"update_id": i, **u} for i, u in enumerate(msgs)]} if m == "getUpdates" else sent.append((m, d)) or {"ok": True, "result": {"message_id": 1}})
    return sent


def test_a_stranger_cannot_change_anything(bot, monkeypatch):  # noqa: F811
    st = bot[0]
    st["owner"] = "42"
    sent = updates(monkeypatch, *[{"message": {"chat": {"id": 666}, "text": t}} for t in ("/pauza", "/setari roi 1", "/stoc", "/sterge 1", "/dashboard", "/cumparat 100 telefon")],
                   {"callback_query": {"id": "1", "from": {"id": 666}, "data": "pr|1|da", "message": {"chat": {"id": 666}, "message_id": 5}}})
    before = dict(st["settings"])
    scanner.process_updates(st, CFG) if hasattr(scanner, "process_updates") else scanner._process_updates(st, CFG)
    assert st["settings"] == before and not st.get("jurnal") and st["owner"] == "42"
    assert not [d for m, d in sent if str(d.get("chat_id")) == "666" and re.search(r"lei|stoc|profit|prag", str(d.get("text")), re.I)]
    updates(monkeypatch, {"message": {"chat": {"id": 42}, "text": "/pauza"}})     # aceeași comandă, de la proprietar, chiar schimbă ceva
    scanner.process_updates(st, CFG) if hasattr(scanner, "process_updates") else scanner._process_updates(st, CFG)
    assert st["settings"].get("pauza")


def test_errors_never_show_addresses_or_tokens():
    e = ValueError("nu pot citi https://api.telegram.org/bot123456:ABC/getUpdates?offset=5 acum")
    assert "123456" not in scanner.why(e) and "http" not in scanner.why(e)
    assert scanner.why(requests.ConnectionError("https://www.olx.ro/oferte/q-cautarea-mea/")) == "ConnectionError"
    assert scanner.pub("Tu: cadou pentru sotie") == "căutare proprie"


def test_no_secret_is_in_the_repository():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    for f in filter(None, files):
        p = ROOT / f
        if p.suffix in (".bin", ".png", ".enc") or not p.is_file() or p.stat().st_size > 2_000_000:
            continue
        assert not SECRET.search(p.read_text(encoding="utf-8", errors="ignore")), f"{f} pare să conțină un secret"


def test_workflows_have_the_least_rights():
    for p in (ROOT / ".github" / "workflows").glob("*.yml"):
        t = p.read_text(encoding="utf-8")
        assert "permissions:" in t, f"{p.name}: drepturile nu sunt scrise"
        assert "pull_request_target" not in t                                  # ar da secretele unui cod străin
        assert not re.search(r"(?:echo|print)[^\n]*secrets\.", t)
        if "contents: write" in t:
            assert p.name in ("scan.yml", "restore.yml")                       # doar ele scriu memoria


def test_dashboard_escapes_what_sellers_write(tmp_path):
    from radar.db import DB
    html = dashboard.render(DB(tmp_path / "s.db"), {}, st={"settings": {}, "jurnal": [{"ce": "</script><img src=x onerror=alert(1)>", "cumparat": 100, "t_cumparat": 1}]}, cfg=CFG)
    assert "<img src=x" not in html and "Content-Security-Policy" in html


def test_no_constant_is_silently_replaced():
    """Un nume scris a doua oară în același fișier îl înlocuiește pe primul fără nicio eroare. La pasul 10 a oprit așa, 15 minute, mașinile de pe OLX."""
    import ast
    from pathlib import Path
    root, bad = Path(__file__).resolve().parents[1], []
    for f in [root / "scanner.py", *sorted((root / "radar").glob("*.py"))]:
        seen = {}
        for n in ast.parse(f.read_text(encoding="utf-8")).body:
            names = [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else [n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else []
            for name in names:
                own = {x.id for x in ast.walk(n.value) if isinstance(x, ast.Name)} if isinstance(n, ast.Assign) else set()
                if name in seen and name not in own:                       # „X = {… din X}” e o prelucrare, nu o înlocuire
                    bad.append(f"{f.name}:{n.lineno} {name}")
                seen[name] = n.lineno
    assert not bad, bad
