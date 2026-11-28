"""Loader timezone regression tests (§34, Phase 1 integration).

Broker wall clock (ET+7) -> UTC: ambiguous fall-back bars must resolve to
distinct UTC instants (first/EDT), nonexistent spring-forward bars must be
dropped as gaps — never duplicated or shifted. Also guards the pandas-3
StringDtype crash (np.issubdtype on string dtype).
"""

import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import quant_core.data.loader as loader_mod
from quant_core.data.loader import DataLoader


def _write_csv(path, times):
    rows = []
    px = 100.0
    for t in times:
        rows.append(
            {
                "time": t,
                "open": px,
                "high": px + 1,
                "low": px - 1,
                "close": px,
                "tick_volume": 10,
                "spread": 5,
                "real_volume": 0,
            }
        )
        px += 0.1
    pd.DataFrame(rows).to_csv(path, index=False)


def test_loader_dst_no_duplicates(tmp_path, monkeypatch):
    data_dir = tmp_path / "cleaned"
    data_dir.mkdir()
    # Broker wall-clock H1 bars spanning US spring-forward 2024-03-10
    # (02:00-02:59 ET nonexistent -> broker 09:00-09:59 phantom) and
    # fall-back 2024-11-03 (01:00-01:59 ET ambiguous -> broker 08:00-08:59 x2).
    times = list(pd.date_range("2024-03-09 00:00", "2024-03-12 00:00", freq="1h"))
    times += list(pd.date_range("2024-11-02 00:00", "2024-11-05 00:00", freq="1h"))
    # duplicate the ambiguous broker hour as a 24/7 feed would print it
    times.append(pd.Timestamp("2024-11-03 08:00"))
    times = sorted(times)
    _write_csv(data_dir / "BTCUSD_H1_2022_2026.csv", times)

    monkeypatch.setattr(loader_mod, "DATA_DIR", str(data_dir))
    monkeypatch.setenv("QUANT_LAB_CATALOG", str(tmp_path / "no_catalog.json"))
    df = DataLoader.load(
        "BTCUSD", "H1", start_date="2024-03-01", end_date="2024-12-31",
        allow_vault=False,
    )
    assert not df.empty
    assert df["time"].is_monotonic_increasing
    assert int(df["time"].duplicated().sum()) == 0
    # phantom spring-forward bars dropped, not shifted into existence
    assert len(df) < len(times)


def test_loader_csv_string_dtype_no_crash(tmp_path, monkeypatch):
    data_dir = tmp_path / "cleaned"
    data_dir.mkdir()
    times = list(pd.date_range("2024-01-02 00:00", periods=48, freq="1h"))
    _write_csv(data_dir / "EURUSD_H1_2022_2026.csv", times)
    monkeypatch.setattr(loader_mod, "DATA_DIR", str(data_dir))
    monkeypatch.setenv("QUANT_LAB_CATALOG", str(tmp_path / "no_catalog.json"))
    df = DataLoader.load(
        "EURUSD", "H1", start_date="2024-01-01", end_date="2024-12-31",
        allow_vault=False,
    )
    assert len(df) == 48
