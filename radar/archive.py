"""Arhiva: datele istorice nu se șterg. Ce iese din baza de lucru (ca ea să rămână mică) trece întâi în coada `arhiva`,
iar o dată pe zi pleacă într-un fișier criptat, pe ramura `arhiva-<an>-<lună>`. Coada se golește doar după ce fișierul a ajuns acolo."""
from __future__ import annotations

import json
import time

SCHEMA = "CREATE TABLE IF NOT EXISTS arhiva(kind TEXT, data TEXT);"
# ce păstrăm din fiecare tabel: fără linkuri lungi și fără date despre vânzători
KINDS = {
    "anunt": ("listings", "id source title search location first_price last_price min_price first_seen last_seen condition alerted_price brand model facts"),
    "pret": ("listing_snapshots", "listing_id price ts"),
    "analiza": ("deal_analyses", "listing_id ts search price median conservative n_comparables confidence profit_net roi score reasons grade score2 fp"),
    "masina": ("cars", "url mk title price year km fuel hp cc gear first ts"),
    "moto": ("motos", "url mk kind title price year km cc hp first ts"),
    "imob": ("imob", "*"),
    "magazin": ("shop_products", "pid shop title ean price first_day last_day hist state"),
    "pret_produs": ("product_prices", "fp day state n med"),
    "magazin_pret": ("", "pid hist"),                       # prețuri de magazin mai vechi de o lună, scrise direct în coadă
}


def columns(db, kind) -> list:
    table, cols = KINDS[kind]
    return [r[1] for r in db.c.execute(f"PRAGMA table_info({table})")] if cols == "*" else cols.split()


def move(db, kind: str, where: str, args=()) -> int:
    """Copiază rândurile în coadă, apoi le scoate din tabelul de lucru. Ambele în aceeași tranzacție."""
    table, cols = KINDS[kind][0], columns(db, kind)
    db.c.execute(f"INSERT INTO arhiva(kind, data) SELECT ?, json_array({','.join(cols)}) FROM {table} WHERE {where}", (kind, *args))
    return db.c.execute(f"DELETE FROM {table} WHERE {where}", args).rowcount


def pending(db) -> int:
    return db.c.execute("SELECT COUNT(*) FROM arhiva").fetchone()[0]


def pack(db) -> tuple[bytes, int, int]:
    """(conținutul necriptat al fișierului de azi, câte rânduri, până la ce rând)."""
    rows = db.c.execute("SELECT rowid, kind, data FROM arhiva ORDER BY rowid").fetchall()
    head = {"v": 1, "ts": int(time.time()), "coloane": {k: columns(db, k) for k in KINDS}}
    text = "\n".join([json.dumps(head, ensure_ascii=False)] + [f'["{r["kind"]}",{r["data"]}]' for r in rows])
    return text.encode(), len(rows), rows[-1]["rowid"] if rows else 0


def unpack(raw: bytes) -> dict:
    """{fel: [dict, …]} din conținutul decriptat al unui fișier."""
    lines = raw.decode().split("\n")
    cols, out = json.loads(lines[0])["coloane"], {}
    for line in lines[1:]:
        kind, vals = json.loads(line)
        out.setdefault(kind, []).append(dict(zip(cols[kind], vals)))
    return out


def clear(db, last: int):
    db.c.execute("DELETE FROM arhiva WHERE rowid<=?", (last,))


def push(git, branch: str, name: str, blob: bytes, msg: str) -> bool:
    """Adaugă un fișier pe o ramură separată, ca un commit nou, fără suprascriere forțată: fișierele de dinainte rămân.
    `git` e o funcție care rulează o comandă git și întoarce un obiect cu returncode și stdout."""
    old, parent = [], []
    if git("fetch", "-q", "--depth", "1", "origin", branch).returncode == 0:
        parent = ["-p", git("rev-parse", "FETCH_HEAD").stdout.decode().strip()]
        old = [x for x in git("ls-tree", "FETCH_HEAD").stdout.decode().splitlines() if x.split("\t", 1)[-1] != name]
    else:
        ls = git("ls-remote", "--heads", "origin", branch)
        if ls.returncode or ls.stdout.strip():
            return False                                   # ramura există, dar nu o putem citi acum: nu riscăm
    sha = git("hash-object", "-w", "--stdin", inp=blob).stdout.decode().strip()
    tree = git("mktree", inp=("\n".join(old + [f"100644 blob {sha}\t{name}"]) + "\n").encode()).stdout.decode().strip()
    commit = git("commit-tree", tree, *parent, "-m", msg).stdout.decode().strip()
    if not (sha and tree and commit) or git("push", "-q", "origin", f"{commit}:refs/heads/{branch}").returncode:
        return False
    return git("ls-remote", "--heads", "origin", branch).stdout.decode().startswith(commit)
