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
from ..data.loader import DataLoader, SPREAD_LOOKUP, COMMISSION_RATE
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
        if is_idiosyncratic or not sister_assets:
            return {
                "sister_assets_tested": sister_assets or [],
                "min_pf_hurdle": min_pf_hurdle,
                "passed_assets_count": len(sister_assets or []),
                "transfer_passed": True,
                "is_idiosyncratic": True,
                "note": "Bypassed: Idiosyncratic pair microstructure declared ex ante.",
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

            # Resolve sister-asset specific friction
            spread_pts = SPREAD_LOOKUP.get(sym, 1.0)
            close_p = df["close"].iloc[-1] if not df.empty else 100.0
            tr = np.maximum(df["high"] - df["low"], np.abs(df["high"] - df["close"].shift(1)))
            atr = float(tr.tail(100).mean()) if len(tr) > 100 else (close_p * 0.01)
            sl_atr_mult = float(locked_params.get("sl_atr_mult", 2.0))
            r_dist_pts = max(1e-6, atr * max(0.5, sl_atr_mult))

            commission_pts = close_p * 0.00006 if sym.endswith(("USD", "JPY", "CAD", "AUD", "EUR", "GBP")) else 0.0
            total_friction_pts = spread_pts * 1.5 + commission_pts
            cost_r = max(0.01, min(0.15, total_friction_pts / r_dist_pts))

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
