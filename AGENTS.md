<!-- Phase 0 pointer section (2026-11-28) — added so every agent loads the same rules/skills. Original operator text below is preserved unchanged. -->

# Quant Lab — start here (all agents)

- **Rules:** this file (`AGENTS.md`) is the operator rulebook. Read it first.
- **Skills (single source):** `skills/*/SKILL.md` — task playbooks live there; `skills/_shared/quant_constants.yaml` holds the numeric constants (wins over skill text on conflict). Gate thresholds also in `config/protocol_thresholds.yaml`.
- **Tool index:** `docs/TOOL_MAP.md` — which tool/script/skill does what (full version, Phase 4). First-time setup: `docs/SETUP.md`; desktop: `docs/SETUP_DESKTOP.md`; MCP configs: `docs/mcp/`.
- **Sync model:** `docs/SYNC_MODEL.md` — Git is the source of truth for code/skills/candidates/docs; Google Drive holds candle data, outputs and ledger exports. State never lives only in one agent's chat or sandbox.
- **Candidates:** `strategies/candidate/` — one file per candidate in CandidateSpec v6 format (see `strategies/candidate/README.md`); no results/metrics/verdicts inside candidate files. *(2026-11-29 split: candidates, knowledgebase and `docs/MATEO_*.md` live in a private companion repo, symlinked into this checkout on lab machines — see `docs/ARCHITECTURE.md`.)*
- **Scope:** validation only, no trading. **Mateo doctrine is the top doctrine** — see `docs/MATEO_*.md` and `knowledgebase/architecture/MATEO_*.md`.
- **Mechanical enforcement (§21/§30) applies to every agent and chat backend with no exemptions:** structured job specs, mandatory Edge Brief, numbers only from tool outputs, numeric gates, fail-closed. Chat-panel backends (Gemini/Groq/OpenRouter APIs, keys VM-only — see `.env.example`) get the same skills, constants and gates.
- **Never commit** secrets (`config/accounts.json`, `config/google_accounts.json`, `config/telegram.json`, `.env*`, keys) or candle data / ledger DBs. See `.gitignore` and `config/*.example.json`.

---

- **Full operator manual (on demand only):** `docs/OPERATOR_MANUAL.md` — the original lab
  operator protocol, relocated verbatim. Do not load it by default (Tier 0 budget,
  `docs/CONTEXT_BUDGET.md`); load only the section a task needs.
- **Desktop setup:** `docs/SETUP_DESKTOP.md` (clone → deps → Drive mount → MCP → health check → first job).
