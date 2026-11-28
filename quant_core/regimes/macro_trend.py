"""
quant_core.regimes.macro_trend
Higher Timeframe Macro Trend Filter.
Protocol v3.0 Certified.

Directives:
- Applied CONDITIONALLY based on the strategy descriptor hypothesis.
- Not a blind hardcode: strategies with pure mean-reverting or morning liquidity
  hypotheses can disable this filter to avoid killing valid alphas.
"""

from typing import Dict, Any, Optional
import numpy as np
import pandas as pd


class MacroTrendFilter:
    """Computes higher-timeframe trend alignment."""

    @staticmethod
    def calculate_ema(series: pd.Series, period: int = 200) -> pd.Series:
        return series.ewm(span=period, adjust=False).mean()

    @classmethod
    def evaluate_trend_alignment(
        cls,
        df: pd.DataFrame,
        direction: int,
        bar_idx: int,
        filter_config: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Returns True if the trade is permitted under the macro filter.
        If filter is disabled in config, always returns True.
        """
        filter_config = filter_config or {}
        if not filter_config.get("enabled", False):
            return True

        period = filter_config.get("period", 200)
        c = df["close"]

        if len(c) < period:
            return True

        ema_vals = cls.calculate_ema(c, period=period).values
        curr_price = c.iloc[bar_idx]
        curr_ema = ema_vals[bar_idx]

        if direction == 1:
            # Long trades only allowed above EMA
            return curr_price >= curr_ema
        elif direction == -1:
            # Short trades only allowed below EMA
            return curr_price <= curr_ema

        return True
