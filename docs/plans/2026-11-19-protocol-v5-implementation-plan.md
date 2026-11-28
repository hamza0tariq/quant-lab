# Protocol v5.0 Implementation & Skill Harmonization Plan (Amended)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

---

## Goal
Implement the complete, deterministic **Protocol v5.0 Validation Funnel** (Stages 0 to 5) in `Quant Lab Upgraded/quant_core/validation/`, establish a tamper-evident SQLite (WAL) ledger with a cryptographic hash chain, enforce OS-level/isolated data quarantine on 2026 Vault data, execute pipeline self-validation canaries (Task 6A), and run candidate strategies through a strictly sequenced Lab dry run, exposure triage, and sealed epoch vault execution.

---

## Architecture & Subsystems Map

```
                               AMENDED PROTOCOL v5.0 ARCHITECTURE
                                               │
         ┌─────────────────────────────────────┼─────────────────────────────────────┐
         ▼                                     ▼                                     ▼
   TASK 0: PRE-FLIGHT & GUARDS          STAGES 0 TO 4: LAB ENGINE             STAGE 5: SEALED VAULT
   ├── Git Init & Hash Provenance       ├── Stage 0: intake_validator.py      ├── Pre-Vault Power Check
   ├── Link-Target File Backups         │   ├── Schema Validation & Hash      │   (YAML n_min threshold)
   ├── SQLite WAL Hash-Chain Ledger     │   ├── Feature Shift Leak (+1 bar)   ├── Vault Data Isolation
   │   (trials, stages, vault, etc.)    │   ├── Family Lineage & Variant Cap  │   (Restricted OS / Vault Service)
   ├── Loader Hard Date-Cap (<2026)     │   └── Translation-Fidelity Check    ├── Grant Token & Access Ledger
   └── Epoch E1/E2 Definition           ├── Stage 1: raw_baseline_engine.py   └── Hurdle Gates V1 to V6
                                        │   ├── 0-Indicator Pure Price/Time       ├── V1: Net E_R > 0
                                        │   ├── Per-Bar Variable Spread           ├── V2: OOS PF >= 1.15
                                        │   └── Anti-Salvage (Cost Cov >=1.5)     ├── V3: Bootstrap CI > 0
                                        ├── Stage 2: session_gate_engine.py       ├── V4: Retention >= 0.50
                                        │   └── In-Fold Session/Blackouts         ├── V5: DD Ceiling Constraint
                                        ├── Stage 3: regime_gate_engine.py        └── V6: Tail Loss Excursion
                                        │   └── In-Fold Trend/Vol/Shock
                                        ├── Stage 4: adaptive_cv_engine.py
                                        │   ├── T1: Rolling WFO (N >= 120)
                                        │   ├── T2: Expanding WFO (60-120)
                                        │   ├── T3: CPCV Pooling (N < 60)
                                        │   └── Politis-White Block Bootstrap
                                        ├── Stage 4b: robustness_engine.py
                                        │   ├── Plateau-Center Selection
                                        │   ├── 1.5x/2.0x Cost Stress
                                        │   ├── Entry Delay (+1 bar) Test
                                        │   ├── 1,000 Permutation Runs
                                        │   ├── 5,000 Path MC Resampling
                                        │   └── Deflated Sharpe Ratio (DSR)
                                        └── freeze.py (Frozen Hash Commit)
```

---

## Detailed Task Breakdown

### Task 0: Pre-Flight Governance, Backups, Ledger DB & Vault Isolation (MANDATORY)
**Goal:** Establish technical barriers, version control, cryptographic provenance, and database infrastructure before any code is executed.

- [ ] **Step 0.1: Initialize Git and Interim Provenance Hashes**
  - Initialize git repository in `Quant Lab Upgraded` and companion `Quant Lab`.
  - Configure `.gitignore` to strictly exclude data archives, raw vault files, and `_backups/`.
  - Create initial commit.
  - Record SHA-256 content hashes of `quant_core/` and `protocol_thresholds.yaml` into `docs/provenance_manifest.json`.
