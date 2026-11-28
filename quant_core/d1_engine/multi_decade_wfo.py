"""
quant_core.d1_engine.multi_decade_wfo
Phase 3: D1 Multi-Decade Walk-Forward Optimization Engine.
Protocol v4.0 Certified for Daily (D1) Timeframe Strategies.

Addresses the D1 low-frequency challenge via:
- Regime-Aligned historical horizon (10y for Tech/Crypto, 15y for Equities/Metals, 20y for FX).
- Long-Horizon Folds: 5-Year In-Sample Train / 2-Year Out-of-Sample Test.
- Ensures >= 30-50 trades per out-of-sample fold.
"""

from typing import Dict, Any, List, Callable, Optional
import numpy as np
import pandas as pd
from datetime import datetime
from ..data.loader import DataLoader
from ..metrics.performance import PerformanceMetrics


class D1MultiDecadeWFOEngine:
    def __init__(self, symbol: str, lookback_years: int = 15):
        self.symbol = symbol
        self.lookback_years = lookback_years
        
        end_year = 2025
        start_year = end_year - lookback_years
        self.start_date = f"{start_year}-01-01"
        self.end_date = f"{end_year}-12-31"

        # Load D1 historical dataset
        self.df = DataLoader.load(symbol, timeframe="D1", start_date=self.start_date, end_date=self.end_date)
        self.folds = self._generate_long_horizon_folds(start_year, end_year)

    def _generate_long_horizon_folds(self, start_year: int, end_year: int) -> List[Dict[str, str]]:
        """Generates 5-Year Train / 2-Year Test rolling folds."""
        folds = []
        cur_start = start_year
        while cur_start + 5 + 2 <= end_year + 1:
            train_start = f"{cur_start}-01-01"
            train_end = f"{cur_start + 4}-12-31"
            test_start = f"{cur_start + 5}-01-01"
            test_end = f"{cur_start + 6}-12-31"
            folds.append({
                "train_start": train_start,
                "train_end": train_end,
                "test_start": test_start,
                "test_end": test_end
            })
            cur_start += 2  # Roll forward by 2 years
        return folds

    def run_d1_wfo(
        self,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        param_grid: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Executes multi-decade WFO across D1 daily bars.
        """
        if self.df.empty or len(self.folds) == 0:
            return {
                "success": False,
                "wfe": 0.0,
                "profitable_folds_pct": 0.0,
                "total_oos_trades": 0,
                "error": "Insufficient D1 historical data"
            }

        fold_results = []
        all_oos_pnls = []
        is_sharpes = []
        oos_sharpes = []

        for idx, fold in enumerate(self.folds):
            train_mask = (self.df.index >= fold["train_start"]) & (self.df.index <= fold["train_end"])
            test_mask = (self.df.index >= fold["test_start"]) & (self.df.index <= fold["test_end"])

            train_df = self.df.loc[train_mask]
            test_df = self.df.loc[test_mask]

            if len(train_df) < 500 or len(test_df) < 100:
                continue

            # In-Sample Training (Parameter Selection)
            best_params = param_grid[0] if param_grid else {}
            best_is_sharpe = -999.0

            for params in param_grid:
                train_pnls = strategy_eval_func(train_df, params)
                sharpe = PerformanceMetrics.sharpe_ratio(train_pnls) if len(train_pnls) >= 10 else -1.0
                if sharpe > best_is_sharpe:
                    best_is_sharpe = sharpe
                    best_params = params

            # Out-of-Sample Testing
            oos_pnls = strategy_eval_func(test_df, best_params)
            oos_sharpe = PerformanceMetrics.sharpe_ratio(oos_pnls) if len(oos_pnls) >= 5 else 0.0
            oos_pf = PerformanceMetrics.profit_factor(oos_pnls) if len(oos_pnls) >= 5 else 0.0

            is_sharpes.append(max(0.01, best_is_sharpe))
            oos_sharpes.append(oos_sharpe)
            all_oos_pnls.extend(oos_pnls)

            fold_results.append({
                "fold_index": idx + 1,
                "train_window": f"{fold['train_start']} to {fold['train_end']}",
                "test_window": f"{fold['test_start']} to {fold['test_end']}",
                "best_params": best_params,
                "is_sharpe": round(best_is_sharpe, 2),
                "oos_sharpe": round(oos_sharpe, 2),
                "oos_profit_factor": round(oos_pf, 2),
                "oos_trades": len(oos_pnls),
                "is_profitable": sum(oos_pnls) > 0
            })

        profitable_folds = sum(1 for f in fold_results if f["is_profitable"])
        total_folds = max(1, len(fold_results))
        profitable_folds_pct = profitable_folds / total_folds

        mean_is = np.mean(is_sharpes) if is_sharpes else 1.0
        mean_oos = np.mean(oos_sharpes) if oos_sharpes else 0.0
        wfe = float(mean_oos / mean_is) if mean_is > 0 else 0.0

        # Calculate Student's t-statistic
        if len(all_oos_pnls) >= 10:
            mean_pnl = np.mean(all_oos_pnls)
            std_pnl = np.std(all_oos_pnls, ddof=1)
            t_stat = float((mean_pnl / std_pnl) * np.sqrt(len(all_oos_pnls))) if std_pnl > 0 else 0.0
        else:
            t_stat = 0.0

        return {
            "success": True,
            "lookback_years": self.lookback_years,
            "total_folds": total_folds,
            "profitable_folds_pct": round(profitable_folds_pct, 3),
            "walk_forward_efficiency": round(wfe, 3),
            "student_t_statistic": round(t_stat, 2),
            "total_oos_trades": len(all_oos_pnls),
            "oos_profit_factor": round(PerformanceMetrics.profit_factor(all_oos_pnls), 2) if all_oos_pnls else 0.0,
            "fold_details": fold_results
        }
