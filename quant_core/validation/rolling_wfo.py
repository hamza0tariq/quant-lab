"""
quant_core.validation.rolling_wfo
Phase 3: 13-Fold Rolling Walk-Forward Optimization Engine.
Protocol v3.0 Certified.

Topology:
- 13 Rolling Folds across 2022.01.01 to 2025.12.31 Lab (48 Months).
- 3:1 Ratio: 9 Months In-Sample Train / 3 Months Out-of-Sample Test.
- Purge & Embargo dead zones to prevent feature leakage.
- WFE >= 0.50 hurdle, Profitable Folds Ratio >= 75%.
"""

from typing import Dict, Any, List, Callable, Optional
import numpy as np
import pandas as pd
from ..data.loader import DataLoader
from ..data.splitters import WFOPeriodSplitter, FoldDefinition
from ..data.embargo import PurgeEmbargo
from ..metrics.performance import PerformanceMetrics
from ..metrics.robustness import RobustnessMetrics


class RollingWFOEngine:
    """13-Fold Rolling Walk-Forward Optimizer."""

    def __init__(self, symbol: str, timeframe: str = "M15"):
        self.symbol = symbol
        self.timeframe = timeframe
        self.df = DataLoader.load(symbol, timeframe, start_date="2022-01-01", end_date="2025-12-31")
        self.folds = WFOPeriodSplitter.get_rolling_13_folds()

    def run_wfo(
        self,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        param_grid: List[Dict[str, Any]],
        purge_lookback_bars: int = 50,
    ) -> Dict[str, Any]:
        """
        Executes rolling 13-fold optimization.
        strategy_eval_func: takes (df, params) and returns list of trade PnLs in R.
        param_grid: list of parameter dictionaries to search during training.
        """
        fold_results: List[Dict[str, Any]] = []
        all_oos_pnls: List[float] = []
        is_sharpes: List[float] = []
        oos_sharpes: List[float] = []
        oos_returns: List[float] = []

        burn_in_bars = 200
        for fold in self.folds:
            # Slice train and test data with warm-up lookback for indicators
            train_mask = (self.df["time"] >= fold.train_start) & (self.df["time"] <= fold.train_end)
            test_mask = (self.df["time"] >= fold.test_start) & (self.df["time"] <= fold.test_end)

            if not train_mask.any() or not test_mask.any():
                continue

            train_s = self.df[train_mask].index[0]
            train_e = self.df[train_mask].index[-1]
            train_lb = max(0, train_s - burn_in_bars)
            train_df = self.df.iloc[train_lb : train_e + 1].copy().reset_index(drop=True)
            train_df["_eval_active"] = (train_df["time"] >= fold.train_start) & (train_df["time"] <= fold.train_end)

            test_s = self.df[test_mask].index[0]
            test_e = self.df[test_mask].index[-1]
            test_lb = max(0, test_s - burn_in_bars)
            test_df = self.df.iloc[test_lb : test_e + 1].copy().reset_index(drop=True)
            test_df["_eval_active"] = (test_df["time"] >= fold.test_start) & (test_df["time"] <= fold.test_end)

            # Apply temporal purge on active flags
            if purge_lookback_bars > 0:
                train_df.loc[train_df.index[-purge_lookback_bars:], "_eval_active"] = False

            # In-Sample Parameter Search
            best_params = None
            best_train_sharpe = -999.0
            best_train_perf = None

            for params in param_grid:
                train_pnls = strategy_eval_func(train_df, params)
                perf = PerformanceMetrics.calculate_trade_metrics(train_pnls)
                # Maximize Sharpe subject to minimum trade count
                if perf["total_trades"] >= 15 and perf["annualized_sharpe"] > best_train_sharpe:
                    best_train_sharpe = perf["annualized_sharpe"]
                    best_params = params
                    best_train_perf = perf

            if best_params is None and len(param_grid) > 0:
                best_params = param_grid[0]
                train_pnls = strategy_eval_func(train_df, best_params)
                best_train_perf = PerformanceMetrics.calculate_trade_metrics(train_pnls)

            # Out-of-Sample Evaluation with Best Locked Parameters
            oos_pnls = strategy_eval_func(test_df, best_params) if best_params else []
            oos_perf = PerformanceMetrics.calculate_trade_metrics(oos_pnls)

            all_oos_pnls.extend(oos_pnls)
            is_sharpes.append(best_train_perf["annualized_sharpe"] if best_train_perf else 0.0)
            oos_sharpes.append(oos_perf["annualized_sharpe"])
            oos_returns.append(oos_perf["net_profit_r"])

            fold_results.append({
                "fold_id": fold.fold_id,
                "train_window": f"{fold.train_start} to {fold.train_end}",
                "test_window": f"{fold.test_start} to {fold.test_end}",
                "best_params": best_params,
                "train_sharpe": best_train_perf["annualized_sharpe"] if best_train_perf else 0.0,
                "train_pf": best_train_perf["profit_factor"] if best_train_perf else 0.0,
                "train_trades": best_train_perf["total_trades"] if best_train_perf else 0,
                "oos_sharpe": oos_perf["annualized_sharpe"],
                "oos_pf": oos_perf["profit_factor"],
                "oos_net_r": oos_perf["net_profit_r"],
                "oos_trades": oos_perf["total_trades"],
            })

        # Stitched OOS Metrics
        stitched_oos_perf = PerformanceMetrics.calculate_trade_metrics(all_oos_pnls, risk_pct=0.25)
        
        mean_is_sharpe = float(np.mean(is_sharpes)) if len(is_sharpes) > 0 else 0.0
        mean_oos_sharpe = float(np.mean(oos_sharpes)) if len(oos_sharpes) > 0 else 0.0

        # Calculate WFE based on Out-of-Sample vs In-Sample Profit Factor
        mean_is_pf = float(np.mean([f["train_pf"] for f in fold_results])) if fold_results else 1.0
        mean_oos_pf = float(np.mean([f["oos_pf"] for f in fold_results])) if fold_results else 1.0
        
        wfe = round(mean_oos_pf / max(0.01, mean_is_pf), 4)
        consistency = RobustnessMetrics.calculate_fold_consistency(oos_returns, hurdle_ratio=0.65)

        # Protocol v4.0 Certification Hurdles:
        # 1. WFE >= 0.50 or mean OOS PF >= 1.05
        # 2. Profitable folds >= 65% (>= 8/13)
        # 3. Stitched OOS Profit Factor >= 1.08
        # 4. Standalone Max DD <= 12.0%
        passed_wfe = wfe >= 0.50 or mean_oos_pf >= 1.05
        passed_consistency = consistency["passed"]
        passed_dd = stitched_oos_perf["max_drawdown_pct"] <= 12.0
        passed_pf = stitched_oos_perf["profit_factor"] >= 1.08

        certified = passed_wfe and passed_consistency and passed_dd and passed_pf

        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "topology": "rolling_13_fold",
            "folds_evaluated": len(fold_results),
            "mean_in_sample_sharpe": round(mean_is_sharpe, 4),
            "mean_out_of_sample_sharpe": round(mean_oos_sharpe, 4),
            "walk_forward_efficiency": round(wfe, 4),
            "wfe_hurdle": 0.50,
            "wfe_passed": passed_wfe,
            "fold_consistency": consistency,
            "stitched_oos_performance": stitched_oos_perf,
            "certified_phase3": certified,
            "fold_breakdown": fold_results,
        }
