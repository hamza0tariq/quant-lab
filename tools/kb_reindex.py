#!/usr/bin/env python3
"""KB graph reindex with dirty-check (Phase 5).

Rebuilds the knowledgebase graph via the existing graphify path
(``tools/graphify_knowledgebase.py --update``, which runs
``python -m graphify update <kb>`` — local deterministic parse only, no
cloud/LLM flags) — but only when the KB actually changed:

- ``--if-dirty`` (default): compare KB ``*.md`` file count + max mtime +
  total bytes (excluding ``graphify-out/``) against the state file; skip the
  rebuild when unchanged.
- ``--full``: force a rebuild regardless of the dirty check.

State file: ``--state-file`` (default ``$QUANT_LAB_STATE_DIR/kb_reindex_state.json``
else ``~/quant-lab-status/kb_reindex_state.json``). Every run appends one JSON
line to stdout and to ``kb_reindex.log`` next to the state file. Exit 0 on
success or clean skip, nonzero on failure (fail-closed: a failed rebuild is
never recorded as success in the state file, so the next run retries).

This tool only reindexes the knowledgebase graph. It never runs candidate
validations and never touches candidates/ledger (owner gate §42).

Stdlib only. Usage:
  python tools/kb_reindex.py [--if-dirty | --full] [--kb-root DIR]
                             [--state-file PATH] [--timeout SECONDS]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def kb_fingerprint(kb_root: Path) -> dict:
    """Count + max mtime + total bytes of KB markdown (graphify-out excluded)."""
    count = 0
    total_bytes = 0
    max_mtime = 0.0
    for path in Path(kb_root).rglob("*.md"):
        if "graphify-out" in path.parts:
            continue
        try:
            st = path.stat()
        except OSError:
            continue
        count += 1
        total_bytes += st.st_size
        max_mtime = max(max_mtime, st.st_mtime)
    return {"md_count": count, "total_bytes": total_bytes,
            "max_mtime": max_mtime}


def _load_state(state_file: Path) -> dict | None:
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _same_fingerprint(a: dict | None, b: dict) -> bool:
    if not a:
        return False
    return (a.get("md_count") == b["md_count"]
            and a.get("total_bytes") == b["total_bytes"]
            and a.get("max_mtime") == b["max_mtime"])


def run_graphify(kb_root: Path, timeout: int) -> subprocess.CompletedProcess:
    """Invoke the existing graphify wrapper. Monkeypatchable in tests."""
    cmd = [sys.executable, str(REPO / "tools" / "graphify_knowledgebase.py"),
           "--update"]
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout, cwd=str(REPO))


def default_state_file() -> Path:
    state = os.environ.get("QUANT_LAB_STATE_DIR")
    if state:
        return Path(state) / "kb_reindex_state.json"
    return Path.home() / "quant-lab-status" / "kb_reindex_state.json"


def _log_line(state_file: Path, record: dict) -> None:
    line = json.dumps(record, sort_keys=True)
    print(line, flush=True)
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(state_file.parent / "kb_reindex.log", "a",
                  encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass  # stdout line already emitted; log file is best-effort


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--if-dirty", action="store_true",
                      help="rebuild only if the KB changed (default)")
    mode.add_argument("--full", action="store_true",
                      help="force a rebuild")
    ap.add_argument("--kb-root", default=str(REPO / "knowledgebase"))
    ap.add_argument("--state-file", default=None)
    ap.add_argument("--timeout", type=int, default=3600,
                    help="graphify subprocess timeout in seconds")
    args = ap.parse_args(argv)

    kb_root = Path(args.kb_root)
    state_file = Path(args.state_file) if args.state_file else default_state_file()
    now = datetime.now(timezone.utc).isoformat()

    if not kb_root.is_dir():
        _log_line(state_file, {"ts_utc": now, "action": "error",
                               "detail": f"kb root not found: {kb_root}"})
        return 2

    fingerprint = kb_fingerprint(kb_root)
    previous = _load_state(state_file)
    if not args.full and _same_fingerprint(previous, fingerprint):
        _log_line(state_file, {"ts_utc": now, "action": "skip",
                               "reason": "kb unchanged",
                               "fingerprint": fingerprint})
        return 0

    try:
        proc = run_graphify(kb_root, args.timeout)
    except subprocess.TimeoutExpired:
        _log_line(state_file, {"ts_utc": now, "action": "error",
                               "detail": f"graphify timed out after "
                                         f"{args.timeout}s",
                               "fingerprint": fingerprint})
        return 1
    except OSError as exc:
        _log_line(state_file, {"ts_utc": now, "action": "error",
                               "detail": f"graphify spawn failed: {exc}",
                               "fingerprint": fingerprint})
        return 1

    if proc.returncode != 0:
        _log_line(state_file, {
            "ts_utc": now, "action": "error",
            "detail": f"graphify exited {proc.returncode}",
            "stderr_tail": (proc.stderr or proc.stdout or "").strip()[-1000:],
            "fingerprint": fingerprint})
        return 1

    # Re-fingerprint after the run: graphify must not modify sources, but if
    # it ever did, the next --if-dirty run must see the change.
    after = kb_fingerprint(kb_root)
    state = dict(after)
    state.update({"last_run_utc": now, "last_result": "ok"})
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    _log_line(state_file, {"ts_utc": now, "action": "rebuilt",
                           "forced": bool(args.full),
                           "fingerprint": after})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
