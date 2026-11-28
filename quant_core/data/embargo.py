"""
quant_core.data.embargo
Temporal dead-zone enforcement (Purge and Embargo) to prevent lookahead bias and feature leakage.
Protocol v3.0 Certified.
"""

from typing import Tuple
import pandas as pd


class PurgeEmbargo:
    """Enforces temporal dead-zones between train and test sets."""

    @staticmethod
    def apply_purge(
        train_df: pd.DataFrame,
        test_df: pd.DataFrame,
        lookback_bars: int = 50,
        embargo_bars: int = 10,
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Purges the end of the training window by lookback_bars to prevent feature bleed,
        and embargos the start of the test window by embargo_bars.
        """
        purged_train = train_df
        embargoed_test = test_df

        if len(train_df) > lookback_bars:
            purged_train = train_df.iloc[:-lookback_bars].copy()

        if len(test_df) > embargo_bars:
            embargoed_test = test_df.iloc[embargo_bars:].copy()

        return purged_train, embargoed_test
