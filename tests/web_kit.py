"""O memorie mică a botului, cu anunțuri inventate, pentru testele platformei web."""
import json
import subprocess
import time

from radar.db import DB, _zip, encrypt

TOKEN = "123:proba"
WORDS = ("", " negru", " alb", " albastru", " cu husa", " impecabil", " ca nou", " roz", " verde", " rosu", " urgent")
ADS = [("iPhone 13 128GB stare buna", p) for p in (1150, 1180, 1200, 1210, 1230, 1190, 1250, 1170, 1220, 1205)]


def memory(path, now=None, alerts=(("B", 1),)):
    now, db = int(now or time.time()), DB(path)
    for i, (title, price) in enumerate(ADS + [("iPhone 13 128GB stare buna", 650)]):
        db.c.execute("INSERT INTO listings(id, source, url, title, location, first_price, last_price, min_price, currency, first_seen, last_seen, active, condition) VALUES(?,?,?,?,?,?,?,?,?,?,?,1,'folosit')",
                     (f"a{i}", "olx.ro", f"https://www.olx.ro/d/oferta/proba-{i}-IDab{i}.html", f"{title}{WORDS[i]}", "Pitesti", price, price, price, "RON", now - 86400 * 3, now - 3600))
    for g, sent in alerts:
        db.c.execute("INSERT INTO deal_analyses(listing_id, ts, search, price, median, conservative, n_comparables, confidence, profit_net, roi, score, reasons, evidence, alerted, grade, score2) VALUES('a10',?,'telefoane',650,1200,1000,10,0.7,250,38,80,'[]','[]',?,?,80)", (now - 600, sent, g))
    db.c.execute("INSERT INTO scan_runs(started, finished) VALUES(?,?)", (now - 900, now - 600))
    db.c.commit()
    return db


def remote(tmp_path):
    """Un GitHub de probă: (git din „server”, git din „bot”)."""
    bare = tmp_path / "hub.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)

    def at(name):
        d = tmp_path / name
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        subprocess.run(["git", "-C", str(d), "remote", "add", "origin", str(bare)], check=True)

        def git(*a, check=False, inp=None):
            r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-C", str(d), *a], capture_output=True, input=inp)
            if check and r.returncode:
                raise RuntimeError(r.stderr.decode()[:300])
            return r
        return git
    return at("server"), at("bot")


def publish(git, db, st, token=TOKEN):
    """Ce face botul la sfârșitul scanării: memoria criptată, pe ramura „data”."""
    db.c.commit()
    db.c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    src = open(db.c.execute("PRAGMA database_list").fetchone()[2], "rb").read()
    rows = []
    for name, blob in (("radar.db.enc", encrypt(_zip(src), token)), ("state.json.enc", encrypt(json.dumps(st).encode(), token))):
        rows.append(f"100644 blob {git('hash-object', '-w', '--stdin', check=True, inp=blob).stdout.decode().strip()}\t{name}")
    tree = git("mktree", check=True, inp=("\n".join(rows) + "\n").encode()).stdout.decode().strip()
    c = git("commit-tree", tree, "-m", "memorie", check=True).stdout.decode().strip()
    git("push", "-q", "-f", "origin", f"{c}:refs/heads/data", check=True)
