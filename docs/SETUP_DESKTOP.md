# Desktop setup — Claude Code / Antigravity on Windows

One-time per machine; afterwards `git pull` is the only sync step. General
(any-agent) setup: `docs/SETUP.md`. Tools: `docs/TOOL_MAP.md`.

**Before anything: read `AGENTS.md`** (operator rulebook), then your
surface entry file — `CLAUDE.md` for Claude Code, `GEMINI.md` for
Antigravity. Load only the 1–2 relevant `skills/*/SKILL.md` per task
(`docs/CONTEXT_BUDGET.md`).

## 1. Clone the repo

Private repo — authenticate with your own GitHub login. Either route works:

```powershell
# Option A: GitHub CLI (recommended on Windows)
gh auth login
gh repo clone hamza0tariq/quant-lab
cd quant-lab

# Option B: HTTPS + credential manager, or SSH with your own key
git clone https://github.com/hamza0tariq/quant-lab.git
# or: git clone git@github.com:hamza0tariq/quant-lab.git
cd quant-lab
```

Credentials are per-agent and revocable — use your own login/key, never a
shared token. **Never commit** secrets or candle data (see `.gitignore`;
templates in `config/*.example.json`, `.env.example` names only).

## 2. Python 3.12 venv

Python 3.12+ required. From the repo root in PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If `Activate.ps1` is blocked by execution policy, run once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate
again. (cmd.exe: `.venv\Scripts\activate.bat`.)

`requirements.txt` pins 15 direct dependencies verified on Python 3.12
(includes `graphifyy==0.9.122` — double-y; CLI is `graphify`).

## 3. Google Drive mount

Google Drive is synced/mounted on the desktop. Candle data, run outputs,
and ledger exports live in Drive folder `Quant Lab/` (see
`docs/SYNC_MODEL.md` and `data/README.md`). Point the engine at your local
mount with environment variables (set once in PowerShell profile or a
gitignored `.env`):

```powershell
$env:QUANT_LAB_ROOT = "C:\path\to\quant-lab"            # repo checkout
$env:QUANT_LAB_DATA_DIR = "G:\My Drive\Quant Lab\data\cleaned"  # the cleaned/ dir itself
# or instead of DATA_DIR:
$env:QUANT_LAB_DRIVE_ROOT = "G:\My Drive\Quant Lab"     # the Quant Lab/ folder
```

Adjust the drive letter/path to your actual mount. Data paths in jobs
reference the catalog (`data/catalog.json`), never hardcoded local paths —
the loader resolves catalog basenames inside `QUANT_LAB_DATA_DIR`.

## 4. MCP config to the VM

Desktop agents reach the VM control plane over Tailscale. The MCP server
is **HTTP JSON-RPC** at `http://100.116.67.44:8766/mcp` with header
`X-API-Key` (owner-issued per agent; the value lives in your local env as
`QUANT_LAB_API_KEY`, never in Git).

Ready-to-paste configs are in `docs/mcp/`:

- `docs/mcp/claude-code.json` — Claude Code (`.mcp.json` in the repo root,
  or `claude mcp add`).
- `docs/mcp/antigravity.json` — Antigravity MCP settings.
- `docs/mcp/gemini-cli.json` — Gemini CLI (`~/.gemini/settings.json`).

Set the key in your shell before launching the agent:

```powershell
$env:QUANT_LAB_API_KEY = "<value issued by the owner>"
```

Where the key comes from and how to verify the connection:
`docs/mcp/README.md`. Until the VM is reachable, desktop agents run the
engine locally against the clone + Drive data — same code, same catalog.

## 5. Health check

```powershell
python -c "import quant_core"   # import smoke
python tools/validate_candidates.py --candidates strategies/candidate --lab-root .
python -m pytest tests/ -q
curl.exe http://100.116.67.44:8765/health   # VM liveness (Tailscale; no auth)
```

All four must pass before real work. Candidates under `_manual_review/`
with `MISSING_FIELDS` are expected legacy state — never invent the missing
fields; they are filled from source material by a reviewer.

## 6. First job: a KB search (read-only, always safe)

Local CLI:

```powershell
python tools/kb_query.py --query "london open sweep" --limit 5 --text
```

Or via MCP `search_knowledgebase` once §4 is configured. Results are
top-k snippets **with locators** — cite the locator; never bulk-load
transcripts/papers into context.

For a first *validation* run: pick a Stage-0-passing candidate, read its
Edge Brief, and submit through the VM (`submit_validation` /
`POST /jobs/validate`) **only with explicit owner approval for that
candidate** (§42) — or run locally with `tools/run_dual_track.py` for an
exploratory check and label it EXPLORATORY.

## Rules every desktop agent follows

- Read `AGENTS.md` first; load only the 1–2 relevant `skills/*/SKILL.md`
  per task (`docs/CONTEXT_BUDGET.md`).
- Mateo doctrine on top (`docs/MATEO_DOCTRINE.md`; constants in
  `skills/_shared/quant_constants.yaml` win on conflict); mechanical
  enforcement (§21/§30) — no exemptions. Numbers only from tool outputs.
- **Owner gate (§42):** no validation run without explicit owner approval
  per candidate.
- Edit code/candidates → commit/push to Git; read candle data and outputs
  via the Drive mount. State goes to Git/Drive/ledger, never only in
  chat. Never edit exported artifacts in place.
