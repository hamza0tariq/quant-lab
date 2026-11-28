"""
quant_core.validation.parameter_surface
Parameter Surface & Robustness Plateau Analyzer.
Protocol v3.0 Certified.

Directives:
- Evaluates parameter neighbor stability around optimal candidate.
- Rejects sharp isolated spikes (overfitting).
- Validates wide, robust parameter plateaus.
"""

from typing import Dict, Any, List, Callable, Optional
import numpy as np
import pandas as pd
from ..metrics.performance import PerformanceMetrics
from ..metrics.robustness import RobustnessMetrics


class ParameterSurfaceAnalyzer:
    """Evaluates parameter stability around candidate values."""

    @staticmethod
    def analyze_neighborhood(
        df: pd.DataFrame,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        optimal_params: Dict[str, Any],
        param_variations: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Runs strategy across neighbor parameter perturbations (+-10% to +-20%).
        Computes stability score and flags overfitting spikes.
        """
        center_pnls = strategy_eval_func(df, optimal_params)
        center_perf = PerformanceMetrics.calculate_trade_metrics(center_pnls)
        center_score = center_perf["annualized_sharpe"]

        # If variations not specified or too sparse, auto-generate +-10% neighbors around numeric parameters
        effective_variations = param_variations or []
        if len(effective_variations) < 2:
            auto_vars = []
            for k, v in optimal_params.items():
                if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in ["entry_day", "exit_day", "max_holding_bars"]:
                    p_up = dict(optimal_params)
                    p_down = dict(optimal_params)
                    delta = max(0.1, abs(v) * 0.10)
                    p_up[k] = round(v + delta, 2) if isinstance(v, float) else int(round(v + delta))
                    p_down[k] = round(v - delta, 2) if isinstance(v, float) else int(round(v - delta))
                    auto_vars.extend([p_up, p_down])
            effective_variations = auto_vars if auto_vars else [optimal_params]

        neighbor_scores = []
        variation_details = []

        for p_var in effective_variations:
            var_pnls = strategy_eval_func(df, p_var)
            var_perf = PerformanceMetrics.calculate_trade_metrics(var_pnls)
            score = var_perf["annualized_sharpe"]
            neighbor_scores.append(score)
            variation_details.append({
                "params": p_var,
                "sharpe": score,
                "profit_factor": var_perf["profit_factor"],
                "trades": var_perf["total_trades"],
            })

        plateau_audit = RobustnessMetrics.calculate_plateau_stability(neighbor_scores, center_score)

        return {
            "optimal_params": optimal_params,
            "center_sharpe": center_score,
            "plateau_audit": plateau_audit,
            "passed_plateau_hurdle": plateau_audit["is_plateau"],
            "variations_tested": len(variation_details),
            "variation_details": variation_details,
        }
