"""Legătura cu motorul: aduce o copie a memoriei botului, o deschide și o folosește doar pentru citire. Un singur fir lucrează cu ea odată."""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import yaml

import scanner as motor

from .. import appsync, catalog, dashboard, ledger, opportunity, research
from ..db import DB, decrypt
from ..db import _unzip

ROOT = Path(motor.__file__).resolve().parent


class Engine:
    def __init__(self, store, data_dir: Path, *, token="", db_file="", state_file="", git=None):
        self.store, self.dir, self.token, self.git = store, Path(data_dir), token, git or motor._git
        self.local = (db_file, state_file) if db_file else None      # pentru dezvoltare și teste: o bază de pe disc, fără GitHub
        self.lock, self.head, self.st, self.cfg, self.db, self.error = threading.RLock(), "", {}, {}, None, ""
        self.loaded = 0.0
        self._data, self._data_key, self._app_head, self._sent = None, None, "", None
        self.raw_cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        opportunity.KEEP = 72                                        # botul le socotește noaptea; aici se citesc, nu se refac la fiecare copie
        motor.log = lambda *a: None                                  # jurnalul motorului nu se amestecă cu al serverului

    # ---------- copia memoriei ----------
    def refresh(self) -> bool:
        """Aduce memoria nouă, dacă există. O memorie care nu se deschide nu o înlocuiește pe cea bună."""
        try:
            if self.local:
                if self.db:
                    return False
                src, sf = self.local
                self._open(Path(src).read_bytes(), json.loads(Path(sf).read_text(encoding="utf-8")) if sf and Path(sf).exists() else {}, "local")
                return True
            if not self.token:
                raise RuntimeError("lipsește TELEGRAM_TOKEN: fără el memoria botului nu se poate deschide")
            r = self.git("ls-remote", "origin", f"refs/heads/{motor.DATA_BRANCH}")
            head = r.stdout.decode().split()[0] if r.returncode == 0 and r.stdout.strip() else ""
            if not head:
                raise RuntimeError("nu pot ajunge la memoria de pe GitHub")
            if head == self.head:
                self.error = ""
                return False
            if self.git("fetch", "-q", "--depth", "1", "origin", motor.DATA_BRANCH).returncode:
                raise RuntimeError("memoria nu s-a putut descărca")
            blob = lambda f: self.git("show", f"{head}:{f}", check=True).stdout
            self._open(_unzip(decrypt(blob("radar.db.enc"), self.token)), json.loads(decrypt(blob("state.json.enc"), self.token)), head)
            return True
        except Exception as e:  # noqa: BLE001 – platforma merge mai departe cu ultima copie bună și spune de când e
            self.error = str(e)[:160] if isinstance(e, RuntimeError) else f"{type(e).__name__}: memoria nouă nu s-a putut deschide"
            return False

    def _open(self, raw: bytes, st: dict, head: str):
        path = self.dir / f"copie-{int(time.time() * 1000)}.db"
        path.write_bytes(raw)
        os.chmod(path, 0o600)
        db = DB(path, shared=True)
        ledger.setup(db.c)
        cfg, ready = motor.eff_cfg(self.raw_cfg, st), None
        if self.db and self.db.index:                                 # copia veche rămâne în folosință până sunt gata indexul și tabloul celei noi
            db.index = catalog.Index(db, self.db.index)
            ready = self._collect(db, st, cfg)
        with self.lock:
            old, self.db, self.st, self.head, self.loaded, self.error = self.db, db, st, head, time.time(), ""
            motor.DBX, self.cfg, self._data = db, cfg, ready
            if old:
                old.c.close()
        for f in self.dir.glob("copie-*.db*"):
            if not f.name.startswith(path.name):
                f.unlink(missing_ok=True)
        self.store.merge(ledger.get(db.c))                            # ce a scris botul intră în registru
        if db.index is None:                                          # prima pornire: interfața merge deja, căutarea așteaptă indexul
            db.index = catalog.Index(db)

    @staticmethod
    def _collect(db, st, cfg) -> dict:
        return dashboard.collect(db, st.get("source_health") or {}, st, cfg)

    def sync(self) -> bool:
        """Trimite botului ce s-a scris aici. True când totul e dus."""
        if self.local or not self.token:
            return False
        ev = self.store.mine()
        key = (len(ev), ev[-1]["id"] if ev else "", len(self.store.rows("SELECT id FROM imports")), len(self.store.rows("SELECT id FROM reports")))
        if key == self._sent or not any(key):
            return True
        ok = appsync.push(self.git, self.token, ev, self.store.extra())
        if ok:
            self._sent = key
            self.store.set("sincronizat", time.time())
        return ok

    def recover(self) -> int:
        """Server nou sau bază pierdută: evenimentele, importurile și rapoartele se iau din copia criptată."""
        if self.local or not self.token or self.store.mine():
            return 0
        _, events, extra = appsync.pull(self.git, self.token)
        return self.store.restore(events or [], extra)

    def ready(self):
        if not self.db:
            raise ledger.Bad("Memoria botului nu e încă aici" + (f": {self.error}" if self.error else ". Încearcă din nou într-un minut."))

    def ready_index(self):
        self.ready()
        if self.db.index is None:
            raise ledger.Bad("Pregătesc lista de produse. Durează cam un minut după pornire, apoi merge repede.")

    # ---------- ce citește interfața ----------
    def items(self) -> list:
        """Jurnalul, cu tot ce s-a scris și pe web. Până trece botul prin registru, cumpărările lui vechi se iau din starea lui."""
        deals = self.store.deals()
        out = [ledger.to_item(d) for d in deals.values() if ledger.owned(d)]
        have = {x["uid"] for x in out} | set(deals)
        return sorted(out + [x for x in self.st.get("jurnal") or [] if x.get("uid") not in have], key=lambda x: x["t_cumparat"])

    def data(self) -> dict:
        """Tot tabloul de bord, din aceeași funcție ca fișierul de pe Telegram. Se socotește o dată pe copie."""
        self.ready()
        with self.lock:
            if self._data is None:
                self._data = self._collect(self.db, self.st, self.cfg)
            return self._data

    def new_alerts(self, since: float) -> list:
        """Ofertele A și B trimise, judecate după `since`. O ofertă poate sta la rând ore întregi, deci cine întreabă ține minte ce a văzut, nu doar ora."""
        with self.lock:
            return [dict(r) for r in self.db.c.execute("""SELECT a.id, a.ts, a.grade, a.price, a.profit_net, a.roi, l.title, l.url FROM deal_analyses a JOIN listings l ON l.id=a.listing_id
                WHERE a.alerted=1 AND a.ts>? AND a.grade IN ('A','B') ORDER BY a.ts""", (since,))] if self.db else []

    def research(self, period: str) -> dict:
        self.ready()
        with self.lock:
            return research.report(self.db, period)

    def status(self) -> dict:
        with self.lock:
            last = self.db and self.db.c.execute("SELECT MAX(finished) FROM scan_runs").fetchone()[0]
        return {"loaded": self.loaded or None, "bot_last": last, "error": self.error, "local": bool(self.local), "synced": self.store.get("sincronizat"), "pending": not self.local and bool(self.store.mine()) and self._sent is None}
