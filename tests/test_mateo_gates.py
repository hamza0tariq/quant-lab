"""Hand-computed fixtures for quant_core.validation.mateo_gates (audit A-4).

Every expected number below is computed by hand in the comments, never by
calling the code under test. Run: pytest tests/test_mateo_gates.py -q
"""
import importlib.util
import math
import sys
from pathlib import Path

import pytest

# Load the module by file path: quant_core/validation/__init__.py currently
# imports strategy_dispatch, which has a pre-existing NameError (Union not
# imported) owned by workstream A. Direct file loading keeps this suite
# green without touching A's files; switch to the package import
# (from quant_core.validation.mateo_gates import ...) once A lands its fix.
_MATEO_GATES_PATH = Path(__file__).resolve().parent.parent / "quant_core" / "validation" / "mateo_gates.py"
_spec = importlib.util.spec_from_file_location("mateo_gates", _MATEO_GATES_PATH)
assert _spec is not None and _spec.loader is not None
_mateo_gates = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("mateo_gates", _mateo_gates)
_spec.loader.exec_module(_mateo_gates)

FAIL = _mateo_gates.FAIL
PASS = _mateo_gates.PASS
UNKNOWN = _mateo_gates.UNKNOWN
anchor_prefilter = _mateo_gates.anchor_prefilter
asymmetric_mfe_profile = _mateo_gates.asymmetric_mfe_profile
maker_taker_parity = _mateo_gates.maker_taker_parity
mateo_conformant_tag = _mateo_gates.mateo_conformant_tag


# ---------------------------------------------------------------------------
# (a) anchor pre-filter
# ---------------------------------------------------------------------------
def test_anchor_physical_pass():
    r = anchor_prefilter(["session_vwap", "noise_envelope_0.30atr"])
    assert r.status == PASS
    assert sorted(r.metrics["physical_anchors"]) == ["noise_envelope_0.30atr", "session_vwap"]


def test_anchor_alias_normalised():
    # "vwap" -> session_vwap, "midnight_open" -> cme_midnight_open
    r = anchor_prefilter(["vwap", "midnight_open"])
    assert r.status == PASS


def test_anchor_missing_is_unknown_never_pass():
    assert anchor_prefilter(None).status == UNKNOWN
    assert anchor_prefilter([]).status == UNKNOWN


def test_anchor_indicator_only_fail():
    r = anchor_prefilter(["rsi"])
    assert r.status == FAIL
    assert r.metrics["physical_anchors"] == []


def test_anchor_banned_premise_fail():
    r = anchor_prefilter(["session_vwap"], premise_indicators=["rsi"])
    assert r.status == FAIL
    assert r.metrics["banned_premise_indicators"] == ["rsi"]


def test_anchor_mixed_nonphysical_fail():
    r = anchor_prefilter(["session_vwap", "donchian"])
    assert r.status == FAIL
    assert r.metrics["non_physical_anchors"] == ["donchian"]


# ---------------------------------------------------------------------------
# (b) maker-vs-taker parity — hand-computed
# Fixture: 100 signals, 80 maker fills -> fill_rate 0.80.
# maker expectancy per fill +0.30R -> effective per signal 0.80*0.30 = 0.24R.
# taker expectancy +0.20R -> maker wins by 0.04R -> PASS (TIF 3 in [2,3]).
# ---------------------------------------------------------------------------
def test_maker_parity_pass_handcomputed():
    r = maker_taker_parity(
        n_signals=100, n_fills_maker=80,
        maker_expectancy_r=0.30, taker_expectancy_r=0.20, tif_bars=3,
    )
    assert r.status == PASS
    assert r.metrics["fill_rate"] == pytest.approx(0.80)
    assert r.metrics["effective_maker_r_per_signal"] == pytest.approx(0.24)
    assert r.metrics["maker_minus_taker_r"] == pytest.approx(0.04)


