import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def fara_retea(monkeypatch):
    """Testele nu ating internetul: orice cerere nesimulată eșuează imediat."""
    import requests

    def nu(*a, **k):
        raise requests.ConnectionError("fără rețea în teste")
    monkeypatch.setattr(requests, "get", nu)
