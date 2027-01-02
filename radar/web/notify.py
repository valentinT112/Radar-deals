"""Notificările pe telefon și calculator (Web Push). Pleacă doar pentru ofertele sigure, clasele A și B."""
from __future__ import annotations

import base64
import json
import time
from urllib.parse import urlparse

from .. import ledger

# serviciile de notificări ale browserelor; altă adresă nu se acceptă, ca serverul să nu poată fi pus să trimită cereri oriunde
HOSTS = (".googleapis.com", ".push.services.mozilla.com", ".notify.windows.com", ".push.apple.com")
MOST = 5


def _key(store):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    pem = store.get("vapid")
    if not pem:
        pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
        store.set("vapid", pem)
    return serialization.load_pem_private_key(pem.encode(), None)


def public_key(store) -> str:
    from cryptography.hazmat.primitives import serialization
    raw = _key(store).public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def add(store, x: dict):
    p, k = urlparse(str(x.get("endpoint") or "")), x.get("keys")
    if p.scheme != "https" or not (p.hostname or "").endswith(HOSTS) or not isinstance(k, dict) or not all(isinstance(k.get(n), str) and len(k[n]) < 200 for n in ("p256dh", "auth")):
        raise ledger.Bad("Browserul nu a trimis o adresă de notificări cunoscută")
    store.run("INSERT OR REPLACE INTO push VALUES(?,?,?,0)", x["endpoint"][:1000], json.dumps({"endpoint": x["endpoint"][:1000], "keys": {n: k[n] for n in ("p256dh", "auth")}}), time.time())


def send(store, message: dict, post=None) -> int:
    """La câte dispozitive a ajuns. Un dispozitiv care nu mai există iese din listă."""
    from cryptography.hazmat.primitives import serialization
    subs, n = store.rows("SELECT endpoint, data FROM push"), 0
    if not subs:
        return 0
    if post is None:
        from py_vapid import Vapid
        from pywebpush import webpush
        der = _key(store).private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        post = lambda sub, text: webpush(sub, text, vapid_private_key=Vapid.from_der(der), vapid_claims={"sub": "mailto:radar@localhost.invalid"}, ttl=3600, timeout=10)
    for s in subs:
        try:
            post(json.loads(s["data"]), json.dumps(message, ensure_ascii=False))
            store.run("UPDATE push SET fails=0 WHERE endpoint=?", s["endpoint"])
            n += 1
        except Exception as e:  # noqa: BLE001
            code = getattr(getattr(e, "response", None), "status_code", None)
            store.run("DELETE FROM push WHERE endpoint=? AND (? OR fails>=10)", s["endpoint"], code in (404, 410))
            store.run("UPDATE push SET fails=fails+1 WHERE endpoint=?", s["endpoint"])
    return n


def alerts(store, engine, now=None, post=None) -> int:
    """Ofertele sigure trimise de bot și neanunțate încă aici. La prima pornire nu trimite nimic din urmă."""
    now, seen = now or time.time(), store.get("anuntate")
    got = engine.new_alerts(now - 86400)
    new = [r for r in got if r["id"] not in set(seen or [])]
    if seen is None and not engine.db:
        return 0
    if new or seen is None:
        store.set("anuntate", ((seen or []) + [r["id"] for r in new])[-500:])
    if seen is None:
        return 0
    f = lambda v: f"{round(v or 0):,}".replace(",", ".")
    for r in new[-MOST:]:
        send(store, {"title": (r["title"] or "Ofertă")[:80], "body": f"{f(r['price'])} lei · câștig estimat {f(r['profit_net'])} lei · clasa {r['grade']}", "url": "/#live", "tag": str(r["id"])}, post)
    return len(new)
