import os
import sys
import pytest
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quant_core.validation.regime_gate_engine import RegimeGateEngine
from quant_core.validation.adaptive_cv_engine import AdaptiveCVEngine
from quant_core.validation.robustness_engine import RobustnessEngine
from quant_core.validation.freeze import StrategyFreezer


def test_topology_auto_selection():
    cv = AdaptiveCVEngine()
    # >= 120 trades/yr -> T1
    assert cv.select_topology(expected_trades_per_year=150) == "T1"
    # 60 to 120 -> T2
    assert cv.select_topology(expected_trades_per_year=80) == "T2"
    # < 60 -> T3
    assert cv.select_topology(expected_trades_per_year=35) == "T3"


def test_plateau_center_selection_and_hurdles():
    # Grid of parameter neighborhood performances
    # Optimal center = 0.20R, neighbors >= 0.16R (all positive)
    neighbor_performances = [0.18, 0.19, 0.20, 0.17, 0.19, 0.18, 0.16, 0.19]

    engine = RobustnessEngine()
    res = engine.evaluate_plateau(optimum=0.20, neighbors=neighbor_performances)

    assert res["neighbor_positive_fraction"] == 1.0  # >= 0.80
    assert res["median_ratio"] >= 0.70
    assert res["passed"] is True


def test_strategy_freeze_and_hash():
    desc = {
        "strategy_id": "CAND_STRAT_01",
        "family_id": "FAM_01",
        "target_asset": "XAUUSD",
        "parameters": {"ema": 200, "atr_mult": 1.5},
        "gates": {"session": "08:00-11:00"}
    }
    commit_hash = "abc123def456"

    frozen = StrategyFreezer.freeze(desc, commit_hash=commit_hash)
    assert "frozen_hash" in frozen
    assert len(frozen["frozen_hash"]) == 64
    assert frozen["status"] == "FROZEN"
    assert frozen["commit_hash"] == commit_hash
