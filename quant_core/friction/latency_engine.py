"""
quant_core.friction.latency_engine
Execution Delay & Asymmetric Slippage Simulator.
Protocol v3.0 Certified.

Directives:
- Simulates realistic order routing latency: 0ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1000ms.
- Enforces ASYMMETRIC NEGATIVE SLIPPAGE: price moves against the trader during delays.
"""

from typing import Dict, Any, List
import numpy as np


class LatencySlippageEngine:
    """Stress tests trade executions against network latency and negative slippage."""

    LATENCY_TIERS_MS = [0, 25, 50, 100, 250, 500, 1000]

    @staticmethod
    def calculate_slippage(
        base_spread: float,
        latency_ms: int,
        market_volatility_scalar: float = 1.0,
    ) -> float:
        """
        Computes expected adverse slippage penalty in price points.
        Adverse slippage scales with sqrt of latency and market volatility.
        """
        if latency_ms <= 0:
            return 0.0

        # Empirical model: 100ms delay yields ~0.35x base spread in adverse slippage
        time_factor = np.sqrt(latency_ms / 100.0)
        slippage_points = base_spread * 0.35 * time_factor * market_volatility_scalar
        return round(float(slippage_points), 6)

    @classmethod
    def run_latency_sensitivity_matrix(
        cls,
        base_pnls_r: List[float],
        base_spread: float,
        avg_risk_pts: float,
    ) -> Dict[str, Any]:
        """
        Evaluates PnL degradation across all standard latency tiers.
        """
        results = {}
        for lat in cls.LATENCY_TIERS_MS:
            slip_pts = cls.calculate_slippage(base_spread, lat)
            slip_penalty_r = (slip_pts / avg_risk_pts) if avg_risk_pts > 0 else 0.0

            # Apply adverse penalty to every trade
            degraded_pnls = [r - slip_penalty_r for r in base_pnls_r]
            from ..metrics.performance import PerformanceMetrics
            perf = PerformanceMetrics.calculate_trade_metrics(degraded_pnls)

            results[f"{lat}ms"] = {
                "latency_ms": lat,
                "adverse_slippage_pts": slip_pts,
                "profit_factor": perf["profit_factor"],
                "expectancy_r": perf["expectancy_r"],
                "max_drawdown_pct": perf["max_drawdown_pct"],
                "passed": perf["profit_factor"] >= 1.15 and perf["expectancy_r"] > 0,
            }

        return results
