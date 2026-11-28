"""
tools.reset
Resets strategy counter to STRAT-001, clears trial ledgers, and resets status directories.
"""

import os
import sys
import json
import shutil
import sqlite3
from pathlib import Path

LAB_ROOT = Path(__file__).parent.parent.resolve()
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

def reset_lab():
    # 1. Reset Strategy Counter
    counter_path = LAB_ROOT / "config" / "strategy_counter.json"
    counter_data = {
        "next_strategy_index": 1,
        "prefix": "STRAT",
        "padding": 3
    }
    counter_path.parent.mkdir(parents=True, exist_ok=True)
    with open(counter_path, "w", encoding="utf-8") as f:
        json.dump(counter_data, f, indent=2)
    print("[RESET] Strategy counter successfully reset to STRAT-001")

    # 2. Reset Status Folders (preserve README.md, delete all run artifacts/subdirs)
    status_folders = ["retired", "rejected", "validated", "inconclusive"]
    for folder in status_folders:
        folder_path = LAB_ROOT / "strategies" / folder
        if folder_path.exists():
            for item in folder_path.iterdir():
                if item.name.lower() == "readme.md":
                    continue
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
            print(f"[RESET] Cleared strategies/{folder}/ (preserved README.md)")

    # 3. Reset SQLite Ledger DB
    ledger_dir = LAB_ROOT / "data" / "ledger"
    ledger_db = ledger_dir / "quant_ledger.db"
    for ext in ["", "-wal", "-shm"]:
        db_file = Path(str(ledger_db) + ext)
        if db_file.exists():
            try:
                db_file.unlink()
            except Exception as e:
                print(f"[WARN] Could not unlink {db_file.name}: {e}")

    # Re-initialize fresh DB schema
    from quant_core.ledger.ledger_db import QuantLedgerDB
    new_ledger = QuantLedgerDB(str(ledger_db))
    new_ledger.export_json_views(str(ledger_dir))
    print("[RESET] Re-initialized quant_ledger.db to 0 trials (clean WAL genesis)")

    # 4. Clean test and scratch caches
    test_run = LAB_ROOT / "temp" / "unit_test_run"
    if test_run.exists():
        shutil.rmtree(test_run, ignore_errors=True)
        print("[CLEAN] Cleaned temp/unit_test_run cache")

    val_dir = LAB_ROOT / "reports" / "validation"
    if val_dir.exists():
        for f in val_dir.glob("TEST-*"):
            f.unlink(missing_ok=True)

    print("[SUCCESS] Quant Lab reset complete. Ready for fresh execution.")

if __name__ == "__main__":
    reset_lab()
