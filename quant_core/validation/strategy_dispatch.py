"""
quant_core.validation.strategy_dispatch
Dynamic Strategy Evaluator Dispatcher for Walk-Forward Optimization & Plateau Analysis.
Protocol v4.0 Certified.

Directives:
- Returns exact trade R-multiples based on the candidate's actual mathematical archetype.
- Supports warm-up lookback bars via '_eval_active' column mask.
- Eliminates hardcoded dummy placeholder evaluation functions.
"""

from typing import Dict, Any, List, Callable, Union
import numpy as np
import pandas as pd


def get_strategy_eval_func(strategy_id: str, archetype: str = "auto") -> Callable[[pd.DataFrame, Dict[str, Any]], List[float]]:
    """
    Returns an evaluation function: eval_func(df, params) -> List[float] of R-returns.
    """
    strat_lower = strategy_id.lower()
    arch_lower = archetype.lower()

    if "vwap" in strat_lower and "drift" in strat_lower or arch_lower == "vwap_pullback_drift":
        return _eval_vwap_drift_pullback
    if "dominant" in strat_lower or "multi_inside" in strat_lower:
        from .strategy_spec import _eval_multi_inside_bar_breakout
        return _eval_multi_inside_bar_breakout
    elif "chianti" in strat_lower or "trisection" in strat_lower:
        return _eval_chianti_overnight_trisection
    elif "silfrain" in strat_lower or "bollinger_bottom" in strat_lower or "measured_wave" in strat_lower:
        return _eval_silfrain_bollinger_reversal
    elif "wavy" in strat_lower or "afzal" in strat_lower:
        return _eval_afzal_wavy_base
    elif "connors" in strat_lower or "rsi" in strat_lower or "mr" in strat_lower or arch_lower == "mean_reversion":
        return _eval_connors_mean_reversion
    elif "orb" in strat_lower or "opening" in strat_lower or "expansion" in strat_lower or arch_lower == "opening_range":
        return _eval_opening_range_breakout
    elif "donchian" in strat_lower or "channel" in strat_lower or "turtle" in strat_lower:
        return _eval_donchian_trend
    elif "turn_of_month" in strat_lower or "tom" in strat_lower or arch_lower in ["calendar_flow", "turn_of_month"]:
        return _eval_turn_of_month
    elif "drift" in strat_lower or "overnight" in strat_lower or "midweek" in strat_lower or "gold" in strat_lower or "rush" in strat_lower or "monday" in strat_lower or "calendar" in strat_lower or arch_lower == "calendar_anomaly":
        return _eval_calendar_anomaly
    elif "nr4" in strat_lower or "compression" in strat_lower or "inside" in strat_lower or arch_lower == "compression_breakout":
        return _eval_nr4_compression
    elif "supertrend" in strat_lower or "kichek" in strat_lower or "pullback" in strat_lower or arch_lower == "trend_pullback":
        return _eval_supertrend_pullback
    elif "sweep" in strat_lower or "asian" in strat_lower or "pdh" in strat_lower or "pwh" in strat_lower or "fvg" in strat_lower or arch_lower == "session_anomaly":
        return _eval_asian_sweep
    else:
        # Default based on structural breakout
        return _eval_opening_range_breakout


