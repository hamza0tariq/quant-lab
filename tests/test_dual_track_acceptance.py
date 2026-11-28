"""§40/§41 acceptance: dual-track independence + validation dimensions.

Synthetic M30 series with an embedded turn-of-month drift (75% of months
drift up in the TOM window, 25% drift down) run through the full
UniversalValidationPipeline at Sprint (0.533R) and Harvest (2.75R)
geometries. Demonstrates:
  - split verdicts: Sprint REJECTED while Harvest passes all lab gates
    (UNDERPOWERED = lab funnel passed, vault has no 2026 data; QUALIFIED
    is unreachable while vault E1 is CONSUMED — F-9 policy),
  - both tracks passing lab gates,
  - both tracks rejected (no drift),
  - §41: mid-band geometry (1.5R) accepted, direction split, limit
    order-type job spec, sibling instruments counted toward K.

Real-data evidence (9 candidates x 2 tracks, all rejected on both) lives
in ~/workspace/quant-lab-import/phase1-validation/ (PHASE1_REPORT.md).
"""

import os
import sys
import tempfile

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.data import loader as loader_mod
from quant_core.validation.job_spec import JobSpec, evaluate_limit_fill
from quant_core.validation.universal_pipeline import UniversalValidationPipeline


def _synth(drift, sigma, seed=20261027, good_month_frac=0.75):
    rng = np.random.default_rng(seed)
    times = pd.date_range("2022-01-01", "2025-12-31 23:30", freq="30min")
    n = len(times)
    steps = rng.normal(0.0, sigma, n)
    day, hour, minute = times.day.values, times.hour.values, times.minute.values
    month_key = times.year.values * 12 + times.month.values
    good = {m: rng.random() < good_month_frac for m in np.unique(month_key)}
    is_good = np.array([good[m] for m in month_key])
    tom = (day >= 28) | (day <= 3)
    after = (hour > 16) | ((hour == 16) & (minute >= 30))
    steps = steps + np.where(tom & after & is_good, drift, 0.0)
    steps = steps + np.where(tom & after & ~is_good, -drift * 0.5, 0.0)
    close = 100.0 + np.cumsum(steps)
    open_ = np.concatenate([[100.0], close[:-1]])
    high = np.maximum(open_, close) + sigma * 0.6
    low = np.minimum(open_, close) - sigma * 0.6
    return pd.DataFrame({
        "time": times, "open": open_, "high": high, "low": low,
        "close": close, "volume": 100.0, "spread": 0.0002,
    })


def _descriptor(rr, label, direction="LONG", order_type="market", siblings=None):
    grid = [
        {"sl_atr_mult": s, "risk_reward_ratio": rr, "max_holding_bars": 48,
         "direction": direction}
        for s in (1.5, 2.0, 2.5)
    ]
    return {
        "strategy_id": f"CAND_TOM_ACCEPT_{label}",
        "family_id": "FAM_TOM_ACCEPT",
        "target_asset": "EURUSD",
        "base_timeframe": "M30",
        "strategy_class": "turn_of_month",
        "hypothesis": "Turn-of-month drift (synthetic §40 acceptance)",
        "parameters": dict(grid[1]),
        "parameter_grid": grid,
        "sessions": ["ALL_SESSIONS"],
        "cost_model": {"spread_pts": 0.0002},
        "direction_mode": direction.lower(),
        "target_rr": rr,
        "order_type": order_type,
        "sibling_instruments": siblings or [],
    }


def _run(monkeypatch, df, descriptor):
    monkeypatch.setattr(
        loader_mod.DataLoader, "load", staticmethod(lambda *a, **k: df.copy())
    )
    with tempfile.TemporaryDirectory() as tmp:
        pipeline = UniversalValidationPipeline(
            ledger_db_path=os.path.join(tmp, "ledger.db")
        )
        from pathlib import Path
        pipeline.output_root = Path(tmp) / "strategies"
        return pipeline.validate_strategy(descriptor)


PASS_LABELS = {"QUALIFIED", "FORWARD_TEST_PENDING", "UNDERPOWERED", "INCONCLUSIVE"}
FAIL_LABELS = {"REJECTED", "RETIRED", "INVALID"}


