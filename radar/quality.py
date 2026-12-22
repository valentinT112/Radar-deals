"""Raport zilnic de calitate a alertelor, criptat: jurnalul GitHub e public, deci titlurile și prețurile nu apar în clar."""
from __future__ import annotations

import base64
import json
import time
import zlib
from pathlib import Path

KEY = Path(__file__).with_name("quality_public_key.pem")


def rows(db, hours=24, now=None):
    cut = int(now or time.time()) - hours * 3600
    return [dict(r) for r in db.c.execute(
        """SELECT a.ts, a.listing_id, a.search, a.price, a.median, a.conservative, a.n_comparables, a.confidence, a.profit_net,
                  a.score, a.passed, a.evidence, l.title, l.url FROM deal_analyses a LEFT JOIN listings l ON l.id=a.listing_id
           WHERE a.alerted=1 AND a.ts>=? ORDER BY a.ts""", (cut,))]


def encrypted_report(db, hours=24):
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    data = {"alerte": rows(db, hours), "verificari": db.check_summary(), "respinse": db.rejection_reasons(days=1)}
    k = Fernet.generate_key()
    wrapped = serialization.load_pem_public_key(KEY.read_bytes()).encrypt(
        k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    blob = base64.b64encode(wrapped).decode() + "." + Fernet(k).encrypt(
        zlib.compress(json.dumps(data, ensure_ascii=False).encode())).decode()
    return ["CALITATE-ENC:" + blob[i:i + 4000] for i in range(0, len(blob), 4000)]