def _eval_afzal_wavy_base(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates Afzal Lokhandwala Wavy Base Volatility Contraction on given slice."""
    if len(df) < 50:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    use_session = params.get("use_session_filter", True)
    session_window = params.get("session_window_utc", [5, 18])

    use_macro_trend = params.get("use_macro_trend", True)
    macro_period = params.get("macro_trend_period", 200)

    # Resample daily SMA 200
    d1_sma = pd.Series(c, index=df["time"]).resample("1D").last().dropna()
    d1_sma_200 = d1_sma.rolling(macro_period, min_periods=20).mean()
    daily_dates = df["time"].dt.floor("1D")
    h1_d1_sma = daily_dates.map(d1_sma_200).ffill().values

    w1_len = params.get("wave1_len", 12)
    w2_len = params.get("wave2_len", 6)
    contraction_ratio = params.get("contraction_ratio", 0.50)
    rr = params.get("risk_reward_ratio", 2.50)
    max_hold = params.get("max_holding_bars", 24)
    direction = params.get("direction", "BOTH")
    return_records = params.get("return_trade_records", False)

    trades_R = []
    trade_records = []
    in_pos = False
    pos_dir = 0
    pos_entry = 0.0
    pos_sl = 0.0
    pos_tp = 0.0
    pos_risk = 0.0
    hold_bars = 0
    entry_idx = 0

    hours = df["time"].dt.hour.values
    min_idx = max(20, w1_len + w2_len + 1)

    for i in range(min_idx, n):
        if in_pos:
            hold_bars += 1
            cur_h = h[i]
            cur_l = l[i]
            closed = False
            r_out = 0.0
            exit_p = 0.0

            if pos_dir == 1:
                if cur_l <= pos_sl:
                    exit_p = pos_sl
                    r_out = -1.0
                    closed = True
                elif cur_h >= pos_tp:
                    exit_p = pos_tp
                    r_out = rr
                    closed = True
                elif hold_bars >= max_hold:
                    exit_p = c[i]
                    r_out = (exit_p - pos_entry) / pos_risk
                    closed = True
            elif pos_dir == -1:
                if cur_h >= pos_sl:
                    exit_p = pos_sl
                    r_out = -1.0
                    closed = True
                elif cur_l <= pos_tp:
                    exit_p = pos_tp
                    r_out = rr
                    closed = True
                elif hold_bars >= max_hold:
                    exit_p = c[i]
                    r_out = (pos_entry - exit_p) / pos_risk
                    closed = True

            if closed:
                if eval_mask[entry_idx]:
                    trades_R.append(r_out)
                    if return_records:
                        trade_records.append({
                            "entry_idx": entry_idx,
                            "exit_idx": i,
                            "direction": "LONG" if pos_dir == 1 else "SHORT",
                            "entry_price": pos_entry,
                            "exit_price": exit_p,
                            "holding_bars": hold_bars,
                            "gross_r": r_out,
                            "net_r": r_out,
                            "mfe_r": max(0.0, (cur_h - pos_entry)/pos_risk if pos_dir == 1 else (pos_entry - cur_l)/pos_risk),
                            "mae_r": min(0.0, (cur_l - pos_entry)/pos_risk if pos_dir == 1 else (pos_entry - cur_h)/pos_risk)
                        })
                in_pos = False
            continue

        if use_session:
            if not (session_window[0] <= hours[i] < session_window[1]):
                continue

        sma_val = h1_d1_sma[i] if use_macro_trend else np.nan
        is_bull = True if not use_macro_trend or np.isnan(sma_val) else (c[i] > sma_val)
        is_bear = True if not use_macro_trend or np.isnan(sma_val) else (c[i] < sma_val)

        w2_h = np.max(h[i - w2_len : i])
        w2_l = np.min(l[i - w2_len : i])
        w2_rng = w2_h - w2_l

        w1_h = np.max(h[i - w1_len - w2_len : i - w2_len])
        w1_l = np.min(l[i - w1_len - w2_len : i - w2_len])
        w1_rng = w1_h - w1_l

        if w1_rng <= 0 or w2_rng <= 0:
            continue

        if w2_rng > (w1_rng * contraction_ratio):
            continue

        prev_c = c[i - 1]
        cur_c = c[i]

        if direction in ["BOTH", "LONG"] and is_bull and (w2_l >= w1_l):
            if cur_c > w2_h and prev_c <= w2_h:
                sl = w2_l
                risk = cur_c - sl
                if risk > 0:
                    in_pos = True
                    pos_dir = 1
                    pos_entry = cur_c
                    pos_sl = sl
                    pos_risk = risk
                    pos_tp = cur_c + risk * rr
                    hold_bars = 0
                    entry_idx = i
                    continue

        if direction in ["BOTH", "SHORT"] and is_bear and (w2_h <= w1_h):
            if cur_c < w2_l and prev_c >= w2_l:
                sl = w2_h
                risk = sl - cur_c
                if risk > 0:
                    in_pos = True
                    pos_dir = -1
                    pos_entry = cur_c
                    pos_sl = sl
                    pos_risk = risk
                    pos_tp = cur_c - risk * rr
                    hold_bars = 0
                    entry_idx = i
                    continue

    return trade_records if return_records else trades_R


def _eval_connors_mean_reversion(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates Larry Connors 2-Period RSI Mean-Reversion on given slice."""
    if len(df) < 20:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    use_sma200 = params.get("use_sma200", True)
    sma200_period = params.get("sma200_period", 200)
    rsi_thresh = params.get("rsi_threshold", 10.0)
    exit_sma_period = params.get("exit_sma_period", 5)
    sl_pct = params.get("sl_percent", 1.5)
    max_hold = params.get("max_holding_bars", 5)

    sma200 = pd.Series(c).rolling(sma200_period).mean().values if (use_sma200 and n >= sma200_period) else np.zeros(n)
    sma_exit = pd.Series(c).rolling(exit_sma_period).mean().values

    delta = pd.Series(c).diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=0.5, adjust=False).mean()
    avg_loss = loss.ewm(alpha=0.5, adjust=False).mean()
    rs = avg_gain / (avg_loss + 1e-9)
    rsi = (100.0 - (100.0 / (1.0 + rs))).values

    trades_r: List[float] = []
    in_pos = False
    entry_p = 0.0
    sl_p = 0.0
    entry_idx = 0

    for i in range(10, n - 1):
        if in_pos:
            bars_held = i - entry_idx
            if l[i] <= sl_p:
                trades_r.append(-1.0)
                in_pos = False
                continue
            if c[i] > sma_exit[i] or c[i] > h[i - 1]:
                r_dist = entry_p - sl_p
                trades_r.append(round(float((c[i] - entry_p) / r_dist), 4) if r_dist > 0 else 0.0)
                in_pos = False
                continue
            if bars_held >= max_hold:
                r_dist = entry_p - sl_p
                trades_r.append(round(float((c[i] - entry_p) / r_dist), 4) if r_dist > 0 else 0.0)
                in_pos = False
                continue

        if not in_pos and eval_mask[i]:
            regime_ok = (not use_sma200) or (sma200[i] == 0) or (not np.isnan(sma200[i]) and c[i] > sma200[i])
            panic_ok = (rsi[i] <= rsi_thresh) or (c[i] < c[i - 1] and c[i - 1] < c[i - 2] and rsi[i] <= 15.0)

            if regime_ok and panic_ok and i + 1 < n:
                entry_p = o[i + 1]
                sl_p = entry_p * (1.0 - sl_pct / 100.0)
                in_pos = True
                entry_idx = i + 1

    return trades_r


