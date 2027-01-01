"""Măsurarea identificării pe titluri reale, etichetate de mână.

Titlurile sunt anunțuri ale altor oameni, deci stau criptate în `tests/data/benchmark.bin` și se pot deschide doar cu tokenul botului
(Actions → „Benchmark”). În jurnal apar doar cifre. Precizie = cât din ce spune motorul e corect; recall = cât din produsele din mostră le recunoaște."""
from __future__ import annotations

import json
import re
import zlib
from pathlib import Path

from . import identify as I

FILE = Path(__file__).resolve().parents[1] / "tests" / "data" / "benchmark.bin"
ROMAN = {"genii": "gen2", "geniii": "gen3", "geniv": "gen4"}


# ---------- cutia criptată: oricine poate pune în ea cu cheia publică, doar botul o poate deschide ----------
def _private(token: str):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return X25519PrivateKey.from_private_bytes(HKDF(hashes.SHA256(), 32, None, b"radar-benchmark-v1").derive(token.encode()))


def _box(shared: bytes):
    import base64

    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return Fernet(base64.urlsafe_b64encode(HKDF(hashes.SHA256(), 32, None, b"radar-benchmark-box").derive(shared)))


def public_key(token: str) -> str:
    return _private(token).public_key().public_bytes_raw().hex()


def seal(data, public_hex: str) -> bytes:
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    eph = X25519PrivateKey.generate()
    body = _box(eph.exchange(X25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)))).encrypt(zlib.compress(json.dumps(data, ensure_ascii=False).encode(), 9))
    return eph.public_key().public_bytes_raw() + body


def unseal(blob: bytes, token: str):
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    return json.loads(zlib.decompress(_box(_private(token).exchange(X25519PublicKey.from_public_bytes(blob[:32]))).decrypt(blob[32:])))


# ---------- notele ----------
def name(q) -> str:
    """Răspunsul motorului, scris ca etichetele: „marcă coduri variante generație memorie”, „acc” (accesoriu) sau „-” (nu știm)."""
    if q.accessory or "posibil fals" in q.risks:
        return "acc"
    if not q.identifiable:
        return "-"
    x = [q.brand] + sorted(q.codes) + sorted(q.variants) + sorted(q.gen) + sorted(q.storage)
    if any(q.mac):
        x = [q.brand, "macbook"] + [v for v in (("air" if "air" in q.tokens else "pro"), q.mac[0], str(q.mac[1] or ""), q.mac[2] and "m" + q.mac[2], q.mac[3]) if v] + sorted(q.storage)
    return " ".join(x)


def loose(s: str):
    """Fără stil: marca, grupurile de cifre și variantele. „forerunner955” = „955”, „watch7” = „series7”."""
    w = [ROMAN.get(x, x) for x in s.split()]
    return w[0] if w else "", frozenset(d for x in w[1:] for d in re.findall(r"\d+", x)), frozenset(x for x in w[1:] if x in I.VARIANTS)


def identification(rows: list, strict=False) -> dict:
    """rows: [(titlu, [răspunsuri acceptate])]. „veh” (mașini, moto) nu se măsoară aici."""
    r = {"titluri": 0, "corecte": 0, "produse": 0, "spuse": 0, "alt_produs": 0, "inventate": 0, "ratate": 0}
    for title, gold in rows:
        if gold == ["veh"]:
            continue
        got = name(I.identify(title))
        none, no_product = got in ("acc", "-"), all(g in ("acc", "-") for g in gold)
        r["titluri"] += 1
        r["produse"] += not no_product
        r["spuse"] += not none
        if any((none and g in ("acc", "-")) or (set(got.split()) == set(g.split()) if strict else loose(got) == loose(g)) for g in gold):
            r["corecte"] += 1
        elif no_product:
            r["inventate"] += 1
        elif none:
            r["ratate"] += 1
        else:
            r["alt_produs"] += 1
    r["precizie"] = round(100 * (r["spuse"] - r["inventate"] - r["alt_produs"]) / max(1, r["spuse"]), 1)
    r["recall"] = round(100 * (r["produse"] - r["ratate"] - r["alt_produs"]) / max(1, r["produse"]), 1)
    return r


def pairs(rows: list) -> dict:
    """rows: [(titlu A, titlu B, etichetă)], S = același produs și aceeași configurație, D = altul, U = nu se poate ști, A = accesoriu."""
    tp = fp = fn = same = 0
    for a, b, lab in rows:
        x = I.identify(a)
        exact = I.match(x, I.identify(b))[0] == "exact" and x.identifiable and not x.accessory and not x.broken
        same += lab == "S"
        tp += lab == "S" and exact
        fn += lab == "S" and not exact
        fp += lab == "D" and exact
    return {"perechi": len(rows), "identice": same, "precizie": round(100 * tp / max(1, tp + fp), 1), "recall": round(100 * tp / max(1, same), 1), "gresite": fp, "ratate": fn}


def report(data: dict) -> str:
    """Doar cifre: se poate scrie în jurnalul public."""
    out = []
    for k, rows in data["titluri"].items():
        s, l = identification(rows, True), identification(rows)
        out.append(f"{k}: {l['titluri']} titluri, {l['produse']} produse · la fel ca un om: precizie {l['precizie']}%, recall {l['recall']}% · strict: {s['precizie']}% / {s['recall']}% · alt produs {l['alt_produs']}, inventate {l['inventate']}, ratate {l['ratate']}")
    p = pairs(data["perechi"])
    return "\n".join(out + [f"perechi: {p['perechi']}, identice {p['identice']} · precizie {p['precizie']}%, recall {p['recall']}% · greșite {p['gresite']}, ratate {p['ratate']}"])


def main(token: str) -> str:
    """Fără fișier, spune doar cheia publică, cu care se poate pune un set nou. Cheia publică nu deschide nimic."""
    if not FILE.exists():
        return f"Nu există încă setul de titluri. Cheia publică pentru a-l sigila: {public_key(token)}"
    return report(unseal(FILE.read_bytes(), token))


if __name__ == "__main__":
    import os
    print(main(os.environ["TELEGRAM_TOKEN"]))
