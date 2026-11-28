# Setup — first-time onboarding for any agent (Phase 4)

One-time per machine/surface; afterwards `git pull` is the only sync step.
Desktop (Windows) specifics: `docs/SETUP_DESKTOP.md`. Second accounts:
`docs/SECOND_ACCOUNT_SETUP.md`. Tools: `docs/TOOL_MAP.md`.

**Before anything: read `AGENTS.md`.** It is the operator rulebook for
every agent. Then load only the 1–2 relevant `skills/*/SKILL.md` per task
(`docs/CONTEXT_BUDGET.md`) — never bulk-load the knowledgebase or all
skills.

## 1. Prerequisites

- **Python 3.12+** and **git**.
- **GitHub access** to the private repo `hamza0tariq/quant-lab` (your own
  login / SSH key / connector — credentials are per-agent and revocable).
- **Google Drive access** to the `Quant Lab/` folder (candle data,
  outputs, ledger exports). Desktop: Drive synced/mounted locally.
  App surfaces: Drive connector / shared folder.
- **Tailscale** membership (to reach the VM at `100.116.67.44`) — required
  for the VM API (:8765) and MCP (:8766); not required for local-only work.
- **A lab API key** issued by the owner (for MCP/API calls). The key lives
  in the VM `~/.quant-lab/env` and in your local env as
  `QUANT_LAB_API_KEY` — **never** in Git or chat. See `docs/mcp/README.md`.

## 2. Clone and install

```bash
git clone https://github.com/hamza0tariq/quant-lab.git
cd quant-lab
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` pins 15 direct dependencies verified on Python 3.12
(includes `graphifyy==0.9.122` — note the double-y; CLI is `graphify`).

## 3. Environment variables (names only)

Copy `.env.example` to `.env` (gitignored) or export in your shell. Values
come from the owner / VM env file — **never commit values**. Local work
needs only a subset; VM-only names are listed for completeness.

| Variable | Needed for | Notes |
|---|---|---|
| `QUANT_LAB_ROOT` | all | Repo checkout path (overrides auto-detection). |
| `QUANT_LAB_DATA_DIR` | local engine runs | Must point at the `cleaned/` payload dir itself (Drive mount). |
| `QUANT_LAB_DRIVE_ROOT` | local engine runs (alt.) | The `Quant Lab/` Drive folder. |
| `QUANT_LAB_API_KEY` | MCP / API calls | Owner-issued per agent. Header `X-API-Key`. |
| `QUANT_LAB_STATE_DIR` | VM | State dir: control DB + results (default `<repo>/.state`). |
| `QUANT_LAB_CONTROL_DB` | VM | Control DB path (overrides state dir). |
| `QUANT_LAB_RESULTS_DIR` | VM | Validation output root (`<dir>/<job_id>/…`). |
| `QUANT_LAB_LEDGER_DB` | VM / exports | Shared engine ledger DB. |
| `QUANT_LAB_EXPORT_DIR` | VM / exports | Nightly export root. |
| `QUANT_LAB_BIND` | VM | Bind host for API/MCP (tailnet IP on the VM). |
| `MCP_PORT` | VM | MCP port (default 8766). |
| `QUANT_LAB_DASHBOARD_AUTH` | VM | `off` (default, Tailscale boundary) \| `basic` (re-enable login). |
| `QUANT_LAB_DASH_USER` / `QUANT_LAB_DASH_PASSWORD` | VM (basic mode) | Dashboard HTTP Basic credentials. |
| `GEMINI_API_KEY` / `GROQ_API_KEY` / `OPENROUTER_API_KEY` | VM chat panel | Owner-provided, VM-only. Never on desktop/sandboxes. |
| `CHAT_BACKEND_DEFAULT` | VM chat panel | Optional: `gemini` \| `groq` \| `openrouter`. |
| `CHAT_MODEL_GEMINI` / `CHAT_MODEL_GROQ` / `CHAT_MODEL_OPENROUTER` | VM chat panel | Optional per-backend model overrides. |

## 4. Health checks (all must pass before real work)

```bash
# 1. Import smoke
python -c "import quant_core"

# 2. Stage-0 candidate validator (schema check over all candidates)
python tools/validate_candidates.py --candidates strategies/candidate --lab-root .

# 3. Test suite
python -m pytest tests/ -q

# 4. VM liveness (needs Tailscale; no auth required)
curl http://100.116.67.44:8765/health
# → {"status":"ok","commit":"<deployed commit>"}
```

If (2) reports candidates in `_manual_review/` with `MISSING_FIELDS`, that
is expected legacy state — do not invent the missing fields; they must be
filled from source material by a reviewer.

## 5. First job: a KB search (read-only, always safe)

Local CLI:

```bash
python tools/kb_query.py --query "london open sweep" --limit 5 --text
```

Or via the VM API (needs `QUANT_LAB_API_KEY`):

```bash
curl -H "X-API-Key: $QUANT_LAB_API_KEY" \
  "http://100.116.67.44:8765/api/kb/search?q=london%20open%20sweep&limit=5"
```

Or via MCP `search_knowledgebase` (configs in `docs/mcp/`). Results come
back as top-k snippets **with locators** — cite the locator, never paste
full transcripts/papers into context.

## 6. Rules summary (binding on every surface)

- **Validation only, no trading.** Mateo doctrine is the top doctrine
  (`docs/MATEO_DOCTRINE.md`; machine form in
  `skills/_shared/quant_constants.yaml` — YAML wins on conflict).
- **Mechanical enforcement (§21/§30), no exemptions:** structured job
  specs, mandatory Edge Brief before any candidate, numbers only from
  tool outputs (say UNKNOWN when you have none), numeric gates,
  fail-closed. Never invent parameters, rules, or metrics.
- **Owner gate (§42):** no validation run without explicit owner approval
  for that candidate (`owner_approved=true`). Chat may propose a JobSpec;
  only the owner approves execution.
- **Dual-track:** every strategy gets separate Sprint + Harvest verdicts
  (§40). One track never implies the other.
- **State lives in Git/Drive/ledger** — never only in chat or a sandbox.
  Decisions and hypotheses are saved as `.md` files in Git.
- **Never commit** secrets (`config/accounts.json`,
  `config/google_accounts.json`, `config/telegram.json`, `.env*`, keys),
  candle data, or ledger DBs. See `.gitignore` and
  `config/*.example.json`.
- **Context budget:** Tier 0 (entry file + constants + TOOL_MAP) always;
  Tier 1 = 1–2 skills per task; Tier 2 = `kb_query` snippets only.
  Details: `docs/CONTEXT_BUDGET.md`.

Pointers: tools `docs/TOOL_MAP.md` · architecture `docs/ARCHITECTURE.md` ·
flows `docs/DATA_FLOW.md` · sync `docs/SYNC_MODEL.md` · KB
`docs/KB_PIPELINE.md` · candidates `strategies/candidate/README.md` ·
full operator manual (on demand only) `docs/OPERATOR_MANUAL.md`.
