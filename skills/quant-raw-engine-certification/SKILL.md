---
name: quant-raw-engine-certification
description: Execution friction stress, sizing implementation and promotion of validated single edges to production EAs and Python edges. Use after validation to test spread, commission, swap, latency and slippage, to implement risk sizing with the broker's native contract math, and to register an edge as a production component.
---

# Raw Engine Certification and Promotion

## Friction matrix (every candidate)
1. Spread: median, P75, P90 (active sessions) and P99 (news, opens) from the actual feed/execution broker data; state which broker.
2. Commission and swap: the execution firm's actual schedule; full triple-swap day for overnight holds; index financing included.
3. Latency and slippage: execution delay 0, 50, 100, 250, 500, 1000 ms where the tester supports it, plus 1-3 ticks adverse slippage on market orders; use tester delay mode (random delay) for real-tick runs.
4. Tail shocks: weekend gaps, flash moves, liquidity voids, applied to the trade list with the actual stop logic.
Report the breakeven cost multiple (the factor on spread+slippage at which net expectancy reaches zero).

## Pass criteria (all required, constants file governs)
1. Net expectancy remains positive at P75 spread plus 1 tick slippage plus 250 ms delay, with the bootstrap lower bound > 0 where N allows, otherwise `LOW_N`.
2. Breakeven cost multiple >= 1.5.
3. Result not dominated by a few trades: top-3 trade share reported; edges where it exceeds half of profit are flagged.
Thresholds must be consistent with the validation gates; do not demand PF > 1.20 here while promoting edges at PF 1.05.

## Sizing implementation
1. Risk money = equity (or the firm's baseline) x risk fraction from the risk engine; the loss per lot at the stop comes from `OrderCalcProfit` (or the verified tick-value formula) at run time, never from hardcoded point values.
2. Lot rounding: floor to lot step, enforce min and max; if the minimum lot risk exceeds the allowed risk, skip the trade (see thermostat min-lot gate).
3. Log per trade: risk money intended, stop distance, volume, actual initial risk at the stop, edge ID, so R-multiples are exact. Tester EAs must export this (order comment or CSV); without it, R must be estimated and the report must say so.
4. Volatility scaling is optional and, on prop accounts, clamped to 0.50-1.00. The constants file holds the one set of clamp values used everywhere.

## Promotion
1. Compile with zero errors and warnings; record compiler build and EA hash.
2. Register the edge: ID, version, parameter hash, validation report, friction report, trial K at validation, time basis and data requirements (see `mt5-time-and-data-integrity`), status `PROMOTED_TO_FORWARD` (not "certified").
3. A promoted edge goes to demo forward testing; capital allocation follows `prop-farm-runtime-actuator` graduation criteria.
4. Any change to code or parameters creates a new version and restarts forward evidence.

## Outputs
Friction table, breakeven multiple, top-3 share, sizing unit tests, per-trade risk log specification, registry record.
