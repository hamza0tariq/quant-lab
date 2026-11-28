"""Ingest/catalog tests (plan §11 + §34): synthetic fixtures, fail-closed.

Fixtures are tiny broker-naive (ET+7) CSV/parquet files built in tmp_path.
The good M15 fixture spans the US spring-forward week (Mar 10, 2024) so the
UTC offset change UTC+2 -> UTC+3 is exercised end to end.
"""

import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from tools.ingest_catalog import broker_naive_to_utc, build_catalog

COLS = ["time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"]


def make_ohlc(times):
    n = len(times)
    base = 1.1000 + np.arange(n) * 0.0001
    return pd.DataFrame(
        {
            "time": times,
            "open": base,
            "high": base + 0.0005,
            "low": base - 0.0005,
            "close": base + 0.0002,
            "tick_volume": np.full(n, 1000),
            "spread": np.full(n, 2),
            "real_volume": np.zeros(n, dtype=int),
        }
    )


def write_csv(df, path):
    out = df.copy()
    out["time"] = pd.to_datetime(out["time"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    out.to_csv(path, index=False)


def catalog_for(tmp_path, files: dict, scan_name="cleaned"):
    root = tmp_path / scan_name
    root.mkdir(parents=True, exist_ok=True)
    for name, writer in files.items():
        writer(root / name)
    return build_catalog({scan_name: root})


def entry(cat, name):
    for e in cat["datasets"] + cat["rejects"]:
        if e["file_name"] == name:
            return e
    raise AssertionError(f"{name} missing from catalog (coverage broken)")


def test_good_m15_csv_across_us_spring_forward_registers(tmp_path):
    # Mon 2024-03-04 00:00 -> Fri 2024-03-15 23:45 broker naive, continuous.
    times = pd.date_range("2024-03-04 00:00", "2024-03-15 23:45", freq="15min")
    df = make_ohlc(times)
    cat = catalog_for(tmp_path, {"EURUSD_M15_2024_2024.csv": lambda p: write_csv(df, p)})
    e = entry(cat, "EURUSD_M15_2024_2024.csv")
    assert e["status"] == "registered"
    assert e["source_tz"] == "America/New_York+7h"
    assert e["rows"] == len(df)
    assert e["start"] == "2024-03-04T00:00:00"
    # Winter broker UTC+2: 2024-03-04 00:00 broker = 2024-03-03 22:00 UTC.
    assert e["utc_start"] == "2024-03-03T22:00:00Z"
    # After US spring-forward (Mar 10) broker UTC+3: 23:45 broker = 20:45 UTC.
    assert e["utc_end"] == "2024-03-15T20:45:00Z"
    assert len(e["checksum_sha256"]) == 64
    assert e["checks"]["duplicate_timestamps_source"] == 0
    assert e["checks"]["monotonic_utc"] is True


def test_duplicate_timestamps_rejected(tmp_path):
    times = pd.date_range("2024-01-02 00:00", periods=50, freq="15min")
    df = make_ohlc(times)
    df = pd.concat([df, df.iloc[[10]]], ignore_index=True)  # duplicate bar
    cat = catalog_for(tmp_path, {"EURUSD_M15_2024_2024.csv": lambda p: write_csv(df, p)})
    e = entry(cat, "EURUSD_M15_2024_2024.csv")
    assert e["status"] == "rejected"
    assert any(r.startswith("duplicate_timestamps_source") for r in e["reject_reasons"])


def test_non_monotonic_rejected(tmp_path):
    times = pd.date_range("2024-01-02 00:00", periods=50, freq="15min")
    df = make_ohlc(times).iloc[::-1].reset_index(drop=True)  # reversed
    cat = catalog_for(tmp_path, {"EURUSD_M15_2024_2024.csv": lambda p: write_csv(df, p)})
    e = entry(cat, "EURUSD_M15_2024_2024.csv")
    assert e["status"] == "rejected"
    assert "non_monotonic_timestamps_source" in e["reject_reasons"]


def test_degenerate_1970_parquet_rejected(tmp_path):
    df = make_ohlc(pd.to_datetime(["1970-01-01 00:00:00"]))

    def w(p):
        df.to_parquet(p, index=False)

    cat = catalog_for(tmp_path, {"AUDCAD_M30_2022_2026.parquet": w})
    e = entry(cat, "AUDCAD_M30_2022_2026.parquet")
    assert e["status"] == "rejected"
    assert any(r.startswith("degenerate_rows") for r in e["reject_reasons"])


def test_int64_epoch_parquet_is_broker_wall_clock(tmp_path):
    times = pd.date_range("2024-01-02 00:00", periods=200, freq="15min")
    df = make_ohlc(times)
    epoch_s = (pd.to_datetime(df["time"]) - pd.Timestamp("1970-01-01")).dt.total_seconds()
    df["time"] = epoch_s.astype("int64")

    def w(p):
        df.to_parquet(p, index=False)

    cat = catalog_for(tmp_path, {"EURUSD_M15_2024_2024.parquet": w})
    e = entry(cat, "EURUSD_M15_2024_2024.parquet")
    assert e["status"] == "registered"
    assert e["time_storage"] == "int64_epoch_seconds_broker_wall_clock"
    # Jan = winter UTC+2: broker 2024-01-02 00:00 = 2024-01-01 22:00 UTC.
    assert e["utc_start"] == "2024-01-01T22:00:00Z"


def test_misaligned_h1_rejected(tmp_path):
    times = pd.date_range("2024-01-02 00:30", periods=50, freq="1h")  # :30 grid
    df = make_ohlc(times)
    cat = catalog_for(tmp_path, {"EURUSD_H1_2024_2024.csv": lambda p: write_csv(df, p)})
    e = entry(cat, "EURUSD_H1_2024_2024.csv")
    assert e["status"] == "rejected"
    assert "bar_alignment_mismatch" in e["reject_reasons"]


def test_unparseable_filename_rejected(tmp_path):
    df = make_ohlc(pd.date_range("2024-01-02", periods=10, freq="15min"))
    cat = catalog_for(tmp_path, {"random_notes.csv": lambda p: write_csv(df, p)})
    e = entry(cat, "random_notes.csv")
    assert e["status"] == "rejected"


def test_filename_range_lie_is_flagged_not_trusted(tmp_path):
    times = pd.date_range("2021-06-01 00:00", periods=100, freq="15min")
    df = make_ohlc(times)
    cat = catalog_for(tmp_path, {"EURUSD_M15_2022_2026.csv": lambda p: write_csv(df, p)})
    e = entry(cat, "EURUSD_M15_2022_2026.csv")
    assert e["status"] == "registered"
    assert e["start"].startswith("2021-06-01")  # measured, not filename
    assert "filename_range_note" in e


def test_binance_utc_parquet_registers_and_naive_rejected(tmp_path):
    times = pd.date_range("2024-01-02 00:00", periods=100, freq="15min", tz="UTC")
    df = make_ohlc(times.tz_localize(None))
    df = df.drop(columns=["time"]).rename(columns={"tick_volume": "volume"})
    df["open_time"] = times
    df["close_time"] = times + pd.Timedelta(minutes=14, seconds=59)

    def w_good(p):
        df.to_parquet(p, index=False)

    naive_df = df.copy()
    naive_df["open_time"] = times.tz_localize(None)
    naive_df["close_time"] = naive_df["open_time"] + pd.Timedelta(minutes=14)

    def w_bad(p):
        naive_df.to_parquet(p, index=False)

    cat = catalog_for(
        tmp_path,
        {"XAUUSDT_15m.parquet": w_good, "PAXGUSDT_15m.parquet": w_bad},
        scan_name="binance_futures",
    )
    good = entry(cat, "XAUUSDT_15m.parquet")
    assert good["status"] == "registered"
    assert good["source_tz"] == "UTC"
    assert good["utc_start"] == "2024-01-02T00:00:00Z"
    bad = entry(cat, "PAXGUSDT_15m.parquet")
    assert bad["status"] == "rejected"  # naive binance timestamps fail closed


def test_coverage_every_file_registered_or_rejected(tmp_path):
    good = make_ohlc(pd.date_range("2024-01-02", periods=50, freq="15min"))
    dup = pd.concat([good, good.iloc[[0]]], ignore_index=True)
    cat = catalog_for(
        tmp_path,
        {
            "EURUSD_M15_2024_2024.csv": lambda p: write_csv(good, p),
            "GBPUSD_M15_2024_2024.csv": lambda p: write_csv(dup, p),
            "junk.csv": lambda p: write_csv(good, p),
        },
    )
    assert cat["summary"] == {"registered": 1, "rejected": 2, "total_files": 3}


def test_broker_conversion_fall_back_and_spring_rules():
    # Fall-back Sunday broker 08:00 (ambiguous ET 01:00) -> first (EDT) = 05:00 UTC.
    utc, n_amb, n_non = broker_naive_to_utc(pd.Series(pd.to_datetime(["2024-11-03 08:00:00"])))
    assert utc.iloc[0] == pd.Timestamp("2024-11-03 05:00:00", tz="UTC")
    assert n_amb == 1 and n_non == 0
    # Spring-forward nonexistent broker 09:00 (ET 02:00) -> NaT gap, never shifted.
    utc2, n_amb2, n_non2 = broker_naive_to_utc(pd.Series(pd.to_datetime(["2024-03-10 09:00:00"])))
    assert pd.isna(utc2.iloc[0])
    assert n_non2 == 1
