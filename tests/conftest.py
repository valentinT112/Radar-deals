import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def fara_retea(monkeypatch, request):
    """Testele nu ating internetul: orice cerere nesimulată eșuează imediat."""
    import requests

    def nu(*a, **k):
        raise requests.ConnectionError("fără rețea în teste")
    monkeypatch.setattr(requests, "get", nu)
    if "audit_preturi" not in request.node.nodeid:          # acolo se testează chiar verificarea paginii
        import scanner
        monkeypatch.setattr(scanner, "page_ok", lambda *a: True)
