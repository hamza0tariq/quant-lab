import os
import sys
import tempfile
import pytest

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quant_core.ledger.ledger_db import QuantLedgerDB, TamperDetectedException


def test_ledger_initialization_and_wal():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_ledger.db")
        ledger = QuantLedgerDB(db_path)
        assert os.path.exists(db_path)
        mode = ledger.get_journal_mode()
        assert mode.upper() == "WAL"


def test_append_trial_and_uniqueness():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_ledger.db")
        ledger = QuantLedgerDB(db_path)

        trial_data = {
            "family_id": "FAM_001",
            "descriptor_hash": "hash_abc_123",
            "param_vector": {"ema_period": 200, "atr_mult": 1.5},
            "gate_config": {"session": "08:00-11:00"}
        }

        row_id, row_hash = ledger.append_trial(trial_data)
        assert row_id == 1
        assert len(row_hash) == 64

        # Adding identical trial vector must return the existing trial, not duplicate or inflate K
        dup_row_id, dup_row_hash = ledger.append_trial(trial_data)
        assert dup_row_id == row_id
        assert ledger.get_total_trials() == 1

        # Adding different parameter vector must create trial 2
        trial_data_2 = dict(trial_data)
        trial_data_2["param_vector"] = {"ema_period": 100, "atr_mult": 1.5}
        row_id_2, _ = ledger.append_trial(trial_data_2)
        assert row_id_2 == 2
        assert ledger.get_total_trials() == 2


def test_hash_chain_integrity_and_tamper_detection():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_ledger.db")
        ledger = QuantLedgerDB(db_path)

        for i in range(5):
            ledger.append_trial({
                "family_id": "FAM_001",
                "descriptor_hash": f"hash_{i}",
                "param_vector": {"p": i},
                "gate_config": {}
            })

        # Integrity check should pass
        assert ledger.verify_chain_integrity("trials") is True

        # Tamper with row 3
        ledger._tamper_for_test("trials", row_id=3, new_data="tampered_value")
        with pytest.raises(TamperDetectedException):
            ledger.verify_chain_integrity("trials")
