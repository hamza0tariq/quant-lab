# Tool map (stub — full version in Phase 4)

One-line purpose per tool/script/skill. `TODO(Phase 4)`: add exact command,
inputs/outputs and MCP wrapper for each row.

## Validation engine (`quant_core/`)

| Path | Purpose |
|---|---|
| `quant_core/validation/universal_pipeline.py` | Main validation pipeline entry (Stage 0 → verdict). |
| `quant_core/validation/strategy_spec.py` | StrategySpec model + candidate parsing. |
| `quant_core/validation/strategy_dispatch.py` | Engine registry: engine name → evaluator. |
| `quant_core/validation/raw_baseline_engine.py`, `quant_core/baseline/raw_evaluator.py` | Raw (Stage 1) baseline evaluation. |
| `quant_core/validation/rolling_wfo.py`, `expanding_wfo.py`, `adaptive_wfo.py`, `adaptive_cv_engine.py` | Walk-forward / CV engines. |
| `quant_core/validation/anti_overfitting.py`, `parameter_surface.py` | Overfitting audit + parameter plateau analysis. |
| `quant_core/validation/intake_validator.py`, `hypothesis_auditor.py` | Data-integrity / causality checks; brief↔rules consistency. |
| `quant_core/validation/canary_suite.py` | Canary regression suite. |
| `quant_core/validation/freeze.py`, `regime_block_tester.py`, `regime_gate_engine.py`, `session_gate_engine.py`, `multi_exit_engine.py`, `mfe_horizon_engine.py`, `robustness_engine.py`, `transferability.py` | Freeze, regime/session gates, multi-exit + MFE profiling, robustness, sister-asset transfer. |
| `quant_core/data/loader.py` | Candle loader (parquet/CSV from `data/cleaned/`, Drive-synced). |
| `quant_core/data/splitters.py`, `embargo.py` | Fold splitting; purge/embargo. |
| `quant_core/metrics/performance.py`, `robustness.py`, `tail_risk.py` | Performance / robustness / tail-risk metrics. |
| `quant_core/monte_carlo/simulator.py`, `cvar_engine.py` | Monte Carlo simulation; CVaR. |
| `quant_core/friction/spread_model.py`, `latency_engine.py` | Spread/friction model; latency slippage. |
| `quant_core/ledger/ledger_db.py` | Hash-chained SQLite trial/verdict ledger. |
| `quant_core/regimes/` (`classifier.py`, `macro_trend.py`, `gamma_engine.py`, `volatility_target.py`) | Regime classification and gates. |
| `quant_core/anchors/` (`session_vwap.py`, `cme_midnight_open.py`, `noise_envelopes.py`) | Physical anchors (VWAP, CME midnight, noise envelopes). |
| `quant_core/mfe_calibrator.py` | MFE-based target calibration. |
| `quant_core/clustering/` (`correlation_matrix.py`, `risk_budgeter.py`, `ea_compiler.py`) | Cluster correlation / risk budgeting (EA compile is MT5, out of validation scope). |
| `quant_core/prop_simulation/` (`challenge_sim.py`, `risk_thermostat.py`) | Prop challenge simulation (cluster-level reporting; not a per-strategy gate). |
| `quant_core/parity/` | MT5 parity (out of scope for validation-only v1; do not deploy). |
| `quant_core/d1_engine/` | D1 multi-decade evaluation. |

## Scripts (`tools/`)

| Path | Purpose |
|---|---|
| `tools/build_catalog.py` | Builds the knowledgebase catalog (`knowledgebase/catalog.json`). |
| `tools/graphify_knowledgebase.py` | Runs/queries Graphify over the KB (needs `graphify` package — see `requirements.txt` TODO). |
| `tools/batch_synthesize_all_channels.py` | Batch synthesis over KB channels. |
| `tools/mateo_cluster_optimizer.py` | Mateo cluster optimization report. |
| `tools/status.py` | Lab/cluster status report. |
| `tools/reset.py` | Reset lab runtime state (counters/queues). |
| `tools/migrate_candidates.py` | Convert legacy dossiers → CandidateSpec v6 candidates. *(merged by coordinator, Phase 0)* |
| `tools/validate_candidates.py` | Stage-0 schema validation of candidate files. *(merged by coordinator, Phase 0)* |
| `data/chromosomes/populate_registry.py` | Populate registry from chromosome parameter sets. |

## Intake (`intake/`)

| Path | Purpose |
|---|---|
| `intake/intake_coordinator.py` | Intake orchestration (URLs, PDFs, ideas → queue/KB). |
| `intake/scrapers/youtube_scraper.py` | YouTube transcript/metadata scraping (`yt-dlp` + `youtube-transcript-api`). |
| `intake/parsers/pdf_extractor.py` | PDF → text/markdown (`markitdown`, `pdfplumber` fallback). |
| `intake/parsers/transcript_analyzer.py`, `hypothesis_generator.py`, `notes_builder.py`, `ingestion_ledger.py` | Transcript analysis, hypothesis drafting, KB notes, ingestion ledger. |
| `intake/knowledge_indexer.py` | KB indexing (see audit F5 before use). |

## Services & support

| Path | Purpose |
|---|---|
| `web_dashboard/backend/server.py` | FastAPI dashboard/API server (Phase 2 rewrite target). |
| `daemon/master_daemon.py` | Background daemon (not deployed in v1). |
| `agent/agent_core.py`, `agent/telegram_bot.py` | Chat agent core; Telegram notify/status bot. |
| `ai_engine/` | AI extraction drivers + account pool (desktop/CLI use; no API-key backends in the sync design). |
| `common/` (`schemas.py`, `queue_manager.py`, `cluster_state.py`, `strategy_id_manager.py`, `phase_store.py`) | Shared schemas, file queue, cluster state, ID sequence, phase report store. |
| `tests/run_all_tests.py` | Test suite entry (`pytest` in `tests/`). |
| `deploy/azure/` | VM provisioning/systemd (Phase 2; strip Wine/MT5 per audit). |

## Key skills (`skills/*/SKILL.md`)

| Skill | Purpose |
|---|---|
| `master-quant-orchestrator` | Router + hard laws for all validation work. Start here. |
| `quant-tier1-validation` | Tier-1 validation protocol. |
| `quant-edge-discovery`, `quant-world-champion-miner`, `quant-ssrn-academic-miner`, `quant-video-transcript-extractor` | Edge sourcing from champions, SSRN papers, videos. |
| `quant-raw-engine-certification`, `quant-evidence-integrity`, `quant-regime-filter`, `quant-worst-case-monte-carlo` | Engine certification, evidence checks, regime filtering, MC. |
| `quant-composite-strategy-builder`, `quant-discretionary-hybrid-protocol`, `quant-knowledge-evolution-ledger` | Composite building, discretionary hybrid, KB evolution. |
| `audit-*` (7 skills) | Static scan, strategy integrity, performance evidence, time/data integrity, risk oracle, scenario matrix, execution/security. |
| `prop-firm-*`, `prop-farm-*`, `pine-*`, `mt5-*` | Prop-firm / Pine / MT5 material — kept in repo; execution parts out of validation-only scope (do not port/deploy in v1). |
| `skills/_shared/quant_constants.yaml` | Numeric constants (single source; wins over skill text). |

TODO(Phase 4): per-tool command lines, inputs/outputs, exit codes, and which
API/MCP tool wraps each entry.
