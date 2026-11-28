"""
quant_core.validation.regime_gate_engine
Stage 3: Ex-Ante Macro Regime Gates Engine.
Protocol v5.0 Certified.

Directives:
- Evaluates Macro Trend Gate (Direction by strategy class; never with-trend gate on mean reversion).
- Volatility Band Filtering (Past-only closed-bar rolling percentiles in train folds).
- Shock Cooldown Gate (ATR ratio z-score threshold).
- Gating Rule: A regime filter is adopted only if it improves pooled OOS expectancy,
  improves >= 60% of folds, and retains >= 40% of trades.
"""

from typing import Dict, Any, List, Tuple
import numpy as np
import pandas as pd


class RegimeGateEngine:
    def __init__(
        self,
        fold_win_share_min: float = 0.60,
        retention_rate_min: float = 0.40
    ):
        self.fold_win_share_min = fold_win_share_min
        self.retention_rate_min = retention_rate_min

    @staticmethod
    def classify_trend(df: pd.DataFrame, fast_period: int = 50, slow_period: int = 200) -> pd.Series:
        """
        Classifies trend using past-only closed bars:
        1: Bullish, -1: Bearish, 0: Neutral.
        """
        fast_ema = df["close"].ewm(span=fast_period, adjust=False).mean()
        slow_ema = df["close"].ewm(span=slow_period, adjust=False).mean()
        trend = np.where(fast_ema > slow_ema, 1, np.where(fast_ema < slow_ema, -1, 0))
        return pd.Series(trend, index=df.index)

    @staticmethod
    def classify_volatility_bands(df: pd.DataFrame, window: int = 100) -> pd.Series:
        """
        Classifies volatility quartile based on rolling past-only ATR:
        0: Low (Q1), 1: Normal (Q2/Q3), 2: Extreme High (Q4).
        """
        tr = np.maximum(
            df["high"] - df["low"],
            np.maximum(
                np.abs(df["high"] - df["close"].shift(1)),
                np.abs(df["low"] - df["close"].shift(1))
            )
        )
        rolling_atr = tr.rolling(window=14).mean()
        p25 = rolling_atr.rolling(window=window).quantile(0.25)
        p75 = rolling_atr.rolling(window=window).quantile(0.75)

        vol_state = np.where(rolling_atr < p25, 0, np.where(rolling_atr > p75, 2, 1))
        return pd.Series(vol_state, index=df.index)

    def evaluate_adoption(
        self,
        base_folds_R: List[float],
        filtered_folds_R: List[float],
        total_trades_base: int,
        total_trades_filtered: int
    ) -> Tuple[bool, Dict[str, Any]]:
        """Applies Protocol 4.4 fold-consistency adoption hurdle."""
        k = len(base_folds_R)
        improved_folds = sum(1 for b, f in zip(base_folds_R, filtered_folds_R) if f > b)
        improved_share = improved_folds / k if k > 0 else 0.0

        mean_base = float(np.mean(base_folds_R)) if k > 0 else 0.0
        mean_filtered = float(np.mean(filtered_folds_R)) if k > 0 else 0.0
        delta_r = mean_filtered - mean_base

        retention_rate = total_trades_filtered / total_trades_base if total_trades_base > 0 else 0.0

        adopted = (
            delta_r > 0
            and improved_share >= self.fold_win_share_min
            and retention_rate >= self.retention_rate_min
        )

        return adopted, {
            "adopted": adopted,
            "delta_R": round(delta_r, 4),
            "improved_fold_share": round(improved_share, 4),
            "retention_rate": round(retention_rate, 4)
        }