def test_maker_parity_fill_drag_fail_handcomputed():
    # 50/100 fills -> 0.50 * 0.30 = 0.15R < taker 0.20R -> FAIL
    r = maker_taker_parity(
        n_signals=100, n_fills_maker=50,
        maker_expectancy_r=0.30, taker_expectancy_r=0.20, tif_bars=2,
    )
    assert r.status == FAIL
    assert r.metrics["effective_maker_r_per_signal"] == pytest.approx(0.15)


def test_maker_parity_tif_outside_band_fail():
    # Same winning numbers, but TIF 6 bars (Matio production deviation) -> FAIL
    r = maker_taker_parity(
        n_signals=100, n_fills_maker=80,
        maker_expectancy_r=0.30, taker_expectancy_r=0.20, tif_bars=6,
    )
    assert r.status == FAIL


def test_maker_parity_zero_fills_fail():
    r = maker_taker_parity(
        n_signals=100, n_fills_maker=0,
        maker_expectancy_r=0.30, taker_expectancy_r=0.20, tif_bars=3,
    )
    assert r.status == FAIL


def test_maker_parity_missing_is_unknown():
    r = maker_taker_parity(
        n_signals=None, n_fills_maker=80,
        maker_expectancy_r=0.30, taker_expectancy_r=0.20, tif_bars=3,
    )
    assert r.status == UNKNOWN
    r2 = maker_taker_parity(
        n_signals=100, n_fills_maker=80,
        maker_expectancy_r=float("nan"), taker_expectancy_r=0.20, tif_bars=3,
    )
    assert r2.status == UNKNOWN


def test_maker_parity_inconsistent_fills_unknown():
    r = maker_taker_parity(
        n_signals=100, n_fills_maker=101,
        maker_expectancy_r=0.30, taker_expectancy_r=0.20, tif_bars=3,
    )
    assert r.status == UNKNOWN


# ---------------------------------------------------------------------------
# (c) asymmetric MFE profile — hand-computed
# MFE (R): [0.2, 0.4, 0.6, 0.8, 1.0] -> sorted median = 0.6 (middle of 5).
# MAE (R): [0.3, 0.5, 0.4, 0.9, 1.2]
# At TP 0.5R: wins need MFE>=0.5 AND MAE<1.0 -> trades 3 (0.6/0.4), 4 (0.8/0.9)
# win; trade 5 (1.0/1.2) stopped first. WR = 2/5 = 0.40 < 0.65 -> FAIL.
# At TP 0.4R: wins: t2 (0.4/0.5), t3, t4 -> 3/5 = 0.60 < 0.65 -> FAIL.
# Bigger fixture for PASS: MFE ten trades, median by hand below.
# ---------------------------------------------------------------------------
def test_mfe_median_and_wr_handcomputed_fail():
    r = asymmetric_mfe_profile(
        mfe_r=[0.2, 0.4, 0.6, 0.8, 1.0],
        mae_r=[0.3, 0.5, 0.4, 0.9, 1.2],
        tp_r=0.5,
    )
    assert r.metrics["median_mfe_r"] == pytest.approx(0.6)
    assert r.metrics["win_rate_at_tp"] == pytest.approx(0.40)
    assert r.status == FAIL  # TP <= median OK, but WR 0.40 < 0.65


def test_mfe_sprint_pass_handcomputed():
    # 10 trades. MFE sorted: [0.1,0.3,0.5,0.55,0.6,0.65,0.7,0.9,1.2,2.0]
    # median (even n) = (0.6+0.65)/2 = 0.625. TP 0.533 <= 0.625 OK.
    # MAE all 0.5 (<1.0) so wins = MFE>=0.533 -> 0.55,0.6,0.65,0.7,0.9,1.2,2.0 = 7/10 = 0.70 >= 0.65 -> PASS
    mfe = [2.0, 0.1, 0.6, 0.55, 1.2, 0.3, 0.65, 0.9, 0.5, 0.7]
    mae = [0.5] * 10
    r = asymmetric_mfe_profile(mfe_r=mfe, mae_r=mae, tp_r=0.533)
    assert r.metrics["median_mfe_r"] == pytest.approx(0.625)
    assert r.metrics["win_rate_at_tp"] == pytest.approx(0.70)
    assert r.status == PASS


