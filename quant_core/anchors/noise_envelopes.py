"""
Noise Area Envelopes (NAE) Engine
Based on Mateo Conti (SQR Capital) Volatility Modeling:
Filters out false breakouts and identifies extreme statistical exhaustion zones
using rolling realized ATR and volatility-adjusted percentile channels.
"""
from typing import Tuple
import pandas as pd
import numpy as np

class NoiseAreaEnvelopes:
    """Calculates non-linear noise envelopes to bound false breakouts and identify exhaustion turns."""

    @staticmethod
    def calculate(
        df: pd.DataFrame,
        high_col: str = "high",
        low_col: str = "low",
        close_col: str = "close",
        period: int = 20,
        inner_multiplier: float = 1.5,
        outer_multiplier: float = 2.5
    ) -> pd.DataFrame:
        df = df.copy()
        tr1 = df[high_col] - df[low_col]
        tr2 = (df[high_col] - df[close_col].shift(1)).abs()
        tr3 = (df[low_col] - df[close_col].shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()

        midline = df[close_col].rolling(window=period).mean()
        df["noise_midline"] = midline
        df["noise_inner_upper"] = midline + (inner_multiplier * atr)
        df["noise_inner_lower"] = midline - (inner_multiplier * atr)
        df["noise_outer_upper"] = midline + (outer_multiplier * atr)
        df["noise_outer_lower"] = midline - (outer_multiplier * atr)
        df["noise_band_width"] = (df["noise_outer_upper"] - df["noise_outer_lower"]) / midline
        return df

    @staticmethod
    def calculate_cme_midnight_envelope(
        df: pd.DataFrame,
        time_col: str = "time",
        open_col: str = "open",
        high_col: str = "high",
        low_col: str = "low",
        close_col: str = "close",
        atr_period: int = 15,
        noise_factor: float = 0.30
    ) -> pd.DataFrame:
        """
        Mateo Conti Institutional Noise Area Envelope:
        Anchored to CME Midnight Central Time Open (00:00 CT / 08:00 MT5).
        Envelope = Midnight Open +/- (noise_factor * DailyATR).
        Price action inside the envelope is white noise. Expansion outside confirms dealer flow.
        """
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df[time_col]):
            df[time_col] = pd.to_datetime(df[time_col])

        # Daily ATR proxy (15-day rolling)
        tr1 = df[high_col] - df[low_col]
        tr2 = (df[high_col] - df[close_col].shift(1)).abs()
        tr3 = (df[low_col] - df[close_col].shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        df["_tr"] = tr
        daily_atr = df["_tr"].rolling(window=atr_period * 24, min_periods=24).mean()

        # Identify CME Midnight Open (00:00 MT5 / 18:00 EST)
        is_midnight = (df[time_col].dt.hour == 0) & (df[time_col].dt.minute == 0)
        df["_midnight_open"] = df[open_col].where(is_midnight).ffill()

        df["cme_noise_midline"] = df["_midnight_open"]
        df["cme_noise_upper"] = df["_midnight_open"] + (noise_factor * daily_atr)
        df["cme_noise_lower"] = df["_midnight_open"] - (noise_factor * daily_atr)

        df.drop(columns=["_tr", "_midnight_open"], inplace=True, errors="ignore")
        return df
