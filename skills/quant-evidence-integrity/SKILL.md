---
name: quant-evidence-integrity
description: Standards for producing trustworthy audits, reports, catalogs and documentation about strategies and the Prop Farm system. Use whenever writing or reviewing any report, scorecard, catalog, dossier, changelog, test result or "fixed" claim. Prevents placeholder numbers, copied statistics, templated narrative, contradictory documents, hollow consistency checks and false "fixed" labels.
---

# Quant Evidence Integrity

These rules exist because earlier packages contained placeholder statistics, out-of-sample values copied from in-sample, documents that contradicted their own evidence, and a consistency check that could not fail.

## 1. Numbers
1. One source of truth per metric: a CSV or script output produced in the current run. Documents quote it; they never restate from memory or from older documents.
2. Unknown stays unknown: write `UNKNOWN` or leave the cell empty. Never fill with a constant, a default, a copy of another column, or a round number.
3. State the unit of every count: deals, trades, or round trips. State the period, sizing basis, cost assumptions and R definition next to every performance number.
4. Run identity checks on every table and fail the run if any breaks: net = gross profit - gross loss; PF = GP/GL; win rate = wins/trades; mean R = mean PnL / risk unit; shares sum to what they claim; counts reconcile across tables.
5. Flag suspicious uniformity: identical values across many rows (same max DD, same Calmar, same PnL), OOS equal to in-sample, walk-forward ratios clustered near 1.0, a blanket pass status. Treat as a defect until traced to a source.

## 2. Writing
1. Prose is written by the analyst after reading the code and the evidence. Scripts may generate tables only. A generator that writes every dossier in seconds with generic text is forbidden.
2. Every statement about code cites file, function and line range. Every statement about behavior cites a test or a command output.
3. Neutral language. Losses, negative expectancy and insignificance get the same prominence as gains.

## 3. Status vocabulary
`ENFORCED` (runtime code changes behavior), `SCHEMA ONLY` (field exists, nothing reads it), `LOG ONLY`, `NOT IMPLEMENTED`, `UNVERIFIABLE` (say why), `PROPOSAL ONLY`, `AWAITING OWNER`.
"Fixed" requires: the code path, a test that fails before and passes after, and proof that no override (environment file, DB setting, cluster config) defeats it. A default changed under an override is NOT fixed. A security feature that is off when a secret is unset is fail-open and must be reported as such.

## 4. Consistency checking
1. Build the checker to parse every numeric table cell in every document and compare it with the evidence file within a stated tolerance. A checker that covers only a few fields must say so.
2. `verified` columns are computed, never typed.
3. Mutation test: before trusting a checker, plant at least five deliberate errors (one of each field type) in a temporary copy and show the checker flags all of them. Save the output.
4. After any correction, re-run the checker and re-read the changed documents.

## 5. Tests and environments
1. Tests and scripts run on temporary copies. Record SHA-256 of the production DB, cluster config, environment file (hash only) and logs before and after; they must be identical.
2. Record the environment in every report: machine, user, project roots, Python version, date. Absolute paths with a user name are defects.
3. Tests that assert behavior must derive their expected values from the approved rule, not from the current output. Never edit an assertion just to make a test pass.

## 6. Liveness and fail-closed
For every edge and filter, test what happens when required data is missing or stale: it must return no signal and log a reason (fail-closed). Also run a liveness test: replay recorded bars through the live code path and count signals. An edge that never fires is reported as `NEVER FIRES IN TEST`, with the cause.

## 7. Report skeleton
Environment; sources and evidence files; findings ranked by severity with evidence; what was verified vs not; unknown list; owner decisions needed. Nothing else.
