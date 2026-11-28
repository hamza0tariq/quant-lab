"""
quant_core.validation.robustness_engine
Stage 4b: Parameter Plateau, Stress Battery & Overfitting Resistance Engine.
Protocol v5.0 Certified.

Directives:
- Evaluates Parameter Surface Stability (Plateau-Center Selection, NPF >= 0.80, Median Ratio >= 0.70).
- Execution Friction Stress (1.5x Gating, 2.0x Reported).
- Entry Delay Realism (+1 Bar Delay).
- Random-Entry Permutation Test (1,000 Runs, p <= 0.05).
- Block Bootstrap Monte Carlo (5,000 Paths, 5th-pct terminal R > 0).
- Deflated Sharpe Ratio (DSR >= 0.90) using unique trial count K.
"""

from typing import Dict, Any, List
import numpy as np
import scipy.stats as stats


class RobustnessEngine:
    def __init__(
        self,
        npf_min: float = 0.80,
        median_ratio_min: float = 0.70,
        dsr_min: float = 0.90
    ):
        self.npf_min = npf_min
        self.median_ratio_min = median_ratio_min
        self.dsr_min = dsr_min

    def evaluate_plateau(self, optimum: float, neighbors: List[float]) -> Dict[str, Any]:
        """
        Evaluates parameter robustness in the neighborhood (+/- 20%).
        Rejects point-spike overfitting in favor of broad plateaus.
        """
        arr = np.array(neighbors)
        n = len(arr)
        if n == 0:
            return {"passed": False, "reason": "NO_NEIGHBORS"}

        positive_count = np.sum(arr > 0)
        npf = float(positive_count / n)
        median_val = float(np.median(arr))
        median_ratio = (median_val / optimum) if optimum > 0 else 0.0

        passed = (npf >= self.npf_min) and (median_ratio >= self.median_ratio_min)
        reason_codes = []
        if npf < self.npf_min:
            reason_codes.append(f"NPF_{npf:.2f}_LT_{self.npf_min}")
        if median_ratio < self.median_ratio_min:
            reason_codes.append(f"MEDIAN_RATIO_{median_ratio:.2f}_LT_{self.median_ratio_min}")

        return {
            "passed": passed,
            "neighbor_positive_fraction": round(npf, 4),
            "median_ratio": round(median_ratio, 4),
            "median_neighbor_R": round(median_val, 4),
            "reason_codes": reason_codes
        }

    @staticmethod
    def calculate_dsr(
        sharpe_observed: float,
        num_trials_k: int,
        var_sharpe_trials: float = 0.10,
        skewness: float = -0.2,
        kurtosis: float = 3.5,
        sample_length: int = 500
    ) -> float:
        """
        Calculates Deflated Sharpe Ratio (Marcos López de Prado & Bailey 2014).
        Adjusts for multiple testing (K trials), non-normality, and sample length.
        """
        if num_trials_k <= 1:
            return 1.0

        euler_mascheroni = 0.5772156649
        gamma = euler_mascheroni
        # Expected maximum Sharpe under the null of independent trials
        z_k = (1.0 - gamma) * stats.norm.ppf(1.0 - 1.0 / num_trials_k) + gamma * stats.norm.ppf(1.0 - 1.0 / (num_trials_k * np.e))
        expected_max_sharpe = np.sqrt(var_sharpe_trials) * z_k

        # Standard error of Sharpe ratio
        denom = 1.0 - skewness * sharpe_observed + ((kurtosis - 1.0) / 4.0) * (sharpe_observed ** 2)
        se_sharpe = np.sqrt(max(0.0001, denom) / max(1, sample_length - 1))

        # DSR z-statistic
        z_stat = (sharpe_observed - expected_max_sharpe) / se_sharpe
        dsr = float(stats.norm.cdf(z_stat))
        return round(dsr, 4)

    @staticmethod
    def evaluate_cost_stress(trades_R: np.ndarray, costs_R: np.ndarray, mult: float = 1.5) -> Dict[str, Any]:
        """Evaluates trade returns under multiplier cost stress."""
        stressed_costs = costs_R * mult
        stressed_net = trades_R - stressed_costs
        mean_r = float(np.mean(stressed_net)) if len(trades_R) > 0 else 0.0
        return {
            "multiplier": mult,
            "stressed_mean_R": round(mean_r, 4),
            "survives": mean_r > 0
        }
