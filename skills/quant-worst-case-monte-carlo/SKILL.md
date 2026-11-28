---
name: quant-worst-case-monte-carlo
description: Rule-exact Monte Carlo and challenge simulation for prop-firm accounts. Estimates breach probability, pass probability, payout probability and tail drawdown with proper uncertainty, using a firm profile and empirical joint trade series. Use for sizing decisions, cluster qualification and expected-value estimates.
---

# Worst-Case Monte Carlo and Challenge Simulation

## Inputs
1. Trade series in R or dollars with timestamps, from the validated edges, after costs. R = PnL / intended initial risk at the stop (logged per trade). If only a proxy exists (median loss), say so, show results as tested in dollars as well, and report a sensitivity over the true risk (true risk = s x proxy, s in 0.5, 0.75, 1, 1.5, 2).
2. Firm profile with exact definitions (daily basis and reset, trailing type, lock, consistency, minimum days, payout rules, time limit).
3. Sizing rule: one stated rule, identical to production (risk as a fraction of equity/buffer; compounding rule). Results in percent must be invariant to the starting capital; write a test that runs 5k, 10k, 50k and 100k and demands identical percentage outcomes.

## Simulation dimensions
Trade-order shuffle; stationary block bootstrap on DAILY portfolio PnL (preserves clustering and cross-edge dependence); fat-tailed shocks; execution-cost noise; regime-cluster stress (extended adverse periods); tail events including gaps; parameter uncertainty (resample the estimation sample and shrink expectancy by `edge_haircut_selection_bias` when the edge was selected on the same data). Dependence between edges comes from the empirical joint series; under stress raise same-asset-class correlation to at least `stress_correlation_floor_same_asset_class`. Diversification does not scale as 1/sqrt(N) unless correlations are measured near zero including in the tails.

## Runs and probabilities
Use at least `runs_tail` (100,000) paths for tail statistics: 10,000 runs leave about ten observations in the worst 0.1%. A simulation can never show a probability is exactly zero. With M runs and zero breaches the 95% upper bound is about 3/M. Report the point estimate AND the upper bound. Policy default: P(breach within one payout cycle) <= 2% with upper bound <= 3%, set before looking at results.

## Evaluation (coded rule, printed in the output)
Challenge or payout cycle: target, time window N trading days, daily and trailing limits, consistency, minimum days. Evaluate over rolling start dates across the sample (every trading day as a start) and over bootstrap paths. Report pass rate, median and P90 days to target, and the share of failures by cause (target not reached, daily loss, trailing, consistency, time). Label PASS or FAIL only by the printed rule. A return over the whole sample is not a result for a 30-day challenge.

## Drawdown measurement
Use floating drawdown, not closed-trade equity. Where intra-trade paths are unavailable, report a conservative proxy (open positions marked at their largest historical loss) and label it a proxy.

## Concentration
Report results with the top-1, top-3 and top-5 trades removed, with the best edge removed and with the largest asset family removed. If profits depend on a handful of trades the payout probability is fragile.

## Payout probability and EV
P(payout in window), expected number of payouts, expected net payout after split and fees, time to first payout, worst-case recovery time. Feed `prop-firm-payout-arbitrage`.

## Outputs
Tables with point estimates and uncertainty, the invariance test result, the sensitivity table, concentration table, assumptions list, and the explicit PASS/FAIL rule text.
