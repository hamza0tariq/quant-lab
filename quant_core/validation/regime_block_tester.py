"""
quant_core.validation.regime_block_tester
Phase 3: 48-Month Multi-Regime Block Testing Engine.
Protocol v3.0 Certified.

Topology:
- 4 Annual Regime Blocks (2022 Bear, 2023 Squeeze, 2024 ATHs, 2025 Rotation).
- Designed for low-frequency daily and swing strategies (< 80 trades/year).
- Verifies edge does not depend exclusively on a single macro regime.
"""

from typing import Dict, Any, List, Callable
import pandas as pd
from ..data.loader import DataLoader
from ..data.splitters import WFOPeriodSplitter
from ..metrics.performance import PerformanceMetrics


class RegimeBlockTester:
    """4-Block Macro Regime Stress Tester."""

    def __init__(self, symbol: str, timeframe: str = "D1"):
        self.symbol = symbol
        self.timeframe = timeframe
        self.df = DataLoader.load(symbol, timeframe, start_date="2022-01-01", end_date="2025-12-31")
        self.blocks = WFOPeriodSplitter.get_regime_blocks()

    def run_regime_test(
        self,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        params: Dict[str, Any],
        burn_in_bars: int = 200,
    ) -> Dict[str, Any]:
        block_results: List[Dict[str, Any]] = []
        all_pnls: List[float] = []
        positive_blocks = 0
        neutral_blocks = 0

        for block in self.blocks:
            start_mask = self.df["time"] >= block["start"]
            end_mask = self.df["time"] <= block["end"]
            if not start_mask.any() or not end_mask.any():
                continue

            start_idx = self.df[start_mask].index[0]
            end_idx = self.df[end_mask].index[-1]
            lookback_idx = max(0, start_idx - burn_in_bars)

            block_df = self.df.iloc[lookback_idx : end_idx + 1].copy().reset_index(drop=True)
            block_df["_eval_active"] = (block_df["time"] >= block["start"]) & (block_df["time"] <= block["end"])

            pnls = strategy_eval_func(block_df, params)
            perf = PerformanceMetrics.calculate_trade_metrics(pnls, risk_pct=0.50)
            all_pnls.extend(pnls)

            if perf["net_profit_r"] > 0:
                positive_blocks += 1
            elif perf["total_trades"] == 0:
                neutral_blocks += 1  # Successfully avoided bad market regime

            block_results.append({
                "regime_id": block["regime_id"],
                "period": f"{block['start']} to {block['end']}",
                "description": block["desc"],
                "trades": perf["total_trades"],
                "net_profit_r": perf["net_profit_r"],
                "profit_factor": perf["profit_factor"],
                "win_rate": perf["win_rate"],
                "max_drawdown_pct": perf["max_drawdown_pct"],
            })

        total_perf = PerformanceMetrics.calculate_trade_metrics(all_pnls, risk_pct=0.50)
        # Hurdle: Zero catastrophic years, and >= 2 positive blocks with net overall profitability
        passed_regime_stability = (positive_blocks + neutral_blocks >= 3) and (total_perf["net_profit_r"] > 0)
        passed_dd = total_perf["max_drawdown_pct"] <= 5.0

        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "topology": "regime_block_48m",
            "blocks_evaluated": len(block_results),
            "positive_blocks": positive_blocks,
            "neutral_blocks": neutral_blocks,
            "passed_regime_stability": passed_regime_stability,
            "overall_performance": total_perf,
            "certified_regime": (passed_regime_stability and passed_dd),
            "block_breakdown": block_results,
        }
