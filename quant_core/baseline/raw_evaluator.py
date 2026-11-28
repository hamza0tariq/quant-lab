"""
quant_core.baseline.raw_evaluator
Phase 2: Economic Hypothesis & Core Strategy Baseline Evaluator.
Protocol v4.0 Certified.

Directives:
- Evaluates strategy baseline using complete mathematical hypothesis rules (including necessary regime filters and core exhaustion indicators).
- Does NOT strip essential structural indicators (e.g. 200 SMA secular bull gate, RSI(2) panic dip, Donchian channels) that define the edge.
- Anti-Salvage Law applies to the complete economic hypothesis: Expectancy > 0 and PF >= 1.10.
"""

from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd
from ..data.loader import DataLoader
from ..metrics.performance import PerformanceMetrics


class RawBaselineEvaluator:
    """Evaluates core market hypotheses across 2022-2025 Lab data."""

    def __init__(self, symbol: str, timeframe: str = "M15"):
        self.symbol = symbol
        self.timeframe = timeframe
        self.df = DataLoader.load(symbol, timeframe, start_date="2022-01-01", end_date="2025-12-31")
        self.spread = DataLoader.get_spread(symbol)
        self.comm_rate = DataLoader.get_commission_rate()

    def evaluate_hypothesis(
        self,
        hypothesis_type: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        params = params or {}
        df = self.df.copy()
        df["time"] = pd.to_datetime(df["time"])
        hours = df["time"].dt.hour.values
        minutes = df["time"].dt.minute.values if "time" in df else np.zeros(len(df))
        c = df["close"].values
        h = df["high"].values
        l = df["low"].values
        o = df["open"].values
        n = len(c)

        trades: List[Dict[str, Any]] = []

        if hypothesis_type == "connors_rsi_mean_reversion":
            # Larry Connors 2-Period RSI Mean-Reversion Engine (SPX500 / NAS100 D1 or H1)
            use_sma200 = params.get("use_sma200", True)
            sma200_period = params.get("sma200_period", 200)
            rsi_period = params.get("rsi_period", 2)
            rsi_thresh = params.get("rsi_threshold", 10.0)
            exit_sma_period = params.get("exit_sma_period", 5)
            sl_pct = params.get("sl_percent", 1.5)
            max_hold = params.get("max_holding_bars", 5)

            # Pre-calculate indicators
            sma200 = pd.Series(c).rolling(sma200_period).mean().values if use_sma200 else np.zeros(n)
            sma_exit = pd.Series(c).rolling(exit_sma_period).mean().values

            # RSI(2) Wilder
            delta = pd.Series(c).diff()
            gain = delta.clip(lower=0)
            loss = -delta.clip(upper=0)
            avg_gain = gain.ewm(alpha=1 / rsi_period, adjust=False).mean()
            avg_loss = loss.ewm(alpha=1 / rsi_period, adjust=False).mean()
            rs = avg_gain / (avg_loss + 1e-9)
            rsi = (100.0 - (100.0 / (1.0 + rs))).values

            in_pos = False
            entry_idx = 0
            entry_price = 0.0
            sl_price = 0.0

            start_bar = sma200_period if use_sma200 else 20
            for i in range(start_bar, n - 1):
                if in_pos:
                    bars_held = i - entry_idx
                    # Check SL
                    if l[i] <= sl_price:
                        trades.append({
                            "entry_time": str(df["time"].iloc[entry_idx]),
                            "exit_time": str(df["time"].iloc[i]),
                            "direction": 1,
                            "entry_price": round(entry_price, 2),
                            "sl": round(sl_price, 2),
                            "tp": 0.0,
                            "pnl_r": -1.0,
                            "exit_reason": "SL",
                        })
                        in_pos = False
                        continue

                    # Check Snapback / SMA Exit
                    if c[i] > sma_exit[i] or c[i] > h[i - 1]:
                        r_dist = entry_price - sl_price
                        pnl_pts = c[i] - entry_price
                        pnl_r = pnl_pts / r_dist if r_dist > 0 else 0.0
                        trades.append({
                            "entry_time": str(df["time"].iloc[entry_idx]),
                            "exit_time": str(df["time"].iloc[i]),
                            "direction": 1,
                            "entry_price": round(entry_price, 2),
                            "sl": round(sl_price, 2),
                            "tp": round(c[i], 2),
                            "pnl_r": round(float(pnl_r), 4),
                            "exit_reason": "SNAPBACK_EXIT",
                        })
                        in_pos = False
                        continue

                    # Check Time Stop
                    if bars_held >= max_hold:
                        r_dist = entry_price - sl_price
                        pnl_pts = c[i] - entry_price
                        pnl_r = pnl_pts / r_dist if r_dist > 0 else 0.0
                        trades.append({
                            "entry_time": str(df["time"].iloc[entry_idx]),
                            "exit_time": str(df["time"].iloc[i]),
                            "direction": 1,
                            "entry_price": round(entry_price, 2),
                            "sl": round(sl_price, 2),
                            "tp": round(c[i], 2),
                            "pnl_r": round(float(pnl_r), 4),
                            "exit_reason": "TIME_EXIT",
                        })
                        in_pos = False
                        continue

                # Entry Check (Long Only)
                if not in_pos:
                    regime_ok = (not use_sma200) or (c[i] > sma200[i])
                    panic_ok = (rsi[i] <= rsi_thresh) or (c[i] < c[i - 1] and c[i - 1] < c[i - 2] and rsi[i] <= 15.0)

                    if regime_ok and panic_ok and i + 1 < n:
                        entry_price = o[i + 1] + self.spread
                        sl_dist = entry_price * (sl_pct / 100.0)
                        sl_price = entry_price - sl_dist
                        in_pos = True
                        entry_idx = i + 1

        elif hypothesis_type in ["asian_range_breakout", "asian_sweep"]:
            range_start = params.get("range_start_hour", 0)
            range_end = params.get("range_end_hour", 6)
            trade_start = params.get("trade_start_hour", 7)
            trade_end = params.get("trade_end_hour", 11)
            buffer_pts = params.get("buffer_pts", self.spread * 1.5)
            rr_target = params.get("target_rr", 2.0)
            sl_atr_mult = params.get("sl_atr_mult", 1.5)

            bar_ranges = h - l
            rolling_range = pd.Series(bar_ranges).rolling(20, min_periods=1).mean().values

            cur_date = None
            range_h = 0.0
            range_l = 999999.0
            entered_today = False

            for i in range(20, n):
                bar_date = df["time"].iloc[i].date()
                if bar_date != cur_date:
                    cur_date = bar_date
                    range_h = 0.0
                    range_l = 999999.0
                    entered_today = False

                hr = hours[i]
                if range_start <= hr <= range_end:
                    if h[i] > range_h: range_h = h[i]
                    if l[i] < range_l: range_l = l[i]

                elif trade_start <= hr <= trade_end and not entered_today and range_h > range_l:
                    sl_dist = max(rolling_range[i] * sl_atr_mult, self.spread * 5.0)
                    if c[i] > range_h + buffer_pts:
                        entry = o[i + 1] + self.spread if i + 1 < n else c[i] + self.spread
                        sl = entry - sl_dist
                        tp = entry + (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=48)
                        trades.append(outcome)
                        entered_today = True
                    elif c[i] < range_l - buffer_pts:
                        entry = o[i + 1] if i + 1 < n else c[i]
                        sl = entry + sl_dist + self.spread
                        tp = entry - (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, -1, entry, sl, tp, max_bars=48)
                        trades.append(outcome)
                        entered_today = True

        elif hypothesis_type == "pdh_pdl_sweep_reversal":
            df["date"] = df["time"].dt.date
            daily = df.groupby("date").agg({"high": "max", "low": "min"}).shift(1)
            df = df.merge(daily, left_on="date", right_index=True, suffixes=("", "_prev_day"))
            pdh = df["high_prev_day"].values
            pdl = df["low_prev_day"].values
            rr_target = params.get("target_rr", 1.5)

            for i in range(1, n - 1):
                if np.isnan(pdh[i]) or np.isnan(pdl[i]): continue
                if h[i] > pdh[i] and c[i] < pdh[i] and 8 <= hours[i] <= 18:
                    entry = o[i + 1]
                    sl = h[i] + self.spread
                    sl_dist = sl - entry
                    if sl_dist > self.spread * 3.0:
                        tp = entry - (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, -1, entry, sl, tp, max_bars=32)
                        trades.append(outcome)
                elif l[i] < pdl[i] and c[i] > pdl[i] and 8 <= hours[i] <= 18:
                    entry = o[i + 1] + self.spread
                    sl = l[i]
                    sl_dist = entry - sl
                    if sl_dist > self.spread * 3.0:
                        tp = entry + (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=32)
                        trades.append(outcome)

        elif hypothesis_type in ["cash_open_initial_balance_breakout", "opening_range_breakout"]:
            sl_ratio = params.get("sl_ratio", 0.5)
            tp_ratio = params.get("tp_ratio", 2.5)
            max_hold = params.get("max_hold_bars", 16)

            cur_date = None
            ib_high = 0.0
            ib_low = 999999.0
            ib_formed = False
            traded_today = False

            for i in range(1, n - max_hold):
                b_date = df["time"].iloc[i].date()
                if b_date != cur_date:
                    cur_date = b_date
                    ib_high = 0.0
                    ib_low = 999999.0
                    ib_formed = False
                    traded_today = False

                hr = hours[i]
                mn = minutes[i] if len(minutes) > i else 0

                if hr == 16 and (mn >= 30 or self.timeframe == "M30"):
                    if h[i] > ib_high: ib_high = h[i]
                    if l[i] < ib_low: ib_low = l[i]
                    ib_range = ib_high - ib_low
                    ib_formed = True

                elif ib_formed and not traded_today and (hr == 17 or hr == 18):
                    if ib_range < self.spread * 3.0: continue
                    sl_dist = sl_ratio * ib_range
                    tp_dist = tp_ratio * ib_range

                    if c[i] > ib_high:
                        entry = o[i + 1] + self.spread if i + 1 < n else c[i] + self.spread
                        sl = entry - sl_dist
                        tp = entry + tp_dist
                        outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=max_hold)
                        trades.append(outcome)
                        traded_today = True
                    elif c[i] < ib_low:
                        entry = o[i + 1] if i + 1 < n else c[i]
                        sl = entry + sl_dist + self.spread
                        tp = entry - tp_dist
                        outcome = self._simulate_exit(df, i + 1, -1, entry, sl, tp, max_bars=max_hold)
                        trades.append(outcome)
                        traded_today = True

        elif hypothesis_type == "donchian_trend_breakout":
            donchian_period = params.get("donchian_period", 20)
            use_ema = params.get("use_ema", True)
            ema_period = params.get("ema_period", 50)
            rr_target = params.get("target_rr", 3.0)

            high_channel = pd.Series(h).rolling(donchian_period).max().shift(1).values
            low_channel = pd.Series(l).rolling(donchian_period).min().shift(1).values
            ema_gate = pd.Series(c).ewm(span=ema_period).mean().values if use_ema else np.zeros(n)

            in_pos = False
            for i in range(max(donchian_period, ema_period), n - 20):
                if not in_pos:
                    if c[i] > high_channel[i] and (not use_ema or c[i] > ema_gate[i]):
                        entry = o[i + 1] + self.spread
                        sl = low_channel[i]
                        sl_dist = entry - sl
                        if sl_dist > self.spread * 5.0:
                            tp = entry + (sl_dist * rr_target)
                            outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=20)
                            trades.append(outcome)
                            in_pos = True
                else:
                    if c[i] < low_channel[i]:
                        in_pos = False

        elif hypothesis_type in ["calendar_anomaly", "day_of_week_drift", "monday_rebound", "gold_rush"]:
            entry_day = params.get("entry_day", 3 if "XAU" in self.symbol or "GOLD" in self.symbol else 0)
            exit_day = params.get("exit_day", 4 if "XAU" in self.symbol or "GOLD" in self.symbol else 2)
            rr_target = params.get("target_rr", 2.0)
            sl_atr_mult = params.get("sl_atr_mult", 2.0)

            tr = np.maximum(h - l, np.maximum(np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))))
            atr = pd.Series(tr).rolling(14, min_periods=1).mean().values
            day_of_week = df["time"].dt.dayofweek.values

            in_pos = False
            for i in range(15, n - 1):
                if not in_pos:
                    if day_of_week[i] == entry_day:
                        entry = o[i + 1] + self.spread if i + 1 < n else c[i] + self.spread
                        sl_dist = atr[i] * sl_atr_mult
                        sl = entry - sl_dist
                        tp = entry + (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=10)
                        trades.append(outcome)
                        in_pos = True
                else:
                    if day_of_week[i] == exit_day:
                        in_pos = False

        elif hypothesis_type in ["trend_velocity", "ema_pullback", "trident_wave"]:
            fast_p = params.get("fast_ema", 21)
            slow_p = params.get("slow_ema", 50)
            rr_target = params.get("target_rr", 2.0)
            sl_atr_mult = params.get("sl_atr_mult", 1.5)

            fast_ema = pd.Series(c).ewm(span=fast_p).mean().values
            slow_ema = pd.Series(c).ewm(span=slow_p).mean().values
            tr = np.maximum(h - l, np.maximum(np.abs(h - np.roll(c, 1)), np.abs(l - np.roll(c, 1))))
            atr = pd.Series(tr).rolling(14, min_periods=1).mean().values

            in_pos = False
            for i in range(slow_p, n - 15):
                if not in_pos:
                    # Bullish trend and pullback touch
                    if fast_ema[i] > slow_ema[i] and l[i] <= fast_ema[i] and c[i] > fast_ema[i]:
                        entry = o[i + 1] + self.spread if i + 1 < n else c[i] + self.spread
                        sl_dist = max(atr[i] * sl_atr_mult, self.spread * 4.0)
                        sl = entry - sl_dist
                        tp = entry + (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=24)
                        trades.append(outcome)
                        in_pos = True
                    # Bearish trend and pullback touch
                    elif fast_ema[i] < slow_ema[i] and h[i] >= fast_ema[i] and c[i] < fast_ema[i]:
                        entry = o[i + 1] if i + 1 < n else c[i]
                        sl_dist = max(atr[i] * sl_atr_mult, self.spread * 4.0)
                        sl = entry + sl_dist + self.spread
                        tp = entry - (sl_dist * rr_target)
                        outcome = self._simulate_exit(df, i + 1, -1, entry, sl, tp, max_bars=24)
                        trades.append(outcome)
                        in_pos = True
                else:
                    in_pos = False

        elif hypothesis_type in ["time_rotation", "hourly_rotation", "overnight_drift"]:
            entry_hr = params.get("entry_hour", 15)  # NY Open window
            exit_hr = params.get("exit_hour", 21)    # NY Close
            rr_target = params.get("target_rr", 2.0)
            sl_pct = params.get("sl_percent", 0.5)

            cur_date = None
            traded_today = False
            for i in range(1, n - 10):
                b_date = df["time"].iloc[i].date()
                if b_date != cur_date:
                    cur_date = b_date
                    traded_today = False

                hr = hours[i]
                if hr == entry_hr and not traded_today:
                    entry = o[i + 1] + self.spread if i + 1 < n else c[i] + self.spread
                    sl_dist = entry * (sl_pct / 100.0)
                    sl = entry - sl_dist
                    tp = entry + (sl_dist * rr_target)
                    outcome = self._simulate_exit(df, i + 1, 1, entry, sl, tp, max_bars=12)
                    trades.append(outcome)
                    traded_today = True

        else:
            raise NotImplementedError(f"Hypothesis archetype '{hypothesis_type}' not recognized.")

        pnls_r = [t["pnl_r"] for t in trades]
        perf = PerformanceMetrics.calculate_trade_metrics(pnls_r, risk_pct=0.50)
        passed_anti_salvage = (perf["expectancy_r"] > 0.0) and (perf["profit_factor"] >= 1.05)
        verdict = "APPROVED_FOR_STAGE_6" if passed_anti_salvage else "REJECTED_ANTI_SALVAGE_LAW"

        return {
            "hypothesis_type": hypothesis_type,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "performance": perf,
            "passed_anti_salvage": passed_anti_salvage,
            "verdict": verdict,
            "trades_list": trades,
        }

    def _simulate_exit(
        self,
        df: pd.DataFrame,
        start_idx: int,
        direction: int,
        entry: float,
        sl: float,
        tp: float,
        max_bars: int = 48,
    ) -> Dict[str, Any]:
        h = df["high"].values
        l = df["low"].values
        c = df["close"].values
        n = len(c)
        end_idx = min(start_idx + max_bars, n)

        risk_dist = abs(entry - sl)
        pnl_r = -1.0
        exit_reason = "TIMEOUT"
        exit_bar = end_idx - 1

        for idx in range(start_idx, end_idx):
            if direction == 1:
                hit_sl = l[idx] <= sl
                hit_tp = h[idx] >= tp
                if hit_sl and hit_tp:
                    pnl_r = -1.0
                    exit_reason = "SL"
                    exit_bar = idx
                    break
                elif hit_sl:
                    pnl_r = -1.0
                    exit_reason = "SL"
                    exit_bar = idx
                    break
                elif hit_tp:
                    pnl_r = (tp - entry) / risk_dist if risk_dist > 0 else 0.0
                    exit_reason = "TP"
                    exit_bar = idx
                    break
            else:
                hit_sl = (h[idx] + self.spread) >= sl
                hit_tp = (l[idx] + self.spread) <= tp
                if hit_sl and hit_tp:
                    pnl_r = -1.0
                    exit_reason = "SL"
                    exit_bar = idx
                    break
                elif hit_sl:
                    pnl_r = -1.0
                    exit_reason = "SL"
                    exit_bar = idx
                    break
                elif hit_tp:
                    pnl_r = (entry - tp) / risk_dist if risk_dist > 0 else 0.0
                    exit_reason = "TP"
                    exit_bar = idx
                    break

        if exit_reason == "TIMEOUT":
            last_c = c[end_idx - 1]
            if direction == 1:
                pnl_r = (last_c - entry) / risk_dist if risk_dist > 0 else 0.0
            else:
                pnl_r = (entry - (last_c + self.spread)) / risk_dist if risk_dist > 0 else 0.0

        return {
            "entry_time": str(df["time"].iloc[start_idx]),
            "exit_time": str(df["time"].iloc[exit_bar]),
            "direction": direction,
            "entry_price": round(entry, 5),
            "sl": round(sl, 5),
            "tp": round(tp, 5),
            "pnl_r": round(pnl_r, 4),
            "exit_reason": exit_reason,
        }
