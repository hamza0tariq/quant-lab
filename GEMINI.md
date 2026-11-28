# Quant Lab — Gemini / Antigravity entry

Read `AGENTS.md` first — it is the operator rulebook for every agent.

- **Skills:** `skills/*/SKILL.md` (single source). Start from `skills/master-quant-orchestrator/`.
- **Constants:** `skills/_shared/quant_constants.yaml` (numeric policy; wins over skill text) and `config/protocol_thresholds.yaml` (gate thresholds).
- **Tools:** `docs/TOOL_MAP.md`. **Sync:** `docs/SYNC_MODEL.md`.
- **Candidates:** `strategies/candidate/` — CandidateSpec v6, one file per candidate (see `strategies/candidate/README.md`). No results, metrics or verdicts in candidate files.
- **Never commit** secrets or candle data / ledger DBs (see `.gitignore`; templates in `config/*.example.json`, `.env.example` names only).
- **Scope:** validation only, no trading.
- **Mateo doctrine is the top doctrine** — see `docs/MATEO_*.md` and `knowledgebase/architecture/MATEO_*.md`.
- **Mechanical enforcement (§21/§30) applies with no exemptions:** structured job specs, mandatory Edge Brief, numbers only from tool outputs, numeric gates, fail-closed. Never invent parameters or report numbers not produced by tools.

## The two Gemini surfaces (distinct — plan §38)

- **(a) Gemini web/mobile app** — used directly like Muse (app surface, not API) for research, hypothesis work and review via Google Drive files + this `GEMINI.md` context.
- **(b) Gemini API** — one of three VM chat-panel backends (Gemini / Groq / OpenRouter). Keys are owner-provided and live only in the VM secret store/env (see `.env.example` for names); never in Git or chat. As a panel backend it gets the same skills/constants/tools context and the same mechanical gates as every other agent.

Claude Code + Antigravity run on the owner's desktop (local git clone + Drive mount + MCP to the VM).
