"""Seturile de potrivire din audit (19.12.2026): 107 perechi, praguri de acceptare din planul de corecturi.
„Acceptat” = potrivire „exact”, singura care intră în calculul prețului."""
import pytest

from radar.identify import identify, match
from tests.data import match_audit, match_fresh, match_holdout


def metrics(cases):
    tp = fp = fn = 0
    wrong = []
    for a, b, exp in cases:
        acc = match(identify(a), identify(b))[0] == "exact"
        if exp == "same":
            tp += acc
            fn += not acc
        else:
            fp += acc
        if acc != (exp == "same"):
            wrong.append((a, b, exp))
    same = sum(1 for c in cases if c[2] == "same")
    return {"precision": tp / max(1, tp + fp), "fmr": fp / max(1, len(cases) - same), "frr": fn / max(1, same), "wrong": wrong}


@pytest.mark.parametrize("name,cases", [("audit", match_audit.CASES), ("holdout", match_holdout.CASES), ("fresh", match_fresh.CASES)])
def test_matching_thresholds(name, cases):
    m = metrics(cases)
    assert m["precision"] >= 0.90, (name, m)
    assert m["fmr"] <= 0.05, (name, m)
    assert m["frr"] <= 0.20, (name, m)


def test_case_count():
    assert len(match_audit.CASES) + len(match_holdout.CASES) + len(match_fresh.CASES) >= 100
