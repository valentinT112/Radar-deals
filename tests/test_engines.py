import pytest

from radar import identify, pricing, profit, scoring
from radar.models import listing_id, normalize


# ---------- normalizare ----------
def test_normalize_valid_and_ids():
    l = normalize({"url": "https://www.olx.ro/d/oferta/iphone-14-IDhG7a2.html", "title": "  iPhone   14 ", "price": "2300",
                   "location": "Pitesti - Azi"}, "s")
    assert l.title == "iPhone 14" and l.price == 2300 and l.source == "olx.ro" and l.id == "olx.ro:hG7a2"


@pytest.mark.parametrize("raw", [{"url": "x", "title": "abc", "price": 1}, {"url": "https://a.ro/1", "title": "ab", "price": 5},
                                 {"url": "https://a.ro/1", "title": "abc", "price": None}, {"url": "https://a.ro/1", "title": "abc", "price": -3}])
def test_normalize_rejects_invalid(raw):
    assert normalize(raw) is None


def test_listing_id_stable_without_id():
    assert listing_id("https://x.ro/produs/abc/") == listing_id("https://x.ro/produs/abc")


def test_fingerprint_detects_repost():
    a = normalize({"url": "https://www.olx.ro/d/oferta/a-IDaaa.html", "title": "Bormasina Bosch GSR 18V", "price": 401, "location": "Pitesti"})
    b = normalize({"url": "https://www.olx.ro/d/oferta/b-IDbbb.html", "title": "bormasina  BOSCH gsr 18v", "price": 399, "location": "Pitesti, Arges"})
    assert a.id != b.id and a.fingerprint == b.fingerprint


# ---------- identificare ----------
def test_identify_brand_model_condition():
    i = identify.identify("Apple iPhone 14 Pro 128 GB impecabil, cutie si factura")
    assert i.brand == "apple" and "14" in i.model and "pro" in i.model and i.condition == "ca_nou"
    assert "cutie" in i.accessories and "factură" in i.accessories


def test_identify_risks():
    assert identify.identify("iPhone 13 blocat icloud").high_risk
    assert identify.identify("Adidasi Nike replica 1:1").high_risk
    d = identify.identify("Bormasina Bosch defecta pentru piese, fara incarcator")
    assert d.condition == "defect" and "piese/defect" in d.risks and "incarcator" in d.missing
    assert "încărcător" not in d.accessories


def test_match_distinguishes_configuration_and_brand():
    a = identify.identify("iPhone 14 Pro 128GB")
    assert identify.match(a, identify.identify("Apple iPhone 14 Pro 128 GB"))[0] == "exact"
    kind, conf = identify.match(a, identify.identify("iPhone 14 128GB"))
    assert kind != "exact"                            # altă configurație ≠ identic
    assert identify.match(a, identify.identify("Samsung Galaxy S23"))[0] == "different"


# ---------- preț de piață ----------
def obs(prices, **kw):
    return [pricing.Observation(price=p, url=f"u{i}", match_conf=0.9, **kw) for i, p in enumerate(prices)]


def test_outliers_removed():
    v = pricing.remove_outliers([100, 105, 98, 102, 99, 101, 1000, 5])
    assert 1000 not in v and 5 not in v


def test_estimate_conservative_below_median_with_active_discount():
    e = pricing.estimate(obs([1000, 1050, 980, 1020, 990, 1010, 1100, 950, 1005, 995, 1015, 985]), now=1)
    assert e.median and e.conservative < e.median < e.upper * 1.01
    assert e.evidence_type == pricing.ACTIVE and len(e.evidence) <= 10 and e.evidence[0]["url"]


def test_estimate_prefers_completed_sales():
    o = obs([1000] * 6, evidence=pricing.SOLD) + obs([2000] * 20)
    e = pricing.estimate(o, now=1)
    assert e.evidence_type == pricing.SOLD and e.median == 1000 and e.conservative > 900


def test_estimate_low_confidence_when_few():
    e = pricing.estimate(obs([1000, 1200, 900]), now=1)
    assert e.low_confidence
    assert pricing.estimate(obs([1000, 1100]), now=1).conservative is None


def test_estimate_ignores_old_observations():
    o = obs([1000] * 8, observed_at=1)
    assert pricing.estimate(o, now=1 + 90 * 86400).n == 0


# ---------- profit ----------
def test_profit_formula_and_roi():
    r = profit.compute(1000, 1600, costs=profit.Costs(transport=50, reparatii=50), risk_pct=0.05, canal="olx")
    assert r.cost_achizitie == 1100
    assert r.rezerva_risc == 80
    assert r.profit_net == 1600 - 1100 - 0 - 80 == 420
    assert r.roi == round(420 / 1100 * 100, 2)


def test_profit_fee_model_per_channel():
    a = profit.compute(1000, 2000, canal="olx", risk_pct=0)
    b = profit.compute(1000, 2000, canal="emag_marketplace", risk_pct=0)
    assert b.profit_net == a.profit_net - (2000 * 0.12 + 20 + 10)


