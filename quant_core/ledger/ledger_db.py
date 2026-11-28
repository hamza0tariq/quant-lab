"""
quant_core.ledger.ledger_db
Cryptographically Chained SQLite Ledger (Protocol v5.0 Certified).

Directives:
- Append-only tables: trials, stage_results, vault_accesses, verdicts, epochs, families.
- Operates in SQLite WAL (Write-Ahead Logging) mode for crash safety.
- Cryptographic hash chaining: Each row stores sha256(prev_row_hash + current_row_data).
- Trial uniqueness constraint: sha256(family_id + descriptor_hash + param_vector + gate_config)
  prevents inflation of K (multiple-testing penalty).
- Exports read-only JSON views for external auditability.
"""

import os
import json
import sqlite3
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Tuple, Optional, List
from contextlib import contextmanager


class TamperDetectedException(Exception):
    """Raised when cryptographic hash chain verification fails."""
    pass


class QuantLedgerDB:
    GENESIS_HASH = "0" * 64

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "ledger"))
            os.makedirs(base_dir, exist_ok=True)
            self.db_path = os.path.join(base_dir, "quant_ledger.db")
        else:
            self.db_path = db_path
            os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)

        self._init_db()

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
        finally:
            conn.close()

    def get_journal_mode(self) -> str:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA journal_mode;")
            return cursor.fetchone()[0]

    def _init_db(self):
        with self._connection() as conn:
            cursor = conn.cursor()

            # Epochs
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS epochs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                epoch_id TEXT UNIQUE NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                test_budget INTEGER NOT NULL,
                tests_consumed INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                row_hash TEXT NOT NULL
            );
            """)

            # Families
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS families (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                family_id TEXT UNIQUE NOT NULL,
                parent_id TEXT,
                mechanism TEXT NOT NULL,
                created_utc TEXT NOT NULL,
                variant_count INTEGER NOT NULL DEFAULT 0,
                prev_hash TEXT NOT NULL,
                row_hash TEXT NOT NULL
            );
            """)

            # Trials (Unique per distinct variant & parameter vector)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS trials (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trial_key TEXT UNIQUE NOT NULL,
                family_id TEXT NOT NULL,
                descriptor_hash TEXT NOT NULL,
                param_vector TEXT NOT NULL,
                gate_config TEXT NOT NULL,
                created_utc TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                row_hash TEXT NOT NULL
            );
            """)

            # Stage Results
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS stage_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trial_id INTEGER NOT NULL,
                stage_number INTEGER NOT NULL,
                stage_name TEXT NOT NULL,
                metrics TEXT NOT NULL,
                passed INTEGER NOT NULL,
                reason_codes TEXT NOT NULL,
                evaluated_utc TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                row_hash TEXT NOT NULL,
                FOREIGN KEY (trial_id) REFERENCES trials(id)
            );
            """)

            # Vault Accesses
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS vault_accesses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                epoch_id TEXT NOT NULL,
                descriptor_hash TEXT NOT NULL,
                frozen_commit TEXT NOT NULL,
                power_check_passed INTEGER NOT NULL,
                status TEXT NOT NULL,
                accessed_utc TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                row_hash TEXT NOT NULL
            );
            """)

            # Final Verdicts
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS verdicts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                descriptor_hash TEXT UNIQUE NOT NULL,
                family_id TEXT NOT NULL,
                verdict TEXT NOT NULL,
                reason_codes TEXT NOT NULL,
                scorecard_path TEXT,
                created_utc TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                row_hash TEXT NOT NULL
            );
            """)
            conn.commit()

    def _compute_row_hash(self, prev_hash: str, payload_str: str) -> str:
        data = f"{prev_hash}|{payload_str}".encode("utf-8")
        return hashlib.sha256(data).hexdigest()

    def _get_last_hash(self, cursor: sqlite3.Cursor, table: str) -> str:
        cursor.execute(f"SELECT row_hash FROM {table} ORDER BY id DESC LIMIT 1;")
        row = cursor.fetchone()
        return row[0] if row else self.GENESIS_HASH

    @staticmethod
    def compute_trial_key(family_id: str, descriptor_hash: str, param_vector: Dict, gate_config: Dict) -> str:
        payload = f"{family_id}_{descriptor_hash}_{json.dumps(param_vector, sort_keys=True)}_{json.dumps(gate_config, sort_keys=True)}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def append_trial(self, trial_data: Dict[str, Any]) -> Tuple[int, str]:
        family_id = trial_data["family_id"]
        descriptor_hash = trial_data["descriptor_hash"]
        param_vector = trial_data.get("param_vector", {})
        gate_config = trial_data.get("gate_config", {})
        trial_key = self.compute_trial_key(family_id, descriptor_hash, param_vector, gate_config)

        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, row_hash FROM trials WHERE trial_key = ?;", (trial_key,))
            row = cursor.fetchone()
            if row:
                return row[0], row[1]

            prev_hash = self._get_last_hash(cursor, "trials")
            created_utc = datetime.now(timezone.utc).isoformat()
            payload = f"{trial_key}|{family_id}|{descriptor_hash}|{json.dumps(param_vector)}|{json.dumps(gate_config)}|{created_utc}"
            row_hash = self._compute_row_hash(prev_hash, payload)

            cursor.execute("""
            INSERT INTO trials (trial_key, family_id, descriptor_hash, param_vector, gate_config, created_utc, prev_hash, row_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (trial_key, family_id, descriptor_hash, json.dumps(param_vector), json.dumps(gate_config), created_utc, prev_hash, row_hash))
            conn.commit()
            return cursor.lastrowid, row_hash

    def append_stage_result(self, trial_id: int, stage_number: int, stage_name: str, metrics: Dict, passed: bool, reason_codes: List[str]) -> Tuple[int, str]:
        with self._connection() as conn:
            cursor = conn.cursor()
            prev_hash = self._get_last_hash(cursor, "stage_results")
            evaluated_utc = datetime.now(timezone.utc).isoformat()
            metrics_str = json.dumps(metrics, sort_keys=True)
            reasons_str = json.dumps(reason_codes)
            payload = f"{trial_id}|{stage_number}|{stage_name}|{metrics_str}|{int(passed)}|{reasons_str}|{evaluated_utc}"
            row_hash = self._compute_row_hash(prev_hash, payload)

            cursor.execute("""
            INSERT INTO stage_results (trial_id, stage_number, stage_name, metrics, passed, reason_codes, evaluated_utc, prev_hash, row_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (trial_id, stage_number, stage_name, metrics_str, int(passed), reasons_str, evaluated_utc, prev_hash, row_hash))
            conn.commit()
            return cursor.lastrowid, row_hash

    def append_vault_access(self, epoch_id: str, descriptor_hash: str, frozen_commit: str, power_check_passed: bool, status: str) -> Tuple[int, str]:
        with self._connection() as conn:
            cursor = conn.cursor()
            prev_hash = self._get_last_hash(cursor, "vault_accesses")
            accessed_utc = datetime.now(timezone.utc).isoformat()
            payload = f"{epoch_id}|{descriptor_hash}|{frozen_commit}|{int(power_check_passed)}|{status}|{accessed_utc}"
            row_hash = self._compute_row_hash(prev_hash, payload)

            cursor.execute("""
            INSERT INTO vault_accesses (epoch_id, descriptor_hash, frozen_commit, power_check_passed, status, accessed_utc, prev_hash, row_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (epoch_id, descriptor_hash, frozen_commit, int(power_check_passed), status, accessed_utc, prev_hash, row_hash))
            conn.commit()
            return cursor.lastrowid, row_hash

    def append_verdict(self, descriptor_hash: str, family_id: str, verdict: str, reason_codes: List[str], scorecard_path: str = "") -> Tuple[int, str]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, row_hash FROM verdicts WHERE descriptor_hash = ?;", (descriptor_hash,))
            row = cursor.fetchone()
            if row:
                return row[0], row[1]

            prev_hash = self._get_last_hash(cursor, "verdicts")
            created_utc = datetime.now(timezone.utc).isoformat()
            reasons_str = json.dumps(reason_codes)
            payload = f"{descriptor_hash}|{family_id}|{verdict}|{reasons_str}|{scorecard_path}|{created_utc}"
            row_hash = self._compute_row_hash(prev_hash, payload)

            cursor.execute("""
            INSERT INTO verdicts (descriptor_hash, family_id, verdict, reason_codes, scorecard_path, created_utc, prev_hash, row_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """, (descriptor_hash, family_id, verdict, reasons_str, scorecard_path, created_utc, prev_hash, row_hash))
            conn.commit()
            return cursor.lastrowid, row_hash

    def get_total_trials(self, family_id: Optional[str] = None) -> int:
        with self._connection() as conn:
            cursor = conn.cursor()
            if family_id:
                cursor.execute("SELECT COUNT(*) FROM trials WHERE family_id = ?;", (family_id,))
            else:
                cursor.execute("SELECT COUNT(*) FROM trials;")
            return cursor.fetchone()[0]

    def verify_chain_integrity(self, table: str) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"SELECT * FROM {table} ORDER BY id ASC;")
            rows = cursor.fetchall()
            if not rows:
                return True

            col_names = [d[0] for d in cursor.description]
            id_idx = col_names.index("id")
            prev_hash_idx = col_names.index("prev_hash")
            row_hash_idx = col_names.index("row_hash")

            expected_prev = self.GENESIS_HASH
            for r in rows:
                row_id = r[id_idx]
                prev_h = r[prev_hash_idx]
                stored_h = r[row_hash_idx]

                if prev_h != expected_prev:
                    raise TamperDetectedException(f"Broken chain at {table} ID {row_id}: prev_hash {prev_h} != expected {expected_prev}")

                payload_parts = []
                for idx, col in enumerate(col_names):
                    if idx not in (id_idx, prev_hash_idx, row_hash_idx):
                        payload_parts.append(str(r[idx]))
                payload = "|".join(payload_parts)
                recomputed_h = self._compute_row_hash(prev_h, payload)

                if recomputed_h != stored_h:
                    raise TamperDetectedException(f"Tamper detected at {table} ID {row_id}: recomputed {recomputed_h} != stored {stored_h}")

                expected_prev = stored_h
            return True

    def _tamper_for_test(self, table: str, row_id: int, new_data: str):
        with self._connection() as conn:
            cursor = conn.cursor()
            if table == "trials":
                cursor.execute(f"UPDATE trials SET param_vector = ? WHERE id = ?;", (new_data, row_id))
            conn.commit()

    def export_json_views(self, output_dir: Optional[str] = None):
        if output_dir is None:
            output_dir = os.path.dirname(self.db_path)
        os.makedirs(output_dir, exist_ok=True)

        with self._connection() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM trials ORDER BY id ASC;")
            trials = [dict(r) for r in cursor.fetchall()]
            with open(os.path.join(output_dir, "trial_ledger.json"), "w", encoding="utf-8") as f:
                json.dump(trials, f, indent=2)

            cursor.execute("SELECT * FROM vault_accesses ORDER BY id ASC;")
            vault_acc = [dict(r) for r in cursor.fetchall()]
            with open(os.path.join(output_dir, "vault_access_ledger.json"), "w", encoding="utf-8") as f:
                json.dump(vault_acc, f, indent=2)
