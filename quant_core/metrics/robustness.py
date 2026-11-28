"""
quant_core.metrics.robustness
Robustness evaluation engine: Walk-Forward Efficiency (WFE), Profitable
Folds Ratio, and Parameter Surface Stability Score.

Single definitions (F-11, audit Q5.1/Q4.1 — constants file wins):
- WFE = pooled OOS mean R / pooled IS mean R. (PF-ratio and return-ratio
  variants are retired; use calculate_wfe_pooled with trade arrays.)
- Fold consistency hurdle = 0.67 (quant_constants.yaml
  wfo_min_positive_folds_fraction).
- Plateau: neighbourhood MEDIAN >= 0.85 x centre AND median > 0
  (plateau_min_ratio). Empty neighbourhood = FAIL (never fail-open).
"""

from typing import Any, Dict, List, Optional

import numpy as np

from quant_core.quant_constants import FOLD_POSITIVE_MIN, PLATEAU_MIN_RATIO


class RobustnessMetrics:
    """Calculates Walk-Forward Efficiency, Fold Consistency, and Surface Stability."""

    @staticmethod
    def calculate_wfe(in_sample_return: float, out_of_sample_return: float) -> float:
        """
        Legacy scalar WFE = OOS / IS. Retained for API compatibility;
        prefer calculate_wfe_pooled (the single canonical definition).
        """
        if in_sample_return <= 0:
            return 0.0
        return max(0.0, float(out_of_sample_return / in_sample_return))

    @staticmethod
    def calculate_wfe_pooled(is_trades_R, oos_trades_R) -> float:
        """Canonical WFE: pooled OOS mean R / pooled IS mean R."""
        is_arr = np.asarray(is_trades_R, dtype=float)
        oos_arr = np.asarray(oos_trades_R, dtype=float)
        if len(is_arr) == 0 or len(oos_arr) == 0:
            return 0.0
        mean_is = float(np.mean(is_arr))
        if mean_is <= 0:
            return 0.0
        return float(np.mean(oos_arr) / mean_is)

    @staticmethod
    def calculate_fold_consistency(
        fold_returns: List[float], hurdle_ratio: float = FOLD_POSITIVE_MIN
    ) -> Dict[str, Any]:
        """Profitable-folds ratio vs the constants hurdle (0.67)."""
        if not fold_returns:
            return {"total_folds": 0, "profitable_folds": 0, "ratio": 0.0, "passed": False}

        arr = np.asarray(fold_returns, dtype=float)
        total = len(arr)
        profitable = int(np.sum(arr > 0))
        ratio = float(profitable / total) if total > 0 else 0.0
        passed = ratio >= hurdle_ratio

        return {
            "total_folds": total,
            "profitable_folds": profitable,
            "profitable_ratio": round(ratio, 4),
            "ratio": round(ratio, 4),
            "hurdle_ratio": hurdle_ratio,
            "passed": passed,
        }

    @staticmethod
    def calculate_plateau_stability(
        neighbor_performances: List[float],
        center_performance: float,
        min_ratio: float = PLATEAU_MIN_RATIO,
    ) -> Dict[str, Any]:
        """
        Canonical plateau test (constants): neighbourhood median must be
        >= min_ratio (0.85) of the centre score and positive. An empty
        neighbourhood is UNKNOWN -> fail, never a pass.
        """
        if not neighbor_performances:
            return {
                "stability_score": 0.0,
                "is_plateau": False,
                "is_sharp_spike": True,
                "reason": "NO_NEIGHBORHOOD_DATA_UNKNOWN",
            }

        arr = np.asarray(neighbor_performances, dtype=float)
        median_neighbor = float(np.median(arr))
        mean_neighbor = float(np.mean(arr))

        if center_performance > 0:
            ratio = median_neighbor / center_performance
        else:
            ratio = 0.0
        is_plateau = bool(ratio >= min_ratio and median_neighbor > 0)
        perf_drop = max(0.0, 1.0 - ratio) if center_performance > 0 else 1.0

        return {
            "center_performance": round(float(center_performance), 4),
            "median_neighbor_performance": round(median_neighbor, 4),
            "mean_neighbor_performance": round(mean_neighbor, 4),
            "plateau_ratio": round(float(ratio), 4),
            "performance_drop_pct": round(perf_drop * 100.0, 2),
            "stability_score": round(max(0.0, min(1.0, float(ratio))), 4),
            "is_plateau": is_plateau,
            "is_sharp_spike": not is_plateau,
            "reason": None if is_plateau else f"PLATEAU_RATIO_{ratio:.2f}_LT_{min_ratio}",
        }
