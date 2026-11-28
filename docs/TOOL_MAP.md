# Tool map — every tool, script, endpoint and skill (Phase 4)

One index for all agent surfaces (Muse app, Gemini app, Claude Code,
Antigravity, VM chat panel). Rules first: read `AGENTS.md`. This file is the
Tier-0 tool index (`docs/CONTEXT_BUDGET.md`) — load it, then the 1–2
relevant `SKILL.md` files per task, nothing more.

Scope reminder: **validation only, no trading.** Mateo doctrine is the top
doctrine (`docs/MATEO_DOCTRINE.md`, machine form in
`skills/_shared/quant_constants.yaml` — the YAML wins on conflict).
Mechanical enforcement (§21/§30) applies to every surface with no
exemptions: structured job specs, mandatory Edge Brief, numbers only from
tool outputs, numeric gates, fail-closed. **Owner gate (§42): no validation
run executes without explicit owner approval for that candidate** —
`owner_approved=true` is required by the API and the MCP tool.

How to read the tables:

- **Command / route** — exact invocation (flags verified against each
  script's `--help` at `fee0d44`).
- **In → out** — what the entry consumes and produces.
- **Used by** — which agent surface normally calls it.

Paths verified to exist at `fee0d44` (`ls` + `--help` smoke). Out-of-scope
material (MT5 parity/EA, live trading) is marked **[OUT OF SCOPE]** and must
not be deployed from this lab.

---

## 1. Validation engine (`quant_core/`)

Library code — invoked through `tools/run_dual_track.py` (local) or the
control plane (VM). No agent computes metrics by hand; every number in a
dossier or scorecard is copied from these modules' outputs.

| Path | Purpose |
|---|---|
| `quant_core/validation/universal_pipeline.py` | Main validation pipeline entry (Stage 0 → verdict). |
| `quant_core/validation/strategy_spec.py` | StrategySpec model + candidate parsing. |
| `quant_core/validation/strategy_dispatch.py` | Engine registry: engine name → evaluator. A candidate's `engine` must be registered here. |
| `quant_core/validation/job_spec.py` | Structured validation job-spec schema (plan §41). |
| `quant_core/validation/mateo_gates.py` | Mateo numeric gates (geometry, maker TIF, freeze/pulse criteria). |
| `quant_core/validation/dsr.py` | Deflated Sharpe ratio (multiple-testing adjustment). |
| `quant_core/validation/bootstrap.py` | Day-block bootstrap for significance. |
| `quant_core/validation/raw_baseline_engine.py`, `quant_core/baseline/raw_evaluator.py` | Raw (Stage 1) baseline evaluation. |
| `quant_core/validation/rolling_wfo.py`, `expanding_wfo.py`, `adaptive_wfo.py`, `adaptive_cv_engine.py` | Walk-forward / CV engines (nested selection inside folds). |
| `quant_core/validation/anti_overfitting.py`, `parameter_surface.py` | Overfitting audit + parameter plateau analysis. |
| `quant_core/validation/intake_validator.py`, `hypothesis_auditor.py` | Data-integrity / causality checks; brief↔rules consistency. |
| `quant_core/validation/canary_suite.py` | Canary regression suite. |
| `quant_core/validation/freeze.py`, `regime_block_tester.py`, `regime_gate_engine.py`, `session_gate_engine.py`, `multi_exit_engine.py`, `mfe_horizon_engine.py`, `robustness_engine.py`, `transferability.py` | Freeze, regime/session gates, multi-exit + MFE profiling, robustness, sister-asset transfer. |
| `quant_core/validation/vault_2026_runner.py` | Vault-epoch runner (E1 is CONSUMED — see `config/protocol_thresholds.yaml`; QUALIFIED is unreachable while E1 is consumed). |
| `quant_core/quant_constants.py`, `quant_core/validation/quant_constants.py` | Code-side mirrors of `skills/_shared/quant_constants.yaml` (YAML is canonical). |
| `quant_core/data/loader.py` | Candle loader (parquet/CSV via `data/catalog.json`; Drive-synced payloads). |
| `quant_core/data/splitters.py`, `embargo.py` | Fold splitting; purge/embargo. |
| `quant_core/data/tzconv.py` | Timezone conversion helpers (§34 source_tz → UTC). |
| `quant_core/metrics/performance.py`, `robustness.py`, `tail_risk.py` | Performance / robustness / tail-risk metrics. |
| `quant_core/monte_carlo/simulator.py`, `cvar_engine.py` | Monte Carlo simulation; CVaR. |
| `quant_core/friction/spread_model.py`, `latency_engine.py`, `costs.py` | Spread/friction model; latency slippage; cost model. |
| `quant_core/ledger/ledger_db.py` | Hash-chained SQLite trial/verdict ledger (engine ledger). |
| `quant_core/regimes/` (`classifier.py`, `macro_trend.py`, `gamma_engine.py`, `volatility_target.py`) | Regime classification and gates. |
| `quant_core/anchors/` (`session_vwap.py`, `cme_midnight_open.py`, `noise_envelopes.py`) | Physical anchors (VWAP, CME midnight, noise envelopes). |
| `quant_core/mfe_calibrator.py` | MFE-based target calibration. |
| `quant_core/clustering/` (`correlation_matrix.py`, `risk_budgeter.py`, `ea_compiler.py`) | Cluster correlation / risk budgeting. `ea_compiler.py` compiles MT5 EAs — **[OUT OF SCOPE]** for validation-only v1. |
| `quant_core/prop_simulation/` (`challenge_sim.py`, `risk_thermostat.py`) | Prop challenge simulation (cluster-level reporting; never a per-strategy gate, plan §33). |
| `quant_core/parity/` (`config_generator.py`, `mt5_runner.py`, `parity_auditor.py`) | MT5 parity — **[OUT OF SCOPE]** for validation-only v1; do not deploy. |
| `quant_core/d1_engine/` (`basket_evaluator.py`, `multi_decade_wfo.py`) | D1 multi-decade evaluation. |

Used by: `tools/run_dual_track.py` and, through it, `control_plane/core.py`.
Desktop agents may run the engine locally against a clone + Drive data;
the VM is the single-writer ledger host.

---

## 2. Scripts (`tools/`)

All run from the repo root with the project venv active. `python` below
means the venv interpreter (Python 3.12).

### 2.1 Validation and candidates

| Path | Command | In → out | Used by |
|---|---|---|---|
| `tools/run_dual_track.py` | `python tools/run_dual_track.py --candidate strategies/candidate/<id>.md --out <results-dir> [--ledger <ledger.db>]` | CandidateSpec v6 file → per-track `dossier.{sprint,harvest}.md`, `scorecard.{sprint,harvest}.json`, `result.{sprint,harvest}.json`, `dual_track_summary.json` under `<out>/<strategy_id>/`. Engine ledger defaults to `<out>/ledger.db`. Requires `QUANT_LAB_DATA_DIR` pointing at the `cleaned/` payload dir. | Desktop agents (local runs); VM control plane (subprocess). |
| `tools/validate_candidates.py` | `python tools/validate_candidates.py [--candidates <dir>] [--lab-root <path>] [--constants <yaml>] [--dispatch <py>]` | Candidate files → Stage-0 schema verdicts (unknown engine, missing field, value outside grid, free-params over cap, non-IANA session tz, overnight without swap, or any result field = REJECT with reason codes). | All surfaces; health check in `docs/SETUP.md` / `docs/SETUP_DESKTOP.md`. |
| `tools/migrate_candidates.py` | `python tools/migrate_candidates.py [--source <path>] [--lab-root <path>] [--out <dir>]` | Legacy dossiers → CandidateSpec v6 candidates (Phase 0 conversion tool). | Coordinator/migration only. |

### 2.2 Knowledgebase

| Path | Command | In → out | Used by |
|---|---|---|---|
| `tools/kb_query.py` | `python tools/kb_query.py --query "<text>" [--limit N] [--type all\|md\|transcript\|graph] [--json\|--text] [--kb-dir <dir>] [--graph <graph.json>]` (or positional query) | Search text → top-k snippets **with locators** (file + line / video ID + timestamp / SSRN ID + page). Stdlib only; `--limit -1` = all. Default output is JSON. | All surfaces (Tier-2 retrieval). Wrapped by `GET /api/kb/search` and MCP `search_knowledgebase`. |
| `tools/kb_capture.py` | `python tools/kb_capture.py [--kb-root <dir>] (--text <s> \| --file <path> \| --url <url> \| --transcript-file <path>) [--title <s>] [--source-type owner_idea\|owner_discussion\|video_transcript\|academic_paper\|article\|hypothesis\|note] [--source-id <id>] [--author <s>] [--channel <s>] [--tags …] [--strategy-id <id>] [--hypothesis-id <id>]`; enrich: `--enrich <id-or-path> --synthesis-file <path>`; verdict: `--record-verdict <kb-id> --candidate <id> --sprint <v> --harvest <v>` | Raw material → canonical KB `.md` (Stages A/C/E of `docs/KB_PIPELINE.md`). | All surfaces. Wrapped by `POST /api/kb/capture` and MCP `add_research`. |
| `tools/kb_normalize.py` | `python tools/kb_normalize.py [--kb-root <dir>] [--apply] [--reindex] [--list-changed]` | KB files → canonical frontmatter backfill (dry-run unless `--apply`); `--reindex` rebuilds `knowledgebase/kb_index.json` and attempts the Graphify rebuild. | Coordinator/maintenance; after bulk captures. |
| `tools/kb_common.py` | *(library, no CLI)* | Canonical KB frontmatter schema + parse/serialize/hash helpers. Single source of truth for `kb_capture`, `kb_normalize`, `kb_query`. | Imported by the KB tools. |
| `tools/build_catalog.py` | `python tools/build_catalog.py` *(no flags)* | `knowledgebase/` → `knowledgebase/catalog.json` (document index). | Maintenance; before Graphify/catalog consumers. |
| `tools/graphify_knowledgebase.py` | `python tools/graphify_knowledgebase.py [--update] [--query "<text>"]` | KB → `knowledgebase/graphify-out/graph.json` (+ `graph.html`, `GRAPH_REPORT.md`). Needs `graphifyy==0.9.122` (CLI `graphify`) from `requirements.txt`. | Maintenance; relationship questions go to the graph, not raw files. |
| `tools/batch_synthesize_all_channels.py` | `python tools/batch_synthesize_all_channels.py` *(no flags; runs the full batch)* | Channel transcripts (6 channels) → synthesis metadata in the ingestion ledger. Heavy batch — run deliberately, not as a health check. | Coordinator/maintenance. |

### 2.3 Data, ledger, status

| Path | Command | In → out | Used by |
|---|---|---|---|
| `tools/ingest_catalog.py` | `python tools/ingest_catalog.py --scan cleaned=<path> --scan binance_futures=<path> [--catalog <path>] [--report <path>]` | Candle payload dirs → `data/catalog.json` + `data/ingest_report.md`. Fail-closed (§34): measures rows, actual start/end, sha256, columns, alignment, gaps, duplicates from the data — never trusts filename dates. Rejects land in `catalog.json` `rejects[]` with reasons. | Owner/coordinator when adding pairs/timeframes. |
| `tools/export_ledger.py` | `python tools/export_ledger.py [--ledger <db>] [--control-db <db>] [--export-dir <dir>]` | Engine ledger + control DB → `$QUANT_LAB_EXPORT_DIR/<utc-timestamp>/` (sqlite backup snapshots + JSON dump of every table + `manifest.json` with row counts + sha256). Env defaults: `QUANT_LAB_LEDGER_DB`, `QUANT_LAB_EXPORT_DIR` (fallback `.state/exports`). | VM nightly timer (`quantlab-export.timer`); manual snapshots. |
| `tools/restore_ledger.py` | `python tools/restore_ledger.py --snapshot <export-dir> --target <ledger.db> [--control-target <control.db>]` | Export snapshot → restored DB(s). Verifies sha256, per-table row counts, and hash-chain integrity; exits nonzero on any mismatch (fail-closed). | Recovery drills; VM rebuild. |
| `tools/mateo_cluster_optimizer.py` | `python tools/mateo_cluster_optimizer.py` *(no flags; reads `data/vault_2026_trades.json`)* | Real trade logs → pairwise correlation audit (ρ < 0.25 hurdle) + 10,000-path stopping-time Monte Carlo for Sprint/Harvest clusters. Fails if the trade-log file is absent. | Cluster-level analysis only (never a per-strategy gate). |
| `tools/status.py` | `python tools/status.py` *(no flags; needs full venv — imports `common/` + `ai_engine/`)* | — → live cluster status, queue depths, engine state, AI account pool (stdout). | Desktop/VM operator. |
| `tools/reset.py` | `python tools/reset.py` *(no flags; destructive — resets counter to STRAT-001, re-inits ledger, cleans caches)* | Runtime state → clean slate. **Never run against the VM ledger without owner instruction.** | Local dev only. |
| `data/chromosomes/populate_registry.py` | *(see file header)* | Chromosome parameter sets → registry population. | Legacy tooling. |

---

## 3. Control plane (`control_plane/`) — VM only

Two systemd services on the VM (tailnet `100.116.67.44`), bound to the
tailnet IP only — never public. API on **:8765**, MCP on **:8766**
(`MCP_PORT`). Environment file: VM `~/.quant-lab/env` (chmod 600; values
never in Git — see `.env.example` for names). Deployment:
`deploy/README_PHASE2.md`, units in `deploy/systemd/`.

- `control_plane/api.py` — FastAPI app `control_plane.api:app` (uvicorn).
- `control_plane/mcp_server.py` — MCP JSON-RPC server (`python -m control_plane.mcp_server`).
- `control_plane/core.py` — shared logic (candidates, jobs, ledger, KB). Both servers are thin wrappers; no metrics are computed here.
- `control_plane/chat_router.py` — chat-panel router (Gemini/Groq/OpenRouter). Chat never computes numbers and never executes; it may only *propose* a JobSpec JSON, which is schema-checked and still needs the §42 owner gate at submit time.

**Auth model.** `GET /health` — no auth, minimal `{status, commit}`.
`/api/*`, `/jobs*`, `POST /mcp` — `X-API-Key` header must equal
`QUANT_LAB_API_KEY` (fail-closed: unset key → 503, never open). Dashboard
pages (`GET /`) — **no login by default** (owner decision 2026-11-29;
Tailscale membership is the boundary; the dashboard browser rides a
same-origin `ql_dash` cookie for `/api` calls).
`QUANT_LAB_DASHBOARD_AUTH=basic` re-enables HTTP Basic
(`QUANT_LAB_DASH_USER` / `QUANT_LAB_DASH_PASSWORD`).

### 3.1 HTTP API routes (`control_plane/api.py`, base `http://100.116.67.44:8765`)

| Route | What it does | Inputs → outputs |
|---|---|---|
| `GET /health` | Liveness + deployed commit. No auth. | — → `{status, commit}` |
| `GET /` | Serves the dashboard (`web_dashboard/frontend/index.html`). | — → HTML |
| `GET /api/candidates` | List candidates with per-track status. | — → `{candidates: [...]}` |
| `GET /api/candidates/{candidate_id}` | One candidate (frontmatter + body + status). 404 if unknown. | `candidate_id` → candidate record |
| `GET /api/overview` | Lab overview (counts, commit) + chat backend status. | — → overview object |
| `POST /jobs/validate` | Submit a dual-track validation job (202, runs in a background thread). | JobSpec JSON → `{job_id, status: "queued", candidate_id}` |
| `GET /jobs/{job_id}` | Poll one job. 404 if unknown. | `job_id` → job record |
| `GET /jobs?limit=50` | List recent jobs (`limit` 1–500). | — → `{jobs: [...]}` |
| `GET /api/runs/{job_id}/artifacts` | Dossier/scorecard/result paths + scorecards for a run. | `job_id` → artifacts object |
| `GET /api/runs/{job_id}/dossier?track=sprint\|harvest` | Read one track's dossier. | `job_id`, `track` → dossier text |
| `GET /api/ledger/summary` | Engine-ledger table counts + recent verdicts (read-only). | — → summary object |
| `GET /api/ledger/status` | Per-strategy status rows from the control DB. | — → `{strategy_status: [...]}` |
| `GET /api/kb/search?q=&limit=10&type=all\|md\|transcript\|graph` | KB search (wraps `tools/kb_query.py`). | query → JSON results with locators |
| `GET /api/kb/entry?path=` | Read one KB file by KB-relative path. | `path` → entry content |
| `POST /api/kb/capture` | Stage-A KB capture (wraps `tools/kb_capture.py`). | `{text\|file\|url\|transcript_file, title, source_type, source_id, author, channel, tags, strategy_id, hypothesis_id}` → capture result (422 on failure) |
| `GET /api/chat/backends` | Chat backend configured status (names only, never keys). | — → per-backend `{configured, model}` |
| `GET /api/chat/usage?limit=50` | Recent chat usage rows (backend, model, tokens when reported, status). | — → `{usage: [...]}` |
| `POST /api/chat` | Route a chat message to a backend. May return a *proposed* JobSpec — never executes it. | `{backend?, model?, message}` → reply (+ optional proposed JobSpec) |

**JobSpec** (`POST /jobs/validate`, unknown fields rejected):
`candidate_id` (required), `tracks` (subset of `["sprint","harvest"]`),
`target_rr` (any value — no band constraint, §41), `direction_mode`
(`long|short|both`), `order_type` (`limit|market`), `limit_tif_bars`
(**2–3 only**, Mateo maker doctrine — anything else is rejected),
`sibling_instruments` (list), `seed` (default `20261027`),
`owner_approved` (**must be exactly `true`** or the spec is rejected —
§42 owner gate). Per-track status (`status_sprint`/`status_harvest` ∈
candidate/qualified/rejected/retired, §40) is copied verbatim from
scorecards; the API never computes metrics.

**Chat backends** (`control_plane/chat_router.py`): `gemini`
(`GEMINI_API_KEY`, default model `gemini-2.5-flash`), `groq`
(`GROQ_API_KEY`, `llama-3.3-70b-versatile`), `openrouter`
(`OPENROUTER_API_KEY`, `openrouter/auto`). Overrides:
`CHAT_BACKEND_DEFAULT`, `CHAT_MODEL_GEMINI|GROQ|OPENROUTER`. Keys are
owner-provided, VM-env only, never logged or echoed; a missing key returns
`backend_not_configured` (graceful). Every call logs one `chat_usage` row.

### 3.2 MCP server (`control_plane/mcp_server.py`, base `http://100.116.67.44:8766`)

Transport: **HTTP JSON-RPC** at `POST /mcp`, protocol `2024-11-05`,
methods `initialize`, `tools/list`, `tools/call`. Same `X-API-Key` auth as
the HTTP API (unset key → 503). Ready-to-paste client configs:
`docs/mcp/` (`claude-code.json`, `antigravity.json`, `gemini-cli.json`).

| MCP tool | What it does | Inputs |
|---|---|---|
| `search_knowledgebase` | Search the KB via `tools/kb_query.py` (JSON results with locators). | `query` (required), `limit` (default 10), `type` (default `all`) |
| `get_kb_entry` | Read one KB file by KB-relative path. | `path` (required) |
| `add_research` | Stage-A KB capture via `tools/kb_capture.py`. | `text`, `title`, `source_type`, `source_id`, `url`, `author`, `channel`, `tags` |
| `list_candidates` | List candidate strategies with per-track status. | — |
| `submit_validation` | Submit a dual-track validation job (structured JobSpec). **Owner-gated (§42): `owner_approved=true` is required and must reflect an explicit owner instruction for that candidate.** | `candidate_id`, `owner_approved` (both required) + JobSpec fields above |
| `get_run` | Get a job record + run artifacts (scorecards, dossiers). | `job_id` (required) |
| `ledger_summary` | Engine-ledger table counts + recent verdicts (read-only). | — |

Used by: Claude Code + Antigravity on the desktop, Gemini CLI, Muse (via
Tailscale). The Gemini web/mobile app has **no MCP** — see
`docs/SECOND_ACCOUNT_SETUP.md`.

---

## 4. Intake, daemon, dashboard, support

| Path | Purpose | Status |
|---|---|---|
| `intake/intake_coordinator.py` | Intake orchestration (URLs, PDFs, ideas → queue/KB). | Active (desktop/VM). |
| `intake/scrapers/youtube_scraper.py` | YouTube transcript/metadata scraping (`yt-dlp` + `youtube-transcript-api`). | Active. |
| `intake/parsers/pdf_extractor.py` | PDF → text/markdown (`markitdown`, `pdfplumber` fallback). | Active. |
| `intake/parsers/transcript_analyzer.py`, `hypothesis_generator.py`, `notes_builder.py`, `ingestion_ledger.py` | Transcript analysis, hypothesis drafting, KB notes, ingestion ledger. | Active. |
| `intake/knowledge_indexer.py` | KB indexing (legacy path — prefer `tools/kb_*`; see `docs/KB_PIPELINE.md`). | Legacy. |
| `web_dashboard/frontend/index.html` | Dashboard UI (8 tabs: overview, candidates, detail, runs/dossiers, submit job behind the §42 gate, KB, ledger, chat). Served by `control_plane/api.py` at `GET /`. | Active (VM). |
| `web_dashboard/backend/server.py` | Legacy FastAPI dashboard/API server. **Do not extend** — superseded by `control_plane/` (Phase 2). | Legacy. |
| `daemon/master_daemon.py` | Background orchestrator daemon (intake, extraction, validation, Telegram). | **Not deployed in v1.** |
| `agent/agent_core.py`, `agent/telegram_bot.py` | Chat agent core; Telegram notify/status bot. | Desktop/legacy. |
| `ai_engine/` (`account_manager.py`, `extraction_worker.py`, `antigravity_driver.py`, `gemini_cli_driver.py`, `quota_tracker.py`) | AI extraction drivers + account pool. Desktop/CLI use; the sync design uses no API-key backends here. | Desktop. |
| `common/` (`schemas.py`, `queue_manager.py`, `cluster_state.py`, `strategy_id_manager.py`, `phase_store.py`, `watchdog.py`) | Shared schemas, file queue, cluster state, ID sequence, phase report store, watchdog. | Support. |
| `tests/run_all_tests.py` + `tests/test_*.py` (19 test files) | Test suite entry (`pytest tests/`). | All surfaces (CI/local). |
| `deploy/systemd/` (`quantlab-api.service`, `quantlab-mcp.service`, `quantlab-export.service` + `.timer`) | VM service units. | VM. |
| `deploy/azure/` | Legacy VM provisioning/systemd (Wine/MT5 parts are **[OUT OF SCOPE]**). | Legacy. |

---

## 5. Skills (`skills/*/SKILL.md`) — 36 skills + shared constants

Load **only the 1–2 relevant `SKILL.md`** per task (Tier 1,
`docs/CONTEXT_BUDGET.md`). Start from `master-quant-orchestrator`.
`skills/_shared/quant_constants.yaml` holds the numeric constants and wins
over skill text on conflict; gate thresholds also live in
`config/protocol_thresholds.yaml` (synced to the constants).

### 5.1 Core validation

| Skill | One-line purpose |
|---|---|
| `master-quant-orchestrator` | Router + hard laws for all validation work. **Start here.** |
| `quant-tier1-validation` | Tier-1 validation protocol (nested walk-forward, significance, multiple-testing control). |
| `quant-edge-discovery` | Hypothesis creation, holdout governance, raw time/price baseline for new edges. |
| `quant-raw-engine-certification` | Friction stress + sizing certification of validated single edges. |
| `quant-evidence-integrity` | Standards for trustworthy audits, reports, scorecards, dossiers. |
| `quant-regime-filter` | Hypothesis-driven regime/volatility/session filters with nested validation. |
| `quant-worst-case-monte-carlo` | Rule-exact Monte Carlo + challenge simulation for prop accounts. |
| `quant-composite-strategy-builder` | Combining anomalies into one higher-quality strategy without overfitting. |
| `quant-discretionary-hybrid-protocol` | Frozen-rulebook replay for manual/semi-automated setups (owner opt-in only). |
| `quant-knowledge-evolution-ledger` | Research ledger + trial registry (K counting, holdout accounting, idea lineage). |

### 5.2 Edge sourcing

| Skill | One-line purpose |
|---|---|
| `quant-world-champion-miner` | Published practitioner rules → explicit hypotheses through the same validation. |
| `quant-ssrn-academic-miner` | Papers/anomalies → registered, testable hypotheses with verified citations. |
| `quant-video-transcript-extractor` | Videos/webinars → structured blueprints (said vs added separated). |

### 5.3 Audits (7)

| Skill | One-line purpose |
|---|---|
| `audit-static-code-scan` | Static analysis for trading-system bugs (fail-open, time bases, secrets, binds). |
| `audit-strategy-integrity` | Behavioral audit of every edge (lookahead, determinism, fail-closed, parity). |
| `audit-performance-evidence` | Recompute statistics from raw ledgers; detect placeholder/copied values. |
| `audit-time-data-integrity` | Time zones, DST, bar timestamps, session logic, resampling, stale data. |
| `audit-risk-rules-oracle` | Differential testing of risk/prop-rule logic vs an independent oracle. |
| `audit-scenario-matrix` | Scenario-driven test plans across time/market/data/account/failure conditions. |
| `audit-execution-and-security` | Order dispatch/reconciliation + control-plane security (auth, binds, secrets). |

### 5.4 Prop-firm / cluster (cluster-level only — never per-strategy gates)

| Skill | One-line purpose |
|---|---|
| `prop-firm-payout-arbitrage` | Payout economics: sprint vs harvest sizing, pass/payout probabilities, EV per account/fleet. |
| `prop-firm-portfolio-clustering` | Assemble validated edges into clusters/squads with measured dependence. |
| `prop-firm-risk-thermostat` | Account-level protection: ceilings, tiered de-risking, locks, payout-lock behavior. |
| `prop-firm-rulebook-compliance` | Machine-readable firm profiles checked against strategies/clusters/fleets. |
| `prop-farm-audit-orchestrator` | Phased self-audit of the Prop Farm + Quant Lab; drives the other audit skills. |

### 5.5 Out of scope for validation-only v1 (kept in repo — do not deploy)

| Skill | One-line purpose |
|---|---|
| `prop-farm-runtime-actuator` | Live MT5 operations — **[OUT OF SCOPE]** (execution). |
| `mt5-headless-testing-harness` | MT5 Strategy Tester automation + parity — **[OUT OF SCOPE]** (MT5). |
| `mt5-time-and-data-integrity` | MT5 feed/tester time rules — reference only; lab time rules live in `quant_core/data/tzconv.py` + §34. |
| `pinescript`, `pine-developer`, `pine-debugger`, `pine-backtester`, `pine-manager`, `pine-optimizer`, `pine-publisher`, `pine-visualizer` | TradingView Pine Script development/debug/optimize/publish — reference material; not part of the validation pipeline. |

Shared: `skills/_shared/quant_constants.yaml` (numeric constants, single
source). `skills/_archive/` holds archived skills (not loaded).

---

## 6. Key data/config files

| Path | What |
|---|---|
| `data/catalog.json` | Dataset registry (185 registered / 11 rejected): symbol, timeframe, source, measured start/end, rows, columns, sha256, Drive path, `source_tz`. Adding a pair/timeframe is a data operation, never a code change (`data/README.md`). |
| `data/ingest_report.md` | Last ingest report: rejects, duplicate-content groups, gap warnings, timezone determination evidence. |
| `knowledgebase/catalog.json` | KB document catalog (built by `tools/build_catalog.py`). |
| `knowledgebase/kb_index.json` | KB search index (rebuilt by `tools/kb_normalize.py --reindex`). |
| `knowledgebase/graphify-out/graph.json` | Graphify knowledge graph (relationship questions). |
| `config/protocol_thresholds.yaml` | Gate thresholds (synced to `skills/_shared/quant_constants.yaml`; YAML wins). |
| `.env.example` | Environment variable **names only** (chat keys, control-plane vars). Copy to VM `.env` / `~/.quant-lab/env` and fill there — never in Git. |
| `config/*.example.json` | Shapes for account/Telegram configs. Real configs are gitignored — never commit them. |
| `strategies/candidate/*.md` | CandidateSpec v6 candidates (spec only — no results/metrics/verdicts). See `strategies/candidate/README.md`. |

**Never commit:** secrets (`config/accounts.json`,
`config/google_accounts.json`, `config/telegram.json`, `.env*`, keys),
candle data, or ledger DBs. See `.gitignore`.

---

## 7. Which surface uses what (quick reference)

| Surface | Primary tools |
|---|---|
| **Muse app** | GitHub + Drive connectors; VM API/MCP over Tailscale; `tools/kb_query.py` semantics via `GET /api/kb/search` / MCP `search_knowledgebase`. |
| **Gemini web/mobile app** | Drive files + `GEMINI.md` context only (research/review). **No MCP, no engine.** See `docs/SECOND_ACCOUNT_SETUP.md`. |
| **Claude Code / Antigravity (desktop)** | Local clone + Drive mount + MCP to the VM (`docs/mcp/`); local `tools/*` for KB/candidate work; engine locally or via VM `submit_validation`. |
| **VM chat panel** | `POST /api/chat` (Gemini/Groq/OpenRouter backends). Proposes JobSpecs only; execution still goes through `POST /jobs/validate` with the §42 owner gate. |
| **VM services** | `control_plane/api.py` :8765, `control_plane/mcp_server.py` :8766, nightly `tools/export_ledger.py`. |

Architecture: `docs/ARCHITECTURE.md`. Data flows: `docs/DATA_FLOW.md`.
Setup: `docs/SETUP.md` (any agent), `docs/SETUP_DESKTOP.md` (Windows
desktop), `docs/SECOND_ACCOUNT_SETUP.md` (second accounts).
