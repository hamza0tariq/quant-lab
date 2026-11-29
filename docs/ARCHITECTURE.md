# Architecture — components, surfaces, auth, failure modes (Phase 4)

The quant lab is a **strategy validation lab** (validation only, no
trading). No agent owns the lab: all state lives in shared, boring storage
so switching agents mid-work needs zero extra work — open the same repo +
Drive + VM and continue. Tool-level detail: `docs/TOOL_MAP.md`. Sync
discipline: `docs/SYNC_MODEL.md`. Flows: `docs/DATA_FLOW.md`.

> **Repository split (2026-11-29).** This public repository holds the
> framework only: engine, control plane, dashboard, tools, tests, skills,
> and docs. Strategy candidates (`strategies/`), the research
> knowledgebase (`knowledgebase/`), doctrine documents (`docs/MATEO_*.md`),
> the populated data catalog (`data/catalog.json`, `data/chromosomes/`),
> and run reports live in a **separate private companion repository**.
> On machines that run the full lab, the private repo is cloned alongside
> this one and its directories are symlinked in (`.gitignore` guarantees
> they are never committed here). The framework runs standalone with your
> own candidates and data.

## 1. Components

| Component | What it holds / does | Notes |
|---|---|---|
| **GitHub** — public repo `hamza0tariq/quant-lab` + private companion repo | Source of truth split in two: this public repo holds **code, skills, docs**; the private companion holds **candidates, knowledgebase `.md`, doctrine docs, populated catalog, hypotheses**. Every agent clones/pulls both; workers pin a commit per job so any run is reproducible. | Candidates: `strategies/candidate/*.md` (CandidateSpec v6, private repo, symlinked in locally). Skills: `skills/*/SKILL.md`. Secrets and candle data **never** enter Git (`.gitignore`). |
| **Google Drive** — folder `Quant Lab/` | **Candle data, run outputs, ledger exports, raw research.** `data/catalog.json` in Git points at Drive paths (`Quant Lab/data/cleaned/`, `Quant Lab/data/binance_futures/`). | Synced/mounted on the owner's desktop, so desktop agents see data/outputs/exports as local files. |
| **VM** — AWS EC2, tailnet `100.116.67.44` | **Control plane**: API + dashboard (:8765), MCP (:8766), SQLite ledger (engine ledger + control DB), job execution, nightly ledger export. Single-writer ledger via the API. | Ubuntu, 2 vCPU / 1 GiB RAM, 30 GB EBS. Services bound to the tailnet IP only. VM holds working data slices only — canonical payloads stay in Drive. |
| **Agent sandboxes** | Ephemeral compute (Muse sandbox, other agent sandboxes) for heavy jobs (ingest scans, KB rebuilds, audits). | Sandboxes are disposable; results must land in Git/Drive/ledger — never sandbox-only state. |
| **Owner desktop** (Windows) | Local git clone + Drive mount + MCP config to the VM. Runs Claude Code and Antigravity. | Setup: `docs/SETUP_DESKTOP.md`. |
| **Tailscale** (tailnet) | Private network connecting Muse's VM, the quant-lab VM, and the owner's devices. The **only** network path to the VM services. | No public exposure; no Cloudflare in v1. |

### VM services

| Service (systemd) | What | Port |
|---|---|---|
| `quantlab-api.service` | `uvicorn control_plane.api:app` — HTTP API + dashboard (`web_dashboard/frontend/index.html` at `GET /`) | 8765 |
| `quantlab-mcp.service` | `python -m control_plane.mcp_server` — MCP JSON-RPC (`POST /mcp`) | 8766 (`MCP_PORT`) |
| `quantlab-export.service` + `.timer` | Nightly `tools/export_ledger.py` → `$QUANT_LAB_EXPORT_DIR/<utc>/`, then synced to Drive | — |

All units: `WorkingDirectory=/home/ubuntu/quant-lab-repo`,
`EnvironmentFile=/home/ubuntu/.quant-lab/env`, venv
`/home/ubuntu/quant-lab-venv`, `Restart=on-failure`. Install/update:
`deploy/README_PHASE2.md`.

## 2. Agent surfaces

