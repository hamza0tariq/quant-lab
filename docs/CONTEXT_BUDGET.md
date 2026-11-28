# Context budget — tiered loading rules (plan §39)

> Binding for all agents (Muse app, Gemini app, Claude Code, Antigravity,
> VM chat-panel backends). `kb_query` (`tools/kb_query.py`) and the distilled
> Mateo doctrine (`docs/MATEO_DOCTRINE.md`) are delivered (Phase 1) — this
> file fixes the loading rules so no agent bulk-loads by habit.

## Layered context — load only the tier the task needs

- **Tier 0 (always, small):** entry file (`AGENTS.md` / `CLAUDE.md` / `GEMINI.md`) +
  constants summary (`skills/_shared/quant_constants.yaml`) + `docs/TOOL_MAP.md` index.
  Target **≤ ~2k tokens**. Static, cache-friendly prefix.
- **Tier 1 (per task):** exactly the **1–2 relevant `SKILL.md`** files (orchestrator picks
  by task type), the candidate file, and the needed template. Never load all skills.
- **Tier 2 (retrieval, never bulk):** knowledgebase access only via `kb_query`
  (CLI → REST → MCP) returning top-k snippets **with locators** (file + line /
  video ID + timestamp / SSRN ID + page). Relationship questions go to the Graphify
  graph (`knowledgebase/graphify-out/graph.json`), not raw files. Full transcripts and
  papers stay in Drive — cited, not pasted.

## Mateo without the token bill

One distilled `docs/MATEO_DOCTRINE.md` (canonical rules + geometry +
bans distilled from the 726 transcripts, every rule traceable to a transcript locator)
plus the Mateo block in `quant_constants.yaml`. Agents load the doctrine, never the
transcripts.

## Work products stay compact

- Job specs: small structured YAML. Engine outputs: compact JSON + dossier .md.
- Raw trade lists / equity curves: files in Drive, referenced by path.
- Agents read summaries and gate tables, not raw data.

## Context hygiene

- Fresh context per job; checkpoints go to Git/ledger so any session/agent resumes
  from files, not from a long transcript.
- Per-job token usage logged in the ledger (feeds chat-panel backend cost tracking).
- Cheap/fast backends for routing/summarizing/extraction; strongest model only for
  Edge Briefs, review, and audit reasoning.

## Acceptance (Phase 4)

A standard validation job's Tier 0+1 load is measured and recorded; the onboarding
test fails if an agent needs bulk KB/transcript loading to complete it.
