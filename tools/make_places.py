"""Face radar/localitati.txt: localitățile din România, cu coordonate. Se rulează doar când vrei lista la zi; botul nu are nevoie de el.

Sursa: GeoNames (https://www.geonames.org), licența CC BY 4.0, prin pachetul `geonamescache`.
    pip install geonamescache && python tools/make_places.py
Un nume poate fi al mai multor localități: le păstrăm pe toate, de la cea mai mare la cea mai mică."""
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from radar.models import norm_text  # noqa: E402


def main(src: str):
    got = {}
    for v in json.loads(Path(src).read_text(encoding="utf-8")).values():
        if v.get("countrycode") != "RO":
            continue
        for main_name, names in ((True, [v["name"]]), (False, v.get("alternatenames") or [])):
            for n in names:
                k = norm_text(n)
                if k and k.isascii() and all(ord(c) < 0x250 for c in n) and (main_name or SequenceMatcher(None, k, norm_text(v["name"])).ratio() >= 0.8):      # fără numele în alte limbi
                    got.setdefault(k, {}).setdefault((round(v["latitude"], 2), round(v["longitude"], 2)), (main_name, v.get("population") or 0))
    lines = []
    for k, spots in sorted(got.items()):
        own = [(p, x) for p, x in spots.items() if x[0]] or list(spots.items())      # numele de azi bate numele vechi sau în altă limbă
        own.sort(key=lambda y: -y[1][1])
        lines.append(k + "\t" + " ".join(f"{a:g},{b:g}" for (a, b), _ in own[:6]))
    out = ROOT / "radar" / "localitati.txt"
    out.write_text("# GeoNames, CC BY 4.0, https://www.geonames.org\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(len(lines), "nume,", out.stat().st_size, "octeți")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(sys.argv[1])
    else:
        import geonamescache
        main(str(Path(geonamescache.__file__).parent / "data" / "cities500.json"))
