"""
quant_core.validation.bootstrap
Shared bootstrap confidence intervals (F-13).

Primary method: day-block bootstrap — trades are grouped by calendar day
(from their timestamps) and whole days are resampled with replacement, so
same-day clustering is preserved. 10,000 resamples, spec seed (20261027
from quant_constants.yaml), seeded numpy Generator (never global RNG).

When timestamps are unavailable the caller gets a moving-block bootstrap
over trades and the result is explicitly labelled
method="trade_block_no_timestamps" so a verdict never silently claims
day-block rigour it did not perform.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import numpy as np
import pandas as pd

from quant_core.quant_constants import BOOTSTRAP_RESAMPLES, SEED


def day_block_bootstrap_means(
    returns: Sequence[float],
    timestamps: Sequence[Any],
    n_resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = SEED,
) -> np.ndarray:
    """Resample whole calendar days; return the per-resample mean return."""
    arr = np.asarray(returns, dtype=float)
    ts = pd.to_datetime(pd.Series(list(timestamps)))
    if len(arr) != len(ts):
        raise ValueError("returns and timestamps must have equal length")
    if len(arr) == 0:
        raise ValueError("no returns to bootstrap")
    days = ts.dt.normalize()
    grouped = pd.Series(arr).groupby(days.values)
    day_sums = grouped.sum().to_numpy(dtype=float)
    day_counts = grouped.count().to_numpy(dtype=float)
    n_days = len(day_sums)
    if n_days < 2:
        raise ValueError("day-block bootstrap requires >= 2 distinct days")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_days, size=(n_resamples, n_days))
    sums = day_sums[idx].sum(axis=1)
    counts = day_counts[idx].sum(axis=1)
    return sums / counts


def trade_block_bootstrap_means(
    returns: Sequence[float],
    n_resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = SEED,
    block_size: Optional[int] = None,
) -> np.ndarray:
    """Moving-block bootstrap over trades (fallback when no timestamps)."""
    arr = np.asarray(returns, dtype=float)
    n = len(arr)
    if n < 2:
        raise ValueError("need >= 2 returns to bootstrap")
    if block_size is None:
        block_size = max(2, int(np.ceil(np.sqrt(n))))
    block_size = min(block_size, n)
    n_blocks = int(np.ceil(n / block_size))
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n - block_size + 1, size=(n_resamples, n_blocks))
    # Vectorised block gather: (resamples, blocks, block_size) -> mean over first n
    offsets = np.arange(block_size)
    samples = arr[starts[:, :, None] + offsets[None, None, :]].reshape(n_resamples, -1)[:, :n]
    return samples.mean(axis=1)


def bootstrap_expectancy_ci(
    returns: Sequence[float],
    timestamps: Optional[Sequence[Any]] = None,
    n_resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = SEED,
    ci_level: float = 0.90,
) -> Dict[str, Any]:
    """
    One-sided lower confidence bound on mean return at ci_level
    (e.g. 0.90 -> 10th percentile), per Protocol mandate.
    """
    arr = np.asarray(returns, dtype=float)
    if len(arr) < 10:
        return {
            "passed": False,
            "method": "insufficient_data",
            "mean": float(np.mean(arr)) if len(arr) else 0.0,
            "ci_lower": float(np.mean(arr)) if len(arr) else 0.0,
            "ci_upper": float(np.mean(arr)) if len(arr) else 0.0,
            "n_resamples": 0,
            "seed": seed,
            "reason": "INSUFFICIENT_TRADES_FOR_BOOTSTRAP",
        }
    if timestamps is not None:
        boot = day_block_bootstrap_means(arr, timestamps, n_resamples=n_resamples, seed=seed)
        method = "day_block"
    else:
        boot = trade_block_bootstrap_means(arr, n_resamples=n_resamples, seed=seed)
        method = "trade_block_no_timestamps"
    alpha = 1.0 - ci_level
    ci_lower = float(np.percentile(boot, alpha * 100.0))
    ci_upper = float(np.percentile(boot, (1.0 - alpha) * 100.0))
    return {
        "passed": bool(ci_lower > 0.0),
        "method": method,
        "mean": float(np.mean(arr)),
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
        "n_resamples": int(n_resamples),
        "seed": int(seed),
        "reason": None if ci_lower > 0.0 else "BOOTSTRAP_CI_INCLUDES_ZERO",
    }
