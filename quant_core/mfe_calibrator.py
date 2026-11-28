"""
MFE (Maximum Favorable Excursion) Calibrator Engine
Protocol v5.0 Quantitative Research Tool for Mateo Conti Bimodal Edge Optimization.
Analyzes trade signals across historical bars, calculates empirical MFE distributions,
and determines the optimal Sprint Take Profit multiplier (0.50R - 0.80R) that maximizes
challenge pass probability and win rate while ensuring positive net expectancy net of friction.
"""
from typing import List, Dict, Tuple, Optional, Any
import numpy as np
import pandas as pd

class MFECalibrator:
    """
    Computes MFE CDF, win rates across target multipliers, and solves for
    the highest-pass-rate Sprint Take Profit.
    """

    def __init__(self, friction_r: float = 0.05):
        self.friction_r = friction_r  # Friction (spread + commission) in R units

    def calibrate(self, mfe_r_series: List[float], mae_r_series: List[float]) -> Dict[str, Any]:
        """
        Takes list of MFE (in R) and MAE (in R) per trade.
        Evaluates TP multipliers from 0.30R to 3.00R at step 0.05R.
        """
        if not mfe_r_series or len(mfe_r_series) < 10:
            return {"status": "INSUFFICIENT_DATA"}

        mfe = np.array(mfe_r_series)
        mae = np.array(mae_r_series)
        total_trades = len(mfe)

        results = []
        target_multipliers = np.arange(0.30, 3.05, 0.05)

        for tp_r in target_multipliers:
            # Trade is a win if MFE reached tp_r before MAE reached 1.0R
            # (Assuming MAE represents max drawdown during trade)
            wins = (mfe >= tp_r) & (mae < 1.0)
            win_rate = np.mean(wins)
            # Net expectancy per trade in R:
            # E[R] = (WR * (tp_r - friction)) - ((1 - WR) * (1.0 + friction))
            net_e_r = (win_rate * (tp_r - self.friction_r)) - ((1.0 - win_rate) * (1.0 + self.friction_r))
            profit_factor = (win_rate * tp_r) / (max(1e-6, (1.0 - win_rate) * 1.0))

            results.append({
                "tp_r": round(float(tp_r), 2),
                "win_rate_pct": round(float(win_rate * 100.0), 1),
                "net_expectancy_r": round(float(net_e_r), 4),
                "profit_factor": round(float(profit_factor), 2)
            })

        # Find best Sprint TP: highest win rate subject to PF >= 1.15 and Net E[R] > +0.05R
        sprint_candidates = [r for r in results if r["profit_factor"] >= 1.15 and r["net_expectancy_r"] >= 0.05]
        best_sprint = max(sprint_candidates, key=lambda x: x["win_rate_pct"]) if sprint_candidates else results[0]

        # Find best Harvest TP: highest total net expectancy with PF >= 1.30
        harvest_candidates = [r for r in results if r["profit_factor"] >= 1.30 and r["tp_r"] >= 1.20]
        best_harvest = max(harvest_candidates, key=lambda x: x["net_expectancy_r"]) if harvest_candidates else results[-1]

        return {
            "total_trades": total_trades,
            "median_mfe_r": round(float(np.median(mfe)), 2),
            "p75_mfe_r": round(float(np.percentile(mfe, 75)), 2),
            "p90_mfe_r": round(float(np.percentile(mfe, 90)), 2),
            "recommended_sprint_tp_r": best_sprint["tp_r"],
            "sprint_win_rate_pct": best_sprint["win_rate_pct"],
            "sprint_profit_factor": best_sprint["profit_factor"],
            "recommended_harvest_tp_r": best_harvest["tp_r"],
            "harvest_win_rate_pct": best_harvest["win_rate_pct"],
            "harvest_profit_factor": best_harvest["profit_factor"],
            "grid_results": results
        }
