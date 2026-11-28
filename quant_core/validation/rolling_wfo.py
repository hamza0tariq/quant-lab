"""
quant_core.validation.rolling_wfo
13-Fold Rolling Walk-Forward Optimization Engine.

- Nested selection: parameters are chosen INSIDE each training fold only
  (by train per-trade Sharpe), then locked for that fold's test window.
- Purge = max(lookback, holding) bars; embargo = holding bars (F-8/Q1.1).
- Every grid evaluation can be registered to the ledger for honest K.
- Certification is an AND-gate (spec forbids OR): pooled WFE >= 0.50 AND
  mean OOS PF >= 1.10 AND profitable folds >= 0.67 AND stitched PF >= 1.08
  AND max DD <= 12%. WFE = pooled OOS mean R / pooled IS mean R.
"""

from typing import Any, Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from ..data.embargo import PurgeEmbargo
from ..data.loader import DataLoader
from ..data.splitters import WFOPeriodSplitter
from ..metrics.performance import PerformanceMetrics
from ..metrics.robustness import RobustnessMetrics
from ..quant_constants import FOLD_POSITIVE_MIN, WFE_MIN

_LOOKBACK_KEYS = ("trend_ema_period", "ema_period", "lookback_bars", "lookback", "pdh_lookback_bars")


def _grid_lookback_holding(param_grid: List[Dict[str, Any]], default_lookback: int = 50, default_holding: int = 48) -> tuple[int, int]:
    lookback = default_lookback
    holding = default_holding
    for p in param_grid or []:
        for k in _LOOKBACK_KEYS:
            if k in p:
                try:
                    lookback = max(lookback, int(p[k]))
                except (TypeError, ValueError):
                    pass
        if "max_holding_bars" in p:
            try:
                holding = max(holding, int(p["max_holding_bars"]))
            except (TypeError, ValueError):
                pass
    return lookback, holding


