# Quant Lab — a mechanical, agent-agnostic strategy-validation lab

Quant Lab is an open-source framework for **validating trading-strategy
hypotheses with institutional-grade statistical discipline**. It is a
research and validation lab only: there is no live-trading or
order-execution code in this repository, by design.

It is built to be **agent-agnostic**: the same lab can be operated by a
human, by Claude Code, by Antigravity, by Gemini, or by any other coding
agent, interchangeably and mid-task, because all state lives in shared,
boring storage (Git + local files) and every participant follows the same
written rulebook (`AGENTS.md`) and the same numeric policy
(`skills/_shared/quant_constants.yaml`).

The core idea: **a deterministic engine computes; agents and humans never
hand-calculate.** Every candidate strategy is a structured,
schema-validated spec; every verdict comes from numeric gates applied to
tool outputs; every run records its code commit, dataset version,
parameters, and seed so results are reproducible and auditable.

---

## The pipeline

```
  SOURCES                KNOWLEDGEBASE              HYPOTHESIS
  papers, videos,   ──▶  captured, normalized,  ──▶  written as a
  books, discussions     graph-indexed notes         CandidateSpec v6 file
                                                            │
                                                            ▼
  VERDICTS               MECHANICAL VALIDATION        EDGE BRIEF GATE
  dual-track        ◀──  deterministic engine    ◀──  mechanism, provenance,
  dossiers +             runs the gates;              expected signature,
  scorecards             agents only orchestrate      falsification (mandatory)
```

1. **Knowledgebase.** Research material (academic papers, video
   transcripts, book notes, lab findings) is captured with canonical
   frontmatter, deduplicated by content hash, normalized, enriched with
   links to candidate IDs, and indexed into a queryable graph
   (`tools/kb_capture.py`, `tools/kb_normalize.py`, `tools/kb_query.py`,
   graph rebuild via `graphifyy`). The knowledgebase is the lab's memory:
   where an idea came from, what was claimed verbatim, and what later
   validation said about it.
2. **Hypothesis → candidate.** An idea becomes a **CandidateSpec v6**
   file: one Markdown file per strategy with typed YAML frontmatter —
   rules, sessions (IANA timezones, DST-aware), cost model, parameter
   grids, and a mandatory **Edge Brief**. No results, metrics, or verdicts
   are ever stored in a candidate file; malformed candidates fail closed
   at schema validation before any computation happens.
3. **Edge Brief gate.** Every candidate must state, before testing: the
   mechanism (why should this make money, who is on the other side), a
   driver class from a fixed taxonomy, verbatim source provenance with a
   locator, the expected signature (when the edge should and should not
   appear), falsification conditions, and which parameters are fixed vs.
   tunable. This exists so an agent (or human) can never silently
   "improve" an edge into a different one during testing.
4. **Mechanical validation.** The deterministic engine
   (`quant_core/`) evaluates the candidate against registered candle
   data. Agents submit structured, schema-validated **job specs**; they
   never compute numbers themselves. Unknown quantities stay `UNKNOWN`
   in outputs — the engine never fabricates a number to fill a field.
5. **Dual-track verdicts.** Every edge is judged twice, under two
   independent geometry profiles — a short-horizon **Sprint** profile and
   a longer-horizon **Harvest** profile — producing two dossiers and two
   scorecards with independent lifecycles
   (`candidate / qualified / rejected / retired` per track). One track's
   verdict never contaminates the other's. Rejections carry a structured
   taxonomy (`EDGE_FALSE`, `COST_KILLED`, `LOW_N`, `DATA_MISSING`,
   `IMPLEMENTATION_WRONG`, …); only `EDGE_FALSE` permanently closes an
   edge. Verdicts feed back into the knowledgebase entry that spawned the
   candidate.

## Who does what

