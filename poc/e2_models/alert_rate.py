"""Doar citire, doar cifre agregate: câte analize și alerte pe oră, ultimele 30 de ore."""
import os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from radar.db import DB
subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "data"], check=True)
Path("/tmp/r.enc").write_bytes(subprocess.run(["git", "show", "FETCH_HEAD:radar.db.enc"], capture_output=True).stdout)
db = DB.load_encrypted(Path("/tmp/r.enc"), Path("/tmp/r.db"), os.environ["TELEGRAM_TOKEN"])
cut = int(time.time() - 30 * 3600)
print("ora UTC | scanari | anunturi | analize | alerte | tinte_analizate")
for r in db.c.execute("""SELECT strftime('%m-%d %H', ts, 'unixepoch') h, COUNT(*) an, SUM(alerted) al,
                         SUM(search LIKE 'Țintă%') t FROM deal_analyses WHERE ts>=? GROUP BY h ORDER BY h""", (cut,)):
    sc = db.c.execute("SELECT COUNT(*), SUM(listings) FROM scan_runs WHERE strftime('%m-%d %H', started, 'unixepoch')=?", (r["h"],)).fetchone()
    print(r["h"], "|", sc[0], "|", sc[1], "|", r["an"], "|", r["al"], "|", r["t"])
print("respinse azi pe motive:", db.rejection_reasons(days=1, n=6))
