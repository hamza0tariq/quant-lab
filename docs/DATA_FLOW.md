# Data flows — idea to verdict, ingest, KB loop, sync (Phase 4)

How data moves through the quant lab. Components: `docs/ARCHITECTURE.md`.
Tools/routes: `docs/TOOL_MAP.md`. The one rule that governs every flow:
**numbers come only from deterministic tool outputs** — agents never
compute, estimate, or invent metrics, and every quantitative step is
fail-closed.

## 1. Main flow: idea → candidate → validation → verdict

```
idea / paper / video / owner discussion
        │
        ▼
KB capture (Stage A) ──► KB normalize (B) ──► enrich (C) ──► reindex/graph (D)
        │                                                       │
        │◄────────────── KB search (E, Tier-2) ◄────────────────┘
        ▼
Edge Brief (mandatory, §30) ──► CandidateSpec v6 file (strategies/candidate/)
        │
        ▼
Stage-0 validation (tools/validate_candidates.py) ──► registration (G0, family K++)
        │
        ▼
OWNER GATE (§42): explicit owner approval for this candidate
        │
        ▼
Dual-track validation (Sprint + Harvest, independent verdicts, §40)
        │
        ├──► dossier.sprint.md + scorecard.sprint.json
        ├──► dossier.harvest.md + scorecard.harvest.json
        └──► dual_track_summary.json
        │
        ▼
Ledger (hash-chained, VM) ──► nightly export ──► Drive/Git
        │
        ▼
KB verdict feedback (Stage E) + per-track status (candidate/qualified/rejected/retired)
```

Step by step:

1. **Capture.** Raw material (owner idea, discussion, YouTube transcript,
   SSRN paper, article) is captured into the knowledgebase with
   `tools/kb_capture.py` (or `POST /api/kb/capture` / MCP `add_research`).
   Capture is decoupled from extraction — knowledge is never trapped in a
   queue waiting for an AI pool. See `docs/KB_PIPELINE.md`.
2. **Normalize + enrich + reindex.** `tools/kb_normalize.py --apply`
   backfills canonical frontmatter; enrichment adds synthesis
   (`kb_capture.py --enrich … --synthesis-file …`); `--reindex` rebuilds
   `knowledgebase/kb_index.json` and attempts the Graphify rebuild
   (`knowledgebase/graphify-out/graph.json`).
3. **Edge Brief (mandatory, §30).** Before any candidate exists, the agent
   writes the brief: mechanism (who is on the other side, why it
   persists), driver class (fixed taxonomy), verbatim provenance (quoted,
   never paraphrased numbers), expected signature incl. falsification
   conditions, fixed-vs-tunable split (mechanism-fixed elements are never
   grid-searched), native↔lab instrument mapping. If the mechanism cannot
   be stated, the idea is not ready to test.
4. **Candidate file.** One CandidateSpec v6 file per candidate:
   `strategies/candidate/<strategy_id>.md` (YAML frontmatter = machine
   spec, Markdown body = human record). **Spec only — no results, metrics,
   or verdicts.** Sessions in IANA timezones only; direction declared
   ex-ante; `engine` must be registered in
   `quant_core/validation/strategy_dispatch.py`; `symbol` must exist in
   `data/catalog.json`. Schema: `strategies/candidate/README.md`.
5. **Stage-0 validation + registration.** `tools/validate_candidates.py`
   rejects (fail-closed, with reason codes): unknown engine, missing
   required field, value outside grid, free-parameters over cap, non-IANA
   session tz, overnight without swap, any result field present.
   Registration (G0) writes the `trial` block and increments family K —
   every grid point, direction, order-type variant, and sibling counts
   toward honest K.
6. **Owner gate (§42).** A validation job executes **only** on explicit
   owner instruction for that candidate. Enforced in code:
   `owner_approved=true` is required by `POST /jobs/validate` and MCP
   `submit_validation`; the dashboard submit tab sits behind the same
   gate. Chat backends may *propose* a JobSpec but can never submit one.
7. **Dual-track validation (§40/§41).** `tools/run_dual_track.py` runs the
   candidate through `UniversalValidationPipeline` **twice** — once with
   its Sprint geometry profile, once with its Harvest profile — producing
   independent per-track verdicts. One track's verdict never affects the
   other; both-pass, one-pass, and both-rejected are all valid outcomes.
   R geometry is declared per edge (no hard band); long/short and
   limit/market variants are tested as declared (Mateo maker limits:
   2–3 bar TIF). Numbers are copied from pipeline result dicts; anything
   absent stays `null` (UNKNOWN) in the scorecard — never filled in.
8. **Outputs.** Per run: `dossier.{sprint,harvest}.md`,
   `scorecard.{sprint,harvest}.json`, `result.{sprint,harvest}.json`,
   `dual_track_summary.json` under the results dir (VM:
   `$QUANT_LAB_RESULTS_DIR/<job_id>/`; local: the `--out` dir). Raw trade
   lists / equity curves stay as files in Drive, referenced by path.
9. **Ledger.** Every trial and verdict is written to the hash-chained
   engine ledger (`quant_core/ledger/ledger_db.py`, VM
   `$QUANT_LAB_LEDGER_DB`); per-track status is mirrored in the control
   DB. `tools/export_ledger.py` snapshots both nightly (sqlite backup +
   JSON per table + `manifest.json` with sha256); exports sync to Drive.
   `tools/restore_ledger.py` verifies sha256, row counts, and hash-chain
   integrity on restore.
