"""python -m radar.web – pornește platforma. python -m radar.web cod – arată codul pentru prima parolă. python -m radar.web parola-noua – șterge parola uitată."""
import os
import sys
from pathlib import Path


def main():
    from .store import Store
    d = Path(os.environ.get("RADAR_WEB_DIR") or Path.home() / ".radar-web")
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    if len(sys.argv) > 1:
        s = Store(d / "app.db")
        if sys.argv[1] == "parola-noua":
            s.run("DELETE FROM kv WHERE k='parola'")
            s.logout("", everywhere=True)
        elif sys.argv[1] != "cod":
            sys.exit(__doc__)
        print("Parola e deja pusă." if s.has_password() else f"Cod pentru prima parolă: {s.setup_code()}")
        return
    import uvicorn
    s = Store(d / "app.db")
    host, port = os.environ.get("RADAR_WEB_HOST", "127.0.0.1"), int(os.environ.get("RADAR_WEB_PORT", "8700"))
    print(f"Radar Deals: http://{host}:{port}" + ("" if s.has_password() else f"\nCod pentru prima parolă: {s.setup_code()}"), flush=True)
    # antetele de la Caddy se cred doar când vin de pe același calculator
    uvicorn.run("radar.web.app:from_env", factory=True, host=host, port=port, proxy_headers=True, forwarded_allow_ips="127.0.0.1", server_header=False, access_log=False)


if __name__ == "__main__":
    main()
