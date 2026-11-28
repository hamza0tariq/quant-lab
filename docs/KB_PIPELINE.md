# Knowledgebase Expansion Pipeline (Workstream E, Phase 1)

Implements audit part5 §6 (5-stage pipeline) with the canonical frontmatter
schema from §6.2, adapted to the Phase 1 workstream-E contract. Every stage
is a file + CLI contract: no stage requires a specific agent, an LLM, or a
paid service to *capture* knowledge; LLMs only *enrich* it. Capture is
decoupled from extraction, so knowledge is never trapped in a queue waiting
for an AI pool (audit F2).

Tools (stdlib only, no network fetches):

| Tool | Stages | Purpose |
|---|---|---|
| `tools/kb_common.py` | — | Canonical schema, parse/serialize, hashing, section helpers. **The single source of truth for frontmatter** — `kb_capture`, `kb_normalize` and Workstream D's `kb_query` all go through it. |
| `tools/kb_capture.py` | A, C, E-feedback | Capture stubs, enrich, record validation verdicts. |
| `tools/kb_normalize.py` | B, D | Backfill canonical frontmatter; rebuild `kb_index.json`; graphify hook. |
| `tools/kb_query.py` | E | Search CLI (Workstream D — separate; reads the same schema). |

## Canonical frontmatter schema

One dialect, written by `kb_common.serialize_frontmatter` in this field order:

```yaml
---
id: kb-london_open_sweep_fade-1a2b3c4d   # stable slug+hash; legacy ids kept verbatim
title: "London Open Sweep Fade"
source_type: owner_idea                  # owner_idea|owner_discussion|video_transcript|academic_paper|article|hypothesis|note
source_id: ""                            # video_id / DOI / SSRN id / ""
source_url: ""                           # canonical URL or ""
author: owner                            # channel, paper authors, or "owner"
captured_at: "2026-11-28T21:00:00Z"      # ISO-8601 UTC
status: captured                         # captured|normalized|enriched|linked|validated
domain: 01_research_intake_and_sources
tags: []
strategy_ids: []                         # links to strategies/ lifecycle
hypothesis_ids: []                       # links to 01_/hypotheses + trial registry
possible_duplicate_of: ""                # KB id, near-duplicate flag (never auto-merge)
supersedes: []                           # KB ids this entry replaces
superseded_by: ""                        # KB id, when replaced
content_hash: "sha256:…"                 # sha256 of the whitespace-normalized body
captures: []                             # dedupe events [{captured_at, source, note}]
validations: []                          # [{candidate_id, sprint, harvest, date}]
legacy: {}                               # original non-canonical fields, lossless
---
```

Rules:

- **IDs never change.** Files that already carry an id (`SESS-05`,
  `IDEA-…`, `HYP_138`, …) keep it. New ids are `kb-<slug>-<hash8>` where
  the hash is over the normalized body (stable slug+hash).
- **Lossless migration.** The parser tolerates the three legacy dialects
  (curated domain docs, KnowledgeIndexer IDEA stubs, video_notes) plus
  body-table metadata (academic `## Paper Metadata`, video-note tables).
  Mapped fields populate the canonical names (`channel_or_author`→`author`,
  `url`/`video_url`→`source_url`, `video_id`→`source_id`,
  `ingested_at`/`last_updated`/`date`/`publish_date`→`captured_at`,
  `strategy_id`→`strategy_ids`, legacy `source_type`/`status` values mapped
  onto the enums); every original non-canonical key is preserved verbatim
  under `legacy:`. Re-running the normalizer on a canonical file is a no-op
  (idempotent).
- **Body sections** for captured entries: `## Source (verbatim)` (written
  once at capture, **immutable thereafter**), `## Synthesis`, `## Links`.

## Stage A — Capture (`kb_capture.py`, no LLM)

Writes the KB stub *immediately* with `status: captured`:

```bash
python tools/kb_capture.py --text "…" --title "…" [--source-type owner_idea]
python tools/kb_capture.py --file notes.txt --title "…"
python tools/kb_capture.py --url https://… --title "…" [--source-id DOI]   # metadata only, no fetch
python tools/kb_capture.py --transcript-file t.txt --channel MatFinOg --title "…"
```

Routing (all under `knowledgebase/01_research_intake_and_sources/`, folders
created on demand): `owner_idea`→`owner_ideas/`,
`owner_discussion`→`owner_discussions/`,
`video_transcript`→`video_transcripts/{channel}/`,
`academic_paper`→`academic_papers/`, `hypothesis`→`hypotheses/`,
`article`/`note`→`notes/`. Filename: `{id}_{slug}.md`. Existing files are
never renamed (audit §1.3: renaming would break graph/catalog refs).

Dedupe (fail-closed, audit §6.4):

