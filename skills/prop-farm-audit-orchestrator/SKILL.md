---
name: prop-farm-audit-orchestrator
description: Master skill for self-auditing the Prop Farm and Quant Lab inside the agent environment. Use when asked to audit, find bugs or issues, stress the system against many scenarios, verify fixes, or prepare the system for reliable prop-firm payout extraction. Runs a phased, evidence-based audit, calls the other audit-* skills and bundled scripts, ranks findings by payout impact, and drives a fix-and-regress loop without needing outside help.
---

# Prop Farm Audit Orchestrator

## Goal of every audit
Find every way the system can (a) breach a firm rule, (b) lose the account's buffer through a defect, (c) fail to produce eligible profit, (d) mislead the owner with wrong evidence, or (e) be controlled by someone else. Everything is judged by payout impact: a bug that cannot affect a rule breach, a payout, or trust in the numbers is Low.

## Ground rules (never skip)
1. Read-only first. Do not start/stop terminals or the backend, send orders, or touch production data. Run tests and scripts on temporary copies. Prove it: `python prop-farm-audit-orchestrator/scripts/snapshot_hashes.py snapshot --paths <prod db> <clusters.json> <logs dir> <.env> --out before.json` before, `... --out after.json` then `compare` after. Differences = audit violation: stop and report.
2. Every finding has evidence: file:function:lines, a command output, a failing test, or a CSV row. Leads from scripts are not findings until you have read the code or reproduced the behavior.
3. Never invent numbers; unknown stays `UNKNOWN`. Status words: `ENFORCED` (runtime code changes behavior), `SCHEMA ONLY` (field exists, nothing reads it), `LOG ONLY` (warns, does not block), `NOT IMPLEMENTED`, `UNVERIFIABLE` (say why), `PROPOSAL ONLY`, `AWAITING OWNER`. "Fixed" means: code path shown, a test that fails before and passes after, and no override (env file, DB setting, cluster config) defeating it; a security feature that is off when its secret is unset is fail-open, not fixed.
4. Report failures with the same prominence as successes. No promotional language.
5. Decide without asking when the choice is safe and reversible (conservative default, state the assumption). Ask the owner only for behavior changes that alter trades, sizing, limits or timing (Class B).
6. Resolve paths from environment variables (`QUANT_LAB_ROOT`, `PROP_FARM_ROOT`); never assume a user profile path.

## Modes
- quick (about 1 hour of work): phases 0, 1, 2, 3 (security + static), known-failure-pattern sweep, top-10 report.
- standard: all phases except full scenario execution; scenario plan generated and the top-risk scenarios executed.
- deep: everything, with pairwise scenario execution for all subsystems, differential tests, edge probes for every edge, and a regression run after fixes.
- regression (after fixes): re-run only the checks tied to fixed findings plus the known-failure sweep and the full test suite; compare to the baseline.

## Phases
0. Guard: snapshot hashes; record environment (machine, user, OS, Python, MT5 build, date); create `AUDIT/<date>/` with `findings.csv` (columns: id,severity,category,title,file,lines,scenario,evidence,impact,recommendation,status).
1. Inventory: map entry points, processes, sockets, config sources and precedence (env file, cluster JSON, DB settings, code defaults), data flows (feed -> store -> edges -> risk -> router -> slaves -> DB/logs/UI), and every place a number acts as a threshold. Write `inventory.md`.
2. Static scan: `audit-static-code-scan`. Triage every lead (confirm, refute, or mark unverifiable).
3. Security and control plane: `audit-execution-and-security` (routes, auth fail-open, binds, CORS, secrets, netstat evidence).
4. Time and data: `audit-time-data-integrity` (DST matrix, time-basis table, data-availability matrix, resampler and liveness tests).
5. Risk and rules: `audit-risk-rules-oracle` (differential tests of production risk logic against the oracle on boundary and random streams).
6. Strategy integrity: `audit-strategy-integrity` (lookahead, determinism, liveness, fail-closed, parity, time-shift for every edge).
7. Performance evidence: `audit-performance-evidence` (recompute stats from raw ledgers, placeholder scan, doc-vs-CSV check with mutation test, capital-invariance test, selection audit).
8. Scenario matrix: `audit-scenario-matrix` (generate pairwise plans per subsystem, execute what can be executed safely, record expected-vs-actual for each scenario).
9. Payout economics: use `audit-risk-rules-oracle/scripts/prop_mc.py` with the real firm profile to check that the reported pass/breach/payout probabilities are plausible and that fleet-level risk is accounted for.
10. Report: `python prop-farm-audit-orchestrator/scripts/findings_report.py findings.csv AUDIT_REPORT.md`; include coverage (scenarios planned/executed/passed/failed), unknown list, owner decisions needed.
11. Fix loop (only on confirmed findings): write a failing test first, change the smallest thing, run the full suite on temporary data, run the hash guard, then regression-check the finding. Class A (additive/behavior-preserving) may proceed; Class B needs owner approval with a before/after table.

## Severity (by payout impact)
- CRITICAL: can breach a firm limit, bypass a kill-switch, let an unauthenticated party control trading, lose or duplicate orders, or corrupt account state. Also any evidence defect that would lead to funding a losing strategy.
- HIGH: wrong signals, wrong size, wrong time basis, fail-open filters, silent failures in risk/execution paths, misleading reports.
- MEDIUM: degraded robustness (timeouts, retries, resource leaks), missing alerts, config ambiguity.
- LOW: maintainability, noise. INFO: inventory facts.
Rank within a severity by (probability of occurring in live operation) x (size of the loss in buffer or payout).

## Known failure patterns to sweep first
Read `references/known_failure_patterns.md` and test each against the current code. These patterns have already occurred in this system.

## Coverage discipline
Track coverage in `coverage.csv`: scenario ID, subsystem, planned, executed, expected behavior, actual behavior, result. A subsystem with no executed scenarios is reported as NOT COVERED, never as passing.

## Deliverables
`AUDIT_REPORT.md`, `findings.csv`, `coverage.csv`, `inventory.md`, `evidence/` (all outputs and scripts), hash guard proof, owner-decision list. Be concise.
