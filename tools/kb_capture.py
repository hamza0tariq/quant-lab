#!/usr/bin/env python3
"""Knowledgebase capture / enrich / verdict CLI (Workstream E, Stages A+C+E).

Stage A (capture, no LLM, no network): write a KB .md stub immediately with
canonical frontmatter (status: captured) and body sections
`## Source (verbatim)` (immutable after capture), `## Synthesis`, `## Links`.

  kb_capture.py --text "..." --title "..." [--source-type owner_idea]
  kb_capture.py --file notes.txt --title "..."
  kb_capture.py --url https://... --title "..." [--source-id DOI]
  kb_capture.py --transcript-file t.txt --channel MatFinOg --title "..."

Dedupe (fail-closed): identical content_hash -> no new file; the existing
entry is reported and a capture event is appended to its `captures:` list.
Same source_id/source_url with a different hash -> new file flagged with
possible_duplicate_of + warning (never auto-merged).

Stage C (enrich): an agent supplies synthesis text; the verbatim source
section can never be altered (exit nonzero if it would change).

  kb_capture.py --enrich <id-or-path> --synthesis-file s.md [--strategy-id X]

Validation feedback loop (called by Phase 1.5):

  kb_capture.py --record-verdict <kb-id> --candidate <candidate-id> \
      --sprint <verdict> --harvest <verdict>

Stdlib only. Frontmatter schema: tools/kb_common.py. Docs: docs/KB_PIPELINE.md.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kb_common as kb

REPO_ROOT = Path(__file__).resolve().parent.parent
INTAKE = "01_research_intake_and_sources"

# source_type -> routed subfolder under 01_research_intake_and_sources/
ROUTES = {
    "owner_idea": "owner_ideas",
    "owner_discussion": "owner_discussions",
    "academic_paper": "academic_papers",
    "hypothesis": "hypotheses",
    "article": "notes",
    "note": "notes",
}


def routed_dir(kb_root: Path, source_type: str, channel: str) -> Path:
    base = Path(kb_root) / INTAKE
    if source_type == "video_transcript":
        return base / "video_transcripts" / (kb.slugify(channel) if channel else "unknown_channel")
    return base / ROUTES.get(source_type, "notes")


def scan_existing(kb_root: Path):
    """(hash -> path, source_id -> path, source_url -> path) over the KB."""
    by_hash, by_source_id, by_url = {}, {}, {}
    for path in kb.iter_kb_files(kb_root):
        try:
            fm, body = kb.load_entry(path)
        except OSError:
            continue
        canon = kb.canonicalize(fm, body, str(path.relative_to(kb_root)))
        by_hash.setdefault(kb.hash_hex(canon["content_hash"]), path)
        if canon["source_id"]:
            by_source_id.setdefault(canon["source_id"], path)
        if canon["source_url"]:
            by_url.setdefault(canon["source_url"], path)
    return by_hash, by_source_id, by_url


def build_body(title: str, source_text: str) -> str:
    return (
        f"# {title}\n\n"
        f"{kb.SOURCE_HEADING}\n\n{source_text.strip()}\n\n"
        f"{kb.SYNTHESIS_HEADING}\n\n"
        f"{kb.LINKS_HEADING}\n"
    )


def cmd_capture(args) -> int:
    kb_root = Path(args.kb_root)
    if args.text is not None:
        source_text, source_kind = args.text, "text"
    elif args.file:
        source_text = Path(args.file).read_text(encoding="utf-8", errors="replace")
        source_kind = f"file:{Path(args.file).name}"
    elif args.transcript_file:
        source_text = Path(args.transcript_file).read_text(encoding="utf-8", errors="replace")
        source_kind = f"transcript:{Path(args.transcript_file).name}"
        args.source_type = args.source_type or "video_transcript"
    elif args.url:
        if not args.title:
            print("ERROR: --url requires --title (no network fetch is performed).",
                  file=sys.stderr)
            return 2
        source_text = f"URL: {args.url}\nTitle: {args.title}"
        source_kind = "url"
    else:
        print("ERROR: one of --text/--file/--url/--transcript-file is required.",
              file=sys.stderr)
        return 2

    title = args.title or (source_text.strip().splitlines() or ["Untitled"])[0][:80]
    source_type = args.source_type or "owner_idea"
    if source_type not in kb.SOURCE_TYPES:
        print(f"ERROR: --source-type must be one of {kb.SOURCE_TYPES}", file=sys.stderr)
        return 2

    body = build_body(title, source_text)
    chash = kb.content_hash(body)
    entry_id = kb.make_id(title, body)

    by_hash, by_source_id, by_url = scan_existing(kb_root)
    existing = by_hash.get(kb.hash_hex(chash))
    if existing is not None:
        fm, old_body = kb.load_entry(existing)
        canon = kb.canonicalize(fm, old_body, str(existing.relative_to(kb_root)))
        canon["captures"] = list(canon["captures"]) + [{
            "captured_at": kb.utc_now_iso(),
            "source": source_kind,
            "note": "duplicate capture (same content_hash); no new file created",
        }]
        existing.write_text(kb.join_document(canon, old_body), encoding="utf-8")
        print(f"DUPLICATE: content_hash already in KB as {canon['id']}")
        print(f"existing: {existing.relative_to(kb_root)}")
        return 0

    possible_dup = ""
    for key_map, key in ((by_source_id, args.source_id or ""), (by_url, args.url or "")):
        if key and key in key_map:
            dup_fm, _ = kb.load_entry(key_map[key])
            possible_dup = str(dup_fm.get("id", ""))
            print(f"WARNING: near-duplicate — same source {'id' if key_map is by_source_id else 'url'} "
                  f"as {possible_dup} ({key_map[key].relative_to(kb_root)}), different content_hash. "
                  f"Capturing anyway with possible_duplicate_of set.", file=sys.stderr)
            break

    folder = routed_dir(kb_root, source_type, args.channel or args.author or "")
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{entry_id}_{kb.slugify(title)}.md"
    path = folder / filename
    suffix = 2
    while path.exists():
        path = folder / f"{entry_id}_{kb.slugify(title)}-{suffix}.md"
        suffix += 1

    fm = kb.canonicalize({
        "id": entry_id,
        "title": title,
        "source_type": source_type,
        "source_id": args.source_id or "",
        "source_url": args.url or "",
        "author": args.author or ("owner" if source_type.startswith("owner_") else ""),
        "captured_at": kb.utc_now_iso(),
        "status": "captured",
        "domain": INTAKE,
        "tags": args.tags or [],
        "strategy_ids": args.strategy_id or [],
        "hypothesis_ids": args.hypothesis_id or [],
        "possible_duplicate_of": possible_dup,
        "captures": [{"captured_at": kb.utc_now_iso(), "source": source_kind,
                      "note": "initial capture"}],
    }, body, str(path.relative_to(kb_root)))
    # canonicalize() promotes captured->normalized when a body exists; a fresh
    # capture must stay 'captured' until Stage B runs.
    fm["status"] = "captured"

    path.write_text(kb.join_document(fm, body), encoding="utf-8")
    print(f"CAPTURED: {entry_id}")
    print(f"path: {path.relative_to(kb_root)}")
    return 0


_STATUS_RANK = {name: i for i, name in enumerate(kb.STATUSES)}


def _advance_status(current: str, target: str) -> str:
    return target if _STATUS_RANK.get(target, 0) > _STATUS_RANK.get(current, 0) else current


def cmd_enrich(args) -> int:
    kb_root = Path(args.kb_root)
    path = kb.find_entry(kb_root, args.enrich)
    if path is None:
        print(f"ERROR: KB entry not found: {args.enrich}", file=sys.stderr)
        return 2
    if not args.synthesis_file and not args.strategy_id and not args.hypothesis_id:
        print("ERROR: --enrich needs --synthesis-file and/or --strategy-id/--hypothesis-id.",
              file=sys.stderr)
        return 2

    fm, body = kb.load_entry(path)
    canon = kb.canonicalize(fm, body, str(path.relative_to(kb_root)))
    verbatim_before = kb.verbatim_section_hash(body)
    new_body = body

    if args.synthesis_file:
        synthesis = Path(args.synthesis_file).read_text(encoding="utf-8", errors="replace")
        if kb.SOURCE_HEADING in synthesis:
            print("ERROR: synthesis text contains the immutable "
                  f"'{kb.SOURCE_HEADING}' heading; refusing.", file=sys.stderr)
            return 3
        new_body = kb.replace_section(new_body, kb.SYNTHESIS_HEADING, synthesis)
        canon["status"] = _advance_status(canon["status"], "enriched")

    for sid in args.strategy_id or []:
        if sid not in canon["strategy_ids"]:
            canon["strategy_ids"].append(sid)
        new_body = kb.append_to_section(new_body, kb.LINKS_HEADING, f"- strategy: {sid}")
        canon["status"] = _advance_status(canon["status"], "linked")
    for hid in args.hypothesis_id or []:
        if hid not in canon["hypothesis_ids"]:
            canon["hypothesis_ids"].append(hid)
        new_body = kb.append_to_section(new_body, kb.LINKS_HEADING, f"- hypothesis: {hid}")
        canon["status"] = _advance_status(canon["status"], "linked")

    if kb.verbatim_section_hash(new_body) != verbatim_before:
        print(f"ERROR: enrich would alter '{kb.SOURCE_HEADING}'; refusing (no write).",
              file=sys.stderr)
        return 3

    canon["content_hash"] = kb.content_hash(new_body)
    path.write_text(kb.join_document(canon, new_body), encoding="utf-8")
    print(f"ENRICHED: {canon['id']} status={canon['status']}")
    print(f"path: {path.relative_to(kb_root)}")
    return 0


def cmd_record_verdict(args) -> int:
    kb_root = Path(args.kb_root)
    path = kb.find_entry(kb_root, args.record_verdict)
    if path is None:
        print(f"ERROR: KB entry not found: {args.record_verdict}", file=sys.stderr)
        return 2
    fm, body = kb.load_entry(path)
    canon = kb.canonicalize(fm, body, str(path.relative_to(kb_root)))
    verbatim_before = kb.verbatim_section_hash(body)

    date = kb.utc_now_iso()[:10]
    canon["validations"] = list(canon["validations"]) + [{
        "candidate_id": args.candidate,
        "sprint": args.sprint,
        "harvest": args.harvest,
        "date": date,
    }]
    if args.candidate not in canon["strategy_ids"]:
        canon["strategy_ids"].append(args.candidate)
    new_body = kb.append_to_section(
        body, kb.LINKS_HEADING,
        f"- validation: {args.candidate} sprint={args.sprint} harvest={args.harvest} ({date})",
    )
    if kb.verbatim_section_hash(new_body) != verbatim_before:
        print(f"ERROR: verdict recording would alter '{kb.SOURCE_HEADING}'; refusing.",
              file=sys.stderr)
        return 3
    canon["status"] = "validated"
    canon["content_hash"] = kb.content_hash(new_body)
    path.write_text(kb.join_document(canon, new_body), encoding="utf-8")
    print(f"VERDICT RECORDED: {canon['id']} candidate={args.candidate} "
          f"sprint={args.sprint} harvest={args.harvest} status=validated")
    print(f"path: {path.relative_to(kb_root)}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kb-root", default=str(REPO_ROOT / "knowledgebase"),
                        help="knowledgebase directory (default: repo knowledgebase/)")
    # Capture inputs
    parser.add_argument("--text")
    parser.add_argument("--file")
    parser.add_argument("--url")
    parser.add_argument("--transcript-file")
    parser.add_argument("--title")
    parser.add_argument("--source-type", choices=kb.SOURCE_TYPES)
    parser.add_argument("--source-id")
    parser.add_argument("--author")
    parser.add_argument("--channel", help="channel subfolder for video_transcript captures")
    parser.add_argument("--tags", nargs="*", default=None)
    parser.add_argument("--strategy-id", action="append", default=None)
    parser.add_argument("--hypothesis-id", action="append", default=None)
    # Enrich / verdict modes
    parser.add_argument("--enrich", metavar="ID_OR_PATH")
    parser.add_argument("--synthesis-file")
    parser.add_argument("--record-verdict", metavar="KB_ID")
    parser.add_argument("--candidate")
    parser.add_argument("--sprint")
    parser.add_argument("--harvest")
    args = parser.parse_args(argv)

    if args.record_verdict:
        if not (args.candidate and args.sprint and args.harvest):
            print("ERROR: --record-verdict requires --candidate, --sprint and --harvest.",
                  file=sys.stderr)
            return 2
        return cmd_record_verdict(args)
    if args.enrich:
        return cmd_enrich(args)
    return cmd_capture(args)


if __name__ == "__main__":
    raise SystemExit(main())
