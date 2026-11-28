---
name: audit-performance-evidence
description: Audits the evidence behind strategy claims: recomputes statistics from raw trade ledgers, detects placeholder or copied catalog values, checks documents against evidence with a mutation-tested consistency checker, tests capital-invariance of replays and simulators, audits R definitions and drawdown measurement, and audits holdout use and selection bias. Use when any win rate, profit factor, expectancy, return, drawdown, pass probability or "certified" label needs to be trusted.
---

# Performance Evidence Audit

## 1. Recompute from raw
`python scripts/trade_stats.py --trades <ledger.json|csv> --map edge=<col> pnl=<col> [risk=<intended initial risk money col>] --out evidence/stats.csv --unit trades`
- State the unit: deals vs trades vs round trips (a deal ledger has entry and exit rows; use `--pnl-nonzero-only` for closing deals and say so).
- The script runs identity checks (net = GP - GL, PF = GP/GL, win rate, mean R = avg trade / median loss) and exits non-zero if any breaks.
- It reports two R definitions: stop_based (needs a per-trade risk column) and median_loss (a PROXY). If the ledger has no stop/risk fields, say that exact stop-based R is impossible, show dollar results as tested, and present results under a sensitivity range for the unknown true risk (true risk = s x median loss, s = 0.5 ... 2).
- Bootstrap CIs use a fixed seed (state it). Block-bootstrap by day or week when trades cluster.
- Report t-stat and whether the CI includes zero. Report top-1/2/3 trade share of net PnL and of gross profit (state the denominator). Concentration above half of profit is a finding.

## 2. Placeholder and copied-data scan
`python scripts/csv_placeholder_scan.py --csv <catalog.csv> --key <edge column> --pairs <is_col>:<oos_col> ... --ratio-pairs <is_pf>:<oos_pf> --out evidence/placeholder_findings.csv`
Leads: constant columns, repeated round values (for example the same PnL on many rows), paired columns identical (out-of-sample equal to in-sample), ratio clustering (OOS within +-5% of IS for most rows), one status label on all rows, mostly-empty columns. Trace each lead to the script or manual step that produced it. A statistic with no traceable source is `UNVERIFIED` and must not drive sizing, gating or labels.

## 3. Documents vs evidence
Write a mapping JSON from document column names to CSV columns and run:
`python scripts/doc_csv_consistency.py --csv evidence/stats.csv --docs <docs folder> --map mapping.json --mutation-test --report evidence/doc_mismatches.csv`
- The mutation test plants wrong numbers in a temporary copy and requires all to be detected. If it fails, the mapping or tolerances are too loose: fix the checker before trusting any "zero mismatches".
- Tolerance is an absolute difference in the units shown in the document. Check the coverage line: mapped CSV fields never found in the docs mean the check did not test them.
- A claims register must cover every numeric field in the documents (not only count, win rate, net, PF) and `verified` must be computed by the checker.

## 4. Replay and simulator audit
- Read the replay/simulator code and write the arithmetic from raw tester PnL to the reported return, step by step: reference capital, scale factor, 1R definition, sizing rule, compounding, locks.
- Capital invariance: `python scripts/capital_invariance.py --path <repo root> --func <module>:<function> --capitals 5000 10000 50000 100000 --keys return_pct max_dd_pct`. Sibling modes (sprint/harvest) must give identical percentage results for identical trades and risk; any difference must be explained by logged lock events.
- Drawdown: realized-only equity understates floating drawdown. Require a floating-DD estimate or a labeled conservative proxy (open trades marked at the largest historical loss). Day boundaries must use the firm's reset time and time zone.
- Pass criteria: the evaluation window (for example 30 days) must be applied over rolling start dates; a return over the whole sample is not a challenge result. Labels (PASS/QUALIFIED/CERTIFIED) must come only from a coded rule printed in the output; a row that fails the rule cannot carry the label.
- Concentration: results with the top-1/3/5 trades removed and with the best edge removed.
- Monte Carlo: inputs (in-sample catalog values or resampled trades), horizon, seed, number of runs (tails need >= 100,000), dependence handling, edge haircut; probabilities reported with upper bounds, never as exactly zero.

## 5. Holdout and selection audit
1. List every candidate evaluated on each holdout (the ledger of EA results, rejection folders, file times). Count K.
2. For each rejected candidate: which dataset decided the rejection (in-sample, walk-forward, 2026/holdout, unknown). `NO RECORD` if undocumented.
3. If all kept candidates are positive and nearly all rejected are negative on the holdout, either the holdout selected survivors or in-sample results predicted it; test the second with the Spearman correlation of in-sample vs holdout metric across candidates that have both. Report neutrally with N and p-value.
4. Timeline: holdout generation time, edge creation times, parameter/logic change times after the holdout (diff against backups; no git means file times and backups are the evidence).
5. Deflated Sharpe or Holm/BH at K, K = number of candidates in the holdout, and the claimed pool; state formula and inputs.
6. Treat the holdout as consumed for selection when 3-5 show it informed decisions; the clean test is forward data after pre-registration.

## 6. Dossier and report quality
Dossiers/reports written by a generator with generic text, or generated within seconds of each other, are findings. Every dossier needs verbatim code excerpts, real evidence rows, and `NOT AVAILABLE` where no source exists.

## Outputs
stats.csv, identity-check output, placeholder findings, doc mismatch report with mutation-test result, replay arithmetic, invariance results, concentration table, selection audit table and timeline, findings.