| Participant | Role in the pipeline |
|---|---|
| **Knowledgebase** | Long-term memory: sources, verbatim claims, candidate links, verdict feedback. Queried by snippet (`kb_query`) — never bulk-loaded. |
| **Agents** (Claude Code, Antigravity, Gemini, Muse, …) | Research, hypothesis drafting, candidate authoring/review, job-spec preparation, result interpretation. Bound by `AGENTS.md` + `quant_constants.yaml`; numbers only from tool outputs; validation runs require explicit owner approval. |
| **Skills** (`skills/*/SKILL.md`) | Task playbooks shared by every agent surface: orchestration, validation, edge discovery, transcript/paper mining, audits, portfolio clustering. One source, loaded on demand (Tier 0/1/2 context budget — see `docs/CONTEXT_BUDGET.md`). |
| **Tools** (`tools/`) | Deterministic CLIs: candidate schema validation, dual-track runner, catalog ingest, KB pipeline, audit recomputation, ledger export/restore. |
| **Engine** (`quant_core/`) | The only component allowed to produce numbers: evaluators, friction model, statistical gates, holdout-vault governance, ledger. |
| **Control plane** (`control_plane/` + `web_dashboard/`) | FastAPI API, MCP server, and browser dashboard over the same engine and ledger — for humans and agents alike. Runs locally (see Quickstart). |
| **Owner** | Approves every validation run, owns the private data, makes final lifecycle decisions. |

## The mechanical approach

These rules are enforced in code, not by convention:

- **Deterministic engine decides.** Agents orchestrate and interpret;
  they never calculate. A number that did not come out of a tool does not
  exist.
- **Structured job specs.** Every run is a schema-validated spec
  (candidate, tracks, variants, seed). Variants — direction splits,
  order types, time-in-force values, sibling instruments — are declared
  up front and **all count toward the trial count K**.
- **Fail-closed gates.** Missing data, undeclared timezones, malformed
  specs, or exhausted holdout budgets stop the run. Nothing defaults
  silently.
- **Reproducibility records.** Each run stores code commit, dataset
  version/checksum, full parameter set, and RNG seed; an audit tool can
  recompute any verdict from its record.
- **No results in candidate files.** Candidates describe hypotheses;
  dossiers and scorecards (separate artifacts) carry outcomes.

## Quantitative correctness

The validation pipeline is designed to make false positives hard:

- **Nested (purged) walk-forward selection** — parameters are chosen
  inside training folds only; the outer folds are never touched during
  selection. No look-ahead, no selection on the test set.
- **Deflated Sharpe Ratio (DSR)** as the single statistical gate, fed an
  **honest K**: every variant ever tried in the family — including
  rejected ones, direction splits, and order-type variants — counts
  toward the multiple-testing correction, with **Holm** and
  **Benjamini–Hochberg** control across families.
- **Real friction, always.** Per-bar spreads (converted from broker
  points via the catalog's `point_size`), commissions, swap including
  triple-Wednesday, gap-through-stop fills, and latency are modelled
  before any expectancy is reported. Gross expectancy that does not
  survive costs — and a 1.5× cost-stress test — is rejected.
- **Dual-track geometry.** Sprint (0.50–0.70R target geometry) and
  Harvest (2.5–3.0R) profiles judge the same edge under two different
  payout shapes, with independent verdicts. Native geometry outside
  those bands is still tested as-is and judged on robustness, not band
  membership.
- **Holdout vault discipline.** A governed vault epoch with a hard access
  budget; while the current epoch is consumed, `QUALIFIED` is
  structurally unreachable and the best attainable label is
  `FORWARD_TEST_PENDING`. The vault cannot be peeked at to rescue a
  failing candidate.
- **Timezone integrity.** Candles are stored in UTC; every dataset must
  declare its source timezone at ingest or ingest refuses it; sessions
  are IANA-timezone, DST-correct; futures-sourced candidates get a
  ±1h/±2h session-offset sensitivity test.
- **Rejection taxonomy.** A rejection says *why* (`EDGE_FALSE` vs.
  `COST_KILLED` vs. `IMPLEMENTATION_WRONG` vs. `DATA_MISSING` …) so a
  good edge is never buried by a bad implementation, and a bad edge is
  never resurrected by wishful re-testing.

## Repository map

| Path | What it is |
|---|---|
| `quant_core/` | Deterministic validation engine: evaluators, friction, statistics, vault, ledger |
| `control_plane/` | FastAPI API + MCP server + job queue + chat router |
| `web_dashboard/` | Browser UI: candidates, runs, dossiers, ledger, knowledgebase |
| `skills/` | Agent playbooks (`SKILL.md`) + `_shared/quant_constants.yaml` (numeric policy) |
| `tools/` | CLIs: `validate_candidates.py`, `run_dual_track.py`, `ingest_catalog.py`, `kb_*.py`, audits |
| `intake/`, `agent/`, `ai_engine/` | Research ingestion (papers/transcripts) and agent drivers |
| `config/` | Config *shapes* only (`*.example.json`, thresholds) — never real credentials |
| `data/` | Data scaffolding + `README.md`; candle payloads never live in Git |
| `docs/` | Architecture, tool map, sync model, setup guides, templates |
| `examples/` | A synthetic demo candidate + mini catalog for the quickstart |
| `tests/` | Hermetic pytest suite (no network, no private data) |
| `deploy/`, `daemon/`, `queue/`, `common/` | Deployment helpers and shared runtime scaffolding |
| `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` | Per-agent entry points to the same rulebook |

## Quickstart (local desktop)

Everything runs on your own machine — no server required. (Earlier
VM/Tailscale deployment docs under `docs/` and `deploy/` are **legacy /
optional**; the supported setup is local.)

Requires Python 3.12.

```bash
git clone https://github.com/hamza0tariq/quant-lab.git
cd quant-lab
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/ -q        # 175 tests, hermetic
```

Validate the bundled demo candidate's schema (fail-closed; try breaking
a field to see it refuse):

