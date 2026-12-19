"""Doar citire, doar cifre: robots.txt + o pagină Autovit per model, câte anunțuri și câte au an/km/preț."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import scanner
for path in ["dacia/logan", "dacia/logan?search%5Border%5D=created_at_first%3Adesc", "volkswagen/golf", "skoda/octavia"]:
    url = "https://www.autovit.ro/autoturisme/" + path
    ok = scanner.allowed_by_robots(url)
    try:
        ads = scanner.get_listings(scanner.fetch(url), url, 5.09) if ok else []
        err = ""
    except Exception as e:
        ads, err = [], type(e).__name__ + str(e)[:80]
    print(f"{path}: robots={ok} anunturi={len(ads)} cu_an={sum(1 for a in ads if a.get('year'))} "
          f"cu_km={sum(1 for a in ads if a.get('km'))} pret_min_max={min([a['price'] for a in ads] or [0])}-{max([a['price'] for a in ads] or [0])} {err}")
    time.sleep(3)
