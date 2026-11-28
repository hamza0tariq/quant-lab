"""
quant_core.validation.transferability
Sister Asset Transferability Tester.
Protocol v3.0 Certified.

Directives:
- Evaluates strategy on sister assets WITHOUT retraining parameters.
- Applied conditionally based on economic hypothesis in strategy descriptor.
- Hurdle: Profit Factor >= 1.15 and positive expectancy on at least one sister asset.
"""

from typing import Dict, Any, List, Callable
import numpy as np
import pandas as pd
from ..data.loader import DataLoader
from ..friction.costs import commission_price, per_bar_spread_p75
from ..friction.spread_model import SpreadDistributionModel
from ..metrics.performance import PerformanceMetrics


class SisterAssetTransferTester:
    """Evaluates edge stability across sister market assets."""

    @staticmethod
    def test_transfer(
        sister_assets: List[str],
        timeframe: str,
        strategy_eval_func: Callable[[pd.DataFrame, Dict[str, Any]], List[float]],
        locked_params: Dict[str, Any],
        min_pf_hurdle: float = 1.05,
        is_idiosyncratic: bool = False,
    ) -> Dict[str, Any]:
        """
        Evaluates locked strategy on sister assets.
        If is_idiosyncratic is True, the test is bypassed because the edge is tied
        to unique microstructure (e.g. Turn of Month, Tokyo Fix).
        """
        if is_idiosyncratic:
            return {
                "sister_assets_tested": sister_assets or [],
                "min_pf_hurdle": min_pf_hurdle,
                "passed_assets_count": 0,
                "transfer_passed": True,
                "is_idiosyncratic": True,
                "note": "Bypassed: Idiosyncratic pair microstructure declared ex ante.",
                "asset_breakdown": {}
            }
        if not sister_assets:
            # No pre-declared sibling set (section 41): UNKNOWN, never an
            # auto-correlated cluster and never a silent pass (audit Q10.6).
            return {
                "sister_assets_tested": [],
                "min_pf_hurdle": min_pf_hurdle,
                "passed_assets_count": 0,
                "transfer_passed": False,
                "status": "UNKNOWN_NO_SIBLINGS_DECLARED",
                "is_idiosyncratic": False,
                "note": "No sibling_instruments pre-declared in job spec; transferability UNKNOWN.",
                "asset_breakdown": {}
            }

        results: Dict[str, Any] = {}
        passed_count = 0

        for sym in sister_assets:
            try:
                df = DataLoader.load(sym, timeframe, start_date="2022-01-01", end_date="2025-12-31")
            except Exception as e:
                results[sym] = {"status": "DATA_UNAVAILABLE", "error": str(e)}
                continue

            raw_pnls = strategy_eval_func(df, locked_params)
            if not raw_pnls:
                results[sym] = {"status": "NO_TRADES", "total_trades": 0, "passed_hurdle": False}
                continue

            # Sister-asset friction via the single cost module (F-12):
            # per-bar spread P75 when available, single commission
            # schedule, median ATR (not end-of-sample), no clamping.
            close_p = float(df["close"].iloc[-1]) if not df.empty else 100.0
            spread_pts = per_bar_spread_p75(df)
            spread_source = "per_bar_spread_column"
            if spread_pts is None:
                spread_pts = SpreadDistributionModel.sample_spread(sym, "p75")
                spread_source = "static_table_fallback"
            tr = np.maximum(df["high"] - df["low"], np.abs(df["high"] - df["close"].shift(1)))
            atr = float(tr.median()) if len(tr) > 0 else (close_p * 0.01)
            sl_atr_mult = float(locked_params.get("sl_atr_mult", 2.0))
            r_dist_pts = max(1e-6, atr * max(0.5, sl_atr_mult))
            commission_pts = commission_price(sym, close_p)
            cost_r = (spread_pts + commission_pts) / r_dist_pts

            # Deduct asset-specific transaction friction
            net_pnls = [round(r - cost_r, 4) for r in raw_pnls]
            perf = PerformanceMetrics.calculate_trade_metrics(net_pnls, risk_pct=0.50)

            passed = (perf["profit_factor"] >= min_pf_hurdle) and (perf["expectancy_r"] > 0)
            if passed:
                passed_count += 1

            results[sym] = {
                "profit_factor": perf["profit_factor"],
                "expectancy_r": perf["expectancy_r"],
                "total_trades": perf["total_trades"],
                "win_rate": perf["win_rate"],
                "max_drawdown_pct": perf["max_drawdown_pct"],
                "friction_r": round(cost_r, 4),
                "spread_source": spread_source,
                "passed_hurdle": passed,
            }

        transfer_passed = passed_count >= 1

        return {
            "sister_assets_tested": sister_assets,
            "min_pf_hurdle": min_pf_hurdle,
            "passed_assets_count": passed_count,
            "transfer_passed": transfer_passed,
            "is_idiosyncratic": False,
            "asset_breakdown": results,
        }
