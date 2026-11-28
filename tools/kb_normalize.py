#!/usr/bin/env python3
"""Knowledgebase normalizer + reindex (Workstream E, Stages B+D).

Stage B (normalize): scan knowledgebase/**/*.md (excluding graphify-out/),
backfill canonical frontmatter (tools/kb_common.py): map legacy dialect
fields onto the canonical schema, preserve unknown fields under `legacy:`,
assign missing ids/hashes, promote captured->normalized where a body exists.

Content-preserving guarantee: ONLY the frontmatter block changes. The body
is carried through byte-exact and verified per file (sha256 of body before
vs after); any mismatch aborts that file's write. No files are renamed.

  kb_normalize.py                # dry-run (default): report only
  kb_normalize.py --apply        # write backfilled frontmatter
  kb_normalize.py --reindex      # rebuild knowledgebase/kb_index.json and
                                 # attempt a graphify rebuild if importable

Graphify hook: if the `graphify` package is not importable this prints a
clear BLOCKED line and leaves graphify-out/graph.json untouched. A rebuild
is never faked. Stdlib only. Docs: docs/KB_PIPELINE.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kb_common as kb

REPO_ROOT = Path(__file__).resolve().parent.parent


def _body_sha(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def normalize_kb(kb_root: Path, apply: bool) -> dict:
    kb_root = Path(kb_root)
    stats = {
        "scanned": 0,
        "already_canonical": 0,
        "needs_backfill": 0,
        "missing_frontmatter": 0,
        "missing_id": 0,
        "written": 0,
        "body_modifications": 0,
        "errors": 0,
    }
    changed_paths = []
    for path in kb.iter_kb_files(kb_root):
        stats["scanned"] += 1
        rel = str(path.relative_to(kb_root))
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            stats["errors"] += 1
            print(f"ERROR reading {rel}: {exc}", file=sys.stderr)
            continue
        fm_text, body = kb.split_document(text)
        raw = kb.parse_frontmatter_text(fm_text) if fm_text is not None else {}
        if fm_text is None:
            stats["missing_frontmatter"] += 1
        if not raw.get("id"):
            stats["missing_id"] += 1
        mtime_iso = datetime.fromtimestamp(
            path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        canon = kb.canonicalize(raw, body, rel, mtime_iso)
        if not kb.needs_backfill(raw, canon):
            stats["already_canonical"] += 1
            continue
        stats["needs_backfill"] += 1
        new_text = kb.join_document(canon, body)
        # Body-integrity verification (in-memory, every file, both modes).
        _, new_body = kb.split_document(new_text)
        if _body_sha(new_body) != _body_sha(body):
            stats["body_modifications"] += 1
            print(f"ABORT {rel}: body would change; file skipped.", file=sys.stderr)
            continue
        changed_paths.append(rel)
        if apply:
            path.write_text(new_text, encoding="utf-8")
            stats["written"] += 1
    stats["changed_paths"] = changed_paths
    return stats


def reindex(kb_root: Path) -> int:
    kb_root = Path(kb_root)
    index = kb.build_index(kb_root)
    index_path = kb_root / "kb_index.json"
    index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print(f"kb_index.json rebuilt: {index['count']} entries -> {index_path}")

    try:
        import graphify  # noqa: F401
    except ImportError:
        print("BLOCKED — graphify package source not supplied by owner "
              "(no PyPI distribution), graph.json left untouched.")
        return 0
    print("graphify importable; attempting rebuild (python -m graphify update)...")
    proc = subprocess.run(
        [sys.executable, "-m", "graphify", "update", str(kb_root)],
        capture_output=True, text=True,
    )
    if proc.returncode == 0:
        print("graphify rebuild: OK")
        if proc.stdout.strip():
            print(proc.stdout.strip()[-2000:])
        return 0
    print(f"graphify rebuild FAILED (exit {proc.returncode}):", file=sys.stderr)
    print((proc.stderr or proc.stdout).strip()[-2000:], file=sys.stderr)
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kb-root", default=str(REPO_ROOT / "knowledgebase"),
                        help="knowledgebase directory (default: repo knowledgebase/)")
    parser.add_argument("--apply", action="store_true",
                        help="write backfilled frontmatter (default is dry-run)")
    parser.add_argument("--reindex", action="store_true",
                        help="rebuild kb_index.json + attempt graphify rebuild")
    parser.add_argument("--list-changed", action="store_true",
                        help="print every path needing backfill")
    args = parser.parse_args(argv)
    kb_root = Path(args.kb_root)

    if args.reindex and not args.apply:
        return reindex(kb_root)

    mode = "APPLY" if args.apply else "DRY-RUN"
    stats = normalize_kb(kb_root, apply=args.apply)
    print(f"[{mode}] files scanned: {stats['scanned']}")
    print(f"[{mode}] already canonical: {stats['already_canonical']}")
    print(f"[{mode}] needing backfill: {stats['needs_backfill']}")
    print(f"[{mode}] missing frontmatter: {stats['missing_frontmatter']}")
    print(f"[{mode}] missing id: {stats['missing_id']}")
    print(f"[{mode}] body modifications: {stats['body_modifications']}")
    print(f"[{mode}] errors: {stats['errors']}")
    if args.apply:
        print(f"[APPLY] files written: {stats['written']}")
    if args.list_changed:
        for rel in stats["changed_paths"]:
            print(f"  backfill: {rel}")
    if stats["body_modifications"] or stats["errors"]:
        return 1
    if args.reindex:
        return reindex(kb_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
