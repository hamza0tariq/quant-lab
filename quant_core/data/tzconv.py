"""Broker wall-clock -> UTC conversion (plan §34, Phase 1).

MT5 cleaned data (parquet + CSV, verified 2026-11-28 in data/ingest_report.md)
encodes broker server wall clock = America/New_York + 7h (UTC+2 winter /
UTC+3 summer, daily close 17:00 ET). This module is the single conversion
used by the loader; tools/ingest_catalog.py carries the identical logic for
catalog generation (keep in sync).

Rules (§34): ambiguous fall-back bars resolve to DISTINCT UTC instants
(first occurrence EDT, repeated wall-clock bars EST); nonexistent
spring-forward bars become NaT — a gap, never a shifted bar.
"""

import numpy as np
import pandas as pd


def broker_naive_to_utc(naive: pd.Series):
    """Broker wall clock (ET+7) -> tz-aware UTC Series (NaT = phantom bar).

    Returns (utc, n_ambiguous, n_nonexistent).
    """
    t = pd.to_datetime(naive).dt.tz_localize(None)
    ny = t - pd.Timedelta(hours=7)
    probe = ny.dt.tz_localize(
        "America/New_York", ambiguous="NaT", nonexistent="shift_forward"
    )
    amb_mask = probe.isna().to_numpy()
    n_ambiguous = int(amb_mask.sum())
    # First occurrence of an ambiguous wall time -> DST (EDT); repeated
    # occurrences -> standard time (EST), so instants stay distinct (§34).
    amb = np.ones(len(ny), dtype=bool)
    repeated = ny.duplicated(keep="first").to_numpy()
    amb[amb_mask & repeated] = False
    utc = ny.dt.tz_localize(
        "America/New_York", ambiguous=amb, nonexistent="NaT"
    ).dt.tz_convert("UTC")
    n_nonexistent = int(utc.isna().sum())
    return utc, n_ambiguous, n_nonexistent
