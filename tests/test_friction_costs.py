"""F-12: per-bar spread P75, single commission, swap x3 Wed, gap fills, latency."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.friction.costs import (
    commission_price,
    cost_per_trade_r,
    per_bar_spread_p75,
    stop_fill_price,
    swap_cost_price,
)
from quant_core.friction.spread_model import SpreadDistributionModel
from quant_core.validation.job_spec import evaluate_limit_fill


def test_per_bar_spread_p75():
    df = pd.DataFrame({"spread": [1.0] * 75 + [3.0] * 25})
    assert per_bar_spread_p75(df) == pytest.approx(1.5)  # linear-interp 75th pct
    df2 = pd.DataFrame({"spread": list(range(1, 101))})
    assert per_bar_spread_p75(df2) == pytest.approx(75.25)
    # Session mask restricts to entry-session bars
    mask = pd.Series([True] * 50 + [False] * 50)
    assert per_bar_spread_p75(df2, session_mask=mask) == pytest.approx(37.75)


def test_per_bar_spread_unknown_without_column():
    assert per_bar_spread_p75(pd.DataFrame({"close": [1.0]})) is None
    val, source = SpreadDistributionModel.spread_from_bars(
        pd.DataFrame({"close": [1.0]}), "EURUSD"
    )
    assert source == "static_table_fallback"
    # MT5 spread column is in broker POINTS: 20 points on EURUSD
    # (point_size 0.00001) = 0.0002 price units.
    val2, source2 = SpreadDistributionModel.spread_from_bars(
        pd.DataFrame({"spread": [20.0] * 10}), "EURUSD"
    )
    assert source2 == "per_bar_spread_column"
    assert val2 == pytest.approx(0.0002)


def test_single_commission_schedule():
    assert commission_price("NAS100", 20000.0) == 0.0
    assert commission_price("XAUUSD", 2400.0) == 0.02
    assert commission_price("EURUSD", 1.1) == 0.00004
    assert commission_price("BTCUSD", 100000.0) == pytest.approx(40.0)
    # spread_model delegates to the same schedule
    assert SpreadDistributionModel.get_commission_price("EURUSD", 1.1) == commission_price("EURUSD", 1.1)
    # firm profile override
    assert commission_price("EURUSD", 1.1, {"commission_price": 0.0001}) == 0.0001


def test_swap_wednesday_triple():
    table = {"EURUSD": {"long": -0.0001, "short": 0.00005}}
    # Mon 2024-01-01 -> Thu 2024-01-04: nights Mon, Tue, Wed(x3)
    cost = swap_cost_price("EURUSD", 1, "2024-01-01", "2024-01-04", table)
    assert cost == pytest.approx(0.0001 * (1 + 1 + 3))
    # Same-day trade: no nights, no swap
    assert swap_cost_price("EURUSD", 1, "2024-01-01", "2024-01-01", table) == 0.0
    # Short side receives positive swap -> negative cost (credit)
    assert swap_cost_price("EURUSD", -1, "2024-01-01", "2024-01-02", table) == pytest.approx(-0.00005)
    # Missing rate is UNKNOWN, never invented
    with pytest.raises(ValueError):
        swap_cost_price("GBPUSD", 1, "2024-01-01", "2024-01-03", table)


def test_gap_through_stop_fill():
    # Long stop at 99, bar opens at 95 (gapped through): fill at 95, not 99
    assert stop_fill_price(95.0, 99.0, direction=1) == 95.0
    # Long stop at 99, bar opens at 100 (no gap): fill at stop 99
    assert stop_fill_price(100.0, 99.0, direction=1) == 99.0
    # Short stop at 101, bar opens at 105: fill at 105
    assert stop_fill_price(105.0, 101.0, direction=-1) == 105.0
    assert stop_fill_price(100.0, 101.0, direction=-1) == 101.0


def test_cost_per_trade_r_no_clamp_and_latency_wired():
    cheap = cost_per_trade_r("EURUSD", 1.1, risk_distance_price=0.01, spread_price=0.0002, latency_ms=250)
    assert cheap["latency_slippage_price"] > 0  # latency engine wired in
    assert cheap["cost_r"] == pytest.approx(
        (0.0002 + 0.00004 + cheap["latency_slippage_price"]) / 0.01
    )
    # Extreme friction is reported, not clamped to 0.15R
    extreme = cost_per_trade_r("EURUSD", 1.1, risk_distance_price=0.0005, spread_price=0.001, latency_ms=250)
    assert extreme["cost_r"] > 0.15


def test_limit_fill_tif_and_nonfill_reporting():
    highs = [101.0, 100.5, 100.2, 99.0]
    lows = [100.0, 99.8, 99.5, 98.0]
    # Long limit at 99.6: fills on bar 2 (low 99.5) within TIF=3
    res = evaluate_limit_fill(highs, lows, 99.6, direction=1, tif_bars=3)
    assert res["filled"] is True and res["fill_bar"] == 2
    # TIF=2: expires before the fill bar -> explicit non-fill
    res2 = evaluate_limit_fill(highs, lows, 99.6, direction=1, tif_bars=2)
    assert res2["filled"] is False and res2["fill_price"] is None
    # Short limit at 100.4 fills on bar 0 (high 101.0 trades through it)
    res3 = evaluate_limit_fill(highs, lows, 100.4, direction=-1, tif_bars=3)
    assert res3["filled"] is True and res3["fill_bar"] == 0