- [ ] **Step 0.2: Full Link-Target Backups**
  - Create snapshot directory `Quant Lab Upgraded/_backups/<YYYY-MM-DD_HHMMSS>/`.
  - Backup target contents of all NTFS directory junctions (specifically `C:\Users\Hamza\Desktop\Quant Lab\skills\` linked to `~/.gemini/config/skills/`).
  - Confirm execution user identity: `Hamza` (`C:\Users\Hamza\`).
- [ ] **Step 0.3: Build SQLite Hash-Chain Ledger Engine (`ledger_db.py`)**
  - Implement SQLite database in WAL mode at `Quant Lab Upgraded/data/ledger/quant_ledger.db`.
  - Create append-only tables: `trials`, `stage_results`, `vault_accesses`, `verdicts`, `epochs`, `families`.
  - Implement cryptographic hash chaining: each row stores `sha256(prev_row_hash + current_row_data)`.
  - Enforce trial uniqueness constraint on `sha256(family_id + descriptor_hash + param_vector + gate_config)` to prevent fold-inflation of $K$.
  - Provide export utilities generating read-only view snapshots to `trial_ledger.json` and `vault_access_ledger.json`.
- [ ] **Step 0.4: Technical Vault Quarantine & Loader Hard Date-Cap**
  - Move 2026 data files to isolated directory: `C:\Users\Hamza\Desktop\Quant Lab Isolated Vault\`.
  - Update `quant_core/data/loader.py` to assert a hard exception (`VaultQuarantineViolation`) if any query or file read requests data with timestamp $> \text{lab\_end}$ (`2025-12-31 23:59:59 UTC`).
  - Write unit test `tests/test_vault_quarantine_barrier.py` proving that regular loaders fail immediately when attempting to access 2026 data.
- [ ] **Step 0.5: Formalize Epoch Configuration & Exposure Record**
  - Update `protocol_thresholds.yaml` to specify both Epoch E1 (`2026-01-01` to `2026-10-31`, test budget 20) and Epoch E2 (accruing from `2026-11-01`).
  - Explicitly document in the ledger: *"E1 is exposed for any candidate evaluated against 2026 data prior to Protocol v5.0. Those candidates cannot qualify on E1."*

---

### Task 1: Skills & Knowledgebase Harmonization
**Goal:** Align all operational playbooks with Protocol v5.0, add missing asset profiles, strategy playbooks, and vault governance.

- [ ] **Step 1.1: Standardize Core Quant Skills**
  - Verify and lock `master-quant-orchestrator/SKILL.md`, `quant-tier1-validation/SKILL.md`, `quant-edge-discovery/SKILL.md`, `quant-raw-engine-certification/SKILL.md`, and `quant-regime-filter/SKILL.md`.
  - Ensure correct Protocol v5.0 stage taxonomy: Stage 0 (Intake), Stage 1 (Raw Baseline), Stage 2 (Session Gates), Stage 3 (Regime Gates), Stage 4 (Adaptive CV & Robustness), Stage 5 (Sealed Vault).
- [ ] **Step 1.2: Author Missing Asset Cost Profiles & Calendars Playbook**
  - Create `Quant Lab/skills/quant-asset-profiles-and-calendars/SKILL.md` covering per-bar spread distributions, swap schedules, IANA session boundaries, and rollover blackouts across FX, Gold/Metals, Indices, Crypto, and Equities.
- [ ] **Step 1.3: Author Strategy-Type Specific Playbooks**
  - Create `Quant Lab/skills/quant-strategy-type-playbooks/SKILL.md` covering specialized constraints for ML/predictive models, mean reversion, asymmetric trend, pairs/multi-leg, and grid/martingale MAE risk boundaries.
- [ ] **Step 1.4: Author Dedicated Vault Governance Skill**
  - Create `Quant Lab/skills/quant-vault-governance/SKILL.md` formalizing single-shot budgets, token issuance, lineage blocking, and the strict prohibition on subagent/researcher data inspection.
- [ ] **Step 1.5: Run Skills Consistency Audit & Record in CHANGELOG.md**
  - Execute automated cross-reference verification script.

---

### Task 2: Stage 0 Intake, Lineage & Causality Engine (`intake_validator.py`)
**Goal:** Implement Stage 0 pre-flight validating strategy descriptors, lineage, data integrity, feature leakage (+1 bar shift), and translation fidelity.

- [ ] **Step 2.1: Write Unit Tests in `tests/test_intake_validator.py`**
  - Test Protocol Section 8.5 schema compliance and SHA-256 descriptor hashing.
  - Test family lineage tracking and `max_variants_per_family` cap enforcement.
  - Test Feature $+1$ Bar Shift Test: delay features by 1 bar; assert leak detection if performance improves by $> \text{shift\_improvement\_tol}$ (Protocol 4.1).
  - Test Data Integrity: monotonic UTC timestamps, duplicate checks, $\ge 99\%$ completeness, gap detection, outlier spikes, and DST conversion.
  - Test Translation-Fidelity: trade-level reconciliation of Python trade signals against EA reference trades.
- [ ] **Step 2.2: Implement `quant_core/validation/intake_validator.py`**
  - Build `StrategyDescriptorValidator` enforcing Pydantic contracts and hashing.
  - Build `DataIntegrityChecker` enforcing monotonic timestamps, spread presence, and gap audits.
  - Build `FeatureCausalityTester` implementing the protocol's feature shift leak test and truncation invariance.
  - Build `TranslationFidelityValidator` comparing entry timestamps, directions, and realized $R$.
- [ ] **Step 2.3: Execute Unit Tests**
  - Run `pytest tests/test_intake_validator.py` and verify all tests pass.

---

### Task 3: Stage 1 Raw Baseline & Stage 2 Session Engine
**Goal:** Implement Stage 1 pure price/time baseline and Stage 2 in-fold session gate engine.

- [ ] **Step 3.1: Write Unit Tests in `tests/test_raw_baseline_and_session.py`**
  - Test Stage 1 Raw Baseline: pure OHLC/session logic (0 indicators), per-bar variable spread, commission, and swap.
  - Test Stage 1 Hurdle Gates: net $E_R > 0$, 90% stationary bootstrap lower bound $> 0$, Cost Coverage Ratio $\ge 1.5$, $E_R > 0$ under 1.5x cost stress, and $N \ge 100$.
  - Test Stage 2 Session Gate Engine: in-fold session selection, warm-up buffers ($\max(30\text{ min}, 6\text{ bars})$), NY rollover blackout (16:45–17:30 `America/New_York`), and adoption rule (improves pooled OOS, improves $\ge 60\%$ of folds, retains $\ge 40\%$ of trades).
- [ ] **Step 3.2: Implement `quant_core/validation/raw_baseline_engine.py`**
  - Build vectorized baseline runner charging dynamic per-bar spreads with documented P75 fallback.
  - Implement Politis-White stationary block bootstrap for confidence interval estimation.
- [ ] **Step 3.3: Implement `quant_core/validation/session_gate_engine.py`**
  - Build ex-ante candidate session filter evaluator operating strictly inside training folds.
- [ ] **Step 3.4: Run Unit Tests**
  - Execute `pytest tests/test_raw_baseline_and_session.py`.

---

### Task 4: Stage 3 Regime Gates & Stage 4 Adaptive Cross-Validation
**Goal:** Implement Stage 3 in-fold macro regime gates and Stage 4 Adaptive Cross-Validation (Topologies T1, T2, T3).

- [ ] **Step 4.1: Write Unit Tests in `tests/test_regime_and_adaptive_cv.py`**
  - Test Stage 3 `regime_gate_engine.py`: trend gate directionality (no with-trend gate on mean reversion), rolling past-only volatility bands, shock cooldown via ATR z-scores, and 60%-of-folds adoption rule.
  - Test Topology selection: $N_{\text{exp}} \ge 120 \rightarrow T_1$, $60 \le N_{\text{exp}} < 120 \rightarrow T_2$, $N_{\text{exp}} < 60 \rightarrow T_3$.
  - Test Purge & Embargo fold isolation across T1, T2, and T3 (45 splits, 9 paths for T3).
  - Test Determinism: identical random seed produces bitwise-identical bootstrap distributions.
- [ ] **Step 4.2: Implement `quant_core/validation/regime_gate_engine.py`**
  - Calibrate trend, volatility, and compression states strictly within train folds.
- [ ] **Step 4.3: Implement `quant_core/validation/adaptive_cv_engine.py`**
  - Wire Topologies T1, T2, and T3.
  - Bind all hurdle thresholds to `protocol_thresholds.yaml` (WFE $\ge 0.50$, OOS PF $\ge 1.15$, fold consistency $75\% / 70\%$, effective $N_{\text{eff}}$, PBO $\le 0.30$).

---

### Task 4b: Stage 4 Robustness Engine & Parameter Freeze
**Goal:** Implement the full Stage 4 robustness stress battery and parameter freeze mechanism.

- [ ] **Step 4b.1: Write Unit Tests in `tests/test_robustness_and_freeze.py`**
  - Test Plateau Stability: neighbor-positive fraction $\ge 0.80$, median ratio $\ge 0.70$, selection at plateau center.
  - Test Execution Friction Stress: 1.5x cost multiplier (gating) and 2.0x (reported).
  - Test Entry Delay (+1 bar) execution realism test (gating).
  - Test 1,000-run random-entry permutation test ($p \le 0.05$).
  - Test 5,000-path block bootstrap Monte Carlo: 5th percentile terminal $R > 0$.
  - Test Deflated Sharpe Ratio calculation using unique trial count $K$ from SQLite ledger.
  - Test `freeze.py`: parameter locking, descriptor hash generation, and frozen manifest creation.
- [ ] **Step 4b.2: Implement `quant_core/validation/robustness_engine.py`**
  - Combine plateau analysis, cost stress, entry delay, permutation tests, Monte Carlo, and DSR.
- [ ] **Step 4b.3: Implement `quant_core/validation/freeze.py`**
  - Lock parameter vectors, gate configurations, and code commit hash into a signed frozen descriptor.

---

### Task 5: Stage 5 Sealed Epoch Vault Engine & Decision Table
**Goal:** Implement `vault_2026_runner.py` with explicit hurdles V1–V6, YAML $n_{\text{min}}$, single-shot protection, and crash-replay safety.

- [ ] **Step 5.1: Write Integration Tests in `tests/test_vault_runner.py`**
  - Test Pre-Vault Power Check: reads `n_min` from YAML; if underpowered, emits `UNDERPOWERED` without reading vault data.
  - Test Lineage/Exposure Check: exposed or lineage-blocked candidate is rejected without reading vault data.
  - Test Epoch Budget Exhaustion: rejects candidates when budget (20 for E1) is reached.
  - Test Crash-Replay Safety: crash after `VAULT_STARTED` replays only with identical hash, commit, data snapshot, and seed; otherwise marked `INVALID`.
  - Test Hurdles V1 to V6:
    * V1: Net $E_R > 0$
    * V2: Vault PF $\ge 1.15$
    * V3: Stationary bootstrap lower $90\%$ CI $> 0$
    * V4: Performance retention $\ge 0.50$ of Lab OOS
    * V5: Max Drawdown $\le \min(15R, 1.25 \times \text{Lab MC } 95\text{th-pct DD})$
    * V6: Tail loss within declared MAE ceiling
- [ ] **Step 5.2: Refine `quant_core/validation/vault_2026_runner.py`**
  - Implement V1–V6 verification, atomic SQLite logging (`VAULT_STARTED` -> result transaction), and 6-state decision table.
  - Generate filesystem status views in `strategies/{validated,retired,rejected,underpowered,inconclusive,invalid}/`.

---

### Task 6A: Pipeline Self-Validation (Canary Suite)
**Goal:** Prove the pipeline itself is statistically sound before any real candidate is evaluated.

- [ ] **Step 6A.1: Implement Canary Suite Harness (`quant_core/validation/canary_suite.py`)**
  - **Null Canaries:** Run $\ge 200$ synthetic random-entry strategies through Stages 0 to 4 and a synthetic pseudo-vault. Assert pass rate through Stage 4 is $\le 2\%$, and pseudo-vault qualification is $\le 5\%$.
  - **Power Canaries:** Inject synthetic $+0.25R$ edge. Assert qualification rate $\ge 80\%$.
  - **Leak Canary:** Inject 1-bar lookahead into feature generator. Assert Stage 0 catches it $100\%$ of the time.
  - **Regression Set:** Verify historical known-verdict benchmark strategies produce bitwise-identical results.
- [ ] **Step 6A.2: Execute Canary Suite and Halt on Failure**
  - Run `python -m quant_core.validation.canary_suite`. If any canary hurdle fails, halt and do not proceed to real candidates.

---

### Task 6: Resequenced Candidate Ingestion & Execution
**Goal:** Execute legacy migration, state-machine daemon, Lab-only dry run, exposure triage, and clean vault qualification.

- [ ] **Step 6.1: Build State Machine Daemon (`quant_validation_daemon.py`)**
  - Implement resumable per-stage caching keyed by `(descriptor_hash, stage, data_snapshot, code_hash, thresholds_version)`.
  - Support parallel processing for Stages 0 to 4, strictly serial execution for Stage 5.
- [ ] **Step 6.2: Build Legacy Candidate Adapter & Audit Candidate Registry**
  - Parse existing Markdown candidate dossiers (`CAND_STRAT_*.md`) in `strategies/candidate/`.
  - Convert to validated Protocol 8.5 JSON descriptors, logging all default assumptions.
  - Compile the explicit list of all candidate IDs.
- [ ] **Step 6.3: Lab-Only Dry Run (Stages 0 to 4)**
  - Run all candidates through Stages 0 to 4 with **zero vault reads**.
  - Review Lab-only scorecards, WFE, plateau metrics, and autopsies.
- [ ] **Step 6.4: Exposure Triage**
  - Audit candidate history against prior 2026 access. If no historical ledger exists, mark candidate as **exposed**.
  - Apply lineage blocking: candidates derived from exposed parents are marked exposed.
  - Mark exposed candidates as `INCONCLUSIVE` (`reason: EXPOSED_E1`) without reading vault data.
  - Rank clean frozen candidates by descending Lab DSR to establish strict vault entry order (capped at budget = 20).
- [ ] **Step 6.5: Sealed Vault Execution**
  - Pass clean, frozen, powered candidates through `vault_2026_runner.py` one at a time.
  - Commit results to SQLite ledger.
- [ ] **Step 6.6: Consolidated Reporting & Changelog**
  - Generate comprehensive qualification report labeling qualified strategies *"Edge Qualified, Parity Pending"*.
  - Calculate estimated false qualification count ($E = \text{trials} \times \alpha$).
  - Update `CHANGELOG.md` with full execution records.
