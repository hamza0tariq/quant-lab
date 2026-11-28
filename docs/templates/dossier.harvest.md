# VALIDATION DOSSIER — HARVEST TRACK: [STRATEGY_ID]

> Generated output (never hand-edited). One of two per-edge output files (plan §40):
> this Harvest dossier + `scorecard.harvest.json`. The Sprint pair
> (`dossier.sprint.md` + `scorecard.sprint.json`) is independent — verdicts never
> imply each other. Harvest = exit-geometry profile (2.5–3.0R, runners); prop-firm
> rules do NOT gate per-strategy validation (plan §33).

## Header

| Field | Value |
|---|---|
| strategy_id | |
| track | harvest |
| candidate_file | strategies/candidate/[STRATEGY_ID].md |
| descriptor_hash | |
| run_id | |
| code_commit | |
| data_catalog_id / data_checksum | |
| seed | |
| family_k_at_run | |
| run_at (UTC) | |
| registered_by | |

## Verdict

| Field | Value |
|---|---|
| verdict_harvest | QUALIFIED-HARVEST \| REJECTED-HARVEST |
| rejection_class | EDGE_FALSE \| IMPLEMENTATION_WRONG \| DATA_MISSING \| WRONG_MARKET_OR_TIMEFRAME \| COST_KILLED \| LOW_N \| (null if qualified) |
| status_harvest (ledger) | candidate \| qualified \| rejected \| retired |

`EDGE_FALSE` closes only this track. One track's verdict never changes the other's.

## Edge Brief check (plan §30)

- Mechanism as declared in candidate:
- Expected signature vs observed (session / regime / direction / holding):
- Ablation result (key condition removed → edge degrades?):
- Fixed-vs-tunable respected (no mechanism-fixed element was grid-searched):

## Harvest geometry under test

| Field | Value | Source (candidate / derived_from_constants) |
|---|---|---|
| target_rr | | |
| stop | | |
| max_holding_bars | | |
| flat_time (IANA) | | |
| risk_pct_of_buffer | | |

## Results (numbers only from tool outputs — plan §21)

### Raw baseline + directional asymmetry (long vs short)

### Walk-forward (nested selection; fold table: N, expectancy R, CI, PF, WFE)

### Pooled OOS hurdles (AND-gates from constants)

### Plateau / parameter surface

### Multiple testing (K family, DSR or Holm/BH)

### Friction (per-bar spread P75, commission, swap, gap-through-stop, latency)

### Monte Carlo (seeded; drawdown distribution in R — informational, non-gating)

### Mechanism signature splits (regime/session)

## Reproducibility record

- code_commit / data_checksum / seed / job spec hash:
- Re-run command:

## UNKNOWN list

Every quantity that could not be produced is listed here as UNKNOWN — never estimated.
