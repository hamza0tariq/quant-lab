# Second-account setup — other-Gmail Gemini + other-Meta Muse (Phase 4)

How to bring a second account into the lab without splitting state. The
lab's state lives in Git + Drive + the VM ledger (`docs/SYNC_MODEL.md`),
so a second account needs **access**, not a copy. Never fork the repo or
duplicate the Drive folder for a second account — that creates two labs.

## (a) Other-Gmail Gemini app (web/mobile)

The Gemini app is an **app surface, not an API**: it works through Google
Drive files + the `GEMINI.md` entry file. It has **no MCP** and cannot
reach the VM, the engine, or the ledger.

### Setup

1. **Share the Drive folder.** From the primary Google account, share the
   Drive folder **`Quant Lab/`** with the second Gmail address (editor
   access if it should write research notes; viewer if review-only).
2. **Give it the entry context.** In the Gemini app, attach/reference
   `GEMINI.md` from the shared folder (keep a copy of `GEMINI.md`,
   `AGENTS.md`, and `docs/TOOL_MAP.md` in Drive `Quant Lab/` so the app
   can load them — refresh these copies when the repo versions change;
   Git remains canonical).
3. **Verify.** Ask Gemini to summarize `GEMINI.md`'s two-surface rules
   and list what it can access. It should report Drive-only access.

### What Gemini app can / cannot do

| Can | Cannot |
|---|---|
| Read Drive files (KB exports, dossiers, research, candle catalog) | Call MCP tools (`search_knowledgebase`, `submit_validation`, …) |
| Draft hypotheses, Edge Briefs, and review notes as Drive files | Run the validation engine or submit jobs |
| Review candidates/dossiers against `GEMINI.md` + `docs/MATEO_DOCTRINE.md` | Read/write the VM ledger or the Git repo directly |
| Summarize transcripts/papers with locators | Produce numbers — any quantitative claim must be re-executed through the engine |

**Handoff rule:** work product from the Gemini app lands as files in the
shared Drive folder. An MCP-capable surface (Muse, Claude Code,
Antigravity) then captures it into the KB (`tools/kb_capture.py` /
MCP `add_research`) or turns it into a candidate file in Git. Gemini
output is never itself a result.

Note: this is distinct from the **Gemini API** chat-panel backend on the
VM (plan §38) — that one uses `GEMINI_API_KEY` in the VM env only and is
configured by the owner, not per account.

## (b) Other-Meta-account Muse

A second Meta account's Muse is a **separate instance** with its own
memory and connections. It does not inherit the first account's GitHub,
Drive, or Tailscale access — reconnect each once, then it works on the
**same state** (same repo, same Drive, same VM ledger).

### Reconnect checklist (one-time)

- [ ] **GitHub:** connect the GitHub connector in the second Muse;
      verify it can read `hamza0tariq/quant-lab` (private repo — the
      GitHub account used must have access; use a per-agent revocable
      credential, not a shared token).
- [ ] **Google Drive:** connect Drive; verify the `Quant Lab/` folder is
      visible (share it to this Google account if needed, as in (a)).
- [ ] **Tailscale:** join this Muse instance to the tailnet (owner
      approves the join); verify `curl http://100.116.67.44:8765/health`
      returns `{"status":"ok",…}`.
- [ ] **Lab API key:** owner issues a per-agent `QUANT_LAB_API_KEY` for
      MCP/API calls (stored in that instance's env/vault, never in Git).
- [ ] **Smoke test:** run the first KB search from `docs/SETUP.md` §5
      (API or MCP `search_knowledgebase`) and confirm results with
      locators come back.

### Same-state guarantees

- Same **repo** → same skills, candidates, docs. Work committed by either
  Muse is visible to both (and to desktop agents) after `git pull`.
- Same **Drive folder** → same candle data, outputs, ledger exports.
- Same **VM ledger** → one trial/verdict history; K counting and
  per-track statuses stay consistent across accounts.
- **Memory does not sync** between the two Muse instances — that is
  fine by design: decisions live as `.md` files in Git, never only in one
  agent's memory or chat.

### Revocation

Each connection is independently revocable: disconnect the connector,
revoke the GitHub credential, remove the tailnet device, or rotate the
lab API key — without affecting the primary account or any other surface.