```bash
.venv/bin/python tools/validate_candidates.py --candidates examples --lab-root examples
```

Run the demo through the dual-track runner. It will fail closed with an
`INVALID` verdict until you register real data — that refusal *is* the
point; the engine never invents numbers for missing data:

```bash
QUANT_LAB_DATA_DIR=/path/to/your/cleaned \
  .venv/bin/python tools/run_dual_track.py \
  --candidate examples/DEMO_EURUSD_H1_DONCHIAN_TREND.md \
  --out /tmp/quant-lab-results
```

To run it for real: register your own candle datasets (every dataset
must declare its source timezone — ingest is fail-closed):

```bash
.venv/bin/python tools/ingest_catalog.py --help
```

…then point the candidate's `data.catalog_id` at your registered dataset
and re-run. Outputs land in `--out` as per-track dossiers
(`dossier.sprint.md`, `dossier.harvest.md`), scorecards
(`scorecard.*.json`), and a `dual_track_summary.json`.

Run the control plane + dashboard locally:

```bash
.venv/bin/uvicorn control_plane.api:app --host 127.0.0.1 --port 8765
# dashboard + API docs at http://127.0.0.1:8765
```

The hermetic test suite includes a synthetic end-to-end dual-track
acceptance test (`tests/test_dual_track_acceptance.py`) that exercises
split verdicts, both-pass, and both-reject outcomes without any market
data — a good first read of how verdicts work.

## Public framework, private data

This repository is the **framework**. Strategy candidates, the research
knowledgebase, doctrine documents, the populated data catalog, and run
reports are maintained in a **separate private companion repository**
and are not part of this project. The framework is complete and usable
without them: bring your own candidates (start from
`docs/CANDIDATE_STRATEGY_TEMPLATE.md`) and your own data
(`data/README.md`).

**For maintainers** running the full lab: clone the private companion
alongside this repo and symlink its content in —

```bash
git clone <private-companion> ../quant-lab-private
ln -s ../quant-lab-private/strategies    strategies
ln -s ../quant-lab-private/knowledgebase knowledgebase
ln -s ../quant-lab-private/reports       reports
ln -s ../../quant-lab-private/docs/MATEO_DOCTRINE.md docs/MATEO_DOCTRINE.md
ln -s ../../quant-lab-private/data/catalog.json      data/catalog.json
```

`.gitignore` covers every symlinked path, so private content can never
be committed to this public repo by accident. Candle payloads themselves
live outside Git entirely (local disk / Drive) and are referenced through
the catalog.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: numbers only from tool
outputs, fail closed, no secrets or market data in Git, tests stay
hermetic, and no live-trading code — this lab validates, it does not
execute.

## License

[MIT](LICENSE) © 2026 Hamza Tariq.