| Surface | How it reaches the lab | Can do | Cannot do |
|---|---|---|---|
| **Muse app** (main) | GitHub + Drive connectors; Tailscale to the VM (API/MCP). | Full: read/write repo + Drive, KB search, candidate work, submit validation (owner-gated), ledger reads. | Trade (scope). |
| **Gemini web/mobile app** | Google Drive files + `GEMINI.md` context (app surface, not API). | Research, hypothesis drafting, review via Drive files. | No MCP, no engine execution, no direct Git/ledger access. Quantitative work must go through an MCP/API-capable surface. |
| **Claude Code + Antigravity** (desktop) | Local git clone + Drive mount + MCP config to the VM (`docs/mcp/`). | Full: local `tools/*`, engine locally or via VM `submit_validation`, KB capture/search. | Trade (scope). |
| **VM chat panel** | Dashboard chat tab → `POST /api/chat` → `control_plane/chat_router.py` → Gemini / Groq / OpenRouter APIs. | Research/review chat with Tier-0 context; *propose* structured JobSpecs. | Never computes numbers, never executes. Proposals are schema-checked and still need the §42 owner gate. |
| **Gemini CLI** | MCP config (`docs/mcp/gemini-cli.json`) → VM :8766. | Same MCP tools as desktop agents. | Trade (scope). |

**Doctrine is identical on every surface.** All agents load the same
`skills/*/SKILL.md` + `skills/_shared/quant_constants.yaml` (Mateo block on
top) + `docs/TOOL_MAP.md`, and operate mechanically per §21/§30:
schema-validated job specs, mandatory Edge Brief, numbers only from tool
outputs, numeric gates, fail-closed. A backend that cannot call the VM
API/tools may only do research/review — quantitative execution still runs
through the deterministic engine (`quant_core/`).

**Owner gate (§42).** No validation run executes without explicit owner
approval for that candidate. Enforced in code: `owner_approved` must be
exactly `true` in the JobSpec (API `POST /jobs/validate` and MCP
`submit_validation`), and the dashboard submit tab sits behind the same
gate. There is no autonomous fleet revalidation.

## 3. Data placement

| Data | Home | Why / rules |
|---|---|---|
| Code, skills, candidates, docs, KB `.md`, hypotheses | **Git** | Versioned, reviewable, reproducible (commit pinned per job). Candidate files carry spec only — no results/metrics/verdicts. |
| Candle payloads (parquet/CSV), run outputs, ledger exports, raw research | **Google Drive** (`Quant Lab/…`) | Large/binary; `data/catalog.json` in Git is the registry (symbol, timeframe, source, measured start/end, rows, columns, sha256, Drive path, `source_tz`). Datasets are immutable once registered; corrections create a new dated file + catalog entry. |
| Live ledger (engine ledger + control DB), job state, chat usage | **VM SQLite** (`$QUANT_LAB_LEDGER_DB`, `$QUANT_LAB_CONTROL_DB` under `$QUANT_LAB_STATE_DIR`) | Single-writer via the API; nightly export to Drive/Git so VM loss loses nothing. |
| Secrets | VM `~/.quant-lab/env` (chmod 600) / per-agent vaults | Never in Git, never in chat, never in candidate/dossier files. Repo ships names/shapes only (`.env.example`, `config/*.example.json`). |

Timezone rule (§34, fail-closed): every dataset carries a declared
`source_tz`; the engine only ever sees UTC. MT5 payloads are broker server
time (ET+7: UTC+2 winter / UTC+3 summer, daily close 17:00 ET); Binance
payloads are true UTC. Evidence and rejects: `data/ingest_report.md`.

## 4. Auth model

- **Tailscale is the network boundary.** The VM binds API/MCP to its
  tailnet IP (`100.116.67.44`) only — never a public interface. Only
  tailnet members can reach :8765/:8766 at all.
- **Machine auth: `X-API-Key`.** `/api/*`, `/jobs*`, `POST /mcp` require
  header `X-API-Key` == `QUANT_LAB_API_KEY` (VM env). Unset key fails
  closed (503), never open. `GET /health` is the only unauthenticated
  route and returns `{status, commit}` only.
