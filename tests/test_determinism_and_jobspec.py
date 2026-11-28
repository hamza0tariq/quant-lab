"""F-7 determinism (same seed twice -> identical) + section-41 JobSpec."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.monte_carlo.simulator import MonteCarlo7DEngine
from quant_core.validation.adaptive_cv_engine import AdaptiveCVEngine
from quant_core.validation.job_spec import JobSpec
from quant_core.validation.raw_baseline_engine import RawBaselineEngine


def test_monte_carlo_deterministic():
    rng = np.random.default_rng(11)
    pnls = rng.normal(0.05, 1.0, 120)
    a = MonteCarlo7DEngine(pnls).run_simulations(n_simulations=700)
    b = MonteCarlo7DEngine(pnls).run_simulations(n_simulations=700)
    assert a == b
    assert a["seed"] == 20261027


def test_stage1_and_cv_deterministic():
    rng = np.random.default_rng(5)
    rets = rng.normal(0.2, 1.0, 150)
    costs = np.full(150, 0.05)
    e1 = RawBaselineEngine().evaluate(rets, costs)
    e2 = RawBaselineEngine().evaluate(rets, costs)
    assert e1.bootstrap_ci_lower == e2.bootstrap_ci_lower
    assert e1.bootstrap_ci_upper == e2.bootstrap_ci_upper

    cv = AdaptiveCVEngine()
    folds = [{"oos_mean_R": 0.1}, {"oos_mean_R": 0.2}, {"oos_mean_R": -0.05}]
    r1 = cv.evaluate_cv_results("T1", rets[:100], rets[100:], folds)
    r2 = cv.evaluate_cv_results("T1", rets[:100], rets[100:], folds)
    assert r1["ci_lower"] == r2["ci_lower"]


def test_job_spec_any_geometry_accepted():
    for rr in (0.533, 0.7, 2.0, 5.0, 0.25):
        spec = JobSpec("S", "F", "NAS100", "M15", target_rr=rr)
        assert spec.target_rr == rr  # no band constraint (section 41)


def test_job_spec_validation():
    with pytest.raises(ValueError):
        JobSpec("S", "F", "NAS100", "M15", direction_mode="sideways")
    with pytest.raises(ValueError):
        JobSpec("S", "F", "NAS100", "M15", order_type="iceberg")
    # TIF is a testable parameter (owner ruling 2026-11-29): any positive
    # int accepted; outside Mateo 2-3 it is flagged, not rejected.
    dev = JobSpec("S", "F", "NAS100", "M15", order_type="limit", limit_tif_bars=10)
    assert dev.limit_tif_bars == 10
    assert dev.mateo_tif_deviation is True
    assert any("D-14b" in d for d in dev.mateo_deviations())
    with pytest.raises(ValueError):
        JobSpec("S", "F", "NAS100", "M15", order_type="limit", limit_tif_bars=0)
    ok = JobSpec("S", "F", "NAS100", "M15", order_type="limit", limit_tif_bars=2)
    assert ok.limit_tif_bars == 2
    assert ok.mateo_tif_deviation is False
    assert ok.mateo_deviations() == []


def test_job_spec_variants_count_toward_k():
    spec = JobSpec(
        "S", "F", "NAS100", "M15",
        target_rr=0.533, direction_mode="both", order_type="limit",
        sibling_instruments=["SPX500", "US30"],
        parameter_grid=[{"target_rr": 0.533}, {"target_rr": 1.0}],
    )
    # 2 geometries x 2 directions x 3 instruments = 12 variants
    assert spec.variant_count() == 12
    variants = spec.variants()
    assert {v["direction"] for v in variants} == {"long", "short"}
    assert {v["instrument"] for v in variants} == {"NAS100", "SPX500", "US30"}
    assert all(v["order_type"] == "limit" for v in variants)


def test_job_spec_from_descriptor_backward_compatible():
    legacy = {
        "strategy_id": "OLD_01",
        "family_id": "FAM_OLD",
        "target_asset": "EURUSD",
        "base_timeframe": "H1",
        "parameters": {"risk_reward_ratio": 2.5, "direction": "LONG"},
        "sister_assets": ["GBPUSD"],
    }
    spec = JobSpec.from_descriptor(legacy)
    assert spec.target_rr == 2.5
    assert spec.direction_mode == "long"
    assert spec.order_type == "market"
    assert spec.sibling_instruments == ["GBPUSD"]
    assert spec.directions() == ["long"]
    assert spec.grid_or_default()[0]["risk_reward_ratio"] == 2.5