def test_breakeven_gives_zero_profit():
    r = profit.compute(1000, 1500, costs=profit.Costs(transport=40), canal="emag_marketplace", risk_pct=0.05)
    z = profit.compute(1000, r.prag_rentabilitate, costs=profit.Costs(transport=40), canal="emag_marketplace", risk_pct=0.05)
    assert abs(z.profit_net) < 0.05


def test_max_purchase_respects_roi_and_min_profit():
    r = profit.compute(1000, 2000, costs=profit.Costs(transport=50), risk_pct=0.05, target_roi=25, min_profit=100)
    m = profit.compute(r.pret_maxim_recomandat, 2000, costs=profit.Costs(transport=50), risk_pct=0.05)
    assert m.roi >= 24.99 and m.profit_net >= 99.99


def test_profit_rejects_negative():
    with pytest.raises(ValueError):
        profit.compute(-1, 100)


# ---------- scor ----------
def test_score_weights_sum_to_100_at_max():
    s = scoring.score(profit_net=5000, roi=500, confidence=1, liquidity="mare", below_pct=80, condition="nou",
                      risks=[], high_risk=False)
    assert s.total == 100 and s.trece and s.clasa.startswith("🔥🔥")


def test_score_gates_and_high_risk_exclusion():
    s = scoring.score(profit_net=5000, roi=500, confidence=1, liquidity="mare", below_pct=80, condition="nou",
                      risks=["posibil fals"], high_risk=True)
    assert not s.trece and "risc ridicat" in s.motive_respins
    low = scoring.score(profit_net=50, roi=10, confidence=0.4, liquidity="mica", below_pct=10, condition="folosit",
                        risks=[], high_risk=False)
    assert not low.trece and len(low.motive_respins) >= 3


def test_category_threshold_override():
    cfg = {"categorii": {"Auto": {"profit_net_min": 1500}}}
    kw = dict(profit_net=1000, roi=60, confidence=0.9, liquidity="mare", below_pct=40, condition="folosit", risks=[], high_risk=False)
    assert "profit net sub 1500 lei" in scoring.score(category="Auto", cfg=cfg, **kw).motive_respins
    assert "profit net sub 1500 lei" not in scoring.score(category="Alt", cfg=cfg, **kw).motive_respins


def test_classification_bands():
    assert scoring.classify(95).startswith("🔥🔥") and scoring.classify(85).startswith("🔥 ")
    assert scoring.classify(72).startswith("👀") and scoring.classify(50) == "Slab"


def test_ca_noua_is_not_new():
    assert identify.identify("Bormasina Bosch, ca noua").condition == "ca_nou"
    assert identify.identify("Bormasina Bosch noua sigilata").condition == "nou"


def test_accessory_not_priced_as_console():
    """Caz real 19.12.2026: PS Portal (1.399 lei) evaluat după istoricul căutării „playstation 5” (~3.800 lei)."""
    from radar.analyze import analyze
    l = normalize({"url": "https://www.olx.ro/d/oferta/ps-portal-IDlbJm2.html",
                   "title": "PlayStation PS Portal pachet complet + GTA 6", "price": 1399, "location": "Ploiesti"}, "s")
    comps = [{"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": t, "price": p} for i, (t, p) in enumerate([
        ("Consola Sony PlayStation 5 Slim 1TB", 3700), ("PS5 standard cu 2 controllere", 3900),
        ("Playstation 5 + GTA 6", 4000), ("Consola playstation 5 cu jocuri", 3800), ("Sony Playstation 5 disc edition", 3600)])]
    a = analyze(l, comps, history_prices=[3800] * 40, query="playstation 5 standard")
    assert not a.passed                       # nu mai trimite alerta
    assert a.estimate.median is None or a.estimate.median < 2500


def test_real_console_still_uses_history():
    from radar.analyze import analyze, query_coverage
    from radar.identify import identify as idf
    assert query_coverage(idf("Consola Playstation 5 standard 825GB"), "playstation 5 standard") == 1.0
    assert query_coverage(idf("PlayStation PS Portal pachet complet"), "playstation 5 standard") < 0.67
    assert query_coverage(idf("Bicicleta Cube Aim"), "") == 1.0


def test_huge_discount_needs_identical_products():
    from radar.analyze import analyze
    l = normalize({"url": "https://www.olx.ro/d/oferta/x-IDx1.html", "title": "Bicicleta Cube Aim 29", "price": 900}, "s")
    comps = [{"url": f"https://www.olx.ro/d/oferta/c-ID{i}.html", "title": "Bicicleta Cube Aim Race", "price": p}
             for i, p in enumerate(range(2600, 3200, 50))]
    a = analyze(l, comps, query="bicicleta cube")
    assert not a.passed and a.score is None and any("prea puține produse identice" in m for m in a.blockers)
