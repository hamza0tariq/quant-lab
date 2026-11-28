"""F-14: Sharpe annualised by trades/year; Sortino downside deviation; Calmar annualised."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.metrics.performance import PerformanceMetrics


def test_annualized_sharpe_invariant_to_sample_length():
    # Same per-trade distribution, same trades/year, 1y vs 4y samples:
    # annualised Sharpe must be (nearly) equal. The old sqrt(total trades)
    # factor made the 4y sample ~2x larger.
    rng = np.random.default_rng(20261027)
    one_year = rng.normal(0.1, 1.0, 100)
    four_years = np.tile(one_year, 4)  # identical per-trade stats
    m1 = PerformanceMetrics.calculate_trade_metrics(one_year, trades_per_year=100)
    m4 = PerformanceMetrics.calculate_trade_metrics(four_years, trades_per_year=100)
    assert m1["sharpe_per_trade"] == pytest.approx(m4["sharpe_per_trade"], abs=1e-3)
    assert m1["annualized_sharpe"] == pytest.approx(m4["annualized_sharpe"], abs=5e-3)  # ddof effect only; old bug differed ~2x
    assert m1["annualized_sharpe"] == pytest.approx(m1["sharpe_per_trade"] * 10.0, abs=2e-3)


def test_annualization_from_timestamps():
    rng = np.random.default_rng(1)
    rets = rng.normal(0.1, 1.0, 200)
    ts = pd.date_range("2023-01-01", periods=200, freq="D")  # ~0.55y -> ~365 tpy
    m = PerformanceMetrics.calculate_trade_metrics(rets, timestamps=ts)
    assert m["annualization_basis"] == "timestamps"
    assert m["trades_per_year"] == pytest.approx(200 / (199 / 365.25), rel=0.02)
    assert m["annualized_sharpe"] == pytest.approx(
        m["sharpe_per_trade"] * np.sqrt(m["trades_per_year"]), abs=2e-3
    )


def test_no_frequency_reports_per_trade():
    m = PerformanceMetrics.calculate_trade_metrics([0.5, -1.0, 2.0, -1.0, 0.5])
    assert m["annualization_basis"] == "per_trade_no_frequency"
    assert m["annualized_sharpe"] == m["sharpe_per_trade"]
    assert m["trades_per_year"] is None


def test_sortino_downside_deviation_over_all_trades():
    rets = np.array([2.0, -1.0, 2.0, -1.0, 2.0])
    m = PerformanceMetrics.calculate_trade_metrics(rets, trades_per_year=25)
    downside_dev = float(np.sqrt(np.mean(np.minimum(rets, 0.0) ** 2)))
    expected = (np.mean(rets) / downside_dev) * 5.0
    assert m["sortino_ratio"] == pytest.approx(expected, abs=1e-3)
    # Old losses-only std would give a different (inflated) value
    old = (np.mean(rets) / np.std(rets[rets < 0], ddof=1)) * 5.0 if np.std(rets[rets < 0], ddof=1) > 0 else 0.0
    assert abs(m["sortino_ratio"] - old) > 0.1


def test_calmar_annualised():
    rets = np.array([1.0] * 50 + [-1.0] * 10 + [1.0] * 40)
    m2y = PerformanceMetrics.calculate_trade_metrics(rets, sample_years=2.0)
    m1y = PerformanceMetrics.calculate_trade_metrics(rets, sample_years=1.0)
    # Same total return & DD; 2y annualised return is half of 1y
    assert m2y["calmar_ratio"] == pytest.approx(m1y["calmar_ratio"] / 2.0, abs=1e-3)
