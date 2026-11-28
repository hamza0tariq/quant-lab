"""
quant_core.friction.spread_model
Execution Friction & Spread Distribution Engine.
Protocol v3.0 Certified.

Directives:
- Models floating spread distributions across Normal, P75, P90, and P99 percentiles.
- Accounts for overnight financing swaps and round-turn broker commissions (0.04%).
"""

from typing import Dict, Any
import numpy as np


class SpreadDistributionModel:
    """Models realistic floating broker spread and commission friction."""

    BASE_SPREADS = {
        "XAUUSD": {"median": 0.25, "p75": 0.35, "p90": 0.55, "p99": 1.20},
        "EURUSD": {"median": 0.00012, "p75": 0.00018, "p90": 0.00028, "p99": 0.00060},
        "GBPUSD": {"median": 0.00015, "p75": 0.00022, "p90": 0.00035, "p99": 0.00075},
        "USDJPY": {"median": 0.015, "p75": 0.022, "p90": 0.035, "p99": 0.080},
        "GBPJPY": {"median": 0.020, "p75": 0.030, "p90": 0.048, "p99": 0.110},
        "NAS100": {"median": 1.20, "p75": 1.60, "p90": 2.50, "p99": 5.00},
        "US30":   {"median": 2.50, "p75": 3.50, "p90": 5.50, "p99": 11.00},
        "SPX500": {"median": 0.40, "p75": 0.60, "p90": 0.95, "p99": 2.10},
    }

    INDEX_SYMBOLS = {"NAS100", "SPX500", "US30", "GER40", "UK100"}

    @classmethod
    def get_commission_price(cls, symbol: str, entry_price: float) -> float:
        """
        Delegates to the single commission schedule in friction/costs.py
        (F-12: one commission module). Kept for API compatibility.
        """
        from quant_core.friction.costs import commission_price

        return commission_price(symbol, entry_price)

    @classmethod
    def sample_spread(cls, symbol: str, stress_level: str = "median") -> float:
        """
        FALLBACK ONLY: static spread table. Prefer the per-bar `spread`
        column via friction.costs.per_bar_spread_p75 (F-12). Any verdict
        path using this must label spread_source="static_table_fallback".
        stress_level: 'median', 'p75', 'p90', 'p99'
        """
        sym_profile = cls.BASE_SPREADS.get(symbol, {"median": 0.0002, "p75": 0.0003, "p90": 0.0005, "p99": 0.0010})
        return sym_profile.get(stress_level, sym_profile["median"])

    @classmethod
    def spread_from_bars(cls, df, symbol: str, session_mask=None, stress_level: str = "p75"):
        """
        Per-bar spread (P75 in entry session) when the data carries a
        `spread` column; otherwise the labelled static fallback.
        Returns (spread_price, source_label).
        """
        from quant_core.friction.costs import per_bar_spread_p75, resolve_point_size

        pct = {"median": 50.0, "p75": 75.0, "p90": 90.0, "p99": 99.0}.get(stress_level, 75.0)
        point_size, _ps_source = resolve_point_size(symbol)
        val = per_bar_spread_p75(
            df, session_mask=session_mask, percentile=pct, point_size=point_size
        )
        if val is not None:
            return val, "per_bar_spread_column"
        return cls.sample_spread(symbol, stress_level), "static_table_fallback"

    @classmethod
    def calculate_trade_friction(
        cls,
        symbol: str,
        entry_price: float,
        stress_level: str = "median",
    ) -> Dict[str, float]:
        spread = cls.sample_spread(symbol, stress_level)
        commission = cls.get_commission_price(symbol, entry_price)
        total_friction_price = spread + commission

        return {
            "spread_points": spread,
            "commission_price": commission,
            "total_friction": total_friction_price,
            "stress_level": stress_level,
        }
