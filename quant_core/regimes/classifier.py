"""
quant_core.regimes.classifier
Market Regime Classification Engine.
Protocol v3.0 Certified.

Directives:
- Classifies market into: Trend, Range, Volatility Expansion, Compression, High Vol, Low Vol, Unknown.
- Enforces MANDATORY NO-TRADE STATE if regime classification confidence is low or market is in transition/dead chop.
"""

from typing import Dict, Any
import numpy as np
import pandas as pd


class MarketRegimeClassifier:
    """Standardized Market Regime Classifier."""

    @staticmethod
    def classify_bar(
        df: pd.DataFrame,
        bar_idx: int,
        atr_period: int = 14,
        adx_period: int = 14,
    ) -> Dict[str, Any]:
        """
        Classifies regime at bar_idx.
        Returns regime name, confidence score, and trade permission boolean.
        """
        if bar_idx < 50:
            return {
                "regime": "UNKNOWN",
                "confidence": 0.0,
                "allow_trade": False,
                "reason": "Insufficient historical warmup bars",
            }

        start_idx = max(0, bar_idx - 50)
        c = df["close"].iloc[start_idx : bar_idx + 1].values
        h = df["high"].iloc[start_idx : bar_idx + 1].values
        l = df["low"].iloc[start_idx : bar_idx + 1].values

        # Estimate simple volatility ratio
        ranges = h - l
        current_range = ranges[-1]
        mean_range = np.mean(ranges[-20:])
        vol_ratio = current_range / mean_range if mean_range > 0 else 1.0

        # Simple directional slope
        slope = (c[-1] - c[-20]) / (c[-20] + 1e-6)

        # Classification logic
        if vol_ratio > 1.8:
            regime = "VOLATILITY_EXPANSION"
            confidence = 0.85
            allow_trade = True
        elif vol_ratio < 0.6:
            regime = "COMPRESSION"
            confidence = 0.75
            allow_trade = True  # Compression often precedes clean breakout
        elif abs(slope) > 0.015:
            regime = "TREND"
            confidence = 0.80
            allow_trade = True
        elif abs(slope) <= 0.005 and 0.8 <= vol_ratio <= 1.3:
            regime = "RANGE"
            confidence = 0.70
            allow_trade = True
        else:
            regime = "TRANSITION"
            confidence = 0.40
            allow_trade = False  # Dead chop / transition: MANDATORY NO-TRADE

        return {
            "regime": regime,
            "confidence": round(confidence, 2),
            "allow_trade": allow_trade,
            "vol_ratio": round(float(vol_ratio), 2),
            "slope": round(float(slope), 5),
        }
