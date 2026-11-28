---
name: audit-time-data-integrity
description: Audits time zones, daylight saving, bar timestamps, session logic, higher-timeframe availability, resampling, warm-up and stale-data behavior across the feed, feature store, edges and weekend/rollover logic. Use when verifying that every time-dependent rule and every required data series behaves correctly in all calendar and feed conditions.
---

# Time and Data Integrity Audit

## 1. Time-basis table (one row per time-dependent rule in the whole system)
Source rows from the static scan (R005 hour/day/weekday comparisons) plus manual reading: edge entry windows, exits, calendar rules, daily reset, weekend flatten, rollover blackout, heartbeat staleness, session classification.
Columns: file, line, rule, time basis (UTC / broker server time / exchange-local / other), variable that carries the time (UTC datetime, broker-shifted datetime, bar open time, bar close time), DST-aware (Y/N), validated basis (from the tester EA or report, else UNVERIFIABLE), divergence dates.
Rule of thumb for correct logic: store UTC; express session rules in exchange-local time with a tz database; never compare hour and minute separately.

## 2. Daylight-saving matrix
`python scripts/dst_matrix.py --year <year> --server-tz <broker server zone(s) e.g. Europe/Athens Etc/UTC> --out evidence/dst_matrix.csv`
It prints each regime (date ranges where UTC/server times of sessions are constant), and the weeks when London and New York offsets differ from standard. Use it to choose test dates: day before/after each transition, inside each mismatch week, and mid-winter/mid-summer. For every time rule run the real function at those timestamps (mocked clock, aware datetimes) and tabulate the exchange-local time it effectively selects. Any rule whose selected local time moves is a finding unless the validated basis is the same fixed server/UTC time and that is documented.
Windows hosts need `pip install tzdata` for zoneinfo.

## 3. Bar timestamp semantics
For each edge: does the filter read bar OPEN or CLOSE time? Is the decision made on the closed bar? Check conversions (UTC to broker via offset) for off-by-one-hour errors and the unconverted use of `time` fields from the feed. Test with a bar that closes exactly at a session boundary.

## 4. Data-availability matrix
`python scripts/tf_requirements_scan.py --root <edges folder> --available <timeframes actually built live> --buffer-bars <deepest buffer> --out evidence/tf_requirements.csv`
Confirm the "available" list by reading the feed EA and the resampler code, not from documentation. For each edge record: timeframes, lookbacks, minimum warm-up, whether the live pipeline builds each timeframe (stream, resample, terminal fallback), refresh cadence, behavior when missing/stale. Flags: UNAVAILABLE_TF and LOOKBACK_EXCEEDS_BUFFER are findings unless a verified fallback exists. Then run the edge probe (`audit-strategy-integrity`) for fail-closed and liveness behavior.

## 5. Resampler and feed tests
- Build H1/H4/D1 from recorded M1 or M15 history with the live resampler; compare OHLC and volume to terminal-built bars (tolerance stated). Include weekend gaps, holidays, daylight-saving days, and sessions that straddle midnight.
- Duplicate, out-of-order, missing bars and reconnect replays: store remains correct and no duplicate signals.
- Stale feed (no packets 15 s), stale bars (older than 2x timeframe), zero ticks: edges stay quiet, alert raised.
- Warm-up: cold start and restart; no signals until the longest lookback of every active edge is available.
- Symbol aliases: two broker symbols mapping to one canonical name; wrong instrument never traded.

## 6. Weekend, rollover, holiday logic
Flatten cutoff = weekly close in New York time minus margin (see constants): test the minute before/after, fire-once behavior, new-entry block after cutoff, Monday reopen, holiday early closes, and both daylight regimes. Rollover blackout 16:45-17:15 New York: no entries; spread statistics excluded.

## 7. Feed broker vs execution broker
List server time zones, symbol specs, spreads, commissions for feed and each execution account. Confirm signals computed on feed prices are executed with execution-account stops/volumes correctly (tick size rounding, stop level) and that slippage is measured per account.

## Outputs
Time-basis table, DST matrix and per-rule results, data-availability matrix, resampler comparison, liveness/fail-closed results (from the probe), findings.