class RollingWFOEngine:
    """13-Fold Rolling Walk-Forward Optimizer with nested selection."""

    def __init__(self, symbol: str, timeframe: str = "M15", df: Optional[pd.DataFrame] = None):
        self.symbol = symbol
        self.timeframe = timeframe
        self.df = df if df is not None else DataLoader.load(
            symbol, timeframe, start_date="2022-01-01", end_date="2025-12-31"
        )
        self.folds = WFOPeriodSplitter.get_rolling_13_folds()

    def run_wfo(
        self,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        param_grid: List[Dict[str, Any]],
        purge_lookback_bars: int = 50,
        holding_bars: Optional[int] = None,
        ledger=None,
        family_id: Optional[str] = None,
        descriptor_hash: str = "",
    ) -> Dict[str, Any]:
        fold_results: List[Dict[str, Any]] = []
        all_oos_pnls: List[float] = []
        all_is_pnls: List[float] = []
        is_sharpes: List[float] = []
        oos_sharpes: List[float] = []
        oos_returns: List[float] = []

        grid_lookback, grid_holding = _grid_lookback_holding(param_grid)
        lookback = max(purge_lookback_bars, grid_lookback)
        holding = holding_bars if holding_bars is not None else grid_holding

        burn_in_bars = 200
        for fold in self.folds:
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

            # Purge (train tail) + embargo (test head), mask-based.
            train_df, test_df = PurgeEmbargo.apply_purge_mask(
                train_df, test_df, lookback_bars=lookback, holding_bars=holding
            )

            train_years = max(
                (pd.Timestamp(fold.train_end) - pd.Timestamp(fold.train_start)).days / 365.25, 0.01
            )

            # Nested selection INSIDE the training fold.
            best_params = None
            best_train_sharpe = -999.0
            best_train_perf = None
            best_train_pnls: List[float] = []
            fold_grid_scores: List[float] = []

            for params in param_grid:
                train_pnls = strategy_eval_func(train_df, params)
                perf = PerformanceMetrics.calculate_trade_metrics(
                    train_pnls, sample_years=train_years
                )
                fold_grid_scores.append(perf["sharpe_per_trade"])
                if ledger is not None and family_id:
                    ledger.register_evaluation(
                        family_id, descriptor_hash, dict(params),
                        {"engine": "rolling_wfo"}, fold_id=f"fold{fold.fold_id}",
                        sharpe=perf["sharpe_per_trade"],
                    )
                if perf["total_trades"] >= 15 and perf["sharpe_per_trade"] > best_train_sharpe:
                    best_train_sharpe = perf["sharpe_per_trade"]
                    best_params = params
                    best_train_perf = perf
                    best_train_pnls = list(train_pnls)

            if best_params is None and len(param_grid) > 0:
                best_params = param_grid[0]
                best_train_pnls = list(strategy_eval_func(train_df, best_params))
                best_train_perf = PerformanceMetrics.calculate_trade_metrics(
                    best_train_pnls, sample_years=train_years
                )

            test_years = max(
                (pd.Timestamp(fold.test_end) - pd.Timestamp(fold.test_start)).days / 365.25, 0.01
            )
            oos_pnls = strategy_eval_func(test_df, best_params) if best_params else []
            oos_perf = PerformanceMetrics.calculate_trade_metrics(oos_pnls, sample_years=test_years)

            all_oos_pnls.extend(oos_pnls)
            all_is_pnls.extend(best_train_pnls)
            is_sharpes.append(best_train_perf["sharpe_per_trade"] if best_train_perf else 0.0)
            oos_sharpes.append(oos_perf["sharpe_per_trade"])
            oos_returns.append(oos_perf["net_profit_r"])

            fold_results.append({
                "fold_id": fold.fold_id,
                "train_window": f"{fold.train_start} to {fold.train_end}",
                "test_window": f"{fold.test_start} to {fold.test_end}",
                "best_params": best_params,
                "grid_train_sharpes": fold_grid_scores,
                "train_sharpe": best_train_perf["sharpe_per_trade"] if best_train_perf else 0.0,
                "train_pf": best_train_perf["profit_factor"] if best_train_perf else 0.0,
                "train_trades": best_train_perf["total_trades"] if best_train_perf else 0,
                "oos_sharpe": oos_perf["sharpe_per_trade"],
                "oos_pf": oos_perf["profit_factor"],
                "oos_net_r": oos_perf["net_profit_r"],
                "oos_trades": oos_perf["total_trades"],
                "oos_mean_R": oos_perf["expectancy_r"],
            })

        stitched_oos_perf = PerformanceMetrics.calculate_trade_metrics(all_oos_pnls, risk_pct=0.25)
        mean_is_sharpe = float(np.mean(is_sharpes)) if is_sharpes else 0.0
        mean_oos_sharpe = float(np.mean(oos_sharpes)) if oos_sharpes else 0.0
        mean_oos_pf = float(np.mean([f["oos_pf"] for f in fold_results])) if fold_results else 0.0

        # Canonical WFE: pooled OOS mean R / pooled IS mean R
        wfe = RobustnessMetrics.calculate_wfe_pooled(all_is_pnls, all_oos_pnls)
        consistency = RobustnessMetrics.calculate_fold_consistency(
            oos_returns, hurdle_ratio=FOLD_POSITIVE_MIN
        )

        # AND-gate (an OR lets noise through — spec Q5.1)
        passed_wfe = bool(wfe >= WFE_MIN and mean_oos_pf >= 1.10)
        passed_consistency = bool(consistency["passed"])
        passed_dd = bool(stitched_oos_perf["max_drawdown_pct"] <= 12.0)
        passed_pf = bool(stitched_oos_perf["profit_factor"] >= 1.08)
        certified = bool(passed_wfe and passed_consistency and passed_dd and passed_pf)

        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "topology": "rolling_13_fold",
            "folds_evaluated": len(fold_results),
            "mean_in_sample_sharpe": round(mean_is_sharpe, 4),
            "mean_out_of_sample_sharpe": round(mean_oos_sharpe, 4),
            "walk_forward_efficiency": round(wfe, 4),
            "wfe": round(wfe, 4),
            "wfe_hurdle": WFE_MIN,
            "wfe_passed": passed_wfe,
            "mean_oos_pf": round(mean_oos_pf, 4),
            "fold_consistency": consistency,
            "profitable_folds_pct": consistency.get("profitable_ratio", 0.0),
            "stitched_oos_performance": stitched_oos_perf,
            "total_oos_trades": stitched_oos_perf["total_trades"],
            "oos_profit_factor": stitched_oos_perf["profit_factor"],
            "oos_trades_R": all_oos_pnls,
            "is_trades_R": all_is_pnls,
            "certified_phase3": certified,
            "fold_breakdown": fold_results,
        }
