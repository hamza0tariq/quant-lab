---
name: mt5-time-and-data-integrity
description: Canonical rules for time zones, sessions, daylight saving, bar timestamps, data availability and fail-closed behavior across MT5 feeds, tester runs and the live Prop Farm hub. Use when writing or reviewing any session window, hour filter, day-of-month rule, higher-timeframe filter, resampler, warm-up or weekend/rollover logic.
---

# MT5 Time and Data Integrity

## Time rules
1. Store and compare everything in UTC. Convert for display or rules only.
2. Write session logic in the exchange's local time using a tz database (zone names in `_shared/quant_constants.yaml`): US cash 09:30 New York, London 08:00 London, Tokyo 09:00 Tokyo. Never hardcode a broker-server hour or a fixed UTC hour for a session that follows daylight saving.
3. FX week closes Friday 17:00 New York: 21:00 UTC during US daylight time, 22:00 UTC otherwise. The 17:00 New York rollover brings spread spikes: blackout 16:45-17:15 New York.
4. US and EU daylight saving start/end on different dates, so for several weeks a year the London-to-New York offset differs from the usual. Test those weeks explicitly.
5. Record the server time zone and daylight rule of every broker used for the feed, the tester and each execution account. Do not assume they match. The feed's offset applies only to the feed's timestamps.
6. State whether each timestamp is bar OPEN or bar CLOSE time wherever a filter reads it. Entry decisions on a closed bar use the close time; mixing the two causes one-bar shifts.
7. Time comparisons use tuple or datetime comparison, never separate hour and minute tests (`hour >= 20 and minute >= 45` is wrong).

## Tester vs live parity for time
A tester EA validated on server-time hours and a live Python edge using UTC or New York hours are different strategies on the days the offsets differ. For every edge record: the validated basis (EA source or tester report), the live basis, and the dates where they diverge. If the validated basis cannot be established, mark the edge `TIME_BASIS_UNVERIFIED` and do not promote it.

## Data availability matrix (mandatory per edge)
For each edge list: every timeframe and lookback it reads (cite lines), the minimum warm-up bars, whether the live pipeline actually builds that timeframe (stream, resample, or terminal fallback), the refresh schedule, and behavior when data is missing or stale.
Rules:
1. Missing or stale required data means no signal and a rate-limited log line with the data name. Never skip a filter silently (`if len(bars) >= N:` without an `else: return None` is fail-open).
2. Higher timeframes (H4, D1, weekly) must be built by a tested resampler or refreshed on bar-close boundaries with a freshness check; a health flag is exposed to monitoring.
3. Warm-up must cover the longest lookback of every active edge (for example a 1200-bar EMA needs 1200+ bars).

## Resampler tests
Feed a recorded M1 or M15 history through the live resampler and compare OHLC and volume with terminal-built bars for H1, H4 and D1, including session gaps, weekends and daylight-saving days. Differences above tolerance block the edges that depend on that timeframe.

## Liveness test
Replay recorded history through the live feature store and each edge; count signals and compare with the validated trade list (entry time, direction). Report match rate per edge. Zero signals over a long period is a defect.

## Environment
Record machine, user, broker server names, offsets, Python version, MT5 build. Paths come from environment variables or config, never from a user profile string.
