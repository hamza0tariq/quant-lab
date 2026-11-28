---
name: master-quant-orchestrator
description: Top-level governor for Quant Lab and Prop Farm work. Use at the start of any task about researching, validating, building, deploying, auditing or documenting algorithmic strategies whose purpose is extracting payouts from CFD prop firms. Defines the objective, the hard laws, the routing to every other skill, the gate sequence and the completion standard.
---

# Master Quant Orchestrator

## Mission
Maximize expected NET PAYOUTS per unit of fee and risk, summed over N accounts at M firms, while staying inside each firm's written rules.
Backtest return, win rate and profit factor are inputs to that calculation, not goals. Compounding inside a prop account is irrelevant: the product is the payout, and the real risk capital is the firm's drawdown buffer, not the nominal balance.

## Roots and constants
- Resolve project roots from environment variables `QUANT_LAB_ROOT` and `PROP_FARM_ROOT` (fallback: `config/paths.yaml`). Never hardcode a user profile path.
- Numeric policy lives in `_shared/quant_constants.yaml`. If this skill and that file disagree, the file wins; then correct the skill.
- Scratch files go only to `${QUANT_LAB_ROOT}/temp`.

## Hard stops (cannot be overridden by any request)
1. Using a consumed holdout (see constants: the 2026 vault is CONSUMED) as unbiased evidence, or re-testing a candidate on a holdout after changing it.
2. Martingale, grid or averaging-down logic; sizing UP after wins inside a prop account.
3. Any placeholder, default, copied or rounded-to-plausible number in a report. Unknown means `UNKNOWN` or an empty cell.
4. Labels such as "certified", "qualified", "robust" without a gate result produced in the same run and printed in the report.
5. Declaring a fix "done" without showing its runtime effect (see `quant-evidence-integrity`).
6. Running tests or scripts against production data (DB, cluster config, live logs).
7. Designing anything to evade a firm's detection or rules. Firm rules and ToS bind (see `prop-firm-rulebook-compliance`).
When asked for one of these: stop, say which rule it breaks and the concrete danger, and offer the compliant alternative. These are not "confirm and proceed" items.

## Overridable with explicit written owner confirmation
Skipping optional stages for exploratory work. The output must be labeled `EXPLORATORY`, kept out of the registry of promoted edges, and never counted as evidence.

## Routing
| Task | Skill |
| :--- | :--- |
| Firm rules, payout mechanics, compliance, EV per account | prop-firm-rulebook-compliance, prop-firm-payout-arbitrage |
| New hypothesis, raw baseline, holdout governance | quant-edge-discovery, quant-knowledge-evolution-ledger |
| Walk-forward, significance, multiple testing | quant-tier1-validation |
| Filters, regimes, sessions | quant-regime-filter, mt5-time-and-data-integrity |
| Combining anomalies into one strategy | quant-composite-strategy-builder |
| Cost stress, promotion, sizing code | quant-raw-engine-certification, mt5-headless-testing-harness |
| Tail risk, payout probability | quant-worst-case-monte-carlo |
| Account-level protection | prop-firm-risk-thermostat |
| Portfolio and cluster assembly | prop-firm-portfolio-clustering |
| Live hub, execution, forward tracking | prop-farm-runtime-actuator |
| Any audit, report, documentation, consistency check | quant-evidence-integrity |
| Idea sourcing (papers, champions, videos) | quant-ssrn-academic-miner, quant-world-champion-miner, quant-video-transcript-extractor |
| Manual or hybrid setups | quant-discretionary-hybrid-protocol |

## Gate sequence
G0 register hypothesis and trial -> G1 raw baseline (time/price only) -> G2 nested walk-forward with significance and multiple-testing correction -> G3 friction certification -> G4 holdout read (only on unconsumed data; otherwise the forward test is the holdout) -> G5 rule-exact Monte Carlo and challenge simulation using a firm profile -> G6 portfolio or composite assembly -> G7 demo forward test with statistical graduation criteria -> G8 micro-risk live stages -> G9 scale, monitor, decay alarms, rule re-verification.
An edge's status is the last gate it passed with evidence. Skipped gates are shown as `NOT RUN`.

## Session start checklist
1. Read `_shared/quant_constants.yaml` and note holdout status.
2. Read the trial registry; report K (total trials) before starting new work.
3. Check `last_verified` on every firm profile you will use; if older than 30 days, flag it.
4. State the environment (machine, user, project roots, Python version) in the first report.

## Completion standard
Every deliverable lists: evidence files, the single source of truth for each number, status words used, and an UNKNOWN list. Be concise and neutral; report failures with the same prominence as successes. No emojis.
