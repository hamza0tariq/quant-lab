---
name: quant-knowledge-evolution-ledger
description: Maintains the research ledger and the TRIAL REGISTRY used for multiple-testing control, holdout accounting and idea lineage. Use whenever an idea is ingested, a hypothesis is registered, any test is run, a candidate is rejected or promoted, or a report needs the number of trials K.
---

# Knowledge Ledger and Trial Registry

## Why the registry matters
Significance depends on how many things were tried. Without a complete count of trials, deflated Sharpe, Holm/BH and "survivor" claims are meaningless. The registry is the single record of K.

## Trial registry (append-only JSON lines at the path in the constants file)
One line per test run, including failures and abandoned ideas:
```
trial_id, parent_hypothesis_id, timestamp_utc, candidate_name, version, parameter_hash,
variant_of (if a parameter or filter variant), parameter_grid_size (configurations evaluated in this trial),
dataset (lab | vault | forward | other), period_start, period_end, data_source_and_broker,
stage (baseline | wfo | friction | holdout_read | montecarlo | forward),
sizing_basis, cost_model, n_trades (unit stated), net_expectancy, expectancy_ci, pf, outcome (reject | proceed | exploratory),
holdout_exposed (true/false), evidence_file, notes
```
Rules: nothing is edited or deleted; corrections are new lines referencing the old one. K for a family = number of distinct hypotheses and variants tested, with parameter sweeps counted by `parameter_grid_size` (report both "hypotheses" and "configurations").

## Rejection records
Every rejected candidate has a record with: phase, date, dataset used for the decision, metric and threshold, evidence file. "Rejected on the vault" and "rejected in-sample" are different facts; the record must say which. Records with no stated dataset are `NO RECORD` for selection-audit purposes.

## Idea ledger (`ingestion_ledger.json`)
Source ID, type (paper, champion system, video, own observation), author, date, extracted hypothesis ID, prior (peer-reviewed and replicated; practitioner claim; anecdote), status, linked trial IDs. Before registering a hypothesis, search the ledger and registry for duplicates and prior results.

## Lifecycle folders
candidate, discretionary_hybrid, validated, promoted_forward, forward_qualified, rejected (with failure log), retired (with decay evidence). Moving a strategy between folders requires the evidence file that justifies it and an entry in the registry.

## Holdout accounting
Maintain a holdout log: which candidates were read on which holdout and the outcome. When the log shows the holdout was used to select among candidates, mark the holdout `CONSUMED` in the constants file with the date.

## Reports from the ledger
K by family; holdout exposure list; survivors vs rejects with the dataset that decided each; time between registration and first holdout read.

## Knowledge base
Cross-reference findings in the knowledge base with a dated note and rebuild the index with the tooling in the lab; do not leave notes stating empirical results without a link to an evidence file.
