---
name: audit-scenario-matrix
description: Generates and executes scenario-driven test plans across time, market, data, account state, firm rules, execution failures, system failures, signals and security conditions, with expected behavior for each. Use to make sure the system is tested against many combinations of conditions (pairwise coverage) rather than a few happy paths.
---

# Audit Scenario Matrix

## Purpose
Most live failures are combinations: a gap during a daylight-saving week with the account near its ceiling while an order is rejected. This skill produces a compact plan that covers every PAIR of conditions across chosen dimensions, plus boundary cases and known failure patterns, and records expected vs actual behavior.

## Procedure
1. Pick the subsystem and dimensions (see `references/scenario_catalog.json`; extend it, never delete):
   - Risk engine: time, market, account_state, account_size, firm_profile, signal
   - Execution: execution, signal, system, account_state
   - Data/feature store: data, time, market, edge_type
   - Control plane: security, system
   - Whole-flow smoke: time, market, execution, system
2. Generate the plan: `python scripts/gen_scenarios.py --catalog references/scenario_catalog.json --dims time market account_state execution --mode pairwise --out plan_risk.csv --with-boundaries` (use `--mode singles` for one-at-a-time sweeps). The tool proves coverage of every value pair; verify the count it prints.
3. For each row, write the expected behavior BEFORE running (see `references/scenario_playbook.md` for the correct behavior per condition). Expected behavior comes from the firm profile and the design rules, not from what the code currently does.
4. Execute safely: on temporary data copies, with fake/mocked clocks, recorded bars or synthetic bars, a fake broker/slave that returns scripted retcodes, and a test client for the API. Never against live terminals or production data (hash guard).
5. Record in `coverage.csv`: scenario_id, subsystem, dimensions, expected, actual, result (PASS/FAIL/NOT RUN/NOT EXECUTABLE), evidence file. NOT EXECUTABLE needs a reason and a proposed harness.
6. Every FAIL becomes a finding (severity by payout impact) with the scenario ID.
7. Increase depth for the highest-risk areas: re-run pairwise with an added dimension, or run triples for execution x account_state x firm_profile when failures cluster.

## Rules for writing scenarios
- State initial state, injected condition, expected observable (order sent or blocked, size, lock state, log line, DB row), and the rule it protects.
- Include the boundary neighbors: exactly at the limit, one tick before, one after; second before and after a reset; first and last bar of a session.
- Use the account sizes the owner actually runs (for example 5k and 10k) because minimum-lot effects vanish at 100k.
- Run the same scenario under at least two firm-profile variants when the rule differs (daily basis start_balance vs higher_of; trailing fixed-dollar vs percent-of-peak).

## Outputs
`plan_*.csv`, `coverage.csv`, findings for FAIL rows, and a coverage summary per subsystem (planned/executed/passed/failed/not executable).
