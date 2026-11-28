"""
quant_core.data.embargo
Temporal dead-zone enforcement (Purge and Embargo) to prevent lookahead
bias and label overlap (Lopez de Prado purge criterion).

Purge length = max(feature lookback, holding horizon) bars: the last
`purge` train bars are inactive so no train trade's outcome window can
overlap the test fold. Embargo = holding horizon bars at the test head.
Engines that use an `_eval_active` mask should use apply_purge_mask;
apply_purge (row slicing) is retained for frame-based callers.
"""

from typing import Optional, Tuple

import pandas as pd


def purge_bars(lookback_bars: int, holding_bars: int) -> int:
    """Canonical purge length: max(lookback, holding)."""
    return int(max(int(lookback_bars), int(holding_bars)))


class PurgeEmbargo:
    """Enforces temporal dead-zones between train and test sets."""

    @staticmethod
    def apply_purge(
        train_df: pd.DataFrame,
        test_df: pd.DataFrame,
        lookback_bars: int = 50,
        embargo_bars: Optional[int] = None,
        holding_bars: int = 0,
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Purges the end of the training window by max(lookback, holding)
        bars and embargos the start of the test window by embargo_bars
        (default: holding_bars, else 10 for legacy callers that pass
        neither holding nor embargo).
        """
        purge = purge_bars(lookback_bars, holding_bars)
        if embargo_bars is None:
            embargo_bars = holding_bars if holding_bars > 0 else 10

        purged_train = train_df
        embargoed_test = test_df

        if purge > 0 and len(train_df) > purge:
            purged_train = train_df.iloc[:-purge].copy()

        if embargo_bars > 0 and len(test_df) > embargo_bars:
            embargoed_test = test_df.iloc[embargo_bars:].copy()

        return purged_train, embargoed_test

    @staticmethod
    def apply_purge_mask(
        train_df: pd.DataFrame,
        test_df: pd.DataFrame,
        lookback_bars: int,
        holding_bars: int,
        embargo_bars: Optional[int] = None,
        mask_col: str = "_eval_active",
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Mask-based purge/embargo for engines that keep warmup bars in the
        frame: deactivate the last max(lookback, holding) ACTIVE train bars
        and the first `embargo` ACTIVE test bars (default embargo=holding).
        Returns copies; inputs are not mutated.
        """
        purge = purge_bars(lookback_bars, holding_bars)
        if embargo_bars is None:
            embargo_bars = int(holding_bars)

        train_out = train_df.copy()
        test_out = test_df.copy()
        if mask_col not in train_out.columns:
            train_out[mask_col] = True
        if mask_col not in test_out.columns:
            test_out[mask_col] = True

        if purge > 0:
            active_idx = train_out.index[train_out[mask_col].astype(bool)]
            if len(active_idx) > purge:
                train_out.loc[active_idx[-purge:], mask_col] = False
            elif len(active_idx) > 0:
                train_out.loc[active_idx, mask_col] = False

        if embargo_bars > 0:
            active_idx = test_out.index[test_out[mask_col].astype(bool)]
            if len(active_idx) > embargo_bars:
                test_out.loc[active_idx[:embargo_bars], mask_col] = False
            elif len(active_idx) > 0:
                test_out.loc[active_idx, mask_col] = False

        return train_out, test_out
