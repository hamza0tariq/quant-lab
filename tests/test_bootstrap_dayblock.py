"""F-13/F-7: day-block bootstrap, spec seed, determinism."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.validation.bootstrap import (
    bootstrap_expectancy_ci,
    day_block_bootstrap_means,
    trade_block_bootstrap_means,
)
from quant_core.quant_constants import BOOTSTRAP_RESAMPLES, SEED


def test_spec_seed_and_resamples():
    assert SEED == 20261027
    assert BOOTSTRAP_RESAMPLES == 10000


def test_determinism_same_seed_identical():
    rng = np.random.default_rng(7)
    rets = rng.normal(0.05, 1.0, 200)
    ts = pd.date_range("2024-01-01", periods=200, freq="D")
    a = day_block_bootstrap_means(rets, ts, n_resamples=2000, seed=SEED)
    b = day_block_bootstrap_means(rets, ts, n_resamples=2000, seed=SEED)
    assert np.array_equal(a, b)
    c = trade_block_bootstrap_means(rets, n_resamples=2000, seed=SEED)
    d = trade_block_bootstrap_means(rets, n_resamples=2000, seed=SEED)
    assert np.array_equal(c, d)


def test_day_block_preserves_clustering():
    # 20 days x 10 trades; each day is all-win (+1) or all-loss (-1).
    # Day-block resampling must show much wider dispersion than iid trades.
    days = pd.date_range("2024-01-01", periods=20, freq="D")
    rets, ts = [], []
    for i, d in enumerate(days):
        val = 1.0 if i % 2 == 0 else -1.0
        rets.extend([val] * 10)
        ts.extend([d] * 10)
    rets = np.array(rets)
    day_means = day_block_bootstrap_means(rets, ts, n_resamples=4000, seed=SEED)
    rng = np.random.default_rng(SEED)
    iid_means = np.array([np.mean(rng.choice(rets, size=len(rets), replace=True)) for _ in range(4000)])
    assert np.std(day_means) > 2.0 * np.std(iid_means)


def test_bootstrap_ci_method_labels():
    rng = np.random.default_rng(3)
    rets = rng.normal(0.2, 1.0, 150)
    ts = pd.date_range("2024-01-01", periods=150, freq="D")
    with_ts = bootstrap_expectancy_ci(rets, timestamps=ts, n_resamples=2000)
    assert with_ts["method"] == "day_block"
    assert with_ts["seed"] == SEED
    without = bootstrap_expectancy_ci(rets, timestamps=None, n_resamples=2000)
    assert without["method"] == "trade_block_no_timestamps"
    tiny = bootstrap_expectancy_ci([0.5, -0.2], timestamps=None)
    assert tiny["passed"] is False
    assert tiny["method"] == "insufficient_data"