10. **Feedback.** The verdict is recorded back into the KB
    (`kb_capture.py --record-verdict <kb-id> --candidate <id> --sprint <v>
    --harvest <v>`), closing the loop: future KB searches see what was
    tested and what happened. Rejection taxonomy: only `EDGE_FALSE`
    closes a track; other rejections (data, spec, friction) leave the
    candidate fixable.

**Vault note.** Vault epoch E1 (2026-01-01 → 2026-10-31) is CONSUMED
(`config/protocol_thresholds.yaml`), so QUALIFIED is unreachable until a
clean forward epoch accrues — the best current outcome is
FORWARD_TEST_PENDING. This is deliberate: a consumed holdout can never
certify again.

## 2. Candle ingest (§34: declared source_tz → UTC)

```
new candle file ──► Drive Quant Lab/data/cleaned/ (or binance_futures/)
        │
        ▼
tools/ingest_catalog.py --scan cleaned=<path> --scan binance_futures=<path>
        │  measures from the DATA: rows, actual start/end, sha256, columns,
        │  alignment, gaps, duplicates — never trusts filename dates
        ├──► registered ──► data/catalog.json datasets[] (with source_tz)
        └──► rejected   ──► data/catalog.json rejects[] (with reasons, fail-closed)
        │
        ▼
data/ingest_report.md (review) ──► quant_core.data.loader resolves via catalog
        │
        ▼
engine sees UTC only (quant_core/data/tzconv.py)
```

- **Declared `source_tz` per dataset (mandatory).** Each catalog entry
  carries `source_tz` (IANA name or an explicitly declared broker offset),
  `start`/`end` in source-tz wall clock, and `utc_start`/`utc_end` as the
  UTC-normalized registered view. Strategies/engine only ever see UTC.
- **Verified determinations** (`data/ingest_report.md`): MT5 payloads
  (CSV + parquet) are broker server time `America/New_York+7h` (UTC+2
  winter / UTC+3 summer following **US** DST, daily close 17:00 ET) —
  parquet epoch-seconds encode broker wall clock as if UTC and are **not**
  true UTC. Binance futures are true UTC.
- **Sanity checks (fail-closed):** DST transition bars (ambiguous →
  first occurrence; nonexistent → gap, never shifted), alignment, gaps
  > 14 days, duplicates, degenerate/corrupt timestamps. Rejected files
  never enter `datasets[]`.
- **Immutability:** datasets never change once registered; corrections
  create a new dated file + catalog entry so old runs stay reproducible.
  Adding a pair/timeframe is this flow only — no code change.

## 3. KB expansion loop

```
new material (idea / transcript / paper / discussion / verdict)
        │
        ▼
Stage A capture ──► Stage B normalize ──► Stage C enrich ──► Stage D reindex+graph
        │                                                        │
        └──────────── Stage E search (kb_query / API / MCP) ◄────┘
                              │
                              ▼
              Edge Briefs, hypotheses, reviews cite snippets
              WITH locators (file+line / video+timestamp / SSRN+page)
```

- Full stage contract: `docs/KB_PIPELINE.md`. Canonical frontmatter is
  owned by `tools/kb_common.py` — every KB tool reads/writes through it.
- Retrieval is Tier-2 only (`docs/CONTEXT_BUDGET.md`): top-k snippets with
  locators via `tools/kb_query.py` / `GET /api/kb/search` / MCP
  `search_knowledgebase`; relationship questions go to the Graphify graph
  (`knowledgebase/graphify-out/graph.json`). Full transcripts and papers
  stay in Drive — cited, not pasted. Agents load
  `docs/MATEO_DOCTRINE.md` instead of the 726 transcripts.
- IDs never change; near-duplicates are flagged
  (`possible_duplicate_of`), never auto-merged; migration is lossless
  (legacy fields preserved under `legacy:`).

## 4. Sync flows per surface

| Surface | Reads | Writes | Sync discipline |
|---|---|---|---|
| **Muse app** | GitHub + Drive connectors; VM API/MCP over Tailscale | Git commits (code/candidates/docs), Drive outputs, KB captures, owner-gated job submissions | Same repo/Drive/ledger as everyone; work done here is visible everywhere. |
| **Gemini web/mobile app** | Drive files + `GEMINI.md` | Research notes/hypotheses as Drive files (later captured into the KB by an MCP-capable surface) | No MCP, no engine. Anything quantitative must be re-executed through the engine — Gemini output is never a result. |
| **Claude Code / Antigravity (desktop)** | Local clone + Drive mount; MCP to VM | Git commits/pushes; local `tools/*` runs; MCP KB/job calls | `git pull` is the sync step. Edit code/candidates → commit/push; read data/outputs via the Drive mount. Never edit exported artifacts in place. |
| **VM chat panel** | Tier-0 context (AGENTS.md, TOOL_MAP.md, quant_constants.yaml) | Chat replies; *proposed* JobSpec JSON (schema-checked, not executed) | Every call logs a `chat_usage` row. Execution still requires the §42 owner gate at submit time. |
| **VM services** | Git (deploy-key pull), Drive data slices | Results dirs, ledger DBs, nightly exports → Drive | VM writes outputs/exports; desktop agents write research/candidates via Git. Drive files are never edited in two places at once. |
| **Agent sandboxes** | Git clone, Drive slices | Results must land in Git/Drive/ledger | Sandbox-local state does not exist. If it is not in Git, Drive, or a VM ledger export, it never happened. |

**Reproducibility.** Every job pins its git commit + dataset catalog
version + seed (default `20261027`), so any agent can reproduce any run
from files alone. Checkpoints go to Git/ledger — sessions resume from
files, not from long transcripts.
