"""
quant_core.validation.robustness_engine
Stage 4b: Parameter Plateau, Stress Battery & Overfitting Resistance.

Single definitions (F-10/F-11 — quant_constants.yaml wins):
- Plateau: neighbourhood MEDIAN >= 0.85 x optimum and median > 0.
  (Legacy NPF/median-ratio 0.80/0.70 from protocol_thresholds.yaml is
  superseded; NPF is still reported as a diagnostic.)
- DSR: canonical implementation in dsr.py; hurdle 0.95. All inputs must be
  measured — no hardcoded variance/skew/kurtosis/sample-length defaults.
- Holm/BH alternative available via dsr.py.
"""

from typing import Any, Dict, List, Optional

import numpy as np

from quant_core.validation.dsr import deflated_sharpe_ratio
from quant_core.quant_constants import DSR_MIN_PROBABILITY, PLATEAU_MIN_RATIO


class RobustnessEngine:
    def __init__(
        self,
        npf_min: float = 0.80,
        median_ratio_min: float = PLATEAU_MIN_RATIO,
        dsr_min: float = DSR_MIN_PROBABILITY,
    ):
        self.npf_min = npf_min
        self.median_ratio_min = median_ratio_min
        self.dsr_min = dsr_min

    def evaluate_plateau(self, optimum: float, neighbors: List[float]) -> Dict[str, Any]:
        """Plateau test: median ratio >= 0.85 (constants) AND median > 0."""
        arr = np.asarray(neighbors, dtype=float) if neighbors is not None else np.array([])
        n = len(arr)
        if n == 0:
            return {"passed": False, "reason": "PLATEAU_UNKNOWN_NO_NEIGHBORS", "reason_codes": ["PLATEAU_UNKNOWN_NO_NEIGHBORS"]}
        if optimum is None or optimum <= 0:
            return {"passed": False, "reason": "PLATEAU_UNKNOWN_NONPOSITIVE_OPTIMUM", "reason_codes": ["PLATEAU_UNKNOWN_NONPOSITIVE_OPTIMUM"]}

        positive_count = int(np.sum(arr > 0))
        npf = float(positive_count / n)
        median_val = float(np.median(arr))
        median_ratio = float(median_val / optimum)

        passed = bool(median_ratio >= self.median_ratio_min and median_val > 0)
        reason_codes = []
        if median_ratio < self.median_ratio_min:
            reason_codes.append(f"MEDIAN_RATIO_{median_ratio:.2f}_LT_{self.median_ratio_min}")
        if median_val <= 0:
            reason_codes.append("NEIGHBORHOOD_MEDIAN_NONPOSITIVE")

        return {
            "passed": passed,
            "neighbor_positive_fraction": round(npf, 4),
            "median_ratio": round(median_ratio, 4),
            "median_neighbor_R": round(median_val, 4),
            "reason_codes": reason_codes,
        }

    @staticmethod
    def calculate_dsr(
        sharpe_observed: float,
        num_trials_k: int,
        var_sharpe_trials: Optional[float] = None,
        skewness: Optional[float] = None,
        kurtosis: Optional[float] = None,
        sample_length: Optional[int] = None,
    ) -> float:
        """
        Canonical DSR (dsr.py). All statistical inputs are REQUIRED and
        must be measured: cross-trial Var[SR], skewness, kurtosis
        (Pearson), and T. Missing input raises ValueError (UNKNOWN) —
        the old hardcoded defaults (0.10 / -0.2 / 3.5 / 500) are removed.
        sharpe_observed must be a Sharpe ratio, never a profit factor.
        """
        if var_sharpe_trials is None or skewness is None or kurtosis is None or sample_length is None:
            raise ValueError(
                "DSR UNKNOWN: var_sharpe_trials, skewness, kurtosis and "
                "sample_length must all be measured and supplied"
            )
        return round(
            deflated_sharpe_ratio(
                observed_sr=sharpe_observed,
                num_trials=num_trials_k,
                var_sr_trials=var_sharpe_trials,
                skewness=skewness,
                kurtosis=kurtosis,
                n_obs=sample_length,
            ),
            4,
        )

    @staticmethod
    def evaluate_cost_stress(trades_R: np.ndarray, costs_R: np.ndarray, mult: float = 1.5) -> Dict[str, Any]:
        """Evaluates trade returns under multiplier cost stress."""
        stressed_costs = costs_R * mult
        stressed_net = trades_R - stressed_costs
        mean_r = float(np.mean(stressed_net)) if len(trades_R) > 0 else 0.0
        return {
            "multiplier": mult,
            "stressed_mean_R": round(mean_r, 4),
            "survives": mean_r > 0,
        }
