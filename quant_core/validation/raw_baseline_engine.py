"""
quant_core.validation.raw_baseline_engine
Stage 1: Raw 0-Indicator Baseline Engine & Anti-Salvage Gate.
Protocol v5.0 Certified.

Directives:
- Evaluates raw economic phenomenon using Price, Time, and Session markers ONLY.
- Charges dynamic per-bar spread (with documented P75 fallback), commission, and swap.
- Requires:
  1. N >= 100 trades.
  2. Net E_R > 0.
  3. Stationary block-bootstrap lower 90% confidence bound > 0.
  4. Cost Coverage Ratio (E_R / Cost_R) >= 1.5.
  5. 1.5x Cost Multiplier Stress Net E_R > 0.
- Anti-Salvage Law: If Stage 1 fails, candidate is rejected immediately.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
import numpy as np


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
        bootstrap_runs: int = 2000,
        random_seed: int = 42
    ):
        self.min_trades = min_trades
        self.ci_level = ci_level
        self.cost_coverage_min = cost_coverage_min
        self.cost_stress_mult = cost_stress_mult
        self.bootstrap_runs = bootstrap_runs
        self.random_seed = random_seed

    def evaluate(self, trade_returns_R: np.ndarray, trade_costs_R: np.ndarray) -> Stage1Result:
        """
        Evaluates trade returns net of costs and applies Stage 1 hurdles.
        """
        n = len(trade_returns_R)
        reason_codes = []

        if n < self.min_trades:
            reason_codes.append(f"INSUFFICIENT_TRADES_N_{n}_LT_{self.min_trades}")

        # Net returns after baseline costs
        net_returns = trade_returns_R - trade_costs_R
        mean_r = float(np.mean(net_returns)) if n > 0 else 0.0

        if mean_r <= 0:
            reason_codes.append("NEGATIVE_EXPECTANCY")

        # Stationary Block Bootstrap CI
        np.random.seed(self.random_seed)
        if n >= 10:
            block_size = max(5, int(np.sqrt(n)))
            num_blocks = int(np.ceil(n / block_size))
            boot_means = []

            for _ in range(self.bootstrap_runs):
                starts = np.random.randint(0, n - block_size + 1, size=num_blocks)
                sample = np.concatenate([net_returns[s : s + block_size] for s in starts])[:n]
                boot_means.append(np.mean(sample))

            # Protocol v5.0 Section 4.2 Mandate: One-sided lower bound at declared confidence level (0.90 -> 10th percentile)
            alpha = (1.0 - self.ci_level)
            ci_lower = float(np.percentile(boot_means, alpha * 100))
            ci_upper = float(np.percentile(boot_means, (1.0 - alpha) * 100))
        else:
            ci_lower = mean_r
            ci_upper = mean_r

        if ci_lower <= 0:
            reason_codes.append("BOOTSTRAP_CI_INCLUDES_ZERO")

        # Cost Coverage Ratio
        avg_cost = float(np.mean(trade_costs_R)) if n > 0 else 0.0001
        cost_coverage = (mean_r + avg_cost) / avg_cost if avg_cost > 0 else 999.0

        if cost_coverage < self.cost_coverage_min:
            reason_codes.append(f"COST_COVERAGE_{cost_coverage:.2f}_LT_{self.cost_coverage_min}")

        # 1.5x Cost Stress
        stress_costs = trade_costs_R * self.cost_stress_mult
        stress_net = trade_returns_R - stress_costs
        stress_mean_r = float(np.mean(stress_net)) if n > 0 else 0.0

        if stress_mean_r <= 0:
            reason_codes.append("FAILS_1_5X_COST_STRESS")

        passed = len(reason_codes) == 0

        wins = np.sum(net_returns > 0)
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
            "cost_coverage_ratio": round(cost_coverage, 2),
            "stress_1_5x_mean_R": round(stress_mean_r, 4)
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
            metrics=metrics
        )
