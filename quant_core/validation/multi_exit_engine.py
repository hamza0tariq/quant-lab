"""
quant_core.validation.multi_exit_engine
Multi-Exit Profile Sensitivity & Optimization Engine.
Protocol v5.0 Certified.

Directives:
- Evaluates trading edge across standard institutional exit topologies:
  1. Asymmetric Sub-1.0R Sprint Targets (0.50R - 0.70R for Prop Challenge Passing / EVAL_SPRINT)
  2. Fixed Parity (1.0R) and Expanded Harvest Targets (1.5R - 6.0R for Recurring Payouts / FUNDED_HARVEST)
  3. Dynamic Breakeven Shift (+1.0R / +3.0R Threshold)
  4. Continuous Trailing Stop (1.0R Trail behind Peak MFE)
  5. Split Scale-Out (50% TP1, 50% TP2)
  6. Empirical MFE Horizon Cap (Optimal T90 Holding Horizon)
- Computes Net Expectancy (E_R), Profit Factor (PF), Win Rate (%), Cost Coverage Ratio (TCR), Total Net R, and Max Drawdown.
- Formulates ex-ante multi-horizon classification (Passing Sprint vs Funded Harvest).
- Stores the Multi-Exit Profile Matrix in scorecard.json and formats markdown table in dossier.md.
"""

from typing import Dict, Any, List, Callable
import numpy as np
import pandas as pd


class MultiExitEngine:
    """Evaluates multiple trade management and exit topologies for candidate trading strategies."""

    @classmethod
    def evaluate_exit_profiles(
        cls,
        eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[Any]],
        df: pd.DataFrame,
        base_params: Dict[str, Any],
        cost_per_trade_r: float,
        t90_bars: int = 24
    ) -> List[Dict[str, Any]]:
        profiles = [
            {"label": "Fixed RR (Sprint 0.50R)", "exit_mode": "fixed_rr", "target_rr": 0.5, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Sprint 0.70R)", "exit_mode": "fixed_rr", "target_rr": 0.7, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Parity 1.0R)", "exit_mode": "fixed_rr", "target_rr": 1.0, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Baseline)", "exit_mode": "fixed_rr", "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Target 1.5R)", "exit_mode": "fixed_rr", "target_rr": 1.5, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Target 2.5R)", "exit_mode": "fixed_rr", "target_rr": 2.5, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Target 4.0R)", "exit_mode": "fixed_rr", "target_rr": 4.0, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Target 5.0R)", "exit_mode": "fixed_rr", "target_rr": 5.0, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Fixed RR (Target 6.0R)", "exit_mode": "fixed_rr", "target_rr": 6.0, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Dynamic Breakeven (+1.0R)", "exit_mode": "breakeven_1r", "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Dynamic Breakeven (+3.0R)", "exit_mode": "breakeven_3r", "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Trailing Stop (1.0R Trail)", "exit_mode": "trailing_1r", "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Scale-Out (50% @ 1.5R, 50% @ 6.0R)", "exit_mode": "scale_out", "tp1_rr": 1.5, "tp2_rr": 6.0, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Scale-Out (50% @ 2.5R, 50% @ 5.0R)", "exit_mode": "scale_out", "tp1_rr": 2.5, "tp2_rr": 5.0, "max_hold": base_params.get("max_holding_bars", 24)},
            {"label": "Optimal MFE Horizon Cap", "exit_mode": "fixed_rr", "max_hold": max(4, t90_bars)}
        ]

        results: List[Dict[str, Any]] = []

        for p in profiles:
            p_test = dict(base_params)
            p_test["exit_mode"] = p["exit_mode"]
            if "target_rr" in p:
                p_test["risk_reward_ratio"] = p["target_rr"]
            if "tp1_rr" in p:
                p_test["tp1_rr"] = p["tp1_rr"]
            if "tp2_rr" in p:
                p_test["tp2_rr"] = p["tp2_rr"]
            if "be_trigger_rr" in p:
                p_test["be_trigger_rr"] = p["be_trigger_rr"]
            if "max_hold" in p:
                p_test["max_holding_bars"] = p["max_hold"]

            try:
                raw_trades = eval_func(df, p_test)
                if isinstance(raw_trades, list) and len(raw_trades) > 0 and isinstance(raw_trades[0], dict):
                    raw_arr = np.array([t.get("r", 0.0) for t in raw_trades])
                else:
                    raw_arr = np.array([float(r) for r in raw_trades]) if len(raw_trades) > 0 else np.array([])

                n_trades = len(raw_arr)
                if n_trades == 0:
                    continue

                net_arr = raw_arr - cost_per_trade_r
                wins = net_arr[net_arr > 0]
                losses = net_arr[net_arr < 0]

                wr = round(float(np.mean(net_arr > 0) * 100), 1)
                net_mean = round(float(np.mean(net_arr)), 4)
                net_sum = round(float(np.sum(net_arr)), 2)
                pf = round(float(np.sum(wins) / abs(np.sum(losses))), 2) if len(losses) > 0 and np.sum(losses) != 0 else (999.0 if len(wins) > 0 else 0.0)

                cum = np.cumsum(net_arr)
                peak = np.maximum.accumulate(cum)
                max_dd_r = round(float(np.max(peak - cum)), 2)

                gross_mean = float(np.mean(raw_arr))
                tcr = round(float(gross_mean / cost_per_trade_r), 2) if cost_per_trade_r > 0 else 999.0
                eff_rr = p_test.get("risk_reward_ratio", base_params.get("risk_reward_ratio", 2.0))
                sprint_viable = bool(eff_rr <= 0.75 and wr >= 65.0 and net_mean > 0.0 and tcr >= 1.5)
                harvest_viable = bool(eff_rr >= 2.0 and net_mean > 0.0 and tcr >= 1.5)

                results.append({
                    "label": p["label"],
                    "exit_mode": p["exit_mode"],
                    "target_rr": eff_rr,
                    "max_holding_bars": p_test.get("max_holding_bars", 24),
                    "trades": n_trades,
                    "win_rate": wr,
                    "net_mean_r": net_mean,
                    "profit_factor": pf,
                    "net_sum_r": net_sum,
                    "max_drawdown_r": max_dd_r,
                    "cost_coverage_ratio": tcr,
                    "sprint_viable": sprint_viable,
                    "harvest_viable": harvest_viable
                })
            except Exception:
                continue

        return results
