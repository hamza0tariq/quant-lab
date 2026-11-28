"""
quant_core.validation.dsr
Single correct implementation of the Deflated Sharpe Ratio
(Bailey & Lopez de Prado, 2014) plus Holm / Benjamini-Hochberg
multiple-testing adjustments (F-10).

DSR = Phi( (SR - SR0) / SE ),  SE = sqrt( (1 - g3*SR + ((g4-1)/4)*SR^2) / (T-1) )
SR0 = E[max SR over K trials] = sqrt(Var[SR across trials]) * z_K
z_K = (1-gamma) * Phi^-1(1 - 1/K) + gamma * Phi^-1(1 - 1/(K*e)), gamma = Euler-Mascheroni

Hard law: every input must be measured. Missing cross-trial variance,
skewness, kurtosis or sample length raises ValueError — callers must treat
that as UNKNOWN/REJECT, never substitute a default. SR and Var[SR] must be
on the same basis (here: per-trade Sharpe from trade R series, T = #trades).
"""

from __future__ import annotations

from typing import List, Sequence

import numpy as np
import scipy.stats as stats

EULER_MASCHERONI = 0.5772156649015329


def expected_max_sharpe(num_trials: int, var_sr_trials: float, benchmark_sr: float = 0.0) -> float:
    """SR0: expected maximum Sharpe across K independent trials."""
    if num_trials < 1:
        raise ValueError("num_trials (K) must be >= 1")
    if var_sr_trials is None or var_sr_trials < 0:
        raise ValueError("var_sr_trials (cross-trial Var[SR]) is required and must be >= 0")
    if num_trials == 1:
        return float(benchmark_sr)
    gamma = EULER_MASCHERONI
    z_k = (1.0 - gamma) * stats.norm.ppf(1.0 - 1.0 / num_trials) + gamma * stats.norm.ppf(
        1.0 - 1.0 / (num_trials * np.e)
    )
    return float(benchmark_sr + np.sqrt(var_sr_trials) * z_k)


def deflated_sharpe_ratio(
    observed_sr: float,
    num_trials: int,
    var_sr_trials: float,
    skewness: float,
    kurtosis: float,
    n_obs: int,
    benchmark_sr: float = 0.0,
) -> float:
    """
    Deflated Sharpe Ratio probability in [0, 1].

    observed_sr: per-observation Sharpe of the selected strategy (measured).
    num_trials: K, number of trials the winner was selected from (family K).
    var_sr_trials: cross-trial variance of Sharpe estimates (measured from
        the trial registry — NOT the winner's own return variance).
    skewness/kurtosis: measured from the winner's OOS return series
        (kurtosis is Pearson, i.e. 3.0 for normal).
    n_obs: number of observations behind observed_sr (T).
    """
    if observed_sr is None or not np.isfinite(observed_sr):
        raise ValueError("observed_sr must be a finite measured Sharpe ratio")
    if skewness is None or kurtosis is None:
        raise ValueError("skewness and kurtosis must be measured from the OOS series")
    if n_obs is None or n_obs < 2:
        raise ValueError("n_obs (T) must be >= 2")
    sr0 = expected_max_sharpe(num_trials, var_sr_trials, benchmark_sr)
    var_term = 1.0 - skewness * observed_sr + ((kurtosis - 1.0) / 4.0) * observed_sr**2
    if var_term <= 0:
        raise ValueError("non-positive Sharpe variance term; inputs are inconsistent")
    se = np.sqrt(var_term / (n_obs - 1))
    return float(stats.norm.cdf((observed_sr - sr0) / se))


def sharpe_moments(returns: Sequence[float]) -> dict:
    """Measured per-trade Sharpe, skewness, Pearson kurtosis and T for a series."""
    arr = np.asarray(returns, dtype=float)
    arr = arr[np.isfinite(arr)]
    n = len(arr)
    if n < 2:
        raise ValueError("need >= 2 finite returns to measure Sharpe moments")
    std = float(np.std(arr, ddof=1))
    if std <= 1e-12:
        raise ValueError("return series has (near-)zero variance; Sharpe undefined")
    return {
        "sharpe_per_trade": float(np.mean(arr) / std),
        "skewness": float(stats.skew(arr)),
        "kurtosis": float(stats.kurtosis(arr, fisher=False)),
        "n_obs": int(n),
    }


def cross_trial_sharpe_variance(trial_sharpes: Sequence[float]) -> float:
    """
    Cross-trial Var[SR] from a registry of per-trial Sharpe estimates.
    Requires >= 2 trials; otherwise the DSR is UNKNOWN (raise, never invent).
    """
    vals = [float(s) for s in trial_sharpes if s is not None and np.isfinite(s)]
    if len(vals) < 2:
        raise ValueError(
            "cross-trial Var[SR] requires >= 2 registered trial Sharpes; DSR is UNKNOWN"
        )
    return float(np.var(vals, ddof=1))


def holm_adjust(pvalues: Sequence[float]) -> List[float]:
    """Holm step-down adjusted p-values (family-wise error control)."""
    p = np.asarray(pvalues, dtype=float)
    if p.size == 0:
        return []
    if np.any((p < 0) | (p > 1)):
        raise ValueError("p-values must lie in [0, 1]")
    m = len(p)
    order = np.argsort(p)
    adj_sorted = np.empty(m, dtype=float)
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running_max = max(running_max, val)
        adj_sorted[rank] = min(1.0, running_max)
    out = np.empty(m, dtype=float)
    out[order] = adj_sorted
    return [float(x) for x in out]


def benjamini_hochberg_adjust(pvalues: Sequence[float]) -> List[float]:
    """Benjamini-Hochberg adjusted p-values (false discovery rate control)."""
    p = np.asarray(pvalues, dtype=float)
    if p.size == 0:
        return []
    if np.any((p < 0) | (p > 1)):
        raise ValueError("p-values must lie in [0, 1]")
    m = len(p)
    order = np.argsort(p)
    adj_sorted = np.empty(m, dtype=float)
    running_min = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = p[idx] * m / (rank + 1)
        running_min = min(running_min, val)
        adj_sorted[rank] = min(1.0, running_min)
    out = np.empty(m, dtype=float)
    out[order] = adj_sorted
    return [float(x) for x in out]


def sharpe_pvalue(observed_sr: float, skewness: float, kurtosis: float, n_obs: int) -> float:
    """One-sided p-value for H0: SR <= 0 (probabilistic Sharpe machinery)."""
    if n_obs < 2:
        raise ValueError("n_obs must be >= 2")
    var_term = 1.0 - skewness * observed_sr + ((kurtosis - 1.0) / 4.0) * observed_sr**2
    if var_term <= 0:
        raise ValueError("non-positive Sharpe variance term")
    se = np.sqrt(var_term / (n_obs - 1))
    return float(1.0 - stats.norm.cdf(observed_sr / se))
