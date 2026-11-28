# Quant Lab — Claude Code entry

Read `AGENTS.md` first — it is the operator rulebook for every agent.

- **Skills:** `skills/*/SKILL.md` (single source). Start from `skills/master-quant-orchestrator/`.
- **Constants:** `skills/_shared/quant_constants.yaml` (numeric policy; wins over skill text) and `config/protocol_thresholds.yaml` (gate thresholds).
- **Tools:** `docs/TOOL_MAP.md`. **Sync:** `docs/SYNC_MODEL.md` — work on the local git clone + Drive mount; push code/candidates to Git, data/outputs to Drive.
- **Candidates:** `strategies/candidate/` — CandidateSpec v6, one file per candidate (see `strategies/candidate/README.md`). No results, metrics or verdicts in candidate files.
- **Never commit** secrets or candle data / ledger DBs (see `.gitignore`; templates in `config/*.example.json`, `.env.example` names only).
- **Scope:** validation only, no trading.
- **Mateo doctrine is the top doctrine** — see `docs/MATEO_*.md` and `knowledgebase/architecture/MATEO_*.md`.
- **Mechanical enforcement (§21/§30) applies with no exemptions:** structured job specs, mandatory Edge Brief, numbers only from tool outputs, numeric gates, fail-closed. Never invent parameters or report numbers not produced by tools. Claude Code runs on the owner's desktop (local clone + Drive mount + MCP to the VM).
