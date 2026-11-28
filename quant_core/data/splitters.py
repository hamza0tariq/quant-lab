"""
quant_core.data.splitters
WFO temporal splitters for rolling 13-fold, expanding 5-fold, and annual regime blocks.
Protocol v3.0 Certified.
"""

from dataclasses import dataclass
from typing import List, Dict, Optional
import pandas as pd


@dataclass
class FoldDefinition:
    fold_id: int
    train_start: str
    train_end: str
    test_start: str
    test_end: str
    fold_type: str = "rolling"  # "rolling", "expanding", "regime_block"


class WFOPeriodSplitter:
    """Institutional Walk-Forward and Regime Splitting Engine."""

    @staticmethod
    def get_rolling_13_folds() -> List[FoldDefinition]:
        """
        13 rolling folds across 2022.01.01 to 2025.12.31 (48 months).
        Ratio: 3:1 (9 Months In-Sample Train / 3 Months Out-of-Sample Test).
        Step: 3 Months roll forward per fold.
        """
        folds = [
            FoldDefinition(1,  "2022-01-01", "2022-09-30", "2022-10-01", "2022-12-31"),
            FoldDefinition(2,  "2022-04-01", "2022-12-31", "2023-01-01", "2023-03-31"),
            FoldDefinition(3,  "2022-07-01", "2023-03-31", "2023-04-01", "2023-06-30"),
            FoldDefinition(4,  "2022-10-01", "2023-06-30", "2023-07-01", "2023-09-30"),
            FoldDefinition(5,  "2023-01-01", "2023-09-30", "2023-10-01", "2023-12-31"),
            FoldDefinition(6,  "2023-04-01", "2023-12-31", "2024-01-01", "2024-03-31"),
            FoldDefinition(7,  "2023-07-01", "2024-03-31", "2024-04-01", "2024-06-30"),
            FoldDefinition(8,  "2023-10-01", "2024-06-30", "2024-07-01", "2024-09-30"),
            FoldDefinition(9,  "2024-01-01", "2024-09-30", "2024-10-01", "2024-12-31"),
            FoldDefinition(10, "2024-04-01", "2024-12-31", "2025-01-01", "2025-03-31"),
            FoldDefinition(11, "2024-07-01", "2025-03-31", "2025-04-01", "2025-06-30"),
            FoldDefinition(12, "2024-10-01", "2025-06-30", "2025-07-01", "2025-09-30"),
            FoldDefinition(13, "2025-01-01", "2025-09-30", "2025-10-01", "2025-12-31"),
        ]
        return folds

    @staticmethod
    def get_expanding_5_folds() -> List[FoldDefinition]:
        """
        5 expanding folds for medium-frequency strategies (80-250 trades/year).
        In-sample expands by 6 months while test evaluates the succeeding 6 months.
        """
        folds = [
            FoldDefinition(1, "2022-01-01", "2023-06-30", "2023-07-01", "2023-12-31", "expanding"),
            FoldDefinition(2, "2022-01-01", "2023-12-31", "2024-01-01", "2024-06-30", "expanding"),
            FoldDefinition(3, "2022-01-01", "2024-06-30", "2024-07-01", "2024-12-31", "expanding"),
            FoldDefinition(4, "2022-01-01", "2024-12-31", "2025-01-01", "2025-06-30", "expanding"),
            FoldDefinition(5, "2022-01-01", "2025-06-30", "2025-07-01", "2025-12-31", "expanding"),
        ]
        return folds

    @staticmethod
    def get_annual_expanding_folds(start_year: int = 2022, end_year: int = 2025) -> List[FoldDefinition]:
        """
        Institutional 48-Month Annual Multi-Regime Expanding WFO Folds (2022-2025).
        Each OOS test window is exactly 1 full calendar year (~250 trading days),
        providing robust sample size (N >= 150) and true cross-regime testing.
        """
        folds = [
            FoldDefinition(1, f"{start_year}-01-01", "2022-12-31", "2023-01-01", "2023-12-31", "annual_expanding"),
            FoldDefinition(2, f"{start_year}-01-01", "2023-12-31", "2024-01-01", "2024-12-31", "annual_expanding"),
            FoldDefinition(3, f"{start_year}-01-01", "2024-12-31", "2025-01-01", "2025-12-31", "annual_expanding"),
        ]
        return folds

    @staticmethod
    def get_headline_folds() -> List[FoldDefinition]:
        """
        Headline validation topology (tier-1 spec): annual expanding
        (train 2022/test 2023, train 2022-23/test 2024, train 2022-24/
        test 2025). Rolling folds are the secondary topology.
        """
        return WFOPeriodSplitter.get_annual_expanding_folds()

    @staticmethod
    def get_regime_blocks() -> List[Dict[str, str]]:
        """
        4 distinct annual market regime blocks (2022-2025).
        Used for low-frequency swing/daily strategies (< 80 trades/year).
        """
        return [
            {"regime_id": "2022_BEAR_INFLATION", "start": "2022-01-01", "end": "2022-12-31", "desc": "Fed rate hiking, tech bear market, gold dollar squeeze"},
            {"regime_id": "2023_BANKING_RECOVERY", "start": "2023-01-01", "end": "2023-12-31", "desc": "SVB crisis, AI narrative breakout, range compression"},
            {"regime_id": "2024_ALL_TIME_HIGHS", "start": "2024-01-01", "end": "2024-12-31", "desc": "Persistent macro bull trend, gold breakout to records"},
            {"regime_id": "2025_EXPANDED_ROTATION", "start": "2025-01-01", "end": "2025-12-31", "desc": "Tariff transitions, bond yield volatility, sector rotation"},
        ]

    @staticmethod
    def get_vault_window() -> Dict[str, str]:
        """Final quarantined holdout window. Must NEVER be accessed during discovery or optimization."""
        return {
            "window_id": "THE_VAULT_2026",
            "start": "2026-01-01",
            "end": "2026-12-31",
            "quarantine_status": "PERMANENTLY_SEALED_UNTIL_PHASE_8",
        }
