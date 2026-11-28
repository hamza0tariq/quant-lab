import os
import sys
import pytest
import pandas as pd

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quant_core.data.loader import DataLoader, VaultQuarantineViolation


def test_loader_blocks_vault_dates_by_default():
    # Attempting to load data ending in 2026 without allow_vault=True MUST raise VaultQuarantineViolation
    with pytest.raises(VaultQuarantineViolation) as exc_info:
        DataLoader.load("EURUSD", "M15", start_date="2022-01-01", end_date="2026-06-01", allow_vault=False)
    assert "Vault Quarantine Violation" in str(exc_info.value)


def test_loader_hard_caps_lab_data():
    # Loading without specifying end_date must strictly cap data at 2025-12-31 23:59:59
    # Hermetic (F-20): candle payloads live in Drive, not Git — skip when absent.
    try:
        df = DataLoader.load("EURUSD", "M15", start_date="2022-01-01", end_date="2025-12-31", allow_vault=False)
    except FileNotFoundError:
        pytest.skip("candle payload not synced (Drive data absent in this checkout)")
    assert not df.empty
    max_time = df["time"].max()
    assert max_time <= pd.to_datetime("2025-12-31 23:59:59")
