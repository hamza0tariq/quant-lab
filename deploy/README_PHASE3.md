# Phase 3 — UI sync (dashboard + chat panel + Quant Lab space)

## VM dashboard (full control surface)

Served by `control_plane.api` at `GET /` on `http://100.116.67.44:8765/`
(Tailscale only; **no login** — owner decision 2026-11-29: the security
boundary is Tailscale membership, bind stays on the tailnet IP only,
never public. Set `QUANT_LAB_DASHBOARD_AUTH=basic` in the VM env to
re-enable the HTTP Basic login). Single-file frontend
(`web_dashboard/frontend/index.html`, no CDN dependencies) with tabs:
Overview, Candidates (full 227 registry incl. `_manual_review`),
Candidate detail (Edge Brief + Sprint/Harvest profiles), Runs
(dossiers/scorecards viewer), Submit Job, Knowledgebase
(search/entry/capture), Ledger, Chat.

Auth: `/api/*` and `/jobs*` accept `X-API-Key` (machine clients) **or**
the same-origin `ql_dash` cookie set when the dashboard page is served
(HttpOnly; value = API key, so the owner never types anything; in
`basic` mode valid Basic credentials also pass). Fail-closed
when neither is configured.

Owner gate (plan §42): `POST /jobs/validate` and MCP
`submit_validation` require `owner_approved: true` in the JobSpec —
enforced in the API schema **and** `core.create_job`. Validation runs
execute only on explicit owner instruction, one candidate at a time.
The Submit tab additionally requires typing the candidate id to confirm.

New/changed endpoints (Phase 3):

- `GET /api/overview` — candidate/KB/job/ledger counts + chat backend status.
- `GET /api/runs/{job_id}/dossier?track=sprint|harvest` — dossier markdown.
- `GET /api/ledger/status` — per-track `strategy_status` rows.
- `GET /api/chat/backends` — configured booleans + models (never keys).
- `GET /api/chat/usage` — recent chat usage rows.
- `GET /api/candidates` now includes `_manual_review` candidates with
  `review_state: "manual_review"` (top-level files are `"ready"`).

## Chat panel (live backends, plan §38)

`control_plane/chat_router.py` calls Gemini / Groq / OpenRouter with
stdlib HTTP only. Keys: `GEMINI_API_KEY` / `GROQ_API_KEY` /
`OPENROUTER_API_KEY` in the VM env file only (owner provides via secure
entry; until then the router returns `backend_not_configured`).
Models: `CHAT_MODEL_GEMINI` / `CHAT_MODEL_GROQ` / `CHAT_MODEL_OPENROUTER`
overrides; defaults in the module.

Every backend gets the identical Tier-0 system context (AGENTS.md,
docs/TOOL_MAP.md, skills/_shared/quant_constants.yaml) + doctrine
preamble. Chat never computes numbers and never executes: it may only
propose a JobSpec JSON, which is schema-checked in the router and still
needs the owner gate at submit. Every call logs a `chat_usage` row
(tokens when the provider reports them). Key values never appear in
logs, responses, or usage notes.

## Quant Lab space (Muse artifact) sync route

The artifact runtime (Muse cloud) cannot reach the VM's private
Tailscale address, so sync is **agent-mediated** (plan §26 P14): a Muse
agent/cron pulls `/api/candidates`, `/jobs`, `/api/overview` from the VM
API over the tailnet and pushes them into the artifact via its
`syncfromlab` action. The space is a synced companion view; the VM
dashboard remains the full control surface. A scheduled Muse cron
(`quant-lab-artifact-sync`) refreshes it; asking Muse to "sync the
Quant Lab space" refreshes on demand.

## Deploy (Phase 3 changes)

```bash
rsync -az --exclude .state --exclude '*.db' --exclude __pycache__ \
  <repo>/ ubuntu@<vm>:quant-lab-repo/
sudo systemctl restart quantlab-api quantlab-mcp
curl -s http://100.116.67.44:8765/health
```

No new dependencies (chat transport is stdlib `urllib`).
