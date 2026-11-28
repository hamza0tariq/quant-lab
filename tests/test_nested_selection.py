"""F-8: nested per-fold selection, purge/embargo, honest K registration."""
import os
import sys
import tempfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.data.embargo import PurgeEmbargo, purge_bars
from quant_core.ledger.ledger_db import QuantLedgerDB
from quant_core.validation.expanding_wfo import ExpandingWFOEngine


def test_purge_is_max_lookback_holding_and_embargo_applied():
    assert purge_bars(50, 48) == 50
    assert purge_bars(20, 96) == 96
    train = pd.DataFrame({"x": range(200), "_eval_active": [True] * 200})
    test = pd.DataFrame({"x": range(100), "_eval_active": [True] * 100})
    tr, te = PurgeEmbargo.apply_purge_mask(train, test, lookback_bars=30, holding_bars=40)
    # purge = max(30, 40) = 40 train tail bars deactivated
    assert int(tr["_eval_active"].sum()) == 160
    assert not tr["_eval_active"].iloc[-1]
    # embargo = holding = 40 test head bars deactivated
    assert int(te["_eval_active"].sum()) == 60
    assert not te["_eval_active"].iloc[0]
    # inputs not mutated
    assert int(train["_eval_active"].sum()) == 200


def _synthetic_df():
    dates = pd.date_range("2022-01-01", "2025-12-31", freq="D")
    return pd.DataFrame({
        "time": dates,
        "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5,
        "volume": 100.0,
    })


def _monthly_eval(df, params):
    """One trade per active month; R depends on the config's good years."""
    good = set(params.get("good_years", []))
    active = df[df["_eval_active"]] if "_eval_active" in df.columns else df
    if active.empty:
        return []
    months = active["time"].dt.to_period("M")
    out = []
    for period in sorted(months.unique()):
        out.append(1.0 if period.year in good else -0.2)
    return out


def test_nested_selection_picks_different_params_per_fold():
    df = _synthetic_df()
    engine = ExpandingWFOEngine(symbol="TEST", timeframe="D1", df=df)
    grid = [
        {"good_years": [2022], "tag": "early"},
        {"good_years": [2023, 2024, 2025], "tag": "late"},
    ]
    with tempfile.TemporaryDirectory() as tmp:
        ledger = QuantLedgerDB(os.path.join(tmp, "ledger.db"))
        res = engine.run_wfo(
            _monthly_eval, grid,
            ledger=ledger, family_id="FAM_NESTED", descriptor_hash="hash_nested",
        )
        folds = res["fold_breakdown"]
        assert len(folds) == 3
        # Fold 1 train = 2022 only -> "early" wins inside the fold.
        assert folds[0]["best_params"]["tag"] == "early"
        # Fold 3 train = 2022-2024 -> "late" wins. Selection is per-fold,
        # not one fixed parameter set (the old pipeline bug).
        assert folds[2]["best_params"]["tag"] == "late"
        # OOS uses the train-selected params: fold1 test 2023 with "early" loses.
        assert folds[0]["oos_mean_R"] < 0
        # Fold3 test 2025 with "late" wins.
        assert folds[2]["oos_mean_R"] > 0
        # Honest K: every grid evaluation registered (3 folds x 2 configs).
        assert ledger.get_family_k("FAM_NESTED") == 6
        assert len(ledger.get_family_trial_sharpes("FAM_NESTED")) == 6
        # Canonical WFE present (pooled OOS mean R / pooled IS mean R)
        assert res["wfe"] == res["walk_forward_efficiency"]
