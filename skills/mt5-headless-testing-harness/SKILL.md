---
name: mt5-headless-testing-harness
description: Automates MT5 Strategy Tester runs with real ticks and records everything needed to reproduce them, including per-trade risk, broker and time-zone settings. Also audits parity between the validated tester implementation and the live implementation, and runs failure-injection tests. Use for backtests, holdout reads, parity checks and tester configuration.
---

# MT5 Headless Testing Harness

## Principle
The MT5 Strategy Tester on real broker ticks is the reference for what an EA does. The live Prop Farm trades with a different implementation (Python edges through a hub). Parity must be proven between the VALIDATED tester implementation and the LIVE implementation, not only between a research Python model and the tester.

## Run configuration (record all in the run manifest)
Expert and parameter hash, symbol, period, model (real ticks, model 4, for anything intraday; state when a coarser model was used and why), date range, deposit, leverage, execution delay mode, broker server name, server time zone and daylight rule, tick data source and date, spread mode, commission schedule, swap, report path. Resolve paths from environment variables; never hardcode a user profile path or an install folder.

## Per-trade risk export (mandatory)
Every tester EA writes, per trade: intended risk money, stop distance, volume, actual initial risk at the stop, edge ID, open and close time. Without it R-multiples are estimated, and every downstream report must say so. A vault or holdout trade file without stop and risk fields cannot support stop-based R.

## Sizing in EAs
Use `OrderCalcProfit` for the loss per lot at the stop; fall back to the verified tick-value formula only when it fails; floor to lot step; skip when the minimum lot exceeds the allowed risk. Use equity (or the firm baseline) consistently across all EAs; volatility scaling clamped per the constants file.

## Holdout governance in the harness
1. Maintain a run registry: every run on holdout or forward-designated data is logged with the candidate, parameter hash and result, and counts toward K.
2. The harness refuses to run a candidate on a consumed holdout for selection purposes. Runs on it are labeled `DIAGNOSTIC`, never evidence.
3. Parameter changes after a read create a new candidate.

## Parity audit (validated vs live)
1. Replay recorded bars through the live code path and compare with the tester trade list: entry time, direction, stop distance, exit reason, within stated tolerances.
2. Report per-edge match rate for entries, exits and stop distance; edges below 90% entry match are `PARITY_UNVERIFIED`.
3. Do not use daily equity-curve correlation as the parity metric: trending curves correlate even when trades differ. Use trade-level matching; correlation is supplementary.
4. Compare time basis (server hour vs live basis) and data availability per `mt5-time-and-data-integrity`.

## Failure-injection tests
Terminal hard restart mid-trade (state recovered from broker positions); network loss (broker-side stops remain); requote/off-quotes and rejected orders without order spam; duplicate dispatch (idempotency); stale feed; clock shift across daylight saving; unavailable higher timeframe.

## Outputs
Run manifest, trade file with risk fields, parity table, failure-injection results, registry entries.
