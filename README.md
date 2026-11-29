# Quant Lab — a mechanical strategy-validation framework

Quant Lab is an open-source framework for **validating trading-strategy
hypotheses with institutional-grade statistical discipline**. It is a
research and validation lab only: there is no live-trading or
order-execution code in this repository, by design.

The core idea: a deterministic engine computes, agents and humans never
hand-calculate. Every candidate strategy is described by a structured,
schema-validated spec; every verdict comes from numeric gates applied to
tool outputs; every run records its code commit, dataset version,
parameters, and seed so results are reproducible and auditable.

## What it does

- **Candidate specs (CandidateSpec v6)** — one Markdown file per strategy
  hypothesis with typed YAML frontmatter: rules, sessions (IANA timezones,
  DST-aware), cost model, and a mandatory *Edge Brief* (mechanism, driver
  class, verbatim source provenance, expected signature, falsification
  conditions). Malformed candidates fail closed before any computation.
- **Dual-track validation** — every edge is judged twice, under two
  independent geometry profiles (a short-horizon "Sprint" profile and a
  longer-horizon "Harvest" profile), each with its own scorecard, dossier,
  and lifecycle state.
- **Honest statistics** — nested (purged) cross-validation for parameter
  selection, deflated Sharpe ratio with an honest count of all trials
  (including failed variants), Holm/Benjamini–Hochberg multiple-testing
  control, block-bootstrap confidence intervals, and a governed holdout
  vault with a hard access budget.
- **Realistic friction** — per-bar spreads, commissions, swap (including
  triple-Wednesday), gap-through-stop fills, and latency are modelled
  before any expectancy number is reported. Gross expectancy that does not
  survive costs is rejected, with a structured rejection taxonomy
  (`EDGE_FALSE`, `COST_KILLED`, `LOW_N`, `DATA_MISSING`,
  `IMPLEMENTATION_WRONG`, …) so only genuinely falsified edges are closed.
- **Multi-agent control plane** — a FastAPI service + web dashboard and an
  MCP server expose the lab to humans and AI agents alike: submit
  structured job specs, query the knowledgebase, read dossiers, and audit
  the ledger. Validation jobs require explicit owner approval; agents can
  propose, never self-approve.
- **Research intake pipeline** — capture → normalize → enrich → index
  tooling for turning papers, transcripts, and notes into a queryable,
  graph-indexed knowledgebase that feeds candidate generation.

## Architecture

| Component | Role |
|---|---|
| `quant_core/` | Deterministic validation engine: evaluators, friction model, statistical gates, vault governance |
| `control_plane/` | FastAPI API + MCP server, SQLite ledger, job queue, chat router |
| `web_dashboard/` | Browser UI for candidates, runs, dossiers, ledger, knowledgebase |
| `intake/`, `agent/`, `ai_engine/` | Research ingestion (papers/transcripts) and agent drivers |
| `skills/` | Agent playbooks (`SKILL.md`) + shared numeric policy (`skills/_shared/quant_constants.yaml`) |
| `tools/` | Catalog ingest, candidate validation, KB pipeline, audit/recompute utilities |
| `tests/` | Hermetic pytest suite (no network, no private data) |

Deeper docs: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md),
[`docs/TOOL_MAP.md`](docs/TOOL_MAP.md),
[`docs/SYNC_MODEL.md`](docs/SYNC_MODEL.md),
[`docs/SETUP.md`](docs/SETUP.md).

## Quickstart

Requires Python 3.12.

```bash
git clone https://github.com/hamza0tariq/quant-lab.git
cd quant-lab
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/ -q
```

Run the control plane locally:

```bash
.venv/bin/uvicorn control_plane.api:app --host 127.0.0.1 --port 8765
```

Candle data does not live in Git (see [`data/README.md`](data/README.md)):
register your own datasets with `tools/ingest_catalog.py`, which is
fail-closed — every dataset must declare its source timezone or ingest
refuses it.

Write your first candidate from
[`docs/CANDIDATE_STRATEGY_TEMPLATE.md`](docs/CANDIDATE_STRATEGY_TEMPLATE.md)
and validate its schema with:

```bash
.venv/bin/python tools/validate_candidates.py --candidates strategies/candidate
```

## Scope and non-goals

- **Validation only.** No broker connectivity, no order placement, no
  portfolio execution. A `QUALIFIED` verdict means "survived this lab's
  gates", not "trade this".
- **No market data included.** Bring your own; the catalog format and
  ingest tooling are provided.
- **Strategy data and the research knowledgebase are maintained in a
  separate private repository** and are not part of this project. The
  framework is complete and usable without them.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). In short: numbers only from tool
outputs, fail closed, no secrets or data in Git, tests must stay hermetic.

## License

[MIT](LICENSE) © 2026 Hamza Tariq.
