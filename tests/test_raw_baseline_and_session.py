import os
import sys
import pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quant_core.validation.raw_baseline_engine import RawBaselineEngine, Stage1Result
from quant_core.validation.session_gate_engine import SessionGateEngine


def test_raw_baseline_engine_metrics_and_hurdles():
    # Synthetic trade R returns (mean = +0.30R, std = 0.4, 120 trades)
    np.random.seed(42)
    trade_returns = np.random.normal(0.30, 0.4, 120)
    costs = np.full(120, 0.05)  # 0.05R cost per trade

    engine = RawBaselineEngine()
    result = engine.evaluate(trade_returns, costs)

    assert isinstance(result, Stage1Result)
    assert result.total_trades == 120
    assert result.mean_R > 0
    assert result.cost_coverage_ratio > 1.5
    assert result.passed is True


def test_anti_salvage_rejection_on_negative_expectancy():
    # Negative expectancy (-0.10R)
    np.random.seed(42)
    trade_returns = np.random.normal(-0.10, 1.0, 120)
    costs = np.full(120, 0.05)

    engine = RawBaselineEngine()
    result = engine.evaluate(trade_returns, costs)

    assert result.passed is False
    assert "NEGATIVE_EXPECTANCY" in result.reason_codes


def test_session_gate_adoption_rule():
    # Base fold returns across 6 folds
    base_folds_R = [0.10, -0.05, 0.12, 0.08, -0.02, 0.15]
    total_trades_base = 300

    # Filtered fold returns: improves 4 of 6 folds (66.7%), retains 200 trades (66.7%)
    filtered_folds_R = [0.15, 0.02, 0.14, 0.11, -0.05, 0.18]
    total_trades_filtered = 200

    engine = SessionGateEngine()
    adopted, metrics = engine.evaluate_adoption(
        base_folds_R=base_folds_R,
        filtered_folds_R=filtered_folds_R,
        total_trades_base=total_trades_base,
        total_trades_filtered=total_trades_filtered
    )
    assert adopted is True
    assert metrics["improved_fold_share"] >= 0.60
    assert metrics["retention_rate"] >= 0.40