- **Dashboard: no login by default** (owner decision 2026-11-29). The
  dashboard browser rides a same-origin `ql_dash` cookie (set by `GET /`)
  for its `/api` calls. `QUANT_LAB_DASHBOARD_AUTH=basic` re-enables HTTP
  Basic (`QUANT_LAB_DASH_USER` / `QUANT_LAB_DASH_PASSWORD`) if the owner
  wants a login again.
- **Git access is per-agent and revocable.** Muse uses the GitHub
  connector; the VM and desktop use their own SSH deploy keys / personal
  credentials. Revoke one agent without touching the others. No shared
  secrets.
- **Chat-backend keys are VM-only.** `GEMINI_API_KEY`, `GROQ_API_KEY`,
  `OPENROUTER_API_KEY` live in the VM env file, are never logged or
  echoed (status endpoints report configured yes/no only), and are
  revocable per provider. Usage is logged per call (`chat_usage`).
- **MCP keys are owner-issued per agent.** Each agent's MCP config carries
  `X-API-Key: ${QUANT_LAB_API_KEY}` (env var name only in Git — see
  `docs/mcp/README.md`); the value is issued by the owner and stored in
  that agent's local env, never committed.

## 5. Failure modes

| Failure | Effect | Recovery / mitigation |
|---|---|---|
| **VM down / lost** | API, dashboard, MCP, live ledger unavailable. Git + Drive unaffected. | Rebuild the VM from Git (`deploy/README_PHASE2.md`), restore the ledger from the latest Drive export (`tools/restore_ledger.py` — verifies sha256, row counts, hash-chain integrity). Nightly exports bound the loss to < 1 day of ledger writes. |
| **Tailscale unreachable** | No surface can reach the VM. Desktop agents keep working locally (clone + Drive mount); Muse keeps GitHub/Drive. | Restore tailnet connectivity; no data loss (VM state persists). |
| **Drive unavailable / unsynced** | Candle payloads and exports unreachable; catalog still in Git. | Wait for sync; engine runs need `QUANT_LAB_DATA_DIR` slices — never substitute unverified local copies (fail-closed). |
| **GitHub unavailable** | No pushes/pulls. Local clones keep working. | Commit locally; push when service returns. VM keeps running its pinned checkout. |
| **Chat backend key missing / provider down** | That backend returns `backend_not_configured` / error; other backends unaffected. | Owner supplies/rotates the key in the VM env; `GET /api/chat/backends` shows status. Chat is never on the critical path for validation. |
| **Job fails mid-run** | Failure recorded on the job row; poll `GET /jobs/{id}`. Candidate file is never modified by a run. | Fix the cause (data, spec) and resubmit — still owner-gated per candidate. |
| **Ledger corruption suspected** | Hash-chain verification fails. | Restore from the last verified export; never hand-edit ledger DBs. `tools/restore_ledger.py` exits nonzero on any mismatch. |
| **Agent hits usage limits** | That surface stalls. | Switch surfaces (Muse ↔ Claude Code/Antigravity ↔ Gemini app) — state is in Git/Drive/ledger, so the next agent resumes from files, not from chat history. |
| **Secret leaked into Git** | Credential exposure. | Rotate the credential immediately (per-agent revocable by design), purge from history, re-issue. Prevention: `.gitignore` + names-only `.env.example`; secret-scan before push. |

## 6. Scaling notes

- **Adding a pair/timeframe** is a data operation: drop the file in Drive
  `Quant Lab/data/cleaned/`, run `tools/ingest_catalog.py`, review
  `data/ingest_report.md` — no code change (`data/README.md`).
- **Adding a tool/skill**: add the script under `tools/` (or a
  `skills/<name>/SKILL.md`), then add a row to `docs/TOOL_MAP.md` so every
  surface discovers it.
- **Heavy work** (ingest scans, KB/graph rebuilds, audits) runs in agent
  sandboxes or on the desktop, not on the 1 GiB VM; the VM runs the
  control plane and validation jobs.
- **Free-tier constraint**: AWS free plan + Drive + Tailscale free tier.
  The AWS account must be upgraded to a paid plan before the free plan
  ends or the account closes — owner action, tracked outside this repo.
