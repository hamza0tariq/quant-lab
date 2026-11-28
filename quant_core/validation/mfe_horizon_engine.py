"""
quant_core.validation.mfe_horizon_engine
Stage 1b / 4b: Empirical Holding Duration & MFE Horizon Engine.
Protocol v5.0 Certified.

Directives:
- Evaluates empirical trade duration distribution (bars held to target).
- Determines objective T90 horizon (90th percentile duration of winning trades).
- Tests edge decay: compares expectancy of trades held <= T90 vs trades held > T90.
- Calibrates optimal max_holding_bars to liberate margin and prevent negative swap drag.
- Prevents curve-fitting: horizon is derived from the empirical MFE distribution, not parameter search.
"""

from typing import Dict, Any, List
import numpy as np


class MFEHorizonEngine:
    @staticmethod
    def profile_holding_horizon(
        trade_records: List[Dict[str, Any]],
        timeframe: str = "H1",
        cost_per_trade_r: float = 0.0390
    ) -> Dict[str, Any]:
        """
        Profiles trade duration and calculates empirical MFE Horizon metrics.
        
        Args:
            trade_records: List of dicts containing at least 'r' and 'bars_held'.
            timeframe: Strategy timeframe ('M1', 'M15', 'H1', 'D1', etc.).
            cost_per_trade_r: Friction deduction per trade in R.
            
        Returns:
            Dictionary of empirical duration percentiles and optimal max_holding_bars.
        """
        if not trade_records:
            default_bars = 24 if timeframe in ["H1", "H4"] else (16 if timeframe in ["M5", "M15"] else 10)
            return {
                "t50_bars": default_bars // 2,
                "t75_bars": int(default_bars * 0.75),
                "t90_bars": default_bars,
                "t95_bars": default_bars + 4,
                "optimal_max_holding_bars": default_bars,
                "expectancy_leq_t90": 0.0,
                "expectancy_gt_t90": 0.0,
                "edge_decay_confirmed": False,
                "recommendation": f"Default holding duration {default_bars} bars due to empty sample."
            }

        durations = np.array([t.get("bars_held", 1) for t in trade_records])
        raw_r = np.array([t.get("r", 0.0) for t in trade_records])
        net_r = raw_r - cost_per_trade_r

        # Focus on winning / positive R trades to find target horizon
        win_mask = net_r > 0
        win_durations = durations[win_mask]

        if len(win_durations) >= 5:
            t50 = int(np.percentile(win_durations, 50))
            t75 = int(np.percentile(win_durations, 75))
            t90 = int(np.percentile(win_durations, 90))
            t95 = int(np.percentile(win_durations, 95))
        else:
            t50 = int(np.percentile(durations, 50))
            t75 = int(np.percentile(durations, 75))
            t90 = int(np.percentile(durations, 90))
            t95 = int(np.percentile(durations, 95))

        # Ensure sensible bounds based on timeframe
        if timeframe in ["M1", "M5"]:
            t90 = max(6, min(t90, 48))
        elif timeframe in ["M15", "M30"]:
            t90 = max(8, min(t90, 32))
        elif timeframe in ["H1", "H4"]:
            t90 = max(12, min(t90, 48))
        elif timeframe in ["D1", "W1"]:
            t90 = max(5, min(t90, 40))

        # Compare expectancy of trades held <= t90 vs > t90
        leq_mask = durations <= t90
        gt_mask = durations > t90

        exp_leq = float(np.mean(net_r[leq_mask])) if np.sum(leq_mask) > 0 else 0.0
        exp_gt = float(np.mean(net_r[gt_mask])) if np.sum(gt_mask) > 0 else 0.0

        edge_decay = exp_gt < (exp_leq * 0.5)

        return {
            "total_trades_profiled": len(trade_records),
            "winning_trades_count": int(np.sum(win_mask)),
            "t50_bars": t50,
            "t75_bars": t75,
            "t90_bars": t90,
            "t95_bars": t95,
            "optimal_max_holding_bars": t90,
            "expectancy_leq_t90": round(exp_leq, 4),
            "expectancy_gt_t90": round(exp_gt, 4),
            "edge_decay_confirmed": bool(edge_decay),
            "recommendation": (
                f"Cap holding duration at {t90} bars ({timeframe}). Trades held > {t90} bars yield "
                f"E_R={exp_gt:.4f}R vs E_R={exp_leq:.4f}R for swift trades."
            )
        }
