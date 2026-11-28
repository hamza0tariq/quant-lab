"""
CME Midnight Open Anchor
Governs the primary institutional reference price:
- 18:00 EST / 00:00 MT5 server rollover
- Serves as the true physical zero-line for daily institutional inventory positioning.
"""
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone
import pandas as pd

class CMEMidnightOpen:
    """Calculates and anchors the CME / Globex daily open level across multi-asset bars."""

    @staticmethod
    def calculate(df: pd.DataFrame, time_col: str = "time", open_col: str = "open") -> pd.DataFrame:
        """
        Takes a DataFrame of bars with datetime timestamps, finds the 00:00 MT5 / 18:00 EST bar,
        and broadcasts `cme_midnight_open` as a forward-filled anchor for that trading day.
        """
        df = df.copy()
        if not pd.api.types.is_datetime64_any_dtype(df[time_col]):
            df[time_col] = pd.to_datetime(df[time_col])

        # Identify new trading day session open (00:00 server time)
        is_session_open = (df[time_col].dt.hour == 0) & (df[time_col].dt.minute == 0)
        df["is_midnight_anchor"] = is_session_open
        df["midnight_open_price"] = df[open_col].where(is_session_open)
        df["cme_midnight_open"] = df["midnight_open_price"].ffill()
        df.drop(columns=["is_midnight_anchor", "midnight_open_price"], inplace=True)
        return df

    @staticmethod
    def get_latest_anchor(bars: List[Any]) -> Optional[float]:
        """Returns the most recent session open price from a list of bar objects."""
        if not bars:
            return None
        # Walk backwards to find the 00:00 bar
        for bar in reversed(bars):
            dt = datetime.fromtimestamp(bar.timestamp, tz=timezone.utc)
            if dt.hour == 0 and dt.minute == 0:
                return float(bar.open)
        return float(bars[0].open)
