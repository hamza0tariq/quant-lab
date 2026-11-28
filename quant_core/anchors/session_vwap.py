"""
Intraday Session-Anchored VWAP Engine
Calculates rolling and reset-anchored Volume-Weighted Average Price (VWAP)
anchored to:
- US Cash Open (09:30 EST / 16:30 MT5)
- Globex Open (18:00 EST / 00:00 MT5)
- London Open (03:00 EST / 10:00 MT5)
"""
from typing import Optional, List, Any
import numpy as np
import pandas as pd

class SessionVWAP:
    """Computes session-anchored VWAP and standard deviation dispersion bands."""

    @staticmethod
    def calculate(
        df: pd.DataFrame,
        time_col: str = "time",
        high_col: str = "high",
        low_col: str = "low",
        close_col: str = "close",
        vol_col: str = "volume",
        anchor_hour: int = 16, # 16:30 MT5 = 09:30 EST
        anchor_minute: int = 30
    ) -> pd.DataFrame:
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df[time_col]):
            df[time_col] = pd.to_datetime(df[time_col])

        typical_price = (df[high_col] + df[low_col] + df[close_col]) / 3.0
        pv = typical_price * df[vol_col]

        # Reset flag
        reset = (df[time_col].dt.hour == anchor_hour) & (df[time_col].dt.minute == anchor_minute)
        # Create group ids for each session
        session_id = reset.cumsum()

        df["cum_pv"] = pv.groupby(session_id).cumsum()
        df["cum_vol"] = df[vol_col].groupby(session_id).cumsum()
        df["vwap"] = df["cum_pv"] / df["cum_vol"].replace(0, np.nan)

        # Standard deviation bands
        df["sq_diff"] = ((typical_price - df["vwap"]) ** 2) * df[vol_col]
        df["cum_sq_diff"] = df["sq_diff"].groupby(session_id).cumsum()
        df["vwap_std"] = np.sqrt(df["cum_sq_diff"] / df["cum_vol"].replace(0, np.nan))
        df["vwap_upper_1"] = df["vwap"] + df["vwap_std"]
        df["vwap_lower_1"] = df["vwap"] - df["vwap_std"]
        df["vwap_upper_2"] = df["vwap"] + (2.0 * df["vwap_std"])
        df["vwap_lower_2"] = df["vwap"] - (2.0 * df["vwap_std"])

        df.drop(columns=["cum_pv", "cum_vol", "sq_diff", "cum_sq_diff"], inplace=True)
        return df
