# Sync model — how state is shared across agents and devices

No agent owns the lab. All state lives in shared, boring storage that every
agent can reach, so switching agents (Muse, Claude Code, Antigravity/Gemini,
future agents) needs zero extra work: open the same repo + Drive + VM and
continue. Nothing important ever lives only in one agent's chat or sandbox.

## Where things live

| State | Home | Notes |
|---|---|---|
| Code, skills, docs | **Git** (public GitHub repo `hamza0tariq/quant-lab`) | Source of truth for the framework. Every agent clones/pulls it; workers pin a commit per job (§12). Skills are `skills/*/SKILL.md`. |
| Candidates, knowledgebase `.md`, doctrine docs, populated catalog, hypotheses | **Git** (private companion repo) | Split out 2026-11-29. Cloned alongside the public repo on lab machines and symlinked in (`strategies/`, `knowledgebase/`, `docs/MATEO_*.md`, `data/catalog.json`, …); `.gitignore` in the public repo guarantees the symlinks are never committed publicly. Candidates are `strategies/candidate/*.md` (CandidateSpec v6). |
| Candle data, run outputs, ledger exports, raw research | **Google Drive** (`Quant Lab/…`) | Drive is synced/mounted on the owner's desktop, so desktop agents see data, outputs and exports as local files. Candle payloads never enter Git (see `data/README.md`); `data/catalog.json` in Git points at Drive paths. |
| Live operational state: SQLite ledger, job queue, API/dashboard | **VM** (control plane) | Single-writer ledger via the API; **nightly export to Drive/Git** so VM loss loses nothing (plan §13). |
| Secrets | VM secret store / env vars; per-agent vaults elsewhere | Never in Git, never in chat, never in candidate/dossier files. Repo ships shapes only: `config/*.example.json`, `.env.example` (names only). |

## How each participant works

- **Desktop agents (Claude Code, Antigravity):** local git clone + Drive
  mount on the owner's desktop + MCP config to the VM. Edit code/candidates →
  commit/push to Git; read candle data and outputs via the Drive mount.
- **Muse:** GitHub + Drive connectors (plus Tailscale to the VM). Same repo,
  same Drive folders, same ledger API — work done here is visible everywhere.
- **Gemini web/mobile app:** used directly like Muse (app surface, not API)
  for research, hypothesis work and review via Drive files + `GEMINI.md`
  context.
- **VM chat panel:** agent router over three API backends — **Gemini API,
  Groq API, OpenRouter API** (keys owner-provided, VM-only; plan §38) — plus
  Muse via the Muse app (not a panel backend). Model choice is a
  routing/cost decision only; it never changes doctrine.
- **VM:** pulls code from Git and data slices from Drive; hosts API, ledger
  and dashboard; exports ledger snapshots back to Drive/Git.

## Sync discipline

1. **Git work** is committed/pushed per §12 (branch/PR; every job pins its
   commit + dataset catalog version, so any agent can reproduce any run).
2. **No simultaneous edits of exported artifacts.** The VM writes outputs and
   ledger exports; desktop agents write research/candidates via Git — never by
   editing exported artifacts in place. Drive files are never edited in two
   places at once.
3. **No agent-local-only state.** If it is not in Git, Drive, or a VM ledger
   export, it does not exist. Chat history is never the record — decisions and
   hypotheses are saved as `.md` files in Git.
4. **Credentials are per-agent and revocable** (GitHub token/key, lab API key;
   chat-backend keys per provider on the VM only, usage logged, values never
   echoed to logs/UI/exports). No shared secrets, no secrets in the repo.

## Doctrine for every surface

All agents — Muse, Claude Code, Antigravity, Gemini app, and the three
chat-panel backends — load the same `skills/*/SKILL.md` +
`skills/_shared/quant_constants.yaml` (Mateo block on top) + `docs/TOOL_MAP.md`,
and operate mechanically per §21/§30: schema-validated job specs, mandatory
Edge Brief, numbers only from tool outputs, numeric gates, fail-closed.
No exemptions for chat backends; a backend that cannot call the VM API/tools
may only do research/review — quantitative execution still runs through the
deterministic engine.
