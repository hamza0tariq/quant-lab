import os
import sys
import pytest
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quant_core.validation.universal_pipeline import UniversalValidationPipeline


def test_pipeline_initialization():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_ledger.db")
        pipeline = UniversalValidationPipeline(ledger_db_path=db_path)
        assert pipeline is not None
        assert pipeline.ledger.get_total_trials() == 0


def test_pipeline_rejects_malformed_descriptor():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test_ledger.db")
        pipeline = UniversalValidationPipeline(ledger_db_path=db_path)
        bad_desc = {"strategy_id": "BAD_STRAT"}
        with pytest.raises(ValueError):
            pipeline.validate_strategy(bad_desc)
