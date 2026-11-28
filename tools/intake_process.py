#!/usr/bin/env python3
"""Scheduled intake processor: queue/intake -> KB capture + normalize (Phase 5).

Scans the top level of ``queue/intake/`` (skipping ``.gitkeep`` and every
subdirectory, including ``completed/``, ``processing/``, ``quarantined/``).
For each ``.txt`` / ``.md`` / ``.json`` item:

1. Capture (Stage A): ``tools/kb_capture.py --file`` — in-process when the
   module is importable, else via subprocess. Dedupe is kb_capture's own
   ``content_hash`` check: a DUPLICATE result counts as success.
2. Normalize (Stage B): ``tools/kb_normalize.py`` has no single-file CLI mode,
   so this tool applies the exact per-file logic of ``kb_normalize.normalize_kb``
   (``kb_common.canonicalize`` + ``join_document``) to just the created file,
   with the same body-integrity sha256 guard. A fresh capture is already
   canonical except for status ``captured`` -> ``normalized`` promotion.
3. Success -> move item to ``queue/intake/completed/``.
   Failure -> move item to ``queue/intake/quarantined/`` plus a
   ``<name>.error.txt`` sidecar with the reason.

Unsupported extensions are quarantined (never silently dropped). Filename
collisions in completed/quarantined get a ``-2``, ``-3`` suffix. ``--dry-run``
reports what would happen and changes nothing (no moves, no KB writes).
Output is JSON-lines (one record per item + a summary record).

NO enrichment, NO validation, NO network (owner gate §42): intake only
captures raw material into the knowledgebase.

Stdlib only. Usage:
  python tools/intake_process.py [--queue-dir DIR] [--kb-root DIR] [--dry-run]
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

REPO = Path(__file__).resolve().parent.parent
SUPPORTED_SUFFIXES = (".txt", ".md", ".json")
SKIP_NAMES = {".gitkeep"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(record: dict, log_file: Path | None) -> None:
    line = json.dumps(record, sort_keys=True)
    print(line, flush=True)
    if log_file is not None:
        try:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(log_file, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass


def _unique_dest(dest_dir: Path, name: str) -> Path:
    dest = dest_dir / name
    suffix = 2
    while dest.exists():
        dest = dest_dir / f"{Path(name).stem}-{suffix}{Path(name).suffix}"
        suffix += 1
    return dest


def _move(item: Path, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = _unique_dest(dest_dir, item.name)
    item.replace(dest)
    return dest


def _item_metadata(item: Path) -> tuple[str, str]:
    """(title, source_id) for a queue item. JSON items may carry both."""
    title = item.stem.replace("_", " ").replace("-", " ").strip() or "Untitled"
    source_id = ""
    if item.suffix.lower() == ".json":
        try:
            data = json.loads(item.read_text(encoding="utf-8", errors="replace"))
        except ValueError:
            data = None
        if isinstance(data, dict):
            if data.get("title"):
                title = str(data["title"])[:120]
            for key in ("source_id", "doi", "ssrn_id", "video_id"):
                if data.get(key):
                    source_id = str(data[key])
                    break
    return title, source_id


def capture_item(item: Path, kb_root: Path) -> dict:
    """Run kb_capture for one file. Returns {ok, duplicate, kb_path, error}.

    In-process import first (kb_capture.cmd_capture with a namespace),
    subprocess fallback. Monkeypatchable in tests.
    """
    title, source_id = _item_metadata(item)
    try:
        import kb_capture  # noqa: PLC0415 - tools/ is on sys.path

        class _Args:  # minimal namespace mirroring kb_capture's argparse
            pass

        args = _Args()
        args.kb_root = str(kb_root)
        args.text = None
        args.file = str(item)
        args.url = None
        args.transcript_file = None
        args.title = title
        args.source_type = "note"
        args.source_id = source_id or None
        args.author = None
        args.channel = None
        args.tags = None
        args.strategy_id = None
        args.hypothesis_id = None
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = kb_capture.cmd_capture(args)
        out = buf.getvalue()
        if rc != 0:
            return {"ok": False, "duplicate": False, "kb_path": None,
                    "error": f"kb_capture exited {rc}: {out.strip()[-500:]}"}
        return _parse_capture_output(out)
    except ImportError:
        pass  # fall through to subprocess
    cmd = [sys.executable, str(REPO / "tools" / "kb_capture.py"),
           "--kb-root", str(kb_root), "--file", str(item),
           "--title", title, "--source-type", "note"]
    if source_id:
        cmd += ["--source-id", source_id]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"ok": False, "duplicate": False, "kb_path": None,
                "error": f"kb_capture exited {proc.returncode}: "
                         f"{(proc.stderr or proc.stdout).strip()[-500:]}"}
    return _parse_capture_output(proc.stdout)


def _parse_capture_output(out: str) -> dict:
    duplicate = out.startswith("DUPLICATE:")
    kb_path = None
    for line in out.splitlines():
        if line.startswith("path:"):
            kb_path = line.split(":", 1)[1].strip()
        elif line.startswith("existing:"):
            kb_path = line.split(":", 1)[1].strip()
    if duplicate:
        return {"ok": True, "duplicate": True, "kb_path": kb_path,
                "error": None}
    if out.startswith("CAPTURED:") and kb_path:
        return {"ok": True, "duplicate": False, "kb_path": kb_path,
                "error": None}
    return {"ok": False, "duplicate": False, "kb_path": None,
            "error": f"unrecognized kb_capture output: {out.strip()[:500]}"}


def normalize_one_file(kb_root: Path, rel_path: str) -> dict:
    """Stage-B normalize for a single KB file (kb_normalize per-file logic).

    Mirrors tools/kb_normalize.normalize_kb for one path: canonicalize the
    frontmatter, verify the body is byte-identical (sha256), write only when
    backfill is needed. Returns {ok, changed, error}.
    """
    import kb_common as kb  # noqa: PLC0415

    path = Path(kb_root) / rel_path
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"ok": False, "changed": False, "error": f"read failed: {exc}"}
    fm_text, body = kb.split_document(text)
    raw = kb.parse_frontmatter_text(fm_text) if fm_text is not None else {}
    mtime_iso = datetime.fromtimestamp(
        path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    canon = kb.canonicalize(raw, body, rel_path, mtime_iso)
    if not kb.needs_backfill(raw, canon):
        return {"ok": True, "changed": False, "error": None}
    new_text = kb.join_document(canon, body)
    _, new_body = kb.split_document(new_text)
    if hashlib.sha256(new_body.encode("utf-8")).hexdigest() != \
            hashlib.sha256(body.encode("utf-8")).hexdigest():
        return {"ok": False, "changed": False,
                "error": "body would change; file skipped (fail-closed)"}
    path.write_text(new_text, encoding="utf-8")
    return {"ok": True, "changed": True, "error": None}


def process_item(item: Path, queue_dir: Path, kb_root: Path,
                 dry_run: bool) -> dict:
    """Process one queue item. Returns its JSON-lines record."""
    record = {"ts_utc": _now(), "item": item.name, "dry_run": dry_run}
    completed_dir = queue_dir / "completed"
    quarantined_dir = queue_dir / "quarantined"

    def quarantine(reason: str) -> dict:
        record.update({"action": "quarantined", "error": reason})
        if not dry_run:
            dest = _move(item, quarantined_dir)
            sidecar = dest.with_name(dest.name + ".error.txt")
            sidecar.write_text(
                f"item: {item.name}\nquarantined_utc: {_now()}\n"
                f"reason: {reason}\n", encoding="utf-8")
            record["moved_to"] = str(dest)
        return record

    if item.suffix.lower() not in SUPPORTED_SUFFIXES:
        return quarantine(
            f"unsupported extension {item.suffix!r} "
            f"(supported: {', '.join(SUPPORTED_SUFFIXES)})")
    if dry_run:
        record.update({"action": "would_capture"})
        return record

    try:
        capture = capture_item(item, kb_root)
    except Exception as exc:  # fail-closed: quarantine, never drop
        return quarantine(f"capture raised {type(exc).__name__}: {exc}")
    if not capture["ok"]:
        return quarantine(capture["error"] or "capture failed")
    record["duplicate"] = capture["duplicate"]
    record["kb_path"] = capture["kb_path"]

    if not capture["duplicate"] and capture["kb_path"]:
        try:
            norm = normalize_one_file(kb_root, capture["kb_path"])
        except Exception as exc:
            return quarantine(f"normalize raised {type(exc).__name__}: {exc}")
        if not norm["ok"]:
            return quarantine(norm["error"] or "normalize failed")
        record["normalized"] = norm["changed"]

    dest = _move(item, completed_dir)
    record.update({"action": "completed", "moved_to": str(dest)})
    return record


def scan_queue(queue_dir: Path) -> list[Path]:
    """Top-level queue files only; subdirs and .gitkeep skipped."""
    if not queue_dir.is_dir():
        return []
    return [p for p in sorted(queue_dir.iterdir())
            if p.is_file() and p.name not in SKIP_NAMES]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--queue-dir",
                    default=os.environ.get("QUANT_LAB_INTAKE_DIR")
                    or str(REPO / "queue" / "intake"))
    ap.add_argument("--kb-root", default=str(REPO / "knowledgebase"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--log-file", default=None,
                    help="also append JSON-lines records to this file")
    args = ap.parse_args(argv)

    queue_dir = Path(args.queue_dir)
    kb_root = Path(args.kb_root)
    log_file = Path(args.log_file) if args.log_file else None

    if not queue_dir.is_dir():
        _emit({"ts_utc": _now(), "action": "error",
               "error": f"queue dir not found: {queue_dir}"}, log_file)
        return 2

    items = scan_queue(queue_dir)
    counts = {"completed": 0, "quarantined": 0, "would_capture": 0}
    for item in items:
        record = process_item(item, queue_dir, kb_root, args.dry_run)
        _emit(record, log_file)
        counts[record["action"]] = counts.get(record["action"], 0) + 1
    _emit({"ts_utc": _now(), "action": "summary", "items": len(items),
           "dry_run": args.dry_run, **counts}, log_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
