"""Ce trimite platforma web botului: evenimentele din registru, criptate, pe ramura „app”.

Botul scrie doar pe „data”, web-ul doar pe „app”. Niciunul nu poate suprascrie munca celuilalt."""
from __future__ import annotations

import json
import zlib

from .db import decrypt, encrypt

BRANCH, FILE, EXTRA = "app", "events.enc", "extra.enc"


def pack(obj, token: str) -> bytes:
    return encrypt(zlib.compress(json.dumps(obj, ensure_ascii=False).encode(), 9), token)


def unpack(blob: bytes, token: str):
    return json.loads(zlib.decompress(decrypt(blob, token)))


def push(git, token: str, events: list, extra: dict | None = None) -> bool:
    entries = []
    for name, obj in ((FILE, events), (EXTRA, extra or {})):
        sha = git("hash-object", "-w", "--stdin", check=True, inp=pack(obj, token)).stdout.decode().strip()
        entries.append(f"100644 blob {sha}\t{name}")
    tree = git("mktree", check=True, inp=("\n".join(entries) + "\n").encode()).stdout.decode().strip()
    commit = git("commit-tree", tree, "-m", "registru web (criptat)", check=True).stdout.decode().strip()
    return git("push", "-q", "-f", "origin", f"{commit}:refs/heads/{BRANCH}").returncode == 0


def pull(git, token: str, last: str = "") -> tuple:
    """(semnul versiunii, evenimentele sau None dacă nu e nimic nou, restul). Ramura lipsă nu e o eroare: web-ul poate să nu existe."""
    r = git("ls-remote", "origin", f"refs/heads/{BRANCH}")
    head = r.stdout.decode().split()[0] if r.returncode == 0 and r.stdout.strip() else ""
    if not head or head == last:
        return head or last, None, {}
    if git("fetch", "-q", "--depth", "1", "origin", BRANCH).returncode:
        return last, None, {}
    get = lambda f: git("show", f"{head}:{f}").stdout
    extra = get(EXTRA)
    return head, unpack(get(FILE), token), unpack(extra, token) if extra else {}
