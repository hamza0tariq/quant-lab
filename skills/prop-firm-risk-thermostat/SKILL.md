---
name: prop-firm-risk-thermostat
description: Account-level protection for prop firm accounts. Computes internal ceilings from a firm profile, tracks floating drawdown with the firm's exact definitions, de-risks in tiers, locks and flattens at the ceiling, guards consistency and small-account minimum-lot risk, and defines safe payout-lock behavior. Use when writing or reviewing risk engines, kill-switches, cluster limits or account lifecycle rules.
---

# Prop Firm Risk Thermostat

## Three levels (all parameterized by the firm profile)
1. Firm limit L (daily and trailing), from the verified profile. Never hardcode 3%, 5% or 10%.
2. Internal ceiling = `internal_ceiling_fraction_of_firm_limit` x L (constants; default 0.75), so the buffer covers slippage, gaps and latency. An internal ceiling equal to the firm limit has zero buffer and is a configuration defect.
3. Per-trade risk: bounded by the remaining buffer (see below), not by nominal balance.

## Measurement (must match the profile exactly)
Daily loss basis (start balance, start equity, higher of balance/equity), reset time and time zone, inclusion of floating PnL, commissions and swaps; trailing type (static, trailing equity, trailing balance, trail-then-lock), intraday vs end-of-day. Compute on equity, including floating losses of all open positions. Persist the day-start baseline; a restart must not reset it. Unit-test each definition.

## Tiers
At 33%, 66% and 100% of the internal daily ceiling: size multipliers 0.50, 0.25 and 0.00 (constants file). At 100%: lock new entries, flatten all positions with a confirmed close (retry and alert on failure), keep locked until the profile's next reset. Equivalent tiers apply to the trailing ceiling.

## Sizing from the buffer
Risk per trade <= min(fraction of trailing buffer from constants, 20% of remaining daily headroom). Never size up after wins on a prop account. Volatility scaling, if used at all, is clamped to [0.50, 1.00]. Reject trades whose spread plus slippage exceeds 5% of the stop distance.

## Small-account minimum-lot gate
Min-lot risk ratio = (min lot x loss per lot at the stop) / remaining daily headroom. If above 15%, reject the trade now; recompute at every signal because headroom and equity change (not a permanent ban). Use the broker's native contract math (`OrderCalcProfit`), never hardcoded point values. Report intended vs actual risk and the abort rate per edge and account size, using each edge's REAL stop-distance distribution, not one fixed stop per symbol.

## Consistency guard (per profile)
Implement the profile's definition (largest day / total profit, or best day / target). Lock new entries for the day when the day's profit reaches the threshold share; remember that one large trade can exceed the cap by itself, so also cap per-trade reward where the edge allows. State the numeric threshold from the profile, not a hardcoded 25% or 30%.

## Payout lock
Do not lock before the profile's payout eligibility conditions can still be met (minimum profitable days, minimum days, inactivity limits). If the profile requires withdrawals to reset the drawdown, model the post-payout buffer before locking. Define explicit unlock events. A lock must never create inactivity-rule violations.

## Weekend and rollover
Flatten before the weekly close in New York time using tuple comparison, fire once per weekend, and block new entries after the cutoff. Rollover blackout per `mt5-time-and-data-integrity`.

## Single-edge independence
Single-edge EAs contain only trade-level risk (risk per trade, stop, target, time exit, session). Account-level limits live in the hub or the portfolio layer. The replay/simulator must apply the same account-level logic as production.

## Required tests
Each measurement definition; each tier boundary; restart mid-day; flatten failure and retry; weekend cutoff in both daylight regimes; min-lot gate at 5k, 10k, 25k with real stops; consistency lock; auth and kill-switch endpoints.
