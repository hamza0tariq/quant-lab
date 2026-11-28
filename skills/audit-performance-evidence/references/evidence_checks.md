# Evidence checks: quick reference

## Numbers that must reconcile
- Records = deals or trades? Total records across edges = file total. Cluster trades = sum of its edges' trades after documented gating only.
- Net PnL of a cluster in dollars as tested = sum of edge net PnL for the same trades.
- Return % = net PnL / capital base used for sizing (state the base). Sibling modes use the same base.
- Mean R recomputed = average PnL / risk unit. Top-N share = sum of top N / net PnL (or gross profit) with the denominator stated; it can exceed 100% of net when losses are large.

## Red flags
OOS statistics equal to in-sample; walk-forward ratios all near 1.0; identical max drawdown or Calmar across rows; same PnL on many rows; PF inconsistent with win rate x payoff ratio for fixed-exit strategies (gross PF about WR x RR / (1 - WR); large gaps need an explanation such as time exits or costs); status PASSED on every row; return of 8% over ten months called a 30-day pass; zero probabilities; dossiers identical except names.

## Minimal statistical hygiene
Stop-based R when available; bootstrap CI with seed; t-stat; sample size warning below 30 (promotion needs more); multiple-testing correction with K; placebo test for time-based edges; costs at P75 spread; forward data as the clean holdout.
