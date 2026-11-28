# Desktop setup — Claude Code / Antigravity (stub, Phase 0)

> Stub created in Phase 0 (plan §39). Full version with verified commands lands in Phase 4
> after the onboarding test passes on each surface. One-time per machine; afterwards
> `git pull` is the only sync step.

## 1. Clone the repo

```bash
git clone https://github.com/hamza0tariq/quant-lab.git
cd quant-lab
```

Private repo — authenticate with your own GitHub login (gh CLI / SSH key). Never commit
secrets or candle data (see `.gitignore`).

## 2. Install Python dependencies

Python 3.12+ required.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

## 3. Google Drive mount

Google Drive is synced/mounted on the desktop. Candle data, run outputs and ledger
exports live in Drive folder `Quant Lab/` (see `docs/SYNC_MODEL.md`). Note your local
Drive mount path; data paths in jobs reference the catalog (`data/catalog.json`), not
hardcoded local paths.

## 4. MCP config to the VM

Point your agent's MCP config at the VM API/MCP server over Tailscale (Phase 2/3 —
endpoint + per-agent API key issued then; keys never in Git). Until Phase 2 lands,
desktop agents run the engine locally against the clone + Drive data.

## 5. Health check

```bash
python tools/validate_candidates.py --candidates strategies/candidate --lab-root .
python -c "import quant_core"   # import smoke
```

## 6. First small job

Pick the one Stage-0-passing candidate in `strategies/candidate/`, read its Edge Brief,
and run the smallest validation the current engine supports (Phase 1 completes the
engine fixes; until then, treat runs as exploratory and label them EXPLORATORY).

## Rules every desktop agent follows

- Read `AGENTS.md` (thin pointer) first; load only the 1–2 relevant `skills/*/SKILL.md`
  per task (`docs/CONTEXT_BUDGET.md`).
- Mateo doctrine on top; mechanical enforcement (§21/§30) — no exemptions.
- State goes to Git/Drive/ledger, never only in chat.
