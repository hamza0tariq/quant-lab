import os
import sys
import pytest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quant_core.validation.intake_validator import (
    StrategyDescriptorValidator,
    DataIntegrityChecker,
    FeatureCausalityTester,
    TranslationFidelityValidator,
    CausalityLeakException,
    DataIntegrityException
)


def test_descriptor_schema_and_hashing():
    valid_desc = {
        "strategy_id": "CAND_STRAT_01",
        "family_id": "FAM_01",
        "target_asset": "XAUUSD",
        "base_timeframe": "M15",
        "strategy_class": "liquidity_sweep_mean_reversion",
        "hypothesis": "Asian range liquidity sweep fade at London open",
        "parameters": {"ema_period": 200, "atr_multiplier": 1.5},
        "sessions": ["08:00-11:00"],
        "cost_model": {"spread_pts": 0.25, "commission_pct": 0.0004}
    }
    validator = StrategyDescriptorValidator()
    desc_hash = validator.validate_and_hash(valid_desc)
    assert len(desc_hash) == 64

    # Invalid descriptor (missing required hypothesis)
    invalid_desc = dict(valid_desc)
    del invalid_desc["hypothesis"]
    with pytest.raises(ValueError):
        validator.validate_and_hash(invalid_desc)


def test_feature_shift_leak_detection():
    # Oscillating price data
    np.random.seed(42)
    dates = pd.date_range("2024-01-01", periods=100, freq="15min")
    noise = np.random.normal(0, 1, 100)
    prices = 100.0 + np.cumsum(noise)
    df = pd.DataFrame({
        "time": dates,
        "open": prices,
        "high": prices + 1.0,
        "low": prices - 1.0,
        "close": prices + np.random.normal(0, 0.5, 100),
        "volume": 100.0
    })

    # Causal strategy function: looks only at historical closed bar (close > open)
    def causal_signals(data):
        return (data["close"] > data["open"]).astype(int)

    tester = FeatureCausalityTester()
    res = tester.test_feature_shift(df, causal_signals, shift_tol=0.25)
    assert res["leak_detected"] is False

    # Leaky strategy function: peeks into next bar's return
    def leaky_signals(data):
        next_ret = data["close"].shift(-1) - data["close"]
        return (next_ret > 0).astype(int)

    with pytest.raises(CausalityLeakException):
        tester.test_feature_shift(df, leaky_signals, shift_tol=0.25)


def test_data_integrity_monotonic_and_completeness():
    dates = pd.date_range("2024-01-01", periods=50, freq="15min")
    df = pd.DataFrame({
        "time": dates,
        "open": 100.0,
        "high": 101.0,
        "low": 99.0,
        "close": 100.5,
        "volume": 100.0
    })

    checker = DataIntegrityChecker()
    report = checker.check_integrity(df)
    assert report["passed"] is True

    # Non-monotonic data
    bad_df = df.copy()
    bad_df.loc[10, "time"] = bad_df.loc[5, "time"]
    with pytest.raises(DataIntegrityException):
        checker.check_integrity(bad_df)
