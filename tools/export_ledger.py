#!/usr/bin/env python3
"""Export engine ledger + control DB to a timestamped snapshot (Phase 2).

For each source DB: sqlite3 backup-API snapshot + JSON dump of EVERY
table, plus ``manifest.json`` with row counts + sha256 per file. Output:
``$QUANT_LAB_EXPORT_DIR/<utc-timestamp>/``.

Usage:
  QUANT_LAB_LEDGER_DB=/path/ledger.db QUANT_LAB_EXPORT_DIR=/path/exports \
    python tools/export_ledger.py [--ledger PATH] [--control-db PATH]
                                  [--export-dir DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _table_names(conn: sqlite3.Connection) -> list[str]:
    return [
        r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
            " AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]


def export_db(src: Path, dest_dir: Path, label: str) -> dict:
    """Backup snapshot + per-table JSON for one DB. Returns manifest entry."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    snapshot = dest_dir / f"{label}.db"
    src_conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=30.0)
    try:
        dst_conn = sqlite3.connect(str(snapshot))
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
        src_conn.row_factory = sqlite3.Row
        tables = {}
        for table in _table_names(src_conn):
            rows = [
                dict(r) for r in src_conn.execute(
                    f"SELECT * FROM {table} ORDER BY rowid"  # noqa: S608 - sqlite_master name
                ).fetchall()
            ]
            json_path = dest_dir / f"{label}.{table}.json"
            json_path.write_text(json.dumps(rows, indent=2, default=str),
                                 encoding="utf-8")
            tables[table] = {
                "rows": len(rows),
                "json_file": json_path.name,
                "json_sha256": _sha256(json_path),
            }
    finally:
        src_conn.close()
    return {
        "source": str(src),
        "snapshot_file": snapshot.name,
        "snapshot_sha256": _sha256(snapshot),
        "tables": tables,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", default=os.environ.get("QUANT_LAB_LEDGER_DB"),
                    help="engine ledger DB (default: $QUANT_LAB_LEDGER_DB)")
    ap.add_argument("--control-db", default=None,
                    help="control DB (default: control_plane resolution)")
    ap.add_argument("--export-dir",
                    default=os.environ.get("QUANT_LAB_EXPORT_DIR"),
                    help="export root (default: $QUANT_LAB_EXPORT_DIR or .state/exports)")
    args = ap.parse_args(argv)

    from control_plane import core

    export_root = (Path(args.export_dir) if args.export_dir
                   else core.state_dir() / "exports")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = export_root / stamp
    out.mkdir(parents=True, exist_ok=True)

    manifest: dict = {
        "exported_utc": datetime.now(timezone.utc).isoformat(),
        "databases": {},
        "notes": [],
    }
    ledger = Path(args.ledger) if args.ledger else None
    if ledger is not None and ledger.is_file():
        manifest["databases"]["ledger"] = export_db(ledger, out, "ledger")
    else:
        manifest["notes"].append(
            f"engine ledger skipped (missing/unset): {args.ledger!r}")

    control = Path(args.control_db) if args.control_db else core.control_db_path()
    if control.is_file():
        manifest["databases"]["control"] = export_db(control, out, "control")
    else:
        manifest["notes"].append(f"control DB skipped (missing): {control}")

    (out / "manifest.json").write_text(json.dumps(manifest, indent=2),
                                       encoding="utf-8")
    print(f"exported: {out}")
    for label, entry in manifest["databases"].items():
        total = sum(t["rows"] for t in entry["tables"].values())
        print(f"  {label}: {len(entry['tables'])} tables, {total} rows")
    for note in manifest["notes"]:
        print(f"  NOTE: {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
