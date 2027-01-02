"""API-ul platformei web. Un singur proprietar; nimic nu e public în afară de pagina de intrare.

- din browser: sesiune în cookie (HttpOnly, SameSite=Strict) și antetul X-Radar la orice scriere, deci alt site nu poate trimite cereri în numele tău;
- din extensie: o cheie proprie, care poate doar să importe și să salveze."""
from __future__ import annotations

import base64
import binascii
import hmac
import io
import json
import os
import threading
import time
import zipfile
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import capital, importer, ledger, vision
from ..models import norm_text
from . import notify
from .engine import Engine
from .store import IDLE_DAYS, Store

HERE, COOKIE, DAY = Path(__file__).parent, "radar", 86400
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; manifest-src 'self'; worker-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
MAX_BODY, MAX_PHOTO_BODY = 64_000, 20_000_000


def create(store: Store, engine: Engine, *, background=True) -> FastAPI:
    app = FastAPI(title="Radar Deals", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store, app.state.engine = store, engine
    who = lambda q: (q.client.host if q.client else "?")

    @app.exception_handler(ledger.Bad)
    @app.exception_handler(importer.Bad)
    async def bad(_, e):
        return JSONResponse({"error": str(e)}, 400)

    @app.exception_handler(HTTPException)
    async def refused(_, e):
        return JSONResponse({"error": e.detail}, e.status_code)

    @app.exception_handler(Exception)
    async def broken(_, e):
        return JSONResponse({"error": f"Ceva nu a mers ({type(e).__name__}). Încearcă din nou."}, 500)

    @app.middleware("http")
    async def guard(q: Request, call_next):
        limit = MAX_PHOTO_BODY if q.url.path == "/api/inspect" else MAX_BODY
        size = q.headers.get("content-length")
        if q.method in ("POST", "PATCH", "PUT", "DELETE") and (size is None and q.method != "DELETE" or size and (not size.isdigit() or int(size) > limit)):
            return JSONResponse({"error": "Prea mult deodată"}, 413)
        r = await call_next(q)
        r.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow", "Permissions-Policy": "geolocation=(), microphone=(), payment=()"})
        if q.url.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        if secure(q):
            r.headers["Strict-Transport-Security"] = "max-age=31536000"
        return r

    secure = lambda q: q.url.scheme == "https"

    async def body(q: Request) -> dict:
        try:
            x = json.loads(await q.body() or b"{}")
        except ValueError:
            raise HTTPException(400, "Cererea nu e bună") from None
        if not isinstance(x, dict):
            raise HTTPException(400, "Cererea nu e bună")
        return x

    def own(q: Request):
        """Doar proprietarul, din browser."""
        if not store.session(q.cookies.get(COOKIE, "")):
            raise HTTPException(401, "Intră în cont")
        if q.method != "GET" and q.headers.get("x-radar") != "1":
            raise HTTPException(403, "Cerere refuzată")
        return "web"

    def own_or_key(q: Request):
        """Proprietarul sau extensia lui."""
        h = q.headers.get("authorization", "")
        if h.startswith("Bearer "):
            if store.blocked("cheie:" + who(q)):
                raise HTTPException(429, "Prea multe încercări. Așteaptă 15 minute.")
            if store.token(h[7:]):
                return "extensie"
            store.failed("cheie:" + who(q))
            raise HTTPException(401, "Cheia nu e bună")
        return own(q)

    # ---------- intrarea ----------
    @app.get("/api/me")
    def me(q: Request):
        return {"setup": not store.has_password(), "in": store.session(q.cookies.get(COOKIE, ""))}

    def enter(q: Request, r: Response):
        key = store.login(q.headers.get("user-agent", ""))
        r.set_cookie(COOKIE, key, max_age=IDLE_DAYS * DAY, httponly=True, secure=secure(q), samesite="strict", path="/")
        return {"ok": True}

    def gate(q: Request):
        if q.headers.get("x-radar") != "1":
            raise HTTPException(403, "Cerere refuzată")
        if store.blocked(who(q)):
            raise HTTPException(429, "Prea multe încercări. Așteaptă 15 minute.")

    @app.post("/api/setup")
    def setup(q: Request, r: Response, x: dict = Depends(body)):
        gate(q)
        if store.has_password():
            raise HTTPException(409, "Parola e deja pusă")
        if not hmac.compare_digest(str(x.get("code") or "").strip().encode(), store.setup_code().encode()):
            store.failed(who(q))
            raise HTTPException(401, "Codul nu e bun")
        store.set_password(str(x.get("password") or ""))
        return enter(q, r)

    @app.post("/api/login")
    def login(q: Request, r: Response, x: dict = Depends(body)):
        gate(q)
        if not store.check_password(str(x.get("password") or "")):
            store.failed(who(q))
            raise HTTPException(401, "Parola nu e bună")
        return enter(q, r)

    @app.post("/api/logout")
    def logout(q: Request, r: Response, x: dict = Depends(body), _=Depends(own)):
        store.logout(q.cookies.get(COOKIE, ""), bool(x.get("all")))
        r.delete_cookie(COOKIE, path="/")
        return {"ok": True}

    @app.post("/api/password")
    def password(q: Request, r: Response, x: dict = Depends(body), _=Depends(own)):
        gate(q)
        if not store.check_password(str(x.get("old") or "")):
            store.failed(who(q))
            raise HTTPException(401, "Parola de acum nu e bună")
        store.set_password(str(x.get("password") or ""))
        return enter(q, r)

    # ---------- ce citește interfața ----------
    @app.get("/api/status")
    def status(_=Depends(own)):
        return {**engine.status(), "vision": vision.enabled(engine.cfg)}

    @app.get("/api/data")
    def data(_=Depends(own)):
        return engine.data()

    @app.get("/api/search")
    def search(q: str = "", live: int = 0, _=Depends(own)):
        engine.ready_index()
        with engine.lock:
            out = importer.price_report(engine_motor(), engine.cfg, q, live=bool(live))
            words = [w for w in norm_text(q).split() if len(w) >= 2][:6]
            if words:
                out["found"] = [dict(r) for r in engine.db.c.execute("SELECT title, url, last_price price, location, last_seen, condition state FROM listings WHERE active=1 AND url LIKE 'https://%' AND " + " AND ".join("lower(title) LIKE ? ESCAPE '\\'" for _ in words)
                                                                     + " ORDER BY last_seen DESC LIMIT 60", [f"%{w.replace('%', '').replace('_', '')}%" for w in words])]
        return out

    # ---------- tranzacțiile ----------
    def shown(d):
        return ledger.view(d)

    @app.get("/api/deals")
    def deals(_=Depends(own)):
        return {"deals": sorted((shown(d) for d in store.deals().values()), key=lambda d: -d["updated"]), "statuses": ledger.STATUSES, "kinds": ledger.KINDS}

    @app.post("/api/deals")
    def add(x: dict = Depends(body), origin: str = Depends(own_or_key)):
        if origin == "extensie":                                        # cheia extensiei nu poate scrie bani
            x = {k: x[k] for k in ("title", "url", "asked", "est_profit", "est_resale") if k in x} | {"status": "saved"}
        if x.get("url") and x.get("status", "saved") in ("saved", "opportunity"):
            same = next((d for d in store.deals().values() if d.get("url") == x["url"] and d["status"] in ("saved", "opportunity")), None)
            if same:
                return shown(store.write(same["uid"], ledger.change(same, x)))
        return shown(store.write(ledger.new_id(), ledger.change(None, x)))

    def find(uid):
        if not (d := store.deals().get(uid)):
            raise HTTPException(404, "Tranzacția nu există")
        return d

    @app.patch("/api/deals/{uid}")
    def edit(uid: str, x: dict = Depends(body), _=Depends(own)):
        with store.lock:
            return shown(store.write(uid, ledger.change(find(uid), x)))

    @app.post("/api/deals/{uid}/costs")
    def add_cost(uid: str, x: dict = Depends(body), _=Depends(own)):
        if not ledger.owned(find(uid)):
            raise ledger.Bad("Costurile se trec după cumpărare")
        k, v = ledger.cost(x.get("amount"), str(x.get("kind") or "altele"), str(x.get("note") or ""))
        return shown(store.write(uid, {k: v}))

    @app.delete("/api/deals/{uid}/costs/{cid}")
    def drop_cost(uid: str, cid: str, _=Depends(own)):
        if cid not in find(uid)["costs"]:
            raise HTTPException(404, "Costul nu există")
        return shown(store.write(uid, {"cost:" + cid: None}))

    @app.get("/api/money")
    def money(_=Depends(own)):
        items, start = engine.items(), (engine.st.get("settings") or {}).get("capital")
        s = capital.summary(items, start)
        s["vechi"] = [x["ce"] for x in s["vechi"]]
        months = sorted({time.strftime("%Y-%m", time.gmtime((x.get("t_vandut") or x["t_cumparat"]) + 7200)) for x in items}, reverse=True)[:12]
        return {"summary": s, "capital": start, "flow": capital.cash_flow(items, 12), "by": {k: capital.breakdown(items, k) for k in ("categorie", "sursa", "tara")}, "accuracy": capital.accuracy(items),
                "months": [{"month": m, **{k: v for k, v in capital.month_report(items, m).items() if k != "categorii"}} for m in months]}

    # ---------- importul ----------
    @app.post("/api/import/parse")
    def parse(x: dict = Depends(body), _=Depends(own_or_key)):
        return importer.parse_text(str(x.get("text") or ""), eur())

    def eur() -> float:
        return float((engine.cfg.get("defaults") or {}).get("eur_to_lei") or 5.2)

    @app.post("/api/import/analyze")
    def judge(x: dict = Depends(body), origin: str = Depends(own_or_key)):
        engine.ready_index()
        link = str(x.get("url") or "").strip()[:500]
        if link and not link.startswith("https://"):
            raise importer.Bad("Linkul trebuie să înceapă cu https://")
        with engine.lock:
            m = engine_motor()
            item = importer.read_link(m, link, eur()) if link and not x.get("title") else {k: x.get(k) for k in ("title", "price", "description", "state", "location")} | {"url": link}
            if str(x.get("currency") or "").upper() == "EUR" and x.get("title"):
                try:
                    item["price"] = round(float(item["price"]) * eur())
                except (TypeError, ValueError):
                    raise importer.Bad("Scrie prețul") from None
            out = importer.analyze(m, engine.cfg, engine.st, item, live=x.get("live", True) is not False)
        out["id"] = store.remember(origin if origin == "extensie" else "link" if link and not x.get("title") else str(x.get("how") or "formular")[:12], out)
        return out

    @app.get("/api/imports")
    def imports(_=Depends(own)):
        return [{"id": r["id"], "ts": r["ts"], "origin": r["origin"], **json.loads(r["data"])} for r in store.rows("SELECT * FROM imports ORDER BY ts DESC LIMIT 50")]

    @app.post("/api/inspect")
    def inspect(x: dict = Depends(body), _=Depends(own)):
        if not vision.enabled(engine.cfg):
            raise HTTPException(409, "Analiza pozelor e oprită. Costă la fiecare folosire, deci o pornești tu, după ce aprobi costul.")
        cap = int((engine.cfg.get("vision") or {}).get("max_pe_zi", 20))
        if store.rows("SELECT COUNT(*) n FROM inspections WHERE ts>?", time.time() - DAY)[0]["n"] >= cap:
            raise HTTPException(429, f"Ai ajuns la limita de {cap} analize pe zi")
        try:
            photos = [base64.b64decode(str(p), validate=True) for p in (x.get("photos") or [])[:vision.MAX_PHOTOS]]
            out = vision.inspect(photos, str(x.get("said") or ""), engine.cfg)
        except (ValueError, binascii.Error) as e:
            raise importer.Bad(str(e) if not isinstance(e, binascii.Error) else "Poza nu s-a încărcat bine") from None
        except Exception as e:
            store.run("INSERT INTO inspections(ts, photos, usd, error) VALUES(?,?,0,?)", time.time(), len(photos), type(e).__name__)
            raise HTTPException(502, "Analiza nu a mers acum. Încearcă din nou.") from None
        store.run("INSERT INTO inspections(ts, photos, usd, error) VALUES(?,?,?,'')", time.time(), len(photos), out["usd"])
        return out

    # ---------- cercetarea ----------
    @app.get("/api/research")
    def reports(period: str = "zi", _=Depends(own)):
        r = store.rows("SELECT data FROM reports WHERE period=? ORDER BY ts DESC LIMIT 1", "saptamana" if period == "saptamana" else "zi")
        return json.loads(r[0]["data"]) if r else {"items": [], "ts": None}

    @app.post("/api/research")
    def research_now(x: dict = Depends(body), _=Depends(own)):
        return make_report("saptamana" if x.get("period") == "saptamana" else "zi")

    def make_report(period):
        r = engine.research(period)
        with store.lock, store.c:
            store.c.execute("INSERT INTO reports(ts, period, data) VALUES(?,?,?)", (r["ts"], period, json.dumps(r, ensure_ascii=False)))
            store.c.execute("DELETE FROM reports WHERE id NOT IN (SELECT id FROM reports ORDER BY ts DESC LIMIT 60)")
        return r

    # ---------- setările platformei ----------
    @app.get("/api/extension.zip")
    def extension(_=Depends(own)):
        """Extensia, gata de încărcat în Chrome sau Edge."""
        b, src = io.BytesIO(), HERE.parents[1] / "extension"
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(src.iterdir()):
                z.write(f, "radar-extensie/" + f.name)
        return Response(b.getvalue(), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="radar-extensie.zip"'})

    @app.get("/api/keys")
    def keys(_=Depends(own)):
        return store.rows("SELECT id, name, created, used FROM tokens ORDER BY created DESC")

    @app.post("/api/keys")
    def new_key(x: dict = Depends(body), _=Depends(own)):
        return store.new_token(str(x.get("name") or ""))

    @app.delete("/api/keys/{i}")
    def drop_key(i: str, _=Depends(own)):
        return {"ok": bool(store.run("DELETE FROM tokens WHERE id=?", i))}

    @app.get("/api/push")
    def push_key(_=Depends(own)):
        return {"key": notify.public_key(store), "devices": store.rows("SELECT COUNT(*) n FROM push")[0]["n"]}

    @app.post("/api/push")
    def subscribe(x: dict = Depends(body), _=Depends(own)):
        notify.add(store, x)
        return {"ok": True}

    @app.delete("/api/push")
    def unsubscribe(x: dict = Depends(body), _=Depends(own)):
        return {"ok": bool(store.run("DELETE FROM push WHERE endpoint=?", str(x.get("endpoint") or "")))}

    @app.post("/api/push/test")
    def push_test(_=Depends(own)):
        return {"sent": notify.send(store, {"title": "Radar Deals", "body": "Notificările merg.", "url": "/"})}

    @app.get("/health")
    def health():
        """Pentru monitorizare: spune doar dacă merge, nimic despre conținut."""
        ok = bool(engine.db) and time.time() - engine.loaded < 6 * 3600
        return JSONResponse({"ok": ok}, 200 if ok else 503)

    def engine_motor():
        from .engine import motor
        return motor

    # ---------- munca din fundal ----------
    def tick(now=None):
        """O trecere: memorie nouă, alerte noi, rapoarte, trimiterea spre bot. Fiecare parte separat, ca una stricată să nu le oprească pe celelalte."""
        now, done = now or time.time(), {}
        for name, fn in (("memorie", engine.refresh), ("alerte", lambda: notify.alerts(store, engine, now)), ("rapoarte", lambda: due_reports(now)), ("sincronizare", engine.sync)):
            try:
                done[name] = fn()
            except Exception as e:  # noqa: BLE001
                done[name] = f"eroare {type(e).__name__}"
        return done

    def due_reports(now):
        """Dimineața după 7, raportul zilei; lunea, și cel al săptămânii."""
        t, out = time.gmtime(now + 7200), []
        if t.tm_hour < 7 or not engine.db:
            return out
        for period, key in (("zi", time.strftime("%F", t)), ("saptamana", time.strftime("%G-%V", t))):
            if store.get("raport_" + period) != key:
                make_report(period)
                store.set("raport_" + period, key)
                out.append(period)
        return out

    def loop():
        try:
            engine.recover()
        except Exception as e:  # noqa: BLE001
            engine.error = f"copia de siguranță nu s-a citit ({type(e).__name__})"
        while True:
            tick()
            time.sleep(60)

    app.state.tick = tick
    if background:
        threading.Thread(target=loop, daemon=True).start()

    # ---------- interfața ----------
    static = HERE / "static"

    @app.get("/sw.js")
    def worker():
        return FileResponse(static / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})

    app.mount("/", StaticFiles(directory=static, html=True))
    return app


def from_env() -> FastAPI:
    d = Path(os.environ.get("RADAR_WEB_DIR") or Path.home() / ".radar-web")
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    store = Store(d / "app.db")
    return create(store, Engine(store, d, token=os.environ.get("TELEGRAM_TOKEN", ""), db_file=os.environ.get("RADAR_DB", ""), state_file=os.environ.get("RADAR_STATE", "")))
