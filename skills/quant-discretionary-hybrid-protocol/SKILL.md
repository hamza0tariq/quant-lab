---
name: quant-discretionary-hybrid-protocol
description: Secondary path for manual or semi-automated setups that cannot be fully coded. Provides the frozen-rulebook replay test, excursion journaling, the anti-hindsight rule and mandatory risk-harness integration. Use only when the owner explicitly wants a discretionary or hybrid strategy; the algorithmic path is the default for payout extraction.
---

# Discretionary and Hybrid Protocol

## Scope
The Prop Farm objective is algorithmic. Use this path only for setups that depend on discretion at the entry or confirmation step, and treat its evidence as weaker: it cannot be counted as holdout evidence and carries a low risk weight.

## Execution models
1. Fully automated (deterministic rules): default.
2. Semi-automated: a human confirms the trigger; code controls size, stop, trailing and invalidation.
3. Discretionary with automated risk guard: manual entries, hub-enforced stop, lot cap and kill-switch; only for low-frequency macro setups.
Check the firm profile: some firms restrict manual or semi-automated trading differently from EAs.

## Validation
1. Frozen rulebook written and timestamped before any logging: setup, trigger, stop anchor, target and exit, invalidation, instruments, sessions in exchange-local time.
2. Blind replay of at least 100 trades in chronological order without skipping days, spanning trending, ranging and expansion conditions (target mix 30/40/30), using data the trader has not seen for those dates. Every replayed trade is a registry entry.
3. Journal per trade: MFE, MAE, duration, slippage, screenshot reference; compute expectancy with a bootstrap interval after costs.
4. Anti-hindsight: if a rule cannot be shown to trigger using only information available when the bar was forming or closed, discard the trade.
5. Gate: expectancy lower bound > 0 after costs with N >= 100; otherwise reject.

## Risk harness
All manual and semi-automated trades pass through the hub risk layer: lot cap, stop required, daily internal ceiling with lock and confirmed flatten, consistency guard per the firm profile. No revenge-trading overrides.

## Output
Rulebook, replay log, journal statistics with intervals, decision, risk-harness test results.
