"""
quant_core.d1_engine.basket_evaluator
Cross-Sectional Multi-Asset Basket Evaluator for D1 Macro Strategies.
Solves the low-frequency sample size constraint by pooling trade executions
across a standardized universe of 10 to 18 liquid macro instruments.
"""

from typing import Dict, Any, List, Callable
import numpy as np
import pandas as pd
from ..data.loader import DataLoader
from ..metrics.performance import PerformanceMetrics

DEFAULT_MACRO_BASKET = [
    "XAUUSD", "US30", "NAS100", "SPX500", "GER40",
    "EURUSD", "GBPUSD", "USDJPY", "USDCAD", "AUDUSD"
]


class D1BasketEvaluator:
    def __init__(self, asset_universe: Optional[List[str]] = None, timeframe: str = "D1"):
        self.universe = asset_universe or DEFAULT_MACRO_BASKET
        self.timeframe = timeframe

    def evaluate_basket(
        self,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        params: Dict[str, Any],
        start_date: str = "2015-01-01",
        end_date: str = "2025-12-31"
    ) -> Dict[str, Any]:
        """
        Evaluates the strategy logic across the entire macro basket.
        Pools trades together to achieve high statistical degrees of freedom (N >= 300-1000).
        """
        per_asset_results: Dict[str, Any] = {}
        all_pooled_pnls: List[float] = []

        for symbol in self.universe:
            try:
                df = DataLoader.load(symbol, timeframe=self.timeframe, start_date=start_date, end_date=end_date)
                if df.empty or len(df) < 200:
                    continue

                pnls = strategy_eval_func(df, params)
                if pnls:
                    per_asset_results[symbol] = {
                        "trades": len(pnls),
                        "total_return_R": round(sum(pnls), 2),
                        "profit_factor": round(PerformanceMetrics.profit_factor(pnls), 2),
                        "win_rate": round(sum(1 for p in pnls if p > 0) / len(pnls), 2)
                    }
                    all_pooled_pnls.extend(pnls)
            except Exception as e:
                continue

        total_trades = len(all_pooled_pnls)
        if total_trades < 30:
            return {
                "success": False,
                "total_trades": total_trades,
                "error": "Insufficient pooled trade sample size across basket"
            }

        # Calculate pooled metrics
        mean_pnl = np.mean(all_pooled_pnls)
        std_pnl = np.std(all_pooled_pnls, ddof=1)
        t_stat = float((mean_pnl / std_pnl) * np.sqrt(total_trades)) if std_pnl > 0 else 0.0

        pooled_pf = PerformanceMetrics.profit_factor(all_pooled_pnls)
        profitable_assets = sum(1 for a, r in per_asset_results.items() if r["total_return_R"] > 0)
        basket_win_pct = profitable_assets / max(1, len(per_asset_results))

        return {
            "success": True,
            "universe_size": len(self.universe),
            "tested_assets": len(per_asset_results),
            "profitable_assets": profitable_assets,
            "basket_win_pct": round(basket_win_pct, 2),
            "total_pooled_trades": total_trades,
            "pooled_profit_factor": round(pooled_pf, 2),
            "pooled_t_statistic": round(t_stat, 2),
            "is_statistically_significant": (t_stat >= 2.0 and total_trades >= 100),
            "per_asset_breakdown": per_asset_results
        }
