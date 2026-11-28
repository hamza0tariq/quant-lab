---
name: quant-composite-strategy-builder
description: Protocol for combining several anomalies or edges into ONE higher-quality strategy (confluence, score ensembles, regime switching, session-clock composites) without creating an overfit. Use when the goal is better trades from multiple signals, not just more setups from more independent edges.
---

# Composite Strategy Builder

## Why it can work
Weak, genuinely independent signals combine: information ratio grows roughly with signal quality times the square root of the number of independent bets. A second anomaly can also condition the first (an interaction with a stated mechanism), or the combination can change the trade-frequency/precision trade-off in a way that suits prop rules (lower daily variance, steadier eligible profit).

## Why it usually fails
1. Searching combinations is a huge multiple-testing space: every pair or triple tried is a trial.
2. Signals built from the same price series (RSI + stochastic + moving average) are one signal counted three times.
3. A conjunction multiplies the probabilities of its parts: trade count collapses, confidence intervals widen, prop firms' minimum-activity rules are missed.
4. Interaction parameters and fitted weights add degrees of freedom.
5. Contamination: designing a combination after seeing a consumed holdout.

## Hierarchy of designs (prefer the top)
1. Portfolio of components at equal risk (the benchmark, not a composite).
2. Fixed-weight score ensemble: z-score each component, average with EQUAL pre-set weights, trade when the score passes a pre-set threshold (for example at least 2 of 3 agree).
3. Conditioning: component B gates component A only when a written mechanism says B changes A's payoff.
4. Regime or session switching: a different component per pre-defined state, with states defined without looking at PnL.
5. Fitted weights or learned models: last resort, requires nested validation and a larger sample.

## Procedure
1. Component eligibility: at most `max_components_composite` components; each has either passed the Lab gates on its own (net-of-cost CI) or has a strong a-priori mechanism written before testing.
2. Hypothesis (written before any test): what information B adds, who is on the other side, why the interaction exists, expected sign and size of the effect, and what frequency is acceptable.
3. Orthogonality diagnostics on Lab data only: correlation of signals, entry-time overlap (share of A's entries that coincide with B), return correlation on days both traded, performance of A when B is on vs off.
4. Pre-register: combination rule, thresholds, total free parameters (at most `max_free_parameters_composite`), evaluation windows, success criteria, and the benchmarks. Write to the trial registry with a timestamp. Every variant tried is a trial.
5. Evaluate inside nested walk-forward (filters and thresholds chosen on training folds only). Compare against three benchmarks with paired bootstrap on matched periods: (a) best single component, (b) equal-risk portfolio of the components, (c) placebo combination (B shifted in time or shuffled). The composite must beat (b) and (c) on the metrics that matter for payouts: daily Sharpe after costs, P(pass) and EV from the challenge simulator, trades per month, consistency-rule fit. Per-trade expectancy alone is not enough.
6. Sample size: at least `min_trades_promotion_oos` out-of-sample trades; otherwise label `LOW_N` and cap risk weight.
7. Holdout: the 2026 vault is consumed. A composite chosen with knowledge of vault results is contaminated. Its clean test is forward data after the pre-registration timestamp (demo, virtual and then micro-risk).
8. Capacity and rules: trades per month vs the firm profile's minimum days, session and news fit, consistency rule, correlation with the rest of the fleet.

## Applying it to the current fleet
Many edges share an underlying factor (for example eleven NAS100 edges plus SPX500 and US30). Treat edges in the same symbol and session as one family: share a risk budget, check entry overlap, and consider a single ensemble per family instead of separate trades. Group first, then test whether an ensemble beats the equal-risk family portfolio.

## Anti-patterns
Adding indicators until the equity curve smooths; weights chosen to maximize in-sample PnL; thresholds tuned to hit a target trade count; combining only edges that happened to win in the same period; reporting the best of many combinations without the trial count.

## Outputs
Pre-registration note; orthogonality table; benchmark comparison with CIs and trial count; fit-to-rules table for the target firm profile; decision (reject, forward test, or promote to demo) with reasons.
