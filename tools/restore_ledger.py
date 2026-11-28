#!/usr/bin/env python3
"""Restore a ledger export snapshot and verify it (Phase 2).

Verification (fail-closed, exit nonzero on any mismatch):
- snapshot sha256 matches manifest,
- per-table row counts match manifest,
- ``QuantLedgerDB.verify_chain_integrity`` passes on every hash-chained
  engine-ledger table present in the snapshot.

Usage:
  python tools/restore_ledger.py --snapshot <export-dir> \
      --target /path/restored-ledger.db [--control-target /path/control.db]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

HASH_CHAINED_TABLES = (
    "epochs",
    "families",
    "trials",
    "stage_results",
    "vault_accesses",
    "trial_evaluations",
    "verdicts",
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_counts(db_path: Path, tables: dict) -> list[str]:
    errors = []
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30.0)
    try:
        existing = {
            r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        for table, meta in tables.items():
            if table not in existing:
                errors.append(f"table missing after restore: {table}")
                continue
            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"  # noqa: S608 - manifest name
            ).fetchone()[0]
            if count != meta["rows"]:
                errors.append(
                    f"row count mismatch {table}: restored {count} != manifest {meta['rows']}"
                )
    finally:
        conn.close()
    return errors


def restore_one(snapshot_dir: Path, label: str, entry: dict,
                target: Path, check_chains: bool) -> list[str]:
    errors = []
    snapshot = snapshot_dir / entry["snapshot_file"]
    if not snapshot.is_file():
        return [f"{label}: snapshot file missing: {snapshot}"]
    if _sha256(snapshot) != entry["snapshot_sha256"]:
        errors.append(f"{label}: snapshot sha256 mismatch vs manifest")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(snapshot, target)
    errors += [f"{label}: {e}" for e in verify_counts(target, entry["tables"])]
    if check_chains:
        from quant_core.ledger.ledger_db import QuantLedgerDB

        ledger = QuantLedgerDB(str(target))
        for table in HASH_CHAINED_TABLES:
            if table not in entry["tables"]:
                continue
            try:
                ok = ledger.verify_chain_integrity(table)
            except Exception as exc:
                errors.append(f"{label}: chain integrity {table}: {exc}")
                continue
            if ok is not True:
                errors.append(f"{label}: chain integrity {table}: returned {ok!r}")
    return errors


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--snapshot", required=True, help="export dir (with manifest.json)")
    ap.add_argument("--target", required=True, help="restored engine ledger path")
    ap.add_argument("--control-target", default=None,
                    help="restored control DB path (optional)")
    args = ap.parse_args(argv)

    snapshot_dir = Path(args.snapshot)
    manifest_path = snapshot_dir / "manifest.json"
    if not manifest_path.is_file():
        print(f"ERROR: manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    databases = manifest.get("databases") or {}

    errors: list[str] = []
    if "ledger" in databases:
        errors += restore_one(snapshot_dir, "ledger", databases["ledger"],
                              Path(args.target), check_chains=True)
    else:
        errors.append("manifest has no 'ledger' database entry")
    if args.control_target and "control" in databases:
        errors += restore_one(snapshot_dir, "control", databases["control"],
                              Path(args.control_target), check_chains=False)

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"restored + verified: ledger -> {args.target}")
    if args.control_target and "control" in databases:
        print(f"restored + verified: control -> {args.control_target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
