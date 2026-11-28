"""F-9: freeze-hash verification, vault budget, no-reuse, lineage block."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from quant_core.ledger.ledger_db import QuantLedgerDB
from quant_core.validation.freeze import StrategyFreezer
from quant_core.validation.vault_2026_runner import Vault2026Runner


def _descriptor():
    return {
        "strategy_id": "CAND_TEST_01",
        "family_id": "FAM_VAULT",
        "target_asset": "EURUSD",
        "base_timeframe": "M15",
        "parameters": {"ema": 50},
        "cost_per_trade_r": 0.05,
    }


def _eval(df, params):
    return [0.5, -1.0, 1.0] * 40


def test_freeze_verify_detects_tamper():
    desc = _descriptor()
    frozen = StrategyFreezer.freeze(desc, commit_hash="abc123")
    assert StrategyFreezer.verify(frozen) is True
    tampered = dict(frozen)
    tampered["parameters"] = {"ema": 999}
    assert StrategyFreezer.verify(tampered) is False
    assert StrategyFreezer.descriptor_matches_frozen(desc, frozen) is True
    changed = dict(desc)
    changed["parameters"] = {"ema": 51}
    assert StrategyFreezer.descriptor_matches_frozen(changed, frozen) is False


def test_vault_refuses_tampered_freeze_without_reading_data():
    with tempfile.TemporaryDirectory() as tmp:
        ledger = QuantLedgerDB(os.path.join(tmp, "ledger.db"))
        runner = Vault2026Runner(ledger_db=ledger)
        desc = _descriptor()
        frozen = StrategyFreezer.freeze(desc, commit_hash="abc123")
        frozen["parameters"] = {"ema": 999}  # tamper after freeze
        res = runner.run_vault_test(desc, frozen, _eval, lab_trades_per_year=200)
        assert res["final_label"] == "INVALID"
        assert res["reason_code"] == "FREEZE_HASH_MISMATCH"
        assert res["vault_unlocked"] is False
        assert ledger.count_vault_accesses("E1") == 0  # budget untouched


def test_vault_budget_enforced():
    with tempfile.TemporaryDirectory() as tmp:
        ledger = QuantLedgerDB(os.path.join(tmp, "ledger.db"))
        runner = Vault2026Runner(ledger_db=ledger)
        for i in range(20):  # exhaust E1 budget of 20
            ledger.append_vault_access("E1", f"hash_{i}", "c", True, "VAULT_STARTED")
        desc = _descriptor()
        frozen = StrategyFreezer.freeze(desc, commit_hash="abc123")
        res = runner.run_vault_test(desc, frozen, _eval, lab_trades_per_year=200)
        assert res["final_label"] == "INCONCLUSIVE"
        assert res["reason_code"] == "VAULT_BUDGET_EXHAUSTED"
        assert res["vault_unlocked"] is False


def test_vault_no_reuse_and_lineage_block():
    with tempfile.TemporaryDirectory() as tmp:
        ledger = QuantLedgerDB(os.path.join(tmp, "ledger.db"))
        runner = Vault2026Runner(ledger_db=ledger)
        desc = _descriptor()
        frozen = StrategyFreezer.freeze(desc, commit_hash="abc123")
        # Prior access by the same frozen hash -> reuse refused
        ledger.append_vault_access("E1", frozen["frozen_hash"], "c", True, "VAULT_STARTED")
        res = runner.run_vault_test(desc, frozen, _eval, lab_trades_per_year=200)
        assert res["reason_code"] == "EXPOSED_E1_OR_REUSE"

        # Lineage: a different candidate in the same family is blocked
        ledger.append_trial({
            "family_id": "FAM_VAULT",
            "descriptor_hash": frozen["frozen_hash"],
            "param_vector": {"ema": 50},
            "gate_config": {},
        })
        desc2 = dict(desc)
        desc2["strategy_id"] = "CAND_TEST_02"
        desc2["parameters"] = {"ema": 60}
        frozen2 = StrategyFreezer.freeze(desc2, commit_hash="abc123")
        res2 = runner.run_vault_test(desc2, frozen2, _eval, lab_trades_per_year=200)
        assert res2["reason_code"] == "VAULT_LINEAGE_BLOCKED"
        assert res2["vault_unlocked"] is False


def test_consumed_vault_never_qualifies():
    # Even the label constant: E1 is CONSUMED in quant_constants.yaml.
    with tempfile.TemporaryDirectory() as tmp:
        ledger = QuantLedgerDB(os.path.join(tmp, "ledger.db"))
        runner = Vault2026Runner(ledger_db=ledger)
        assert runner.vault_status == "CONSUMED"
