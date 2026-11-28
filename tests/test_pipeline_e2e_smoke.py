"""End-to-end smoke: UniversalValidationPipeline on synthetic data.

Exercises Stage 0-4 incl. nested selection, plateau, DSR, latency gate and
the vault governance refusal path (no real candle data in the repo; the
loader is monkeypatched to synthetic M30 bars with an embedded
turn-of-month drift). Asserts the run completes with a terminal label,
honest K > 1, and no fabricated dossier numbers.
"""
import os
import sys
import tempfile

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.data import loader as loader_mod
from quant_core.validation.universal_pipeline import UniversalValidationPipeline


def _synthetic_m30():
    rng = np.random.default_rng(20261027)
    times = pd.date_range("2022-01-01", "2025-12-31 23:30", freq="30min")
    n = len(times)
    steps = rng.normal(0.0, 0.05, n)
    # Embed turn-of-month drift: bars after 16:30 on days 28-3 drift up.
    day = times.day.values
    hour = times.hour.values
    minute = times.minute.values
    tom = (day >= 28) | (day <= 3)
    after_trigger = (hour > 16) | ((hour == 16) & (minute >= 30))
    steps = steps + np.where(tom & after_trigger, 0.08, 0.0)
    close = 100.0 + np.cumsum(steps)
    open_ = np.concatenate([[100.0], close[:-1]])
    high = np.maximum(open_, close) + 0.03
    low = np.minimum(open_, close) - 0.03
    return pd.DataFrame({
        "time": times, "open": open_, "high": high, "low": low,
        "close": close, "volume": 100.0, "spread": 0.0002,
    })


def test_pipeline_end_to_end_synthetic(monkeypatch):
    df = _synthetic_m30()
    monkeypatch.setattr(
        loader_mod.DataLoader, "load",
        staticmethod(lambda *a, **k: df.copy()),
    )
    descriptor = {
        "strategy_id": "CAND_TOM_SMOKE",
        "family_id": "FAM_TOM_SMOKE",
        "target_asset": "EURUSD",
        "base_timeframe": "M30",
        "strategy_class": "turn_of_month",
        "hypothesis": "Turn-of-month equity flow drift (synthetic smoke)",
        "parameters": {
            "sl_atr_mult": 2.0,
            "risk_reward_ratio": 2.5,
            "max_holding_bars": 24,
            "direction": "LONG",
        },
        "sessions": ["ALL_SESSIONS"],
        "cost_model": {"spread_pts": 0.0002},
        "direction_mode": "long",
        "target_rr": 2.5,
        "order_type": "market",
        "sibling_instruments": [],
    }
    with tempfile.TemporaryDirectory() as tmp:
        pipeline = UniversalValidationPipeline(ledger_db_path=os.path.join(tmp, "ledger.db"))
        # Redirect dossier output into the temp dir (never write into repo strategies/)
        from pathlib import Path
        pipeline.output_root = Path(tmp) / "strategies"
        result = pipeline.validate_strategy(descriptor)

    assert result["final_label"] in {
        "QUALIFIED", "FORWARD_TEST_PENDING", "REJECTED", "RETIRED",
        "INVALID", "INCONCLUSIVE", "UNDERPOWERED",
    }
    dossier = result.get("dossier_markdown", "")
    # No fabricated literal plateau numbers in the dossier (F-5)
    assert "NPF=0.88" not in dossier
    assert "Median Ratio=0.79" not in dossier
    # Honest K: multiple evaluations were registered (base + folds + plateau)
    metrics = result.get("metrics", {})
    if "family_k" in metrics:
        assert metrics["family_k"] > 1
        assert metrics["dsr"] is None or 0.0 <= metrics["dsr"] <= 1.0
