---
name: prop-firm-portfolio-clustering
description: Assembles validated edges into clusters and account squads with measured dependence, family risk budgets and evidence-weighted sizing. Use when choosing which edges run together, setting cluster risk, assigning edges to accounts, or judging whether a portfolio is truly diversified.
---

# Portfolio Clustering and Account Squads

## Eligibility
An edge enters a cluster only with: a status of at least `PROMOTED_TO_FORWARD`, a complete data-availability matrix and time-basis record, a firm profile compliance result, and a registry entry. Edges with `LOW_N`, `TIME_BASIS_UNVERIFIED`, `PARITY_UNVERIFIED` or negative evidence get zero or capped weight and are excluded from any "qualified" cluster label.

## Measuring dependence (not just daily correlation)
1. Daily PnL correlation computed on days where BOTH edges traded, and the full-series version; report the number of active days per edge. Sparse series produce near-zero correlation by construction, so a mean pairwise correlation near zero proves nothing alone.
2. Entry overlap: share of trades open at the same time in the same direction.
3. Tail dependence: co-movement on each pair's worst days; stressed correlation.
4. Factor map: group edges into families by underlying driver (NAS100, SPX500 and US30 are one US-equity-index family; gold is its own; USDJPY is a rate/risk-sentiment family). Family exposure, not edge count, drives risk.
5. Diversification credit only for pairs with overlap-adjusted |r| <= 0.30 and no tail co-movement flag; the hard cap on any pair is 0.60.

## Risk budgeting
1. Budget by family: no family above `max_risk_share_per_asset_family` of total risk.
2. Weight edges by evidence quality, for example proportional to the lower confidence bound of expectancy, capped, with zero weight when the bound is below zero; shrink estimates toward zero when selected on the same data. Do not give the most weight to the edge with the fewest trades.
3. Cap simultaneous open risk per account and per fleet; same-direction positions in one family count together.
4. Use equal risk contribution only with shrunk covariance estimates; report sensitivity.

## Qualification of a cluster
A cluster is judged by the rule-exact challenge simulation (`quant-worst-case-monte-carlo`): rolling-start pass rate, breach upper bound, EV under the firm profile, concentration tests, with the capital-invariance test passed. Report results per cluster under each R assumption. Labels come only from the printed rule.

## Account squads
1. Assign edge mixes per account deliberately (for example different families per account) subject to firm policy; never to disguise prohibited duplication.
2. Same-broker, same-signal accounts breach together: model them as one position for fleet risk.
3. Evaluation accounts and funded accounts use separate clusters with their own parameters from the firm profile.
4. Record, per cluster, accounts, firm profile, edge list with versions, risk per edge, effective ceilings and their buffer to the firm limits.

## One execution path
The cluster definition must be executed by one canonical engine. If both a Python hub and compiled MQL5 portfolio EAs exist, designate which is production and test parity between them, or retire one. Duplicate implementations of thresholds (thermostat, session logic) drift apart.

## Outputs
Dependence table (full, active-day, overlap, tail), family exposure table, weights and rationale, cluster challenge-simulation report, squad assignment sheet, list of excluded edges with reasons.
