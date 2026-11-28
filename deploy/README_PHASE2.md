# Phase 2 control plane — VM deployment

Lean control plane (`control_plane/`) replacing the legacy
`web_dashboard/backend/server.py` (do not extend the legacy server).
The existing frontend (`web_dashboard/frontend/index.html`) is served
as-is at `GET /`.

## Services (systemd, `deploy/systemd/`)

| Unit | What | Port |
|---|---|---|
| `quantlab-api.service` | `uvicorn control_plane.api:app` (MemoryMax=700M) | 8765 |
| `quantlab-mcp.service` | `python -m control_plane.mcp_server` | 8766 (`MCP_PORT`) |
| `quantlab-export.service` + `.timer` | nightly `tools/export_ledger.py` | — |

All units: `WorkingDirectory=/home/ubuntu/quant-lab-repo`,
`EnvironmentFile=/home/ubuntu/.quant-lab/env`,
venv at `/home/ubuntu/quant-lab-venv`, `Restart=on-failure` (services).

Install:

```bash
sudo cp deploy/systemd/quantlab-*.service deploy/systemd/quantlab-*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now quantlab-api quantlab-mcp quantlab-export.timer
```

## Environment variables (names only — values live in the VM env file, never in Git)

| Variable | Purpose |
|---|---|
| `QUANT_LAB_ROOT` | repo checkout path |
| `QUANT_LAB_BIND` | bind host for API/MCP (default `127.0.0.1`; Tailscale IP on VM) |
| `QUANT_LAB_STATE_DIR` | state dir: control DB + results (default `<repo>/.state`) |
| `QUANT_LAB_CONTROL_DB` | control DB path (overrides state dir) |
| `QUANT_LAB_RESULTS_DIR` | validation output root (`<dir>/<job_id>/…`) |
| `QUANT_LAB_LEDGER_DB` | shared engine ledger DB (one ledger for all jobs) |
| `QUANT_LAB_DATA_DIR` | candle payload dir — must point at the `cleaned/` folder itself (loader resolves catalog basenames directly inside it) |
| `QUANT_LAB_EXPORT_DIR` | nightly export root |
| `QUANT_LAB_API_KEY` | `X-API-Key` for `/api/*`, `/jobs*`, `/mcp` |
| `QUANT_LAB_DASH_USER` / `QUANT_LAB_DASH_PASSWORD` | HTTP Basic for dashboard pages |
| `MCP_PORT` | MCP port (default 8766) |
| `GEMINI_API_KEY` / `GROQ_API_KEY` / `OPENROUTER_API_KEY` | chat backends (Phase 3 live calls) |
| `CHAT_BACKEND_DEFAULT` | optional chat default (`gemini`\|`groq`\|`openrouter`) |

## Auth

- `GET /health` — no auth; returns `{status, commit}` only.
- `/api/*`, `/jobs*`, `POST /mcp` — `X-API-Key` header == `QUANT_LAB_API_KEY`
  (dashboard browser calls ride the `ql_dash` cookie set by `GET /`).
- `GET /` (dashboard) — **no login by default** (owner decision
  2026-11-29; Tailscale membership is the boundary, bind is tailnet-IP
  only). `QUANT_LAB_DASHBOARD_AUTH=basic` re-enables HTTP Basic
  (`QUANT_LAB_DASH_USER`/`QUANT_LAB_DASH_PASSWORD`).
- Unset API key fails closed (503) for `/api/*`, never open.

## API surface

- `GET /api/candidates`, `GET /api/candidates/{id}` — candidates + per-track status.
- `POST /jobs/validate` — structured JobSpec (plan §41: `target_rr` any value,
  `direction_mode`, `order_type`, `limit_tif_bars` 2–3, `sibling_instruments`,
  `seed` default 20261027; unknown fields rejected). Runs in a background
  thread; poll `GET /jobs/{id}`; list via `GET /jobs`.
- `GET /api/runs/{job_id}/artifacts` — dossier/scorecard/result paths + scorecards.
- `GET /api/ledger/summary` — engine-ledger counts + recent verdicts (read-only).
- `GET /api/kb/search?q=&limit=`, `GET /api/kb/entry?path=`, `POST /api/kb/capture`.
- `POST /api/chat` — chat-router skeleton (Phase 2: no live LLM calls; proposes
  JobSpecs only, never executes).
- `POST /mcp` — MCP JSON-RPC (`initialize`, `tools/list`, `tools/call`):
  `search_knowledgebase`, `get_kb_entry`, `add_research`, `list_candidates`,
  `submit_validation`, `get_run`, `ledger_summary`.

Per-track status (`status_sprint`/`status_harvest` ∈
candidate/qualified/rejected/retired, plan §40) is copied verbatim from
scorecards written by `tools/run_dual_track.py` — the API never computes
metrics.

## Ledger export / restore

- Export: `python tools/export_ledger.py` → `$QUANT_LAB_EXPORT_DIR/<utc>/`
  (sqlite backup snapshots + JSON per table + `manifest.json` with row
  counts + sha256). Runs nightly via the timer; exports are then synced to
  Drive by the existing sync path.
- Restore: `python tools/restore_ledger.py --snapshot <export-dir>
  --target <ledger.db> [--control-target <control.db>]` — verifies sha256,
  row counts, and hash-chain integrity; exits nonzero on any mismatch.

## Updating code on the VM

Two supported paths (pick one per change; Git remains source of truth):

1. **Deploy-key git pull (preferred):** `cd /home/ubuntu/quant-lab-repo &&
   git pull` using the repo deploy key, then
   `sudo systemctl restart quantlab-api quantlab-mcp`.
2. **rsync:** `rsync -az --exclude .state --exclude '*.db' <repo>/ ubuntu@<vm>:quant-lab-repo/`
   then restart the same services. Never rsync secrets or DBs.

Dependency changes: `/home/ubuntu/quant-lab-venv/bin/pip install -r requirements.txt`
before restarting.
