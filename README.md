# Radar Deals

Bot de Telegram care caută non-stop produse subevaluate (OLX, Autovit, licitații din insolvență, feed-uri de magazine),
estimează prețul de piață cu dovezi, calculează profitul net și ROI-ul determinist, dă un **Deal Score 0–100** și îți
trimite doar oportunitățile care trec pragurile tale. Rulează gratuit pe GitHub Actions, 24/7.

- Ghid de pornire pas cu pas: [CITESTE-MA.md](CITESTE-MA.md)
- Arhitectură: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Surse: [docs/SOURCE_CAPABILITIES.md](docs/SOURCE_CAPABILITIES.md) · 122 de surse testate: [docs/MARKETPLACE_DISCOVERY.md](docs/MARKETPLACE_DISCOVERY.md)
- Preț: [docs/PRICING_ENGINE.md](docs/PRICING_ENGINE.md) · Scor și clase: [docs/SCORING_ENGINE.md](docs/SCORING_ENGINE.md) · Adus din altă țară: [docs/ARBITRAGE.md](docs/ARBITRAGE.md)
- Rezultatele testelor: [docs/TEST_REPORT.md](docs/TEST_REPORT.md)

## Rulare locală (Windows PowerShell)

```powershell
git clone https://github.com/valentinT112/Radar-deals.git; cd Radar-deals
py -3.12 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt pytest
python -m pytest -q tests          # testele automate (date simulate)
$env:TELEGRAM_TOKEN="..."; python scanner.py   # o scanare reală
python scanner.py --loop 20        # scanare la 20 de minute pe PC
```

Linux/macOS: aceleași comenzi, cu `python3 -m venv .venv && source .venv/bin/activate` și `export TELEGRAM_TOKEN=...`.

## Producție

Workflow-ul `.github/workflows/scan.yml` rulează `python scanner.py --daemon 340` și se repornește singur.
Detalii: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
