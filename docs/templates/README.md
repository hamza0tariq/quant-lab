# Per-track output templates (plan §40)

Every validation run produces **two independent output pairs** per edge:

| Track | Dossier | Scorecard | Verdict values |
|---|---|---|---|
| Sprint (0.50–0.70R) | `dossier.sprint.md` | `scorecard.sprint.json` | `QUALIFIED-SPRINT` / `REJECTED-SPRINT` |
| Harvest (2.5–3.0R) | `dossier.harvest.md` | `scorecard.harvest.json` | `QUALIFIED-HARVEST` / `REJECTED-HARVEST` |

Outputs are generated (never hand-edited), named by candidate id + track, stored with the
edge's results (Drive outputs + ledger export mirror), each carrying the reproducibility
record (code commit, data checksum, seed, job spec hash).

## Ledger schema note (independent lifecycles)

The ledger tracks each track separately:

- `status_sprint` ∈ candidate / qualified / rejected / retired
- `status_harvest` ∈ candidate / qualified / rejected / retired
- `verdict_sprint`, `verdict_harvest` + per-track `rejection_class`
  (EDGE_FALSE | IMPLEMENTATION_WRONG | DATA_MISSING | WRONG_MARKET_OR_TIMEFRAME |
  COST_KILLED | LOW_N)

All four combinations are valid (both qualified; one qualified + other rejected/retired;
both rejected). `EDGE_FALSE` closes only its own track. Retirement is per track.
Cluster assembly (G6+) draws Sprint clusters only from `QUALIFIED-SPRINT` and Harvest
clusters only from `QUALIFIED-HARVEST`; prop-firm rules apply at cluster level only (§33).

## Phase 1 acceptance test (must demonstrate)

On sample edges, all verdict combinations:
1. both tracks qualified;
2. Sprint qualified + Harvest rejected;
3. Harvest qualified + Sprint rejected;
4. both rejected —
with per-track status transitions in the ledger and no cross-track interference.
