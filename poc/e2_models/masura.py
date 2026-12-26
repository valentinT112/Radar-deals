"""Doar citire: prima scanare pe versiunea noua."""
import base64, json, os, sys, time, zlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from radar.db import DB
db = DB.load_encrypted(Path("/tmp/r.enc"), Path("/tmp/r.db"), os.environ["TELEGRAM_TOKEN"]); H = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 7200)) if t else None
print("R scanari", [(H(r[0]), round((r[1] - r[0]) / 60) if r[1] else None, r[2], r[3]) for r in db.c.execute("SELECT started,finished,alerts,errors FROM scan_runs ORDER BY started DESC LIMIT 3")]); sec = {}
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
k = Fernet.generate_key()
w = serialization.load_pem_public_key((ROOT / "radar/quality_public_key.pem").read_bytes()).encrypt(k, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
x = base64.b64encode(w).decode() + "." + Fernet(k).encrypt(zlib.compress(json.dumps(sec, ensure_ascii=False).encode())).decode()
for i in range(0, len(x), 4000): print("ENC:" + x[i:i + 4000])
