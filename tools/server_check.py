"""Se vede mai bine internetul de pe alt server? Citește câte o pagină din fiecare sursă și magazin și scrie ce a răspuns.

Rulează-l pe server ȘI pe GitHub (Actions → „Verificare server”), apoi compară cele două liste. Nu trimite nimic și nu are nevoie de token."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scanner  # noqa: E402
from radar import crawler  # noqa: E402

PAGES = ["https://www.olx.ro/oferte/q-iphone-13/", "https://www.autovit.ro/autoturisme", "https://www.licitatii-unpir.ro/auto/autoturisme/", "https://anabi.just.ro/licitatiionline/", "https://licitatii-insolventa.ro/", "https://www.vavato.com/en/c/tools/power-tools/60c25db3-6215-453d-b177-62285943a548", "https://www.mydealz.de/rss/hot"]
# magazine care nu răspundeau de pe GitHub la 31.12.2026
SHOPS = "flanco.ro cel.ro forit.ro itgalaxy.ro f64.ro leroymerlin.ro ikea.com intersport.ro veloteca.ro bikexpert.ro motomus.ro sculeprofesionale.ro elefant.ro notino.ro pcfun.ro pcone.ro autohut.ro epiesa.ro".split()


def main():
    ok = 0
    for u in PAGES + [f"https://{h}/" for h in SHOPS]:
        h, t = crawler.host(u), time.time()
        try:
            if not scanner.allowed_by_robots(u):
                r = "robots.txt nu permite sau nu răspunde"
            else:
                code, html = crawler.get(u, h)
                r = f"{code}, {len(html) // 1024} KB"
                ok += code == 200
        except Exception as e:  # noqa: BLE001
            r = scanner.why(e) if not isinstance(e, crawler.Blocked) else f"blocat: {e}"
        print(f"{h:28} {r}  ({time.time() - t:.1f} s)", flush=True)
        time.sleep(1.5)
    print(f"\nRăspund {ok} din {len(PAGES) + len(SHOPS)}.")


if __name__ == "__main__":
    main()
