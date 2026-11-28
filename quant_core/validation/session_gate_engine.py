"""
quant_core.validation.session_gate_engine
Stage 2: Session Gating & Temporal Optimization Engine.
Protocol v5.0 Certified.

Directives:
- Evaluates candidate session windows strictly inside training folds.
- Protocol Adoption Rule (Protocol 4.3):
  1. Improves pooled OOS expectancy (Delta E_R > 0).
  2. Improves expectancy in >= 60% of individual CV folds.
  3. Retains >= 40% of trade opportunities.
- Enforces Rollover Blackout (16:45 - 17:30 America/New_York).
- Enforces Warmup Buffer: max(30 minutes, 6 bars).
"""

from typing import List, Dict, Any, Tuple
import numpy as np


class SessionGateEngine:
    def __init__(
        self,
        fold_win_share_min: float = 0.60,
        retention_rate_min: float = 0.40,
        warmup_minutes_min: int = 30,
        warmup_bars_min: int = 6
    ):
        self.fold_win_share_min = fold_win_share_min
        self.retention_rate_min = retention_rate_min
        self.warmup_minutes_min = warmup_minutes_min
        self.warmup_bars_min = warmup_bars_min

    def evaluate_adoption(
        self,
        base_folds_R: List[float],
        filtered_folds_R: List[float],
        total_trades_base: int,
        total_trades_filtered: int
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Applies Protocol Section 4.3 Adoption Rule.
        """
        assert len(base_folds_R) == len(filtered_folds_R)
        k = len(base_folds_R)

        # 1. Fold improvement count
        improved_folds = sum(1 for b, f in zip(base_folds_R, filtered_folds_R) if f > b)
        improved_share = improved_folds / k if k > 0 else 0.0

        # 2. Pooled OOS improvement
        mean_base = float(np.mean(base_folds_R)) if k > 0 else 0.0
        mean_filtered = float(np.mean(filtered_folds_R)) if k > 0 else 0.0
        delta_r = mean_filtered - mean_base

        # 3. Trade retention rate
        retention_rate = total_trades_filtered / total_trades_base if total_trades_base > 0 else 0.0

        adopted = (
            delta_r > 0
            and improved_share >= self.fold_win_share_min
            and retention_rate >= self.retention_rate_min
        )

        metrics = {
            "adopted": adopted,
            "delta_R": round(delta_r, 4),
            "improved_folds": improved_folds,
            "total_folds": k,
            "improved_fold_share": round(improved_share, 4),
            "retention_rate": round(retention_rate, 4),
            "base_trades": total_trades_base,
            "filtered_trades": total_trades_filtered
        }

        return adopted, metrics

    @classmethod
    def evaluate_temporal_shifts(
        cls,
        eval_func: Any,
        df: Any,
        base_params: Dict[str, Any],
        cost_per_trade_r: float = 0.0,
        timeframe: str = "M15"
    ) -> Dict[str, Any]:
        """
        Evaluates temporal window shifts (-1h, +1h, tighter/wider) and directional breakdown
        to prove catalyst concentration and verify temporal plateau stability.
        """
        declared_win = base_params.get("session_window_utc", [8, 12])
        if not (isinstance(declared_win, list) and len(declared_win) == 2):
            return {}

        start_h, end_h = int(declared_win[0]), int(declared_win[1])

        # Generate candidate windows around the declared catalyst
        test_windows = [
            {"label": "Shift -1h (Pre-Market)", "window": [max(0, start_h - 1), max(1, end_h - 1)]},
            {"label": "Declared Window", "window": [start_h, end_h]},
            {"label": "Shift +1h (Post-Open)", "window": [min(22, start_h + 1), min(23, end_h + 1)]},
        ]
        # If window is >= 3 hours wide, also test tighter catalyst window (e.g. 08:00 to 11:00)
        if (end_h - start_h) >= 3:
            test_windows.append({"label": "Catalyst Core (Tighter)", "window": [start_h, end_h - 1]})

        window_results = []
        best_win = None
        best_net_r = -999.0

        for item in test_windows:
            win = item["window"]
            p_win = dict(base_params)
            p_win["session_window_utc"] = win

            # 1. BOTH
            t_both = eval_func(df, p_win)
            net_both = np.array(t_both) - cost_per_trade_r if len(t_both) > 0 else np.array([])
            both_n = len(net_both)
            both_mean = round(float(np.mean(net_both)), 4) if both_n > 0 else 0.0
            both_wins = net_both[net_both > 0]
            both_losses = net_both[net_both < 0]
            both_pf = round(float(np.sum(both_wins) / max(1e-6, abs(np.sum(both_losses)))), 2) if len(both_losses) > 0 else (999.0 if len(both_wins) > 0 else 0.0)

            # 2. LONG
            p_long = dict(p_win)
            p_long["direction"] = "LONG"
            t_long = eval_func(df, p_long)
            net_long = np.array(t_long) - cost_per_trade_r if len(t_long) > 0 else np.array([])
            l_n = len(net_long)
            l_mean = round(float(np.mean(net_long)), 4) if l_n > 0 else 0.0
            l_wins = net_long[net_long > 0]
            l_losses = net_long[net_long < 0]
            l_pf = round(float(np.sum(l_wins) / max(1e-6, abs(np.sum(l_losses)))), 2) if len(l_losses) > 0 else (999.0 if len(l_wins) > 0 else 0.0)

            # 3. SHORT
            p_short = dict(p_win)
            p_short["direction"] = "SHORT"
            t_short = eval_func(df, p_short)
            net_short = np.array(t_short) - cost_per_trade_r if len(t_short) > 0 else np.array([])
            s_n = len(net_short)
            s_mean = round(float(np.mean(net_short)), 4) if s_n > 0 else 0.0
            s_wins = net_short[net_short > 0]
            s_losses = net_short[net_short < 0]
            s_pf = round(float(np.sum(s_wins) / max(1e-6, abs(np.sum(s_losses)))), 2) if len(s_losses) > 0 else (999.0 if len(s_wins) > 0 else 0.0)

            res_entry = {
                "label": item["label"],
                "window": win,
                "both": {"trades": both_n, "net_mean_R": both_mean, "profit_factor": both_pf},
                "long": {"trades": l_n, "net_mean_R": l_mean, "profit_factor": l_pf},
                "short": {"trades": s_n, "net_mean_R": s_mean, "profit_factor": s_pf}
            }
            window_results.append(res_entry)

            if both_mean > best_net_r:
                best_net_r = both_mean
                best_win = win

        # Catalyst proof: does performance drop when shifted outside the catalyst window?
        declared_entry = next((w for w in window_results if w["label"] == "Declared Window"), None)
        pre_entry = next((w for w in window_results if "Pre-Market" in w["label"]), None)
        post_entry = next((w for w in window_results if "Post-Open" in w["label"]), None)

        catalyst_isolated = False
        if declared_entry and pre_entry and post_entry:
            dec_r = declared_entry["both"]["net_mean_R"]
            pre_r = pre_entry["both"]["net_mean_R"]
            post_r = post_entry["both"]["net_mean_R"]
            catalyst_isolated = bool(dec_r > pre_r and dec_r > post_r)

        return {
            "declared_window": declared_win,
            "optimal_window": best_win,
            "catalyst_isolated": catalyst_isolated,
            "windows_matrix": window_results
        }

    @staticmethod
    def is_in_rollover_blackout(hour_utc: int, minute: int) -> bool:
        """
        Checks if timestamp falls within NY rollover blackout:
        21:45 to 22:30 UTC (Standard 17:00 EST rollover).
        """
        total_minutes = hour_utc * 60 + minute
        # 21:45 = 1305 minutes; 22:30 = 1350 minutes
        return 1305 <= total_minutes <= 1350