def test_split_verdict_sprint_rejected_harvest_passes(monkeypatch):
    df = _synth(0.10, 0.05)
    sprint = _run(monkeypatch, df, _descriptor(0.533, "SPLIT_SPRINT"))
    harvest = _run(monkeypatch, df, _descriptor(2.75, "SPLIT_HARVEST"))
    assert sprint["final_label"] in FAIL_LABELS
    assert harvest["final_label"] in PASS_LABELS
    assert harvest["metrics"]["dsr"] >= 0.95
    assert harvest["metrics"]["plateau"]["passed"] is True


def test_both_tracks_pass_lab_gates(monkeypatch):
    df = _synth(0.10, 0.10)
    sprint = _run(monkeypatch, df, _descriptor(0.533, "BOTH_SPRINT"))
    harvest = _run(monkeypatch, df, _descriptor(2.75, "BOTH_HARVEST"))
    assert sprint["final_label"] in PASS_LABELS
    assert harvest["final_label"] in PASS_LABELS


def test_both_tracks_rejected_without_edge(monkeypatch):
    df = _synth(0.0, 0.05)
    sprint = _run(monkeypatch, df, _descriptor(0.533, "NONE_SPRINT"))
    harvest = _run(monkeypatch, df, _descriptor(2.75, "NONE_HARVEST"))
    assert sprint["final_label"] in FAIL_LABELS
    assert harvest["final_label"] in FAIL_LABELS


def test_midband_geometry_accepted(monkeypatch):
    # §41: 1.5R sits between Sprint and Harvest bands — no band rejection.
    df = _synth(0.10, 0.10)
    res = _run(monkeypatch, df, _descriptor(1.5, "MIDBAND"))
    assert res["final_label"] in PASS_LABELS | FAIL_LABELS
    assert not any("BAND" in c for c in (res.get("reason_codes") or []))


def test_direction_split_short_fails_on_long_edge(monkeypatch):
    df = _synth(0.10, 0.10)
    short = _run(monkeypatch, df, _descriptor(2.75, "SHORT", direction="SHORT"))
    assert short["final_label"] in FAIL_LABELS


def test_limit_order_type_jobspec_and_fill_model():
    spec = JobSpec(
        strategy_id="X", family_id="F", symbol="EURUSD", timeframe="M30",
        target_rr=0.533, direction_mode="long", order_type="limit",
        limit_tif_bars=3,
    )
    assert spec.order_type == "limit"
    # TIF outside Mateo 2-3 is accepted as a testable parameter and
    # flagged D-14b (owner ruling 2026-11-29), not rejected.
    dev = JobSpec(strategy_id="X", family_id="F", symbol="EURUSD",
                  timeframe="M30", order_type="limit", limit_tif_bars=5)
    assert dev.mateo_tif_deviation is True
    with pytest.raises(ValueError):
        JobSpec(strategy_id="X", family_id="F", symbol="EURUSD",
                timeframe="M30", order_type="limit", limit_tif_bars=0)
    # Non-fill reporting: limit never touched within TIF -> explicit no-fill.
    highs = np.array([100.1, 100.2, 100.15])
    lows = np.array([99.9, 99.95, 99.92])
    res = evaluate_limit_fill(highs, lows, 99.0, direction=1, tif_bars=3)
    assert res["filled"] is False


def test_sibling_instruments_count_toward_k(monkeypatch):
    df = _synth(0.10, 0.10)
    base = _run(monkeypatch, df, _descriptor(2.75, "SIB_BASE"))
    with_sib = _run(
        monkeypatch, df,
        _descriptor(2.75, "SIB_WITH", siblings=["GBPUSD", "AUDUSD"]),
    )
    k_base = base["metrics"].get("family_k") or 0
    k_sib = with_sib["metrics"].get("family_k") or 0
    assert k_sib >= k_base  # sibling evaluations never reduce honest K
    spec = JobSpec(
        strategy_id="X", family_id="F", symbol="EURUSD", timeframe="M30",
        target_rr=2.75, direction_mode="both",
        sibling_instruments=["GBPUSD", "AUDUSD"],
    )
    assert spec.variant_count() >= 3  # base + 2 siblings (x directions)