1. **Exact duplicate** — same `content_hash`: no new file. The existing
   entry's id/path is printed and a capture event is appended to its
   `captures:` frontmatter list.
2. **Near-duplicate** — same `source_id` or `source_url`, different hash:
   capture proceeds with `possible_duplicate_of: <id>` set and a warning on
   stderr, for human/agent review. Never auto-merged.

## Stage B — Normalize (`kb_normalize.py`)

Scans `knowledgebase/**/*.md` (excluding `graphify-out/`), backfills the
canonical frontmatter, assigns missing ids/hashes, and promotes
`captured`→`normalized` where a body exists.

```bash
python tools/kb_normalize.py            # dry-run (default): counts only
python tools/kb_normalize.py --apply    # write
```

**Content-preserving guarantee:** only the frontmatter block changes; the
body is carried through byte-exact and verified per file (sha256 of the
body before vs after). A file whose body would change is skipped and
reported. `--apply` should only be run when the dry-run shows
`body modifications: 0`.

## Stage C — Enrich contract (`kb_capture.py --enrich`)

Enrichment is the only stage an agent/LLM performs, and it is fenced:

```bash
python tools/kb_capture.py --enrich <id-or-path> --synthesis-file s.md \
    [--strategy-id CAND_…] [--hypothesis-id HYP_…]
```

- The agent supplies synthesis text via `--synthesis-file`; it lands in
  `## Synthesis` only. Status advances `→enriched`, or `→linked` when a
  `--strategy-id`/`--hypothesis-id` is appended (also mirrored as a line in
  `## Links`). Status only ever advances, never regresses.
- **Verbatim protection:** if the synthesis text contains the
  `## Source (verbatim)` heading, or the resulting document's verbatim
  section hash differs from before, the tool exits nonzero (3) and writes
  nothing. The verbatim source can never be edited after capture
  (honors the `quant-video-transcript-extractor` verbatim rule).
- Enrichment never invents numbers: synthesis is analyst text; all
  quantitative claims still come from tool outputs (mechanical enforcement,
  §21/§30).

## Stage D — Index (`kb_normalize.py --reindex`)

```bash
python tools/kb_normalize.py --reindex
```

1. Rebuilds `knowledgebase/kb_index.json` from frontmatter:
   `{index_version, generated_at, count, entries:[{id, title, path, status,
   source_type, domain, tags, strategy_ids, hypothesis_ids, content_hash,
   validations}]}`. This is the cheap, stdlib-readable index every agent
   (and `kb_query`) can use without loading the corpus (token efficiency,
   §39 Tier 2: retrieve snippets/locators, never bulk-load).
2. Attempts a graphify rebuild **only if** the `graphify` package is
   importable (`python -m graphify update`). Otherwise it prints:

   ```
   BLOCKED — graphify package source not supplied by owner (no PyPI distribution), graph.json left untouched.
   ```

   and leaves `knowledgebase/graphify-out/graph.json` untouched. A rebuild
   is never faked (audit F1: the package is undeclared/uninstalled; the
   owner must supply its source). `graph.json` is only ever written by
   graphify itself — never hand-edited (audit F5).

## Stage E — Query + validation feedback loop

Query is Workstream D's `tools/kb_query.py` (search CLI over `kb_index.json`
+ frontmatter + `graph.json`); it reads exactly the canonical schema above.

The feedback loop closes the pipeline: when Phase 1.5 validation produces
per-track verdicts for a candidate derived from a KB entry, it calls:

```bash
python tools/kb_capture.py --record-verdict <kb-id> --candidate <candidate-id> \
    --sprint <verdict> --harvest <verdict>
```

This appends `{candidate_id, sprint, harvest, date}` to the entry's
`validations:` frontmatter list, appends a line to `## Links`, adds the
candidate to `strategy_ids`, and sets `status: validated` (per-track
verdicts stay independent — §40: one track's verdict never changes the
other's; both are recorded). The verbatim section is hash-checked here too.

## Status lifecycle

```
captured ──(Stage B: body exists)──▶ normalized ──(Stage C: synthesis)──▶ enriched
    │                                    │                                   │
    └──────────────(Stage C: strategy/hypothesis link)──────────────────────▶ linked
                                                                               │
                                            (verdict recorded) ────────────────▶ validated
```

## Out of scope / unchanged

- The two ingestion ledgers (`01_/ingestion_ledger.json`,
  `intake/ledger/ingestion_ledger.json`) are **not** merged or modified by
  these tools (audit F4/F16 ledger unification is separate work); capture
  dedupe is computed from frontmatter hashes, not ledger counters.
- `catalog.json` / `tools/build_catalog.py` are untouched; `kb_index.json`
  is the new frontmatter index. No KB files are renamed or moved.