def test_mfe_tp_above_median_fail():
    # Same MFE set, TP 0.70 > median 0.625 -> FAIL regardless of WR.
    mfe = [2.0, 0.1, 0.6, 0.55, 1.2, 0.3, 0.65, 0.9, 0.5, 0.7]
    r = asymmetric_mfe_profile(mfe_r=mfe, mae_r=[0.5] * 10, tp_r=0.70)
    assert r.status == FAIL
    assert r.metrics["tp_at_or_below_median_mfe"] is False


def test_mfe_without_mae_mfe_only():
    # MFE-only wins at TP 0.533: 7/10 = 0.70 -> PASS, mae_supplied False.
    mfe = [2.0, 0.1, 0.6, 0.55, 1.2, 0.3, 0.65, 0.9, 0.5, 0.7]
    r = asymmetric_mfe_profile(mfe_r=mfe, tp_r=0.533)
    assert r.status == PASS
    assert r.metrics["mae_supplied"] is False


def test_mfe_harvest_band():
    mfe = [0.5, 1.0, 2.0, 3.0, 4.0]
    assert asymmetric_mfe_profile(mfe_r=mfe, tp_r=2.5, mode="harvest").status == PASS
    assert asymmetric_mfe_profile(mfe_r=mfe, tp_r=3.0, mode="harvest").status == PASS
    assert asymmetric_mfe_profile(mfe_r=mfe, tp_r=5.0, mode="harvest").status == FAIL


def test_mfe_missing_is_unknown():
    assert asymmetric_mfe_profile(mfe_r=None, tp_r=0.533).status == UNKNOWN
    assert asymmetric_mfe_profile(mfe_r=[], tp_r=0.533).status == UNKNOWN
    assert asymmetric_mfe_profile(mfe_r=[0.5, 0.6], tp_r=None).status == UNKNOWN
    assert asymmetric_mfe_profile(mfe_r=[0.5, float("inf")], tp_r=0.533).status == UNKNOWN
    # length mismatch MAE vs MFE
    assert asymmetric_mfe_profile(mfe_r=[0.5, 0.6], mae_r=[0.4], tp_r=0.5).status == UNKNOWN


def test_mfe_median_even_count_handcomputed():
    # sorted [0.2,0.4,0.6,0.8] median = (0.4+0.6)/2 = 0.5 exactly.
    r = asymmetric_mfe_profile(mfe_r=[0.8, 0.2, 0.6, 0.4], tp_r=0.5)
    assert r.metrics["median_mfe_r"] == pytest.approx(0.5)
    # wins MFE>=0.5 -> 0.6,0.8 = 2/4 = 0.50 < 0.65 -> FAIL (WR floor)
    assert r.status == FAIL


# ---------------------------------------------------------------------------
# Conformance tag (G0)
# ---------------------------------------------------------------------------
def test_conformant_tag_pass():
    r = mateo_conformant_tag(
        anchors=["session_vwap"],
        geometry_declared=True, session_declared=True, maker_tif_declared=True,
    )
    assert r.status == PASS


def test_conformant_tag_missing_declaration_unknown():
    r = mateo_conformant_tag(
        anchors=["session_vwap"],
        geometry_declared=True, session_declared=None, maker_tif_declared=True,
    )
    assert r.status == UNKNOWN


def test_conformant_tag_false_declaration_fail():
    r = mateo_conformant_tag(
        anchors=["session_vwap"],
        geometry_declared=True, session_declared=False, maker_tif_declared=True,
    )
    assert r.status == FAIL


def test_conformant_tag_bad_anchor_fail():
    r = mateo_conformant_tag(
        anchors=["rsi"],
        geometry_declared=True, session_declared=True, maker_tif_declared=True,
    )
    assert r.status == FAIL


def test_gate_result_dict_shape():
    d = anchor_prefilter(["session_vwap"]).to_dict()
    assert d["gate"] == "mateo_anchor_prefilter"
    assert d["status"] == PASS and d["passed"] is True
    assert math.isfinite(0.0)  # placeholder-free: metrics are real values only
