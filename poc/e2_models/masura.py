"""Ce a adus Profitshare după ce se iau și prețurile reduse. Doar citire."""
import base64, json, os, time, zlib, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from radar.db import DB
db = DB.load_encrypted(Path("/tmp/r.enc"), Path("/tmp/r.db"), os.environ["TELEGRAM_TOKEN"]); sec = {}
cols = [x[1] for x in db.c.execute("PRAGMA table_info(shop_products)")]; print("R coloane", cols)
d = int(time.time() // 86400)
for lab, q in (("noi azi", "first_day>=?"), ("noi ieri", "first_day=?-1")): print("R", lab, d, [tuple(x) for x in db.c.execute(f"SELECT shop, COUNT(*) FROM shop_products WHERE {q} AND shop IN ('citgrup.ro','depozitsolar.ro','coffeepoint.ro','hotpick.ro','vexio.ro','dwyn.ro','alecoair.ro') GROUP BY 1", (d,))])
print("R zile", tuple(db.c.execute("SELECT MIN(first_day), MAX(first_day) FROM shop_products").fetchone()))
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
k = Fernet.generate_key()
w = serialization.load_pem_public_key((ROOT / "radar/quality_public_key.pem").read_bytes()).encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
x = base64.b64encode(w).decode() + "." + Fernet(k).encrypt(zlib.compress(json.dumps(sec, ensure_ascii=False).encode())).decode()
for i in range(0, len(x), 4000): print("ENC:" + x[i:i + 4000])
