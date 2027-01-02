"""Numără testele pe categorii, ca documentele să nu mai fie scrise de mână (la 2.0 numărasem 6 teste de două ori).

    python tools/count_tests.py            # arată tabelul
    python tools/count_tests.py --scrie    # îl pune în docs/TEST_REPORT.md"""
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

KIND = {"Identificare și potrivire": "product_intel matching_sets confuzii details condition names identitate",
        "Preț de piață": "price_intel marketprice car_market generatie vehicle engines lot_preturi predictie",
        "Profit, capital, import": "capital landed arbitrage learning profit portofoliu laborator",
        "Contractul surselor": "contracts anabi unpir imob executari scade dealster profitshare newsletter eu_auctions auto_sources cercetas",
        "Platforma web, extensia, registrul": "web browser registru", "AI": "ai", "Securitate": "security", "Viteză": "performance", "Recuperare după erori": "backup guard pulse"}
OF = {f"test_{n}": k for k, names in KIND.items() for n in names.split()}


def count(root="tests") -> Counter:
    out = subprocess.run([sys.executable, "-m", "pytest", "-q", root, "--collect-only", "-p", "no:cacheprovider"], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[1]).stdout
    files = Counter(Path(line.split("::")[0]).stem for line in out.splitlines() if "::" in line)
    c = Counter()
    for f, n in files.items():
        c[OF.get(f, "Regresie (greșeli găsite în anunțuri reale)" if f.startswith(("test_calitate", "test_audit")) or f in ("test_drum", "test_followup", "test_alert_quality") else "Integrare (de la anunț la mesaj)")] += n
    return c


def table(c) -> str:
    return "| Categorie | Teste |\n|---|---|\n" + "\n".join(f"| {k} | {n} |" for k, n in c.most_common())


if __name__ == "__main__":
    c = count()
    print(table(c) + f"\n| **Total** | **{sum(c.values())}** |")
    if "--scrie" in sys.argv:
        p = Path(__file__).resolve().parents[1] / "docs" / "TEST_REPORT.md"
        s = re.sub(r"\*\*\d+ trecute\*\*", f"**{sum(c.values())} trecute**", p.read_text(encoding="utf-8"), count=1)
        p.write_text(re.sub(r"\| Categorie \| Teste \|\n\|---\|---\|\n(?:\| [^\n]+\n)+", lambda m: table(c) + "\n", s, count=1), encoding="utf-8")
