"""
quant_core.validation.raw_baseline_engine
Stage 1: Raw 0-Indicator Baseline Engine & Anti-Salvage Gate.

Requires (AND-gates):
  1. N >= min_trades.
  2. Net E_R > 0.
  3. Day-block bootstrap lower CI bound > 0 (10,000 resamples, spec seed;
     trade-block fallback explicitly labelled when timestamps absent).
  4. Cost Coverage Ratio >= 1.5.
  5. 1.5x Cost Multiplier Stress Net E_R > 0.
Anti-Salvage Law: if Stage 1 fails, the candidate is rejected immediately.
All randomness uses a seeded numpy Generator (F-7/F-13).
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from quant_core.validation.bootstrap import bootstrap_expectancy_ci
from quant_core.quant_constants import BOOTSTRAP_RESAMPLES, SEED


@dataclass
class Stage1Result:
    passed: bool
    total_trades: int
    mean_R: float
    bootstrap_ci_lower: float
    bootstrap_ci_upper: float
    cost_coverage_ratio: float
    stress_1_5x_mean_R: float
    reason_codes: List[str]
    metrics: Dict[str, Any]


class RawBaselineEngine:
    def __init__(
        self,
        min_trades: int = 100,
        ci_level: float = 0.90,
        cost_coverage_min: float = 1.5,
        cost_stress_mult: float = 1.5,
        bootstrap_runs: int = BOOTSTRAP_RESAMPLES,
        random_seed: int = SEED,
    ):
        self.min_trades = min_trades
        self.ci_level = ci_level
        self.cost_coverage_min = cost_coverage_min
        self.cost_stress_mult = cost_stress_mult
        self.bootstrap_runs = bootstrap_runs
        self.random_seed = random_seed

    def evaluate(
        self,
        trade_returns_R: np.ndarray,
        trade_costs_R: np.ndarray,
        trade_timestamps: Optional[Sequence[Any]] = None,
    ) -> Stage1Result:
        """Evaluates trade returns net of costs and applies Stage 1 hurdles."""
        trade_returns_R = np.asarray(trade_returns_R, dtype=float)
        trade_costs_R = np.asarray(trade_costs_R, dtype=float)
        n = len(trade_returns_R)
        reason_codes: List[str] = []

        if n < self.min_trades:
            reason_codes.append(f"INSUFFICIENT_TRADES_N_{n}_LT_{self.min_trades}")

        net_returns = trade_returns_R - trade_costs_R
        mean_r = float(np.mean(net_returns)) if n > 0 else 0.0

        if mean_r <= 0:
            reason_codes.append("NEGATIVE_EXPECTANCY")

        boot = bootstrap_expectancy_ci(
            net_returns,
            timestamps=trade_timestamps,
            n_resamples=self.bootstrap_runs,
            seed=self.random_seed,
            ci_level=self.ci_level,
        )
        ci_lower = float(boot["ci_lower"])
        ci_upper = float(boot["ci_upper"])

        if ci_lower <= 0:
            reason_codes.append("BOOTSTRAP_CI_INCLUDES_ZERO")

        avg_cost = float(np.mean(trade_costs_R)) if n > 0 else 0.0
        if avg_cost > 0:
            cost_coverage = (mean_r + avg_cost) / avg_cost
        else:
            # Zero measured cost: coverage is undefined, not infinite.
            cost_coverage = 0.0
            reason_codes.append("COST_UNKNOWN_ZERO_COST_SUPPLIED")

        if cost_coverage < self.cost_coverage_min:
            reason_codes.append(f"COST_COVERAGE_{cost_coverage:.2f}_LT_{self.cost_coverage_min}")

        stress_net = trade_returns_R - trade_costs_R * self.cost_stress_mult
        stress_mean_r = float(np.mean(stress_net)) if n > 0 else 0.0

        if stress_mean_r <= 0:
            reason_codes.append("FAILS_1_5X_COST_STRESS")

        passed = len(reason_codes) == 0

        wins = int(np.sum(net_returns > 0)) if n > 0 else 0
        wr = float(wins / n) if n > 0 else 0.0
        net_sum = float(np.sum(net_returns)) if n > 0 else 0.0
        gw = float(np.sum(net_returns[net_returns > 0])) if n > 0 else 0.0
        gl = float(np.abs(np.sum(net_returns[net_returns < 0]))) if n > 0 else 0.0
        pf = float(gw / gl) if gl > 0 else 0.0

        metrics = {
            "total_trades": n,
            "win_rate": round(wr, 4),
            "net_sum_r": round(net_sum, 2),
            "profit_factor": round(pf, 2),
            "mean_R": round(mean_r, 4),
            "ci_lower": round(ci_lower, 4),
            "ci_upper": round(ci_upper, 4),
            "bootstrap_method": boot["method"],
            "bootstrap_resamples": boot["n_resamples"],
            "bootstrap_seed": boot["seed"],
            "cost_coverage_ratio": round(cost_coverage, 2),
            "stress_1_5x_mean_R": round(stress_mean_r, 4),
        }

        return Stage1Result(
            passed=passed,
            total_trades=n,
            mean_R=mean_r,
            bootstrap_ci_lower=ci_lower,
            bootstrap_ci_upper=ci_upper,
            cost_coverage_ratio=cost_coverage,
            stress_1_5x_mean_R=stress_mean_r,
            reason_codes=reason_codes,
            metrics=metrics,
        )