def _eval_calendar_anomaly(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """
    Evaluates institutional calendar & day-of-week anomalies:
    - Noel T Gold Rush: Thursday Close buy / Friday pre-weekend exit.
    - Monday Rebound: Monday dip long holding into mid-week.
    """
    if len(df) < 10:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    times = pd.to_datetime(df["time"])
    day_of_week = times.dt.dayofweek.values  # 0=Monday, 3=Thursday, 4=Friday
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    entry_day = params.get("entry_day", 3)  # Thursday default
    exit_day = params.get("exit_day", 4)   # Friday default
    sl_atr_mult = params.get("sl_atr_mult", 2.0)
    target_rr = params.get("target_rr", 2.0)

    # ATR calculation
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))))
    atr = pd.Series(tr).rolling(14).mean().values

    trades_r: List[float] = []
    in_pos = False
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0

    for i in range(15, n - 1):
        if in_pos:
            if l[i] <= sl_p:
                trades_r.append(-1.0)
                in_pos = False
                continue
            if h[i] >= tp_p:
                trades_r.append(target_rr)
                in_pos = False
                continue
            if day_of_week[i] == exit_day:
                r_dist = entry_p - sl_p
                trades_r.append(round(float((c[i] - entry_p) / r_dist), 4) if r_dist > 0 else 0.0)
                in_pos = False
                continue

        if not in_pos and eval_mask[i] and day_of_week[i] == entry_day:
            entry_p = c[i]
            r_dist = atr[i] * sl_atr_mult
            sl_p = entry_p - r_dist
            tp_p = entry_p + target_rr * r_dist
            in_pos = True

    return trades_r


def _eval_turn_of_month(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """
    Evaluates Institutional Turn-of-Month (TOM) Equity Index Anomaly:
    - Pure price/calendar baseline (0 moving average indicators).
    - Position state tracked: single active trade (flat state required).
    - Time-exit mark-to-market: (exit_price - entry_price) / sl_distance.
    """
    if len(df) < 30:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    times = pd.to_datetime(df["time"])
    days = times.dt.day.values
    hours = times.dt.hour.values
    minutes = times.dt.minute.values
    dates = times.dt.date.values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    sl_atr_mult = params.get("sl_atr_mult", 2.0)
    target_rr = params.get("risk_reward_ratio", params.get("target_rr", 2.5))
    max_holding_bars = params.get("max_holding_bars", 24)
    frequency = params.get("frequency", "window_days")

    tr = np.maximum(h - l, np.maximum(np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))))
    atr = pd.Series(tr).rolling(16).mean().values  # no bfill (F-17): warmup bars dropped by finite guard

    trades_r: List[float] = []
    in_pos = False
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0
    r_dist = 0.0
    entry_idx = 0
    last_date_traded = None
    last_month_traded = -1

    direction = str(params.get("direction", "LONG")).upper()
    is_short = direction == "SHORT"

    for i in range(20, n - 1):
        if in_pos:
            bars_held = i - entry_idx
            sl_hit = (h[i] >= sl_p) if is_short else (l[i] <= sl_p)
            tp_hit = (l[i] <= tp_p) if is_short else (h[i] >= tp_p)
            if sl_hit:
                trades_r.append(-1.0)
                in_pos = False
                continue
            if tp_hit:
                trades_r.append(target_rr)
                in_pos = False
                continue
            if bars_held >= max_holding_bars:
                move = (entry_p - c[i]) if is_short else (c[i] - entry_p)
                realized = float(move / r_dist) if r_dist > 0 else 0.0
                trades_r.append(round(realized, 4))
                in_pos = False
                continue

        if not in_pos and eval_mask[i]:
            in_tom_window = (days[i] >= 28 or days[i] <= 3)
            timing_trigger = (hours[i] == 16 and (minutes[i] == 15 or minutes[i] == 30))

            if frequency == "monthly":
                can_enter = in_tom_window and timing_trigger and (dates[i].month != last_month_traded)
            else:
                can_enter = in_tom_window and timing_trigger and (dates[i] != last_date_traded)

            if can_enter and i + 1 < n and np.isfinite(atr[i]):
                entry_p = o[i + 1]
                r_dist = max(1e-6, atr[i] * sl_atr_mult)
                if is_short:
                    sl_p = entry_p + r_dist
                    tp_p = entry_p - target_rr * r_dist
                else:
                    sl_p = entry_p - r_dist
                    tp_p = entry_p + target_rr * r_dist
                in_pos = True
                entry_idx = i + 1
                last_date_traded = dates[i]
                last_month_traded = dates[i].month

    return trades_r


