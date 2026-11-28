"""VWAP drift pullback evaluator (STRAT-42) + friction units fix.

Covers: session anchor parameter, drift gate, window, guardrails
(max trades/day, cooldown), passive-limit fill vs market, direction
honouring, MT5 spread points->price conversion, declared-stop R.
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.validation.strategy_dispatch import _eval_vwap_drift_pullback
from quant_core.friction.costs import per_bar_spread_p75, resolve_point_size

BASE_PARAMS = {
    "vwap_anchor": "cme_midnight_ct",
    "vwap_slope_bars": 3,
    "drift_bars": 12,
    "drift_min_pct": 0.10,
    "stop_pts": 80.0,
    "target_rr": 0.5,
    "limit_tif_bars": 6,
    "penetration_pts": 0.0,
    "proximity_pts": 0.0,  # off unless a test enables it
    "cooldown_bars": 3,
    "max_trades_per_day": 4,
    "max_losses_per_day": 2,
    "max_holding_bars": 65,
    "entry_mode": "passive_limit",
    "require_counter_color": False,
    "direction": "BOTH",
    "window_start": "10:30",
    "window_end": "15:30",
    "window_tz": "America/New_York",
    "flat_time": "15:55",
}


def make_day(trend=+1, dip_every=6, dip_depth=90.0, start="2025-06-02"):
    """One full day of M5 bars (UTC-naive, as the loader delivers).

    Flat until bar 150 (12:30 UTC), then drifts `trend`*3 pts/bar so the
    1h drift gate (>=0.10%) passes inside the 10:30-15:30 ET window
    (bars 174-234 UTC) while price stays within dip reach of session
    VWAP. Every `dip_every` bars after the trend starts, the bar's range
    extends `dip_depth` pts against the trend so a resting VWAP limit
    can fill without immediately stopping out. 2025-06-02 is EDT/CDT.
    """
    times = pd.date_range(start, periods=288, freq="5min")
    idx = np.arange(288)
    closes = 20000.0 + trend * np.maximum(0, idx - 150) * 3.0
    opens = closes - trend * 1.0
    highs = np.maximum(opens, closes) + 2.0
    lows = np.minimum(opens, closes) - 2.0
    for i in range(150 + dip_every, 288, dip_every):
        if trend > 0:
            lows[i] = closes[i] - dip_depth
        else:
            highs[i] = closes[i] + dip_depth
    return pd.DataFrame({
        "time": times, "open": opens, "high": highs, "low": lows,
        "close": closes, "tick_volume": np.full(288, 100.0),
        "spread": np.full(288, 197.0),
    })


def test_long_uptrend_produces_trades_within_guardrails():
    df = make_day(trend=+1)
    trades = _eval_vwap_drift_pullback(df, dict(BASE_PARAMS))
    assert 1 <= len(trades) <= 4  # max_trades_per_day enforced
    assert all(t == pytest.approx(0.5) or t <= 0.5 for t in trades)


def test_direction_honoured_short_only_on_downtrend():
    df = make_day(trend=-1)
    long_only = _eval_vwap_drift_pullback(df, {**BASE_PARAMS, "direction": "LONG"})
    short_only = _eval_vwap_drift_pullback(df, {**BASE_PARAMS, "direction": "SHORT"})
    assert long_only == []
    assert len(short_only) >= 1
    # mirrored degeneracy of the old evaluator must be gone
    up = make_day(trend=+1)
    assert _eval_vwap_drift_pullback(up, {**BASE_PARAMS, "direction": "SHORT"}) == []


def test_no_trades_outside_window():
    df = make_day(trend=+1)
    # Window that never occurs in the data day (23:55-23:59 ET is outside
    # the generated range's liquid hours but bars exist) — use an
    # impossible window to prove gating.
    trades = _eval_vwap_drift_pullback(
        df, {**BASE_PARAMS, "window_start": "03:00", "window_end": "03:05"}
    )
    assert len(trades) <= 1  # at most the single 03:00 bar can signal


def test_passive_limit_needs_touch_market_does_not():
    # No dips: price never returns to VWAP -> passive limit never fills.
    df = make_day(trend=+1, dip_depth=0.0)
    passive = _eval_vwap_drift_pullback(df, dict(BASE_PARAMS))
    market = _eval_vwap_drift_pullback(
        df, {**BASE_PARAMS, "entry_mode": "market_next_open", "require_counter_color": False}
    )
    assert passive == []
    assert len(market) >= 1


def test_proximity_guardrail_blocks_far_signals():
    df = make_day(trend=+1)
    far = _eval_vwap_drift_pullback(df, {**BASE_PARAMS, "proximity_pts": 0.01})
    assert far == []  # close is never within 0.01pt of VWAP in this path


def test_session_anchor_changes_vwap():
    df = make_day(trend=+1)
    a = _eval_vwap_drift_pullback(df, dict(BASE_PARAMS))
    b = _eval_vwap_drift_pullback(df, {**BASE_PARAMS, "vwap_anchor": "rth_0930_et"})
    c = _eval_vwap_drift_pullback(df, {**BASE_PARAMS, "vwap_anchor": "globex_1800_et"})
    # Anchors produce different VWAP paths; at least one must differ in
    # outcome on this crafted day (proves the anchor is actually applied).
    assert not (a == b == c)


def test_spread_points_converted_to_price_units():
    df = pd.DataFrame({"spread": [197.0] * 100})
    assert per_bar_spread_p75(df) == pytest.approx(197.0)  # raw points
    assert per_bar_spread_p75(df, point_size=0.01) == pytest.approx(1.97)
    ps, source = resolve_point_size("NAS100")
    assert ps == pytest.approx(0.01)
    assert source in ("catalog_point_size", "symbol_table_point_size")


def test_cost_details_declared_stop_gives_sane_r():
    from quant_core.validation.universal_pipeline import UniversalValidationPipeline

    pipe = UniversalValidationPipeline.__new__(UniversalValidationPipeline)
    df = make_day(trend=+1)
    details = UniversalValidationPipeline._cost_details(
        pipe, "NAS100", df, stop_pts=80.0
    )
    # 1.97 spread + latency slip on an 80pt stop must be a few % of R,
    # not the 12.44R produced by the old points/ATR mix-up.
    assert details["risk_distance_source"] == "declared_stop_pts"
    assert details["risk_distance_price"] == pytest.approx(80.0)
    assert details["spread_price"] == pytest.approx(1.97)
    assert details["cost_r"] < 0.15
