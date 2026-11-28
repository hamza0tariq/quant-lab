---
name: quant-tier1-validation
description: Walk-forward validation, significance testing and multiple-testing control for single edges. Use after an idea passes the raw baseline and before friction certification. Covers nested walk-forward (including filters), plateau analysis, long/short symmetry, cross-asset transfer, low-frequency handling and promotion thresholds.
---

# Tier-1 Validation

## Design
1. Folds: annual expanding folds on the Lab (train 2022, test 2023; train 2022-2023, test 2024; train 2022-2024, test 2025) as the headline. Edges with enough trades also report rolling quarterly folds. State fold count, purge and embargo (feature lookback plus holding time).
2. Nested selection: every choice made after looking at data (parameters, regime filters, session windows, long/short disabling, stop/target multiples) is made inside the training fold only. The final out-of-sample result must never include data used to choose a filter. Attaching filters after walk-forward on the full Lab invalidates the walk-forward.
3. Costs included at P75 spread plus commission and swap in every fold.

## Gates (all required)
1. Pooled out-of-sample trades >= `min_trades_promotion_oos`; otherwise label `LOW_N`.
2. Pooled OOS net expectancy with 95% bootstrap lower bound > 0 (block bootstrap by day or week to respect clustering).
3. WFE >= 0.50 AND mean OOS PF >= 1.10 AND at least two thirds of folds positive (an "or" lets noise through).
4. Plateau: evaluate the neighborhood of each parameter (+/- 20%); require the median neighborhood performance to be at least 0.85 of the chosen point and no net loss in the neighborhood median. Select by neighborhood average, not by the single best grid cell (winner's curse).
5. Multiple testing: report K (registry); require the deflated Sharpe probability >= 0.95 or a Holm/BH-adjusted p-value < 0.05 across the family. Give the formula and inputs.
6. Long/short: signal logic identical for both sides. Different exits or holding times per side are extra parameters: either fix them a priori from a stated mechanism or count them as parameters. Disabling the short side is a fitted choice and belongs inside the nested selection.
7. Cross-asset transfer with zero retuning, but on a DECORRELATED market. NAS100 to US30 or SPX500 is one factor, not independent confirmation. Prefer markets with a different driver or session; report the correlation of the two return series.
8. Free parameters <= `max_free_parameters_single_edge`.

## Low-frequency edges (< 80 trades per year)
Annual folds are too thin. Use the full multi-regime block with a permutation test (shuffle entry days within regime), require a longer history (10-14 years of daily data) or label `LOW_CONFIDENCE`: maximum risk weight, never counted as qualified. Do not promote on fewer than 30 OOS trades.

## Holdout
Do not read the vault. Promote to forward testing; the forward period after pre-registration is the holdout.

## Outputs
Fold table with N, expectancy, CI, PF, WFE; plateau heatmap summary; K and the multiple-testing result; long/short decomposition; transfer table with correlation; decision `REJECT | LOW_N | PROCEED TO FRICTION CERTIFICATION`.
