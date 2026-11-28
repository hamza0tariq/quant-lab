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

## Mateo top doctrine (binding; audit A-3 / D-01)
Mateo's approach is the top doctrine for all Sprint/Harvest evaluation. Load `docs/MATEO_DOCTRINE.md` (distilled rules + locators) and the `mateo:` block in `_shared/quant_constants.yaml` before any prop-intended validation. Never load the 726 transcripts in bulk; trace a rule to its locator on demand.
- **Mateo-first routing:** any candidate declaring a Mateo source, physical anchors, Sprint/Harvest geometry, or prop intent is routed through the Mateo gates first (`quant_core/validation/mateo_gates.py`: anchor pre-filter, maker-vs-taker parity, asymmetric MFE profile) before generic Tier-1 validation. A non-Mateo edge is validated as a non-Mateo edge and labelled as such; it is never dressed in Mateo provenance.
- **`mateo_conformant` tag:** assigned at **G0** when the candidate declares (a) physical anchors only (CME midnight open / session VWAP / 0.30×ATR noise envelope), (b) Mateo geometry (Sprint 0.50–0.70R or Harvest 2.5–3.0R, or a declared native geometry per plan §41), and (c) the post-discovery session (11:00–15:30 America/New_York, or a declared ORB/overnight exception) with maker-limit + 2–3 bar TIF execution. Re-checked at **G6**: a Mateo cluster holds at most 3 engines with pairwise ρ ≤ 0.25 and distinct drivers. The tag is computed from declared fields + gate results, never self-declared alone; missing fields = `UNKNOWN`, never conformant by default.
- Sprint-labelled edges must pass all three Mateo gates; for other edges the gates are reported, not binding. Prop-firm rules (DD %, daily loss, consistency, challenge target) never gate a single strategy (plan §33); they apply at cluster level (G6+) only.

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
Mateo-first: resolve the `mateo_conformant` tag (above) before picking a row. Prop-intended or Mateo-sourced work loads `docs/MATEO_DOCTRINE.md` + the `mateo:` constants block first, then the row's skill.

| Task | Skill |
| :--- | :--- |
| Mateo doctrine, Sprint/Harvest geometry, anchors, maker/TIF, cluster ρ | `docs/MATEO_DOCTRINE.md` + `mateo:` block in `_shared/quant_constants.yaml` + `quant_core/validation/mateo_gates.py` |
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
G0 register hypothesis and trial (assign `mateo_conformant` tag from declared anchors/geometry/session; run anchor pre-filter) -> G1 raw baseline (time/price only) -> G2 nested walk-forward with significance and multiple-testing correction -> G3 friction certification (incl. maker-vs-taker parity + asymmetric MFE profile for Sprint-labelled edges) -> G4 holdout read (only on unconsumed data; otherwise the forward test is the holdout) -> G5 rule-exact Monte Carlo and challenge simulation using a firm profile (reported per strategy; gating only at cluster level, plan §33) -> G6 portfolio or composite assembly (Mateo clusters: ≤3 engines, ρ ≤ 0.25, distinct drivers; re-check `mateo_conformant`) -> G7 demo forward test with statistical graduation criteria -> G8 micro-risk live stages -> G9 scale, monitor, decay alarms, rule re-verification.
An edge's status is the last gate it passed with evidence. Skipped gates are shown as `NOT RUN`.

## Session start checklist
1. Read `_shared/quant_constants.yaml` and note holdout status.
2. Read the trial registry; report K (total trials) before starting new work.
3. Check `last_verified` on every firm profile you will use; if older than 30 days, flag it.
4. State the environment (machine, user, project roots, Python version) in the first report.

## Completion standard
Every deliverable lists: evidence files, the single source of truth for each number, status words used, and an UNKNOWN list. Be concise and neutral; report failures with the same prominence as successes. No emojis.
