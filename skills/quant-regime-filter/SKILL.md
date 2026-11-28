---
name: quant-regime-filter
description: Hypothesis-driven regime, volatility and session filters for validated edges, with nested validation and fail-closed implementation. Use when deciding whether an edge needs a filter, designing a session window, classifying market state, or gating on a higher timeframe.
---

# Regime and Session Filters

## Philosophy
Every filter adds degrees of freedom. A filter is allowed only if (1) a written mechanism says why the edge works inside the state and fails outside it, (2) it is discovered and tuned inside the training folds of the walk-forward (see `quant-tier1-validation`), and (3) it improves out-of-sample results by more than noise. "No filter" is a valid and often the best outcome. There is NO mandatory three-filter stack: macro trend, regime state and session window are options to consider, each earning its place with evidence.

## Procedure (sequential, each step inside the training folds)
1. Session and time profile: decompose expectancy by exchange-local hour. If it is uniform, do not force a window. If concentrated, restrict entries to that window defined in exchange-local time (see `mt5-time-and-data-integrity`).
2. State profile: match the edge to a mechanism (breakout, squeeze, drift, mean reversion), then check expectancy by state. Gate out a state only if its training expectancy is negative with an interval below zero AND removing it improves out-of-sample results.
3. Volatility profile: quartiles of realized volatility. Use it to block extreme states or reduce size; never to upsize on prop accounts (clamp in constants: 0.50 to 1.00).
4. Higher-timeframe gate: choose the HTF at 4x-16x the entry timeframe when a trend mechanism exists; binary gate with a small buffer; disabled for short-horizon bidirectional mean reversion that is profitable on both sides.
5. Friction ceiling: abort when spread plus expected slippage exceeds 5% of the stop distance.

## State taxonomy (fixed definitions before testing)
Trend, range, compression, expansion, high volatility, low volatility, transition, unknown. Define each with explicit thresholds that do not overlap and add hysteresis so states do not flicker (for example an ADX bands 20/25 with a hold period). Classifier confidence is only meaningful if defined: for a rule-based classifier use "indicators agree" fractions or distance-to-threshold, and state the rule. Unknown or unstable state means no new entries.

## Fail-closed implementation
Every filter must return no signal and log a reason when its input data is missing, stale or has insufficient history. A guarded filter that is skipped when data is absent turns the validated strategy into a different, unvalidated one. Test with empty and short histories.

## Prohibitions
Do not mandate a take-profit on a drift or time-exit edge just because a template says so; the exit that was validated is the exit that trades. Do not stack indicators that are transformations of the same price series as independent confirmation. Do not tune filters on the full Lab after walk-forward. Do not hardcode server hours or fixed-UTC hours for sessions that follow daylight saving.

## Regime-transition stress
Replay the stretches around known transitions (compression to expansion, calm to shock). Report maximum drawdown and detection lag as measurements, compared against the firm profile's internal ceiling, not against an arbitrary 2%.

## Outputs
Filter decision per edge (none, or the specific filter with mechanism), training and OOS comparison with and without the filter, the data-availability and fail-closed test results, and the registry entries for every filter variant tried.
