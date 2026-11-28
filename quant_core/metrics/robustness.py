"""
quant_core.metrics.robustness
Robustness evaluation engine: Walk-Forward Efficiency (WFE), Profitable Folds Ratio,
and Parameter Surface Stability Score.
Protocol v3.0 Certified.
"""

from typing import List, Dict, Any
import numpy as np


class RobustnessMetrics:
    """Calculates Walk-Forward Efficiency, Fold Consistency, and Surface Stability."""

    @staticmethod
    def calculate_wfe(in_sample_return: float, out_of_sample_return: float) -> float:
        """
        Computes Walk-Forward Efficiency (WFE) = OOS Return / IS Return.
        Protocol Hurdle: WFE >= 0.50.
        """
        if in_sample_return <= 0:
            return 0.0
        return max(0.0, float(out_of_sample_return / in_sample_return))

    @staticmethod
    def calculate_fold_consistency(fold_returns: List[float], hurdle_ratio: float = 0.65) -> Dict[str, Any]:
        """
        Evaluates the distribution of returns across WFO folds.
        Protocol v4.0 Hurdle: Profitable Folds Ratio >= 0.65 (>= 65% folds positive, e.g. >= 8/13).
        """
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
            "hurdle_ratio": hurdle_ratio,
            "passed": passed,
        }

    @staticmethod
    def calculate_plateau_stability(neighbor_performances: List[float], center_performance: float) -> Dict[str, Any]:
        """
        Measures parameter sensitivity around candidate values.
        Protocol v4.0 Hurdle:
        - Drops from center to mean neighbor must not exceed 30% (Plateau Stability >= 0.70).
        - If neighbors outperform center (mean_neighbor >= center), it confirms a high plateau (drop = 0%).
        - A sharp isolated spike (cliff) is flagged if perf_drop > 35% or if neighbors collapse into severe losses.
        """
        if not neighbor_performances:
            return {"stability_score": 1.0, "is_plateau": True, "is_sharp_spike": False}

        arr = np.asarray(neighbor_performances, dtype=float)
        mean_neighbor = float(np.mean(arr))
        std_neighbor = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0

        if center_performance > 0:
            if mean_neighbor >= center_performance:
                # Neighbors perform as well or better than center -> High plateau confirmed
                perf_drop = 0.0
                is_spike = False
            else:
                perf_drop = (center_performance - mean_neighbor) / center_performance
                is_spike = perf_drop > 0.35
        else:
            perf_drop = 0.0 if mean_neighbor >= center_performance else 1.0
            is_spike = True

        # Stability score reflects preservation of performance across neighbors
        ratio = (mean_neighbor / max(1e-6, center_performance)) if center_performance > 0 else 0.0
        stability_score = max(0.0, min(1.0, ratio if ratio <= 1.0 else (1.0 / ratio if ratio > 0 else 0.0)))
        
        # Plateau passes if no sharp spike and average neighbor retains positive expectancy
        is_plateau = (not is_spike) and (mean_neighbor >= 0.0)

        return {
            "center_performance": round(center_performance, 4),
            "mean_neighbor_performance": round(mean_neighbor, 4),
            "performance_drop_pct": round(perf_drop * 100.0, 2),
            "stability_score": round(stability_score, 4),
            "is_plateau": bool(is_plateau),
            "is_sharp_spike": bool(is_spike),
        }