def _eval_opening_range_breakout(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates Opening Range Breakout with pending stop simulation."""
    if len(df) < 20:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    times = pd.to_datetime(df["time"])
    hours = times.dt.hour.values
    minutes = times.dt.minute.values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    target_rr = params.get("target_rr", 2.5)
    max_hold = params.get("max_hold_bars", 16)

    trades_r: List[float] = []
    cur_date = None
    orb_h = 0.0
    orb_l = 999999.0
    orb_formed = False
    traded_today = False

    for i in range(1, n - max_hold):
        b_date = times.iloc[i].date()
        if b_date != cur_date:
            cur_date = b_date
            orb_h = 0.0
            orb_l = 999999.0
            orb_formed = False
            traded_today = False

        hr = hours[i]
        mn = minutes[i]

        if hr == 16 and mn >= 30:
            if h[i] > orb_h: orb_h = h[i]
            if l[i] < orb_l: orb_l = l[i]
            orb_formed = True

        elif orb_formed and not traded_today and (hr == 17 or hr == 18) and eval_mask[i]:
            orb_rng = orb_h - orb_l
            if orb_rng <= 0: continue
            r_dist = 0.5 * orb_rng

            if h[i] > orb_h:
                entry = orb_h
                sl = orb_h - r_dist
                tp = entry + target_rr * r_dist
                hit_sl = False; hit_tp = False
                for b in range(1, max_hold):
                    if i + b >= n: break
                    if l[i + b] <= sl: hit_sl = True; break
                    if h[i + b] >= tp: hit_tp = True; break
                trades_r.append(target_rr if hit_tp else -1.0)
                traded_today = True

            elif l[i] < orb_l:
                entry = orb_l
                sl = orb_l + r_dist
                tp = entry - target_rr * r_dist
                hit_sl = False; hit_tp = False
                for b in range(1, max_hold):
                    if i + b >= n: break
                    if h[i + b] >= sl: hit_sl = True; break
                    if l[i + b] <= tp: hit_tp = True; break
                trades_r.append(target_rr if hit_tp else -1.0)
                traded_today = True

    return trades_r


def _eval_nr4_compression(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates Trader X NR4 Volatility Compression Breakout."""
    if len(df) < 20: return []
    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    rng = h - l
    target_rr = params.get("target_rr", 2.0)
    trades_r: List[float] = []

    for i in range(4, n - 10):
        if not eval_mask[i]:
            continue
        is_nr4 = (rng[i] < rng[i - 1]) and (rng[i] < rng[i - 2]) and (rng[i] < rng[i - 3])
        if is_nr4:
            r_dist = rng[i]
            if r_dist <= 0: continue
            next_bar = i + 1
            if h[next_bar] > h[i]:
                entry = h[i]
                sl = l[i]
                tp = entry + target_rr * r_dist
                hit_sl = False; hit_tp = False
                for b in range(1, 8):
                    if next_bar + b >= n: break
                    if l[next_bar + b] <= sl: hit_sl = True; break
                    if h[next_bar + b] >= tp: hit_tp = True; break
                trades_r.append(target_rr if hit_tp else -1.0)

            elif l[next_bar] < l[i]:
                entry = l[i]
                sl = h[i]
                tp = entry - target_rr * r_dist
                hit_sl = False; hit_tp = False
                for b in range(1, 8):
                    if next_bar + b >= n: break
                    if h[next_bar + b] >= sl: hit_sl = True; break
                    if l[next_bar + b] <= tp: hit_tp = True; break
                trades_r.append(target_rr if hit_tp else -1.0)

    return trades_r


def _eval_supertrend_pullback(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates trend pullback to 5-day / 20-day moving average."""
    if len(df) < 50: return []
    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    trend_sma = pd.Series(c).rolling(params.get("trend_period", 50)).mean().values
    pullback_sma = pd.Series(c).rolling(params.get("pullback_period", 5)).mean().values
    target_rr = params.get("target_rr", 2.0)
    sl_pct = params.get("sl_percent", 1.0)

    trades_r: List[float] = []
    in_pos = False
    entry = 0.0
    sl = 0.0
    tp = 0.0

    for i in range(50, n - 1):
        if in_pos:
            if l[i] <= sl:
                trades_r.append(-1.0)
                in_pos = False
            elif h[i] >= tp:
                trades_r.append(target_rr)
                in_pos = False
            elif c[i] > pullback_sma[i]:
                r_dist = entry - sl
                trades_r.append(round(float((c[i] - entry) / r_dist), 4) if r_dist > 0 else 0.0)
                in_pos = False

        if not in_pos and eval_mask[i]:
            if c[i] > trend_sma[i] and l[i] <= pullback_sma[i] and c[i] > pullback_sma[i] * 0.995:
                entry = o[i + 1] if i + 1 < n else c[i]
                sl = entry * (1.0 - sl_pct / 100.0)
                tp = entry + target_rr * (entry - sl)
                in_pos = True

    return trades_r


def _eval_vwap_drift_pullback(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Matio Drift VWAP Pullback Engine (STRAT-42), implemented from source rules.

    Sources: KB INSTITUTIONAL_PROP_TITANS_KNOWLEDGEBASE.md "THE DRIFT VWAP
    PULLBACK ENGINE" (drift gate, counter-color trigger, 80/40 geometry,
    guardrails); archive dossier Stage 1/7 (passive limit at VWAP, TIF,
    cooldown/proximity production guardrails); EF Principle 1 (VWAP anchored
    to Midnight Central). Session anchor is an EXPLICIT parameter — the lab
    sources conflict (00:00 CT vs RTH 09:30 ET vs Globex 18:00 ET), so the
    anchor must be declared, never assumed silently.

    Params (defaults = sourced values):
      vwap_anchor: "cme_midnight_ct" | "rth_0930_et" | "globex_1800_et"
      vwap_slope_bars: 3 (15m on M5)   drift_bars: 12 (1h on M5)
      drift_min_pct: 0.10 (percent)    window_start/window_end: "10:30"/"15:30"
      window_tz: "America/New_York"    flat_time: "15:55"
      entry_mode: "passive_limit" | "market_next_open"
      require_counter_color: False (dossier) / True (KB trigger)
      limit_tif_bars: 6                penetration_pts: 0.0
      stop_pts: 80.0                   target_rr: 0.5
      max_trades_per_day: 4            max_losses_per_day: 2 (consecutive)
      cooldown_bars: 3 (900s on M5)    proximity_pts: 25.0 (0 = off)
      max_holding_bars: 65             direction: LONG|SHORT|BOTH
    Returns gross R multiples (friction applied by the pipeline).
    """
    if len(df) < 50:
        return []
    c = df["close"].values.astype(float)
    h = df["high"].values.astype(float)
    l = df["low"].values.astype(float)
    o = df["open"].values.astype(float)
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    vol_col = "tick_volume" if "tick_volume" in df.columns else ("volume" if "volume" in df.columns else None)
    vol = df[vol_col].values.astype(float) if vol_col else np.ones(n)
    vol = np.where(np.isfinite(vol) & (vol > 0), vol, 1.0)

    # --- time handling: loader delivers UTC-naive; assume UTC if naive ---
    t = pd.to_datetime(df["time"])
    if getattr(t.dt, "tz", None) is None:
        t = t.dt.tz_localize("UTC")
    anchor = str(params.get("vwap_anchor", "cme_midnight_ct")).lower()
    if anchor == "rth_0930_et":
        local = t.dt.tz_convert("America/New_York")
        offset = pd.Timedelta(hours=9, minutes=30)
    elif anchor == "globex_1800_et":
        local = t.dt.tz_convert("America/New_York")
        offset = pd.Timedelta(hours=18)
    else:  # cme_midnight_ct (EF Principle 1)
        local = t.dt.tz_convert("America/Chicago")
        offset = pd.Timedelta(0)
    session_key = (local - offset).dt.normalize()

    typical = (h + l + c) / 3.0
    pv = pd.Series(typical * vol)
    cum_pv = pv.groupby(session_key.to_numpy()).cumsum().values
    cum_vol = pd.Series(vol).groupby(session_key.to_numpy()).cumsum().values
    vwap = np.where(cum_vol > 0, cum_pv / np.where(cum_vol > 0, cum_vol, 1.0), np.nan)

    slope_bars = int(params.get("vwap_slope_bars", 3))
    drift_bars = int(params.get("drift_bars", 12))
    drift_min = float(params.get("drift_min_pct", 0.10)) / 100.0
    stop_pts = float(params.get("stop_pts", 80.0))
    target_rr = float(params.get("target_rr", params.get("risk_reward_ratio", 0.5)))
    tif = int(params.get("limit_tif_bars", params.get("tif_bars", 6)))
    penetration = float(params.get("penetration_pts", 0.0))
    proximity = float(params.get("proximity_pts", 25.0))
    cooldown = int(params.get("cooldown_bars", 3))
    max_trades_day = int(params.get("max_trades_per_day", 4))
    max_losses_day = int(params.get("max_losses_per_day", 2))
    max_hold = int(params.get("max_holding_bars", 65))
    entry_mode = str(params.get("entry_mode") or params.get("order_type") or "passive_limit").lower()
    if entry_mode == "limit":
        entry_mode = "passive_limit"
    if entry_mode == "market":
        entry_mode = "market_next_open"
    require_cc = bool(params.get("require_counter_color", entry_mode == "market_next_open"))
    direction = str(params.get("direction", "BOTH")).upper()
    allow_long = direction in ("LONG", "BOTH")
    allow_short = direction in ("SHORT", "BOTH")

    win_tz = str(params.get("window_tz", "America/New_York"))
    win_local = t.dt.tz_convert(win_tz)
    win_start = str(params.get("window_start", "10:30"))
    win_end = str(params.get("window_end", "15:30"))
    flat_raw = str(params.get("flat_time", "15:55")).split()[0]
    def _mins(s):
        hh, mm = s.split(":")[:2]
        return int(hh) * 60 + int(mm)
    ws, we, ft = _mins(win_start), _mins(win_end), _mins(flat_raw)
    mins = (win_local.dt.hour * 60 + win_local.dt.minute).values
    day_key = win_local.dt.normalize().to_numpy()

    trades_r: List[float] = []
    trades_today = 0
    consec_losses_today = 0
    cur_day = None
    next_signal_idx = 0
    i = max(slope_bars, drift_bars)
    while i < n - 1:
        if day_key[i] != cur_day:
            cur_day = day_key[i]
            trades_today = 0
            consec_losses_today = 0
        if i < next_signal_idx or not eval_mask[i]:
            i += 1
            continue
        if not (ws <= mins[i] <= we) or trades_today >= max_trades_day or consec_losses_today >= max_losses_day:
            i += 1
            continue
        if not np.isfinite(vwap[i]) or session_key.to_numpy()[i] != session_key.to_numpy()[i - slope_bars]:
            i += 1
            continue
        slope = vwap[i] - vwap[i - slope_bars]
        drift = c[i] / c[i - drift_bars] - 1.0 if c[i - drift_bars] > 0 else 0.0

        sig = 0
        if allow_long and c[i] > vwap[i] and slope > 0 and drift >= drift_min:
            sig = 1
        elif allow_short and c[i] < vwap[i] and slope < 0 and drift <= -drift_min:
            sig = -1
        if sig == 0:
            i += 1
            continue
        if require_cc and not ((sig == 1 and c[i] < o[i]) or (sig == -1 and c[i] > o[i])):
            i += 1
            continue
        if proximity > 0 and abs(c[i] - vwap[i]) > proximity:
            i += 1
            continue

        # --- entry ---
        entry = None
        entry_idx = None
        if entry_mode == "market_next_open":
            entry, entry_idx = float(o[i + 1]), i + 1
        else:  # passive limit resting at VWAP_i, fills on touch/penetration within TIF
            limit_px = float(vwap[i])
            for j in range(i + 1, min(n, i + 1 + tif)):
                if day_key[j] != cur_day:
                    break
                if sig == 1 and l[j] <= limit_px - penetration:
                    entry, entry_idx = limit_px, j
                    break
                if sig == -1 and h[j] >= limit_px + penetration:
                    entry, entry_idx = limit_px, j
                    break
        if entry is None:
            i += 1
            continue

        # --- exit: stop / target / flat / max holding (stop wins ties) ---
        sl = entry - sig * stop_pts
        tp = entry + sig * target_rr * stop_pts
        exit_px = None
        exit_idx = None
        for k in range(entry_idx, min(n, entry_idx + max_hold)):
            if sig == 1:
                if l[k] <= sl:
                    exit_px, exit_idx = sl, k
                    break
                if h[k] >= tp:
                    exit_px, exit_idx = tp, k
                    break
            else:
                if h[k] >= sl:
                    exit_px, exit_idx = sl, k
                    break
                if l[k] <= tp:
                    exit_px, exit_idx = tp, k
                    break
            if mins[k] >= ft or day_key[k] != cur_day:
                exit_px, exit_idx = float(c[k]), k
                break
        if exit_px is None:
            exit_idx = min(n - 1, entry_idx + max_hold - 1)
            exit_px = float(c[exit_idx])
        r_out = sig * (exit_px - entry) / stop_pts
        trades_r.append(round(float(r_out), 6))
        trades_today += 1
        consec_losses_today = consec_losses_today + 1 if r_out < 0 else 0
        next_signal_idx = exit_idx + cooldown + 1
        i = exit_idx + 1

    return trades_r


def _eval_donchian_trend(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates Donchian Channel trend breakouts."""
    if len(df) < 30: return []
    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    period = params.get("donchian_period", 20)
    target_rr = params.get("target_rr", 3.0)

    hh = pd.Series(h).rolling(period).max().shift(1).values
    ll = pd.Series(l).rolling(period).min().shift(1).values

    trades_r: List[float] = []
    in_pos = False
    entry = 0.0
    sl = 0.0

    for i in range(period, n - 20):
        if not in_pos and eval_mask[i]:
            if c[i] > hh[i]:
                entry = o[i + 1] if i + 1 < n else c[i]
                sl = ll[i]
                r_dist = entry - sl
                if r_dist > 0:
                    in_pos = True
        elif in_pos:
            tp = entry + target_rr * (entry - sl)
            if l[i] <= sl:
                trades_r.append(-1.0)
                in_pos = False
            elif h[i] >= tp:
                trades_r.append(target_rr)
                in_pos = False

    return trades_r


def _eval_asian_sweep(df: pd.DataFrame, params: Dict[str, Any]) -> List[float]:
    """Evaluates Asian Range sweep and reversal."""
    if len(df) < 30: return []
    times = pd.to_datetime(df["time"])
    hours = times.dt.hour.values
    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    target_rr = params.get("target_rr", 1.5)
    trades_r: List[float] = []

    cur_date = None
    asian_h = 0.0
    asian_l = 999999.0
    entered_today = False

    for i in range(20, n - 16):
        b_date = times.iloc[i].date()
        if b_date != cur_date:
            cur_date = b_date
            asian_h = 0.0
            asian_l = 999999.0
            entered_today = False

        hr = hours[i]
        if 0 <= hr <= 6:
            if h[i] > asian_h: asian_h = h[i]
            if l[i] < asian_l: asian_l = l[i]
        elif 8 <= hr <= 12 and not entered_today and asian_h > asian_l and eval_mask[i]:
            if h[i] > asian_h and c[i] < asian_h:
                entry = o[i + 1] if i + 1 < n else c[i]
                sl = h[i]
                r_dist = sl - entry
                if r_dist > 0:
                    tp = entry - target_rr * r_dist
                    hit_sl = False; hit_tp = False
                    for b in range(1, 16):
                        if i + b >= n: break
                        if h[i + b] >= sl: hit_sl = True; break
                        if l[i + b] <= tp: hit_tp = True; break
                    trades_r.append(target_rr if hit_tp else -1.0)
                    entered_today = True

    return trades_r


def _eval_chianti_overnight_trisection(df: pd.DataFrame, params: Dict[str, Any]) -> Union[List[float], List[Dict[str, Any]]]:
    """
    Evaluates Matio Chianti Overnight Trisection Breakout Anomaly:
    - Calculates electronic overnight session range (from 00:00 MT5 up to cash open trigger bar).
    - Divides range into trisections (upper 1/3, middle 1/3, lower 1/3).
    - At NY cash open (16:30 MT5 default / 09:30 EST), checks if opening price is in upper 1/3 (LONG) or lower 1/3 (SHORT).
    - Entry triggered on breakout above/below cash open trigger bar high/low.
    - SL set to trigger bar low (LONG) or trigger bar high (SHORT).
    - TP set to entry + target_rr * risk.
    - Max holding horizon or intraday session close before rollover.
    """
    if len(df) < 50:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    times = pd.to_datetime(df["time"])
    dates = times.dt.date.values
    hours = times.dt.hour.values
    minutes = times.dt.minute.values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    th = params.get("trigger_hour", 16)
    tm = params.get("trigger_minute", 30)
    direction = params.get("direction", "LONG").upper()
    rr = float(params.get("risk_reward_ratio", params.get("target_rr", 4.0)))
    max_hold = int(params.get("max_holding_bars", 32))
    return_records = params.get("return_trade_records", False)
    min_risk = float(params.get("min_risk_points", 0.5 if "spx" in str(params.get("symbol", "")).lower() or "spx" in str(params.get("target_asset", "")).lower() or "500" in str(params.get("symbol", "")) else 5.0))

    unique_dates = np.unique(dates)
    trades_r: List[float] = []
    trade_records: List[Dict[str, Any]] = []

    for d in unique_dates:
        day_idx = np.where(dates == d)[0]
        if len(day_idx) < 25:
            continue

        # Overnight: from 00:00 MT5 up to trigger hour/minute
        on_mask = (hours[day_idx] < th) | ((hours[day_idx] == th) & (minutes[day_idx] < tm))
        on_idx = day_idx[on_mask]
        if len(on_idx) < 8:
            continue

        on_h = np.max(h[on_idx])
        on_l = np.min(l[on_idx])
        on_rng = on_h - on_l
        if on_rng <= 0:
            continue

        upper_third = on_h - (1.0 / 3.0) * on_rng
        lower_third = on_l + (1.0 / 3.0) * on_rng

        trig_idx = day_idx[(hours[day_idx] == th) & (minutes[day_idx] == tm)]
        if len(trig_idx) == 0:
            continue
        t_i = trig_idx[0]
        t_open = o[t_i]
        t_high = h[t_i]
        t_low = l[t_i]

        sub_idx = [i for i in day_idx if i > t_i and hours[i] <= 22]
        if not sub_idx:
            continue

        # Evaluate LONG
        if direction in ["BOTH", "LONG"]:
            if t_open >= upper_third:
                for i in sub_idx:
                    if c[i] > t_high:
                        if i + 1 < n:
                            entry_p = o[i + 1]
                            sl_p = t_low
                            risk = entry_p - sl_p
                            if risk > min_risk:
                                tp_p = entry_p + rr * risk
                                closed = False
                                r_out = 0.0
                                exit_p = 0.0
                                hold_bars = 0
                                exit_idx = i + 1
                                
                                for j in range(i + 1, min(n, day_idx[-1] + 1)):
                                    hold_bars += 1
                                    exit_idx = j
                                    if l[j] <= sl_p:
                                        exit_p = sl_p
                                        r_out = -1.0
                                        closed = True
                                        break
                                    elif h[j] >= tp_p:
                                        exit_p = tp_p
                                        r_out = rr
                                        closed = True
                                        break
                                    elif hold_bars >= max_hold or j == day_idx[-1]:
                                        exit_p = c[j]
                                        r_out = round(float((exit_p - entry_p) / risk), 4)
                                        closed = True
                                        break
                                
                                if closed and eval_mask[i + 1]:
                                    trades_r.append(r_out)
                                    if return_records:
                                        trade_records.append({
                                            "entry_idx": i + 1,
                                            "exit_idx": exit_idx,
                                            "direction": "LONG",
                                            "entry_price": entry_p,
                                            "exit_price": exit_p,
                                            "sl_price": sl_p,
                                            "tp_price": tp_p,
                                            "risk": risk,
                                            "r_multiple": r_out,
                                            "holding_bars": hold_bars,
                                            "mfe_r": max(0.0, (np.max(h[i+1 : exit_idx+1]) - entry_p) / risk) if exit_idx >= i+1 else 0.0
                                        })
                        break

        # Evaluate SHORT
        if direction in ["BOTH", "SHORT"]:
            if t_open <= lower_third:
                for i in sub_idx:
                    if c[i] < t_low:
                        if i + 1 < n:
                            entry_p = o[i + 1]
                            sl_p = t_high
                            risk = sl_p - entry_p
                            if risk > min_risk:
                                tp_p = entry_p - rr * risk
                                closed = False
                                r_out = 0.0
                                exit_p = 0.0
                                hold_bars = 0
                                exit_idx = i + 1
                                
                                for j in range(i + 1, min(n, day_idx[-1] + 1)):
                                    hold_bars += 1
                                    exit_idx = j
                                    if h[j] >= sl_p:
                                        exit_p = sl_p
                                        r_out = -1.0
                                        closed = True
                                        break
                                    elif l[j] <= tp_p:
                                        exit_p = tp_p
                                        r_out = rr
                                        closed = True
                                        break
                                    elif hold_bars >= max_hold or j == day_idx[-1]:
                                        exit_p = c[j]
                                        r_out = round(float((entry_p - exit_p) / risk), 4)
                                        closed = True
                                        break
                                
                                if closed and eval_mask[i + 1]:
                                    trades_r.append(r_out)
                                    if return_records:
                                        trade_records.append({
                                            "entry_idx": i + 1,
                                            "exit_idx": exit_idx,
                                            "direction": "SHORT",
                                            "entry_price": entry_p,
                                            "exit_price": exit_p,
                                            "sl_price": sl_p,
                                            "tp_price": tp_p,
                                            "risk": risk,
                                            "r_multiple": r_out,
                                            "holding_bars": hold_bars,
                                            "mfe_r": max(0.0, (entry_p - np.min(l[i+1 : exit_idx+1])) / risk) if exit_idx >= i+1 else 0.0
                                        })
                        break

    return trade_records if return_records else trades_r


def _eval_silfrain_bollinger_reversal(df: pd.DataFrame, params: Dict[str, Any]) -> Union[List[float], List[Dict[str, Any]]]:
    """
    Evaluates Marci Silfrain Measured Wave Bollinger Bottom/Top Reversal Anomaly:
    - Identifies when price expands beyond 20-period 2.0-sigma Bollinger Band.
    - Reversal confirmation: candle touches/penetrates outside band, then closes back inside band.
    - Entry: Next bar open.
    - Stop Loss: Exhaustion candle extreme (low - 0.5 ATR for LONG, high + 0.5 ATR for SHORT).
    - Exit Topologies: fixed_rr, sma20, dynamic_be, partial_scaleout, time_exit, trailing.
    """
    if len(df) < 30:
        return []

    c = df["close"].values
    h = df["high"].values
    l = df["low"].values
    o = df["open"].values
    n = len(c)
    eval_mask = df["_eval_active"].values if "_eval_active" in df.columns else np.ones(n, dtype=bool)

    direction = params.get("direction", "LONG").upper()
    exit_mode = params.get("exit_mode", "fixed_rr")
    target_rr = float(params.get("risk_reward_ratio", params.get("target_rr", 2.5)))
    max_hold = int(params.get("max_holding_bars", 20))
    return_records = params.get("return_trade_records", False)
    trail_dist_r = float(params.get("trail_dist_r", 1.0))
    be_trigger_r = float(params.get("be_trigger_r", 1.5))
    scale_t1_r = float(params.get("scale_t1_r", 1.5))

    period = int(params.get("bb_period", 20))
    num_std = float(params.get("bb_std", 2.0))
    atr_period = int(params.get("atr_period", 14))

    sma = pd.Series(c).rolling(period).mean().values
    std = pd.Series(c).rolling(period).std().values
    upper_bb = sma + num_std * std
    lower_bb = sma - num_std * std

    tr = np.maximum(h - l, np.maximum(np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))))
    atr = pd.Series(tr).rolling(atr_period).mean().values

    trades_r: List[float] = []
    trade_records: List[Dict[str, Any]] = []

    in_pos = False
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0
    risk = 0.0
    hold_bars = 0
    pos_dir = 0
    cur_sl = 0.0
    be_active = False
    scale_hit = False
    highest_p = 0.0
    lowest_p = 0.0
    entry_idx = 0

    for i in range(25, n - 1):
        if in_pos:
            hold_bars += 1
            closed = False
            r_out = 0.0
            exit_p = 0.0

            if pos_dir == 1: # LONG
                if exit_mode == "trailing":
                    if h[i] > highest_p:
                        highest_p = h[i]
                        cur_sl = max(cur_sl, highest_p - trail_dist_r * risk)
                elif exit_mode == "dynamic_be":
                    if not be_active and h[i] >= (entry_p + be_trigger_r * risk):
                        cur_sl = entry_p
                        be_active = True
                elif exit_mode == "partial_scaleout":
                    if not scale_hit and h[i] >= (entry_p + scale_t1_r * risk):
                        scale_hit = True
                        cur_sl = entry_p

                if l[i] <= cur_sl:
                    exit_p = cur_sl
                    if exit_mode == "partial_scaleout" and scale_hit:
                        r_out = (0.5 * scale_t1_r + 0.5 * 0.0)
                    elif exit_mode == "dynamic_be" and be_active:
                        r_out = 0.0
                    else:
                        r_out = -1.0
                    closed = True
                elif exit_mode == "sma20" and h[i] >= sma[i]:
                    exit_p = sma[i]
                    r_out = round(float((exit_p - entry_p) / risk), 4)
                    closed = True
                elif exit_mode in ["fixed_rr", "dynamic_be", "partial_scaleout"] and h[i] >= tp_p:
                    exit_p = tp_p
                    if exit_mode == "partial_scaleout":
                        r_out = (0.5 * scale_t1_r + 0.5 * target_rr) if scale_hit else target_rr
                    else:
                        r_out = target_rr
                    closed = True
                elif (exit_mode == "time_exit" and hold_bars >= max_hold) or hold_bars >= max_hold:
                    exit_p = c[i]
                    r_out = round(float((exit_p - entry_p) / risk), 4)
                    closed = True

            elif pos_dir == -1: # SHORT
                if exit_mode == "trailing":
                    if l[i] < lowest_p:
                        lowest_p = l[i]
                        cur_sl = min(cur_sl, lowest_p + trail_dist_r * risk)
                elif exit_mode == "dynamic_be":
                    if not be_active and l[i] <= (entry_p - be_trigger_r * risk):
                        cur_sl = entry_p
                        be_active = True
                elif exit_mode == "partial_scaleout":
                    if not scale_hit and l[i] <= (entry_p - scale_t1_r * risk):
                        scale_hit = True
                        cur_sl = entry_p

                if h[i] >= cur_sl:
                    exit_p = cur_sl
                    if exit_mode == "partial_scaleout" and scale_hit:
                        r_out = (0.5 * scale_t1_r + 0.5 * 0.0)
                    elif exit_mode == "dynamic_be" and be_active:
                        r_out = 0.0
                    else:
                        r_out = -1.0
                    closed = True
                elif exit_mode == "sma20" and l[i] <= sma[i]:
                    exit_p = sma[i]
                    r_out = round(float((entry_p - exit_p) / risk), 4)
                    closed = True
                elif exit_mode in ["fixed_rr", "dynamic_be", "partial_scaleout"] and l[i] <= tp_p:
                    exit_p = tp_p
                    if exit_mode == "partial_scaleout":
                        r_out = (0.5 * scale_t1_r + 0.5 * target_rr) if scale_hit else target_rr
                    else:
                        r_out = target_rr
                    closed = True
                elif (exit_mode == "time_exit" and hold_bars >= max_hold) or hold_bars >= max_hold:
                    exit_p = c[i]
                    r_out = round(float((entry_p - exit_p) / risk), 4)
                    closed = True

            if closed:
                if eval_mask[entry_idx]:
                    trades_r.append(r_out)
                    if return_records:
                        mfe_pts = (np.max(h[entry_idx : i + 1]) - entry_p) if pos_dir == 1 else (entry_p - np.min(l[entry_idx : i + 1]))
                        trade_records.append({
                            "entry_idx": entry_idx,
                            "exit_idx": i,
                            "direction": "LONG" if pos_dir == 1 else "SHORT",
                            "entry_price": entry_p,
                            "exit_price": exit_p,
                            "sl_price": sl_p,
                            "tp_price": tp_p,
                            "risk": risk,
                            "r_multiple": r_out,
                            "holding_bars": hold_bars,
                            "mfe_r": max(0.0, float(mfe_pts / risk)) if risk > 0 else 0.0
                        })
                in_pos = False
                continue

        # Position Entry Evaluation (Flat State)
        if not in_pos and eval_mask[i]:
            if direction in ["BOTH", "LONG"]:
                exhaustion_low = min(l[i - 1], l[i])
                if exhaustion_low <= lower_bb[i] and c[i] > lower_bb[i]:
                    entry_p = o[i + 1]
                    sl_p = exhaustion_low - 0.5 * atr[i]
                    risk = entry_p - sl_p
                    if risk > (atr[i] * 0.25):
                        pos_dir = 1
                        in_pos = True
                        entry_idx = i + 1
                        cur_sl = sl_p
                        tp_p = entry_p + target_rr * risk
                        highest_p = entry_p
                        hold_bars = 0
                        be_active = False
                        scale_hit = False
                        continue

            if direction in ["BOTH", "SHORT"]:
                exhaustion_high = max(h[i - 1], h[i])
                if exhaustion_high >= upper_bb[i] and c[i] < upper_bb[i]:
                    entry_p = o[i + 1]
                    sl_p = exhaustion_high + 0.5 * atr[i]
                    risk = sl_p - entry_p
                    if risk > (atr[i] * 0.25):
                        pos_dir = -1
                        in_pos = True
                        entry_idx = i + 1
                        cur_sl = sl_p
                        tp_p = entry_p - target_rr * risk
                        lowest_p = entry_p
                        hold_bars = 0
                        be_active = False
                        scale_hit = False
                        continue

    return trade_records if return_records else trades_r


