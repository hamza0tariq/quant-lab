"""
quant_core.metrics.tail_risk
Tail risk analysis engine: VaR, CVaR 99.9%, daily floating drawdown tracking,
consecutive loss streaks, and prop firm breach probabilities.
Protocol v3.0 Certified.
"""

from typing import List, Dict, Any, Union
import numpy as np


class TailRiskMetrics:
    """Institutional Tail Risk and Drawdown Distribution Engine."""

    @staticmethod
    def calculate_cvar(
        drawdowns_or_losses: Union[List[float], np.ndarray],
        confidence_level: float = 0.999,
    ) -> Dict[str, float]:
        """
        Calculates Value at Risk (VaR) and Conditional Value at Risk (CVaR / Expected Shortfall)
        at the specified confidence level (default 99.9%).
        """
        if len(drawdowns_or_losses) == 0:
            return {"var": 0.0, "cvar": 0.0, "max_observed": 0.0}

        arr = np.sort(np.asarray(drawdowns_or_losses, dtype=float))
        idx_var = int(np.floor(confidence_level * len(arr)))
        idx_var = min(idx_var, len(arr) - 1)

        var_val = float(arr[idx_var])
        tail_losses = arr[idx_var:]
        cvar_val = float(np.mean(tail_losses)) if len(tail_losses) > 0 else var_val
        max_observed = float(np.max(arr))

        return {
            "var": round(var_val, 4),
            "cvar": round(cvar_val, 4),
            "max_observed": round(max_observed, 4),
        }

    @staticmethod
    def calculate_consecutive_streaks(pnls: Union[List[float], np.ndarray]) -> Dict[str, int]:
        """Calculates maximum consecutive winning and losing streaks."""
        if len(pnls) == 0:
            return {"max_consecutive_wins": 0, "max_consecutive_losses": 0}

        max_wins = 0
        max_losses = 0
        curr_wins = 0
        curr_losses = 0

        for r in pnls:
            if r > 0:
                curr_wins += 1
                curr_losses = 0
                if curr_wins > max_wins:
                    max_wins = curr_wins
            elif r < 0:
                curr_losses += 1
                curr_wins = 0
                if curr_losses > max_losses:
                    max_losses = curr_losses
            else:
                curr_wins = 0
                curr_losses = 0

        return {
            "max_consecutive_wins": int(max_wins),
            "max_consecutive_losses": int(max_losses),
        }

    @staticmethod
    def evaluate_prop_limits(
        daily_dds_pct: List[float],
        max_dds_pct: List[float],
        daily_limit: float = 3.0,
        max_limit: float = 5.0,
    ) -> Dict[str, Any]:
        """
        Evaluates breach probabilities against prop firm limits.
        Mandatory Hurdle: P(Daily DD > 3%) == 0% and P(Max DD > 5%) == 0%.
        """
        n_daily = len(daily_dds_pct)
        n_max = len(max_dds_pct)

        daily_arr = np.asarray(daily_dds_pct, dtype=float)
        max_arr = np.asarray(max_dds_pct, dtype=float)

        daily_breaches = int(np.sum(daily_arr > daily_limit)) if n_daily > 0 else 0
        max_breaches = int(np.sum(max_arr > max_limit)) if n_max > 0 else 0

        p_daily_breach = float(daily_breaches / n_daily) if n_daily > 0 else 0.0
        p_max_breach = float(max_breaches / n_max) if n_max > 0 else 0.0

        passed = (p_daily_breach == 0.0) and (p_max_breach == 0.0)

        return {
            "daily_limit_pct": daily_limit,
            "max_limit_pct": max_limit,
            "p_daily_breach": round(p_daily_breach, 6),
            "p_max_breach": round(p_max_breach, 6),
            "worst_daily_dd_pct": round(float(np.max(daily_arr)), 4) if n_daily > 0 else 0.0,
            "worst_max_dd_pct": round(float(np.max(max_arr)), 4) if n_max > 0 else 0.0,
            "hurdle_passed": bool(passed),
        }
