#!/usr/bin/env bash
# Aduce ultima versiune publicată. Dacă platforma nu mai răspunde după ea, se întoarce singură la cea dinainte.
set -euo pipefail
cd /opt/radar-web
as() { sudo -u radar "$@"; }
alive() { for _ in $(seq 60); do curl -fs -o /dev/null http://127.0.0.1:8700/api/me && return 0; sleep 2; done; return 1; }
old=$(as git rev-parse HEAD)
as git fetch -q origin main
new=$(as git rev-parse FETCH_HEAD)
[ "$old" = "$new" ] && [ "${1:-}" != "--acum" ] && { echo "Nimic nou."; exit 0; }
# copia bazei proprii, înainte de orice schimbare; rămân ultimele 7
install -d -m 700 /var/lib/radar-web/copii
.venv/bin/python - <<'P'
import glob, os, sqlite3, time
src = "/var/lib/radar-web/app.db"
if os.path.exists(src):
    to = f"/var/lib/radar-web/copii/app-{time.strftime('%Y%m%d-%H%M%S')}.db"
    a, b = sqlite3.connect(src), sqlite3.connect(to)
    a.backup(b); assert b.execute("PRAGMA integrity_check").fetchone()[0] == "ok"; b.close(); os.chmod(to, 0o600)
    for f in sorted(glob.glob("/var/lib/radar-web/copii/app-*.db"))[:-7]: os.remove(f)
P
chown -R radar:radar /var/lib/radar-web
put() { as git reset -q --hard "$1"; as .venv/bin/pip install -q -r requirements-web.txt; systemctl restart radar-web; }
put "$new"
if alive; then echo "Platforma merge cu ${new:0:7}."; else put "$old"; alive && echo "Versiunea ${new:0:7} nu a pornit; am revenit la ${old:0:7}."; exit 1; fi
