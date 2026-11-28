#!/usr/bin/env python3
"""
Candle-data ingest + catalog builder (plan §11 + §34, fail-closed).

Scans candle payload directories (which live OUTSIDE Git, in Google Drive /
local unzipped copies), measures every file from its DATA (never from its
filename — audit P16), declares a source timezone per dataset family,
converts timestamps to UTC for the registered view (source files are never
rewritten), runs sanity checks, and writes:

  - data/catalog.json      (datasets[] registered + rejects[] with reasons)
  - data/ingest_report.md  (human-readable run report)

Fail-closed rules (§34): a file is REJECTED (listed in rejects[], never in
datasets[]) if any of these hold:
  - filename does not parse to symbol/timeframe
  - source timezone family is undeclared/unknown
  - required OHLC columns missing (OHLCV datasets)
  - fewer than 2 rows, or timestamps at/near the 1970 epoch (corrupt)
  - duplicate or non-monotonic timestamps (source view)
  - timestamps become NaT / duplicate / non-monotonic after UTC conversion
  - bar alignment does not match the declared timeframe grid
  - a data hole longer than MAX_GAP_DAYS (weekends/holidays are ~2-4 days)

Timezone determination (evidence-based, 2026-11-28; see data/README.md):
  - MT5 cleaned CSV + parquet (int64 epoch-seconds AND timestamp[ms/ns]
    storage): broker server wall clock, UTC+2 winter / UTC+3 summer
    (America/New_York + 7h, daily close 17:00 ET). Parquet int64 values are
    broker wall clock encoded as epoch seconds, NOT true UTC.
  - Binance futures parquet: true UTC (timestamp[ms, tz=UTC] columns).

Usage:
  python tools/ingest_catalog.py \
      --scan cleaned=/path/to/data/cleaned \
      --scan binance_futures=/path/to/data/binance_futures \
      --catalog data/catalog.json --report data/ingest_report.md
"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

CONVERSION_VERSION = "et-plus-7-v1"
BROKER_SOURCE_TZ = "America/New_York+7h"
BROKER_TZ_NOTE = (
    "MT5 broker server time: UTC+2 winter / UTC+3 summer "
    "(America/New_York wall clock + 7h, daily close 17:00 ET). "
    "Verified from data 2026-11-28 (CSV volume peak + parquet twin match, "
    "D1 bars at 00:00 broker, weekend gaps Fri 23:xx -> Mon 00:00 broker)."
)
BINANCE_SOURCE_TZ = "UTC"
MAX_GAP_DAYS = 14

TF_MINUTES = {
    "M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H2": 120, "H4": 240, "D1": 1440,
    "1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440,
}
CRYPTO_SYMBOLS = {"BTCUSD", "ETHUSD", "BTCUSDT", "ETHUSDT"}

CLEANED_RE = re.compile(
    r"^(?P<symbol>[A-Z0-9]+)_(?P<tf>M5|M15|M30|H1|H4|D1)_(?P<y1>\d{4})_(?P<y2>\d{4})\.(?P<ext>parquet|csv)$"
)
BINANCE_OHLCV_RE = re.compile(
    r"^(?P<symbol>[A-Z0-9]+)_(?P<tf>1m|3m|5m|15m|30m|1h|4h|1d)\.parquet$"
)
BINANCE_AUX_RE = re.compile(
    r"^(?P<symbol>[A-Z0-9]+)_(?P<tf>FUNDING|OI_5m|TAKER_RATIO_5m|TOP_LS_5m)\.parquet$"
)

# scan-dir name -> (family, source label, drive prefix)
FAMILIES = {
    "cleaned": ("mt5_broker", "MT5", "Quant Lab/data/cleaned"),
    "binance_futures": ("binance_utc", "Binance", "Quant Lab/data/binance_futures"),
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def broker_naive_to_utc(naive: pd.Series):
    """Broker wall clock (ET+7) -> UTC.

    Ambiguous fall-back bars (broker 08:00-08:59 on US fall-back Sundays,
    present only in 24/7 crypto files) resolve to the FIRST (EDT) occurrence
    per §34 ("fall-back duplicates must resolve to distinct UTC instants").
    Nonexistent spring-forward bars become NaT in the UTC view — a gap, never
    a shifted bar (§34) — and are counted; ingest rejects only if they are
    numerous (systematic misalignment) or hit the endpoints.
    Returns (utc, n_ambiguous, n_nonexistent).
    Note: quant_core.data.loader currently uses ambiguous="NaT" + bfill/ffill
    and nonexistent="shift_forward", which duplicates UTC timestamps for
    those bars — flagged in the report (loader tz fix out of F-3 scope).
    """
    t = pd.to_datetime(naive).dt.tz_localize(None)
    ny = t - pd.Timedelta(hours=7)
    probe = ny.dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="shift_forward")
    amb_mask = probe.isna().to_numpy()
    n_ambiguous = int(amb_mask.sum())
    # First occurrence -> EDT, repeated wall-clock bars -> EST (distinct
    # UTC instants, §34). Mirrors quant_core/data/tzconv.py — keep in sync.
    amb = np.ones(len(ny), dtype=bool)
    amb[amb_mask & ny.duplicated(keep="first").to_numpy()] = False
    utc = ny.dt.tz_localize(
        "America/New_York", ambiguous=amb, nonexistent="NaT"
    ).dt.tz_convert("UTC")
    n_nonexistent = int(utc.isna().sum())
    return utc, n_ambiguous, n_nonexistent


def iso_z(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_cleaned_times(path: Path):
    """Return (naive DatetimeIndex/Series, columns, time_storage, tick_volume|None)."""
    if path.suffix.lower() == ".csv":
        header = pd.read_csv(path, nrows=0)
        cols = list(header.columns)
        df = pd.read_csv(path, usecols=["time"] + (["tick_volume"] if "tick_volume" in cols else []))
        naive = pd.to_datetime(df["time"])
        vol = df["tick_volume"] if "tick_volume" in df.columns else None
        return naive, cols, "csv_string", vol
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    cols = list(pf.schema_arrow.names)
    want = ["time"] + (["tick_volume"] if "tick_volume" in cols else [])
    df = pd.read_parquet(path, columns=want)
    t = df["time"]
    if np.issubdtype(t.dtype, np.integer):
        naive = pd.to_datetime(t, unit="s")
        storage = "int64_epoch_seconds_broker_wall_clock"
    else:
        s = pd.to_datetime(t)
        if getattr(s.dt, "tz", None) is not None:
            # Mislabeled-UTC storage: values are broker wall clock (twin-match
            # evidence); keep wall-clock components, drop the wrong label.
            naive = s.dt.tz_localize(None)
            storage = "timestamp_tz_utc_labeled_broker_wall_clock"
        else:
            naive = s
            storage = f"timestamp_{str(t.dtype)}_naive_broker_wall_clock"
    vol = df["tick_volume"] if "tick_volume" in df.columns else None
    return naive, cols, storage, vol


def read_binance_times(path: Path, kind: str):
    """Return (utc-aware Series, columns, time_storage). Binance is true UTC."""
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    cols = list(pf.schema_arrow.names)
    df = pd.read_parquet(path)
    if kind == "ohlcv":
        col = "open_time"
    elif "fundingTime" in cols:
        col = "fundingTime"
    elif "timestamp" in cols:
        col = "timestamp"
    else:
        raise ValueError(f"no recognized time column in {cols}")
    if col in df.columns:
        s = pd.to_datetime(df[col])
    elif df.index.name == col:
        s = pd.Series(pd.to_datetime(df.index))
    else:
        raise ValueError(f"time column {col} not found as column or index")
    if getattr(s.dt, "tz", None) is None:
        raise ValueError("binance timestamps are naive; expected tz=UTC (fail-closed)")
    return s.dt.tz_convert("UTC"), cols, f"timestamp_ms_tz_utc:{col}"


def gap_stats(times: pd.Series, tf_minutes: int, symbol: str, family: str) -> dict:
    s = pd.to_datetime(times).sort_values().reset_index(drop=True)
    diffs_h = s.diff().dt.total_seconds() / 3600.0
    expected_h = tf_minutes / 60.0
    big = diffs_h[diffs_h > 1.5 * expected_h]
    stats = {
        "gap_count_gt_1p5x_tf": int(len(big)),
        "max_gap_hours": float(big.max()) if len(big) else 0.0,
        "median_big_gap_hours": float(big.median()) if len(big) else 0.0,
    }
    # Weekend-pattern share: of gaps > 5h, fraction starting on a Friday
    # (broker-naive weekday for MT5; UTC weekday for Binance).
    over5 = diffs_h[diffs_h > 5]
    if len(over5):
        starts = s.iloc[[max(0, i - 1) for i in over5.index]]
        stats["gaps_gt_5h"] = int(len(over5))
        stats["gap_start_friday_share"] = round(float((starts.dt.day_of_week == 4).mean()), 4)
    else:
        stats["gaps_gt_5h"] = 0
        stats["gap_start_friday_share"] = None
    stats["weekend_pattern_expected"] = not (
        symbol in CRYPTO_SYMBOLS or family == "binance_utc"
    )
    return stats


def volume_peak(naive: pd.Series, vol) -> dict:
    """Mean tick_volume peak HH:MM in Jan vs Jul (broker-tz evidence stat)."""
    out = {}
    if vol is None:
        return out
    df = pd.DataFrame({"t": pd.to_datetime(naive), "v": np.asarray(vol, dtype=float)})
    for label, month in (("jan", 1), ("jul", 7)):
        sub = df[df["t"].dt.month == month]
        if len(sub) < 100:
            continue
        by = sub.groupby([sub["t"].dt.hour, sub["t"].dt.minute])["v"].mean()
        h, m = by.idxmax()
        out[f"peak_{label}"] = f"{int(h):02d}:{int(m):02d}"
    return out


def alignment_ok(times: pd.Series, tf: str, tf_minutes: int) -> tuple:
    s = pd.to_datetime(times)
    if tf in ("D1", "1d"):
        ok = bool(((s.dt.hour == 0) & (s.dt.minute == 0) & (s.dt.second == 0)).all())
        return ok, "D1 bars at 00:00 in source_tz"
    total_min = s.dt.hour * 60 + s.dt.minute
    ok = bool(((total_min % tf_minutes) == 0).all() and (s.dt.second == 0).all())
    if tf_minutes < 60:
        mins = sorted(set((np.arange(0, 60, tf_minutes)).tolist()))
        desc = f"{tf} bars start at minutes {mins} in source_tz"
    elif tf in ("H4", "4h"):
        desc = "H4 bars at 00/04/08/12/16/20 in source_tz"
    else:
        desc = f"{tf} bars on the hour in source_tz"
    return ok, desc


def inspect_file(path: Path, scan_name: str, rel: str) -> dict:
    """Inspect one file. Returns a catalog entry dict with status registered/rejected."""
    family, source_label, drive_prefix = FAMILIES[scan_name]
    entry = {
        "catalog_id": path.stem,
        "file_name": rel,
        "drive_path": f"{drive_prefix}/{rel}",
        "format": path.suffix.lower().lstrip("."),
        "source": source_label,
    }
    reasons = []

    # --- filename parse -------------------------------------------------
    symbol = tf = None
    kind = "ohlcv"
    fname_years = None
    if scan_name == "cleaned":
        m = CLEANED_RE.match(path.name)
        if m:
            symbol, tf = m.group("symbol"), m.group("tf")
            fname_years = (int(m.group("y1")), int(m.group("y2")))
    else:
        m = BINANCE_OHLCV_RE.match(path.name)
        if m:
            symbol, tf = m.group("symbol"), m.group("tf")
        else:
            m = BINANCE_AUX_RE.match(path.name)
            if m:
                symbol, tf, kind = m.group("symbol"), m.group("tf"), "auxiliary"
    if symbol is None:
        entry.update({"status": "rejected", "reject_reasons": ["unparseable_filename_or_not_candle_dataset"]})
        try:
            entry["checksum_sha256"] = sha256_file(path)
            entry["bytes"] = path.stat().st_size
        except Exception:
            pass
        return entry

    entry.update({"symbol": symbol, "timeframe": tf, "dataset_kind": kind,
                  "timestamp_kind": "bar_open_time"})
    if family == "mt5_broker":
        entry["source_tz"] = BROKER_SOURCE_TZ
        entry["source_tz_note"] = BROKER_TZ_NOTE
        entry["conversion"] = (
            f"utc = (broker_naive - 7h) localized America/New_York -> UTC; "
            f"ambiguous fall-back bars -> first (EDT) occurrence; "
            f"nonexistent spring bars -> gap (NaT in UTC view, never shifted) "
            f"[{CONVERSION_VERSION}]"
        )
    else:
        entry["source_tz"] = BINANCE_SOURCE_TZ
        entry["source_tz_note"] = "Binance USD-M futures timestamps are true UTC (tz=UTC in file)."
        entry["conversion"] = "identity (already UTC)"

    try:
        entry["checksum_sha256"] = sha256_file(path)
        entry["bytes"] = path.stat().st_size
    except Exception as e:
        reasons.append(f"unreadable_file:{e}")
        entry.update({"status": "rejected", "reject_reasons": reasons})
        return entry

    # --- read times ------------------------------------------------------
    try:
        if family == "mt5_broker":
            naive, cols, storage, vol = read_cleaned_times(path)
            entry["time_storage"] = storage
            entry["columns"] = cols
            times_src = pd.to_datetime(naive)
            utc, n_ambiguous, n_nonexistent = broker_naive_to_utc(times_src)
        else:
            utc, cols, storage = read_binance_times(path, kind)
            entry["time_storage"] = storage
            entry["columns"] = cols
            times_src = utc.dt.tz_localize(None)  # UTC wall clock == source view
            vol = None
            n_ambiguous, n_nonexistent = 0, 0
    except Exception as e:
        reasons.append(f"time_read_failed:{type(e).__name__}:{e}")
        entry.update({"status": "rejected", "reject_reasons": reasons})
        return entry

    rows = int(len(times_src))
    entry["rows"] = rows
    if rows < 2:
        reasons.append(f"degenerate_rows:{rows}")
    if rows and times_src.min().year < 1990:
        reasons.append(f"corrupt_epoch_timestamps:min={times_src.min()}")
    if kind == "ohlcv":
        missing = [c for c in ("open", "high", "low", "close") if c not in cols]
        if missing:
            reasons.append(f"missing_ohlc_columns:{missing}")

    dup_src = int(times_src.duplicated().sum())
    mono_src = bool(times_src.is_monotonic_increasing)
    nat_utc = int(utc.isna().sum())
    utc_clean = utc.dropna()
    dup_utc = int(utc_clean.duplicated().sum())
    mono_utc = bool(utc_clean.is_monotonic_increasing)
    if dup_src:
        reasons.append(f"duplicate_timestamps_source:{dup_src}")
    if not mono_src:
        reasons.append("non_monotonic_timestamps_source")
    # Nonexistent spring bars become gaps in the UTC view (§34). A handful in
    # 24/7 crypto files is a feed artifact; many = systematic misalignment.
    if nat_utc > max(48, int(0.001 * rows)):
        reasons.append(f"utc_nonexistent_bars_excessive:{nat_utc}")
    if rows and (pd.isna(utc.iloc[0]) or pd.isna(utc.iloc[-1])):
        reasons.append("utc_endpoint_nat")
    if dup_utc:
        reasons.append(f"duplicate_timestamps_utc:{dup_utc}")
    if not mono_utc:
        reasons.append("non_monotonic_timestamps_utc")

    tf_minutes = TF_MINUTES.get(tf)
    align_desc = ""
    if tf_minutes:
        ok, align_desc = alignment_ok(times_src, tf, tf_minutes)
        if not ok:
            reasons.append("bar_alignment_mismatch")
        gaps = gap_stats(times_src, tf_minutes, symbol, family)
        if gaps["max_gap_hours"] > MAX_GAP_DAYS * 24:
            reasons.append(f"data_hole_gt_{MAX_GAP_DAYS}d:max_gap_hours={gaps['max_gap_hours']:.1f}")
    else:
        gaps = {}
        align_desc = f"{tf} auxiliary series (no bar-grid alignment)"
    entry["bar_alignment"] = align_desc

    checks = {
        "duplicate_timestamps_source": dup_src,
        "monotonic_source": mono_src,
        "utc_ambiguous_resolved_first": n_ambiguous,
        "utc_nonexistent_gap_bars": n_nonexistent,
        "duplicate_timestamps_utc": dup_utc,
        "monotonic_utc": mono_utc,
        **gaps,
    }
    if tf == "M15" and family == "mt5_broker":
        checks.update(volume_peak(times_src, vol))
    entry["checks"] = checks

    if rows:
        entry["start"] = times_src.min().strftime("%Y-%m-%dT%H:%M:%S")
        entry["end"] = times_src.max().strftime("%Y-%m-%dT%H:%M:%S")
        if len(utc_clean):
            entry["utc_start"] = iso_z(utc_clean.min())
            entry["utc_end"] = iso_z(utc_clean.max())
        if fname_years and (times_src.min().year != fname_years[0] or times_src.max().year != fname_years[1]):
            entry["filename_range_note"] = (
                f"P16: filename claims {fname_years[0]}-{fname_years[1]}, "
                f"actual {times_src.min().date()}..{times_src.max().date()}"
            )

    if reasons:
        entry.update({"status": "rejected", "reject_reasons": reasons})
    else:
        entry["status"] = "registered"
    return entry


def build_catalog(scans: dict) -> dict:
    """scans: {scan_name: Path}. Returns catalog dict (datasets + rejects)."""
    datasets, rejects = [], []
    for scan_name, root in scans.items():
        if scan_name not in FAMILIES:
            raise ValueError(f"unknown scan family {scan_name!r}; known: {sorted(FAMILIES)}")
        files = sorted(p for p in Path(root).rglob("*") if p.is_file())
        for p in files:
            rel = str(p.relative_to(root))
            e = inspect_file(p, scan_name, rel)
            (datasets if e["status"] == "registered" else rejects).append(e)

    # duplicate-content annotation (same sha256 under different names)
    by_sha = {}
    for e in datasets:
        by_sha.setdefault(e["checksum_sha256"], []).append(e)
    for sha, group in by_sha.items():
        if len(group) > 1:
            names = [g["file_name"] for g in group]
            for g in group:
                g["duplicate_content_of"] = [n for n in names if n != g["file_name"]]

    datasets.sort(key=lambda e: (e["source"], e.get("symbol", ""), e.get("timeframe", ""), e["file_name"]))
    rejects.sort(key=lambda e: e["file_name"])
    return {
        "version": 1,
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "note": (
            "One entry per dataset. Adding a pair/timeframe = add file + entry, no code change. "
            "See IMPLEMENTATION_PLAN.md §11 and §34. Candle payloads live in Google Drive, NOT in Git. "
            "Populated by tools/ingest_catalog.py from measured facts (rows, start, end, sha256); "
            "filename date ranges are never trusted (P16). Rejected files are listed under rejects[] "
            "with reasons (fail-closed, §34). See data/README.md and data/ingest_report.md."
        ),
        "conversion_version": CONVERSION_VERSION,
        "summary": {
            "registered": len(datasets),
            "rejected": len(rejects),
            "total_files": len(datasets) + len(rejects),
        },
        "datasets": datasets,
        "rejects": rejects,
    }


def write_report(catalog: dict, path: Path, scans: dict) -> None:
    ds, rj = catalog["datasets"], catalog["rejects"]
    lines = []
    lines.append("# Candle ingest report — catalog build (§11 + §34)")
    lines.append("")
    lines.append(f"Generated: {catalog['generated']} by `tools/ingest_catalog.py` "
                 f"(conversion `{CONVERSION_VERSION}`). Source files were not modified.")
    lines.append("")
    lines.append("## Coverage")
    lines.append("")
    lines.append(f"- Files scanned: **{catalog['summary']['total_files']}** "
                 f"(registered {catalog['summary']['registered']}, rejected {catalog['summary']['rejected']})")
    for name, root in scans.items():
        n = sum(1 for e in ds + rj if e["drive_path"].startswith(FAMILIES[name][2]))
        lines.append(f"- `{name}` (Drive `{FAMILIES[name][2]}/`): {n} files")
    by_src = Counter(e["source"] for e in ds)
    lines.append(f"- Registered by source: {dict(by_src)}")
    lines.append("")
    lines.append("## Timezone determination (evidence-based)")
    lines.append("")
    lines.append("- **MT5 cleaned (CSV + parquet, all storage forms): broker server wall clock** "
                 f"`{BROKER_SOURCE_TZ}` — UTC+2 winter / UTC+3 summer following **US** DST, daily close 17:00 ET. "
                 "Parquet int64 epoch-seconds encode broker wall clock as if UTC; they are NOT true UTC. "
                 "Evidence: (1) parquet↔CSV twins match at 0h offset with identical closes "
                 "(±2h/±3h offsets match ~0 bars); (2) all 27 D1 parquet files open at 00:00 broker "
                 "(true UTC would be 21:00/22:00 UTC); (3) M15 tick-volume peak at 16:30–17:00 broker "
                 "in both January and July (09:30 ET open + 7h; true UTC would shift 14:30→13:30 by season); "
                 "(4) weekend gaps run Fri 23:xx → Mon 00:00 broker; (5) US-vs-EU DST discriminator: "
                 "EURUSD Friday last bar is 23:45 broker and Monday first bar 00:00 broker in ALL weeks "
                 "including US/EU mismatch weeks, with zero Saturday/Sunday bars (an EU-schedule broker "
                 "would close 22:45 Fri / open Sun 23:00 in mismatch weeks). Files whose parquet `datetime` "
                 "index is labeled UTC carry the same broker wall-clock values (label ignored at ingest).")
    lines.append("- **DST transition bars (24/7 crypto files only):** BTCUSD/ETHUSD contain bars at broker "
                 "08:00–08:59 on US fall-back Sundays (ambiguous ET 01:00–01:59) and a few bars inside "
                 "the nonexistent spring-forward hour. Catalog conversion resolves ambiguous bars to "
                 "the first (EDT) occurrence and turns nonexistent bars into gaps in the UTC view "
                 "(never shifted, §34); counts are in each entry's `checks.utc_ambiguous_resolved_first` "
                 "/ `checks.utc_nonexistent_gap_bars`. **Warning:** `quant_core.data.loader` still "
                 "converts with `ambiguous=\"NaT\"` + bfill/ffill and `nonexistent=\"shift_forward\"`, "
                 "which duplicates UTC timestamps for those bars — loader tz fix is out of scope for "
                 "this workstream (F-3 paths only) and is flagged for the coordinator.")
    lines.append("- **Binance futures: true UTC** (`timestamp[ms, tz=UTC]`, D1 at 00:00 UTC, 24/7 trading).")
    lines.append("- Catalog `start`/`end` are source-tz wall clock; `utc_start`/`utc_end` are the "
                 "UTC-normalized registered view. Strategies/engine only ever see UTC (§31).")
    lines.append("")
    lines.append("## Rejects (fail-closed)")
    lines.append("")
    if rj:
        lines.append("| file | reasons |")
        lines.append("|---|---|")
        for e in rj:
            lines.append(f"| `{e['file_name']}` | {'; '.join(e.get('reject_reasons', []))} |")
    else:
        lines.append("None.")
    lines.append("")
    lines.append("## Duplicate-content files (byte-identical, all registered)")
    lines.append("")
    dup_groups = {}
    for e in ds:
        if "duplicate_content_of" in e:
            dup_groups.setdefault(e["checksum_sha256"][:12], set()).add(e["file_name"])
    if dup_groups:
        for sha, names in sorted(dup_groups.items()):
            lines.append(f"- sha256 `{sha}…`: {', '.join(sorted(names))}")
    else:
        lines.append("None.")
    lines.append("")
    lines.append("## Filename range mismatches (P16 — measured facts win)")
    lines.append("")
    mm = [e for e in ds if "filename_range_note" in e]
    lines.append(f"{len(mm)} registered files whose filename years disagree with actual data range. "
                 "Catalog start/end are always measured from data.")
    for e in mm[:30]:
        lines.append(f"- `{e['file_name']}`: {e['filename_range_note']}")
    if len(mm) > 30:
        lines.append(f"- … and {len(mm) - 30} more (see catalog.json `filename_range_note`).")
    lines.append("")
    lines.append("## Gap warnings (registered files)")
    lines.append("")
    warned = [e for e in ds if e.get("checks", {}).get("max_gap_hours", 0) > 96]
    if warned:
        for e in warned:
            c = e["checks"]
            lines.append(f"- `{e['file_name']}`: max gap {c['max_gap_hours']:.1f}h, "
                         f"{c['gaps_gt_5h']} gaps >5h, Friday-start share {c['gap_start_friday_share']}")
    else:
        lines.append("No registered file has a gap over 96h (4 days).")
    lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build candle catalog (fail-closed, §34).")
    ap.add_argument("--scan", action="append", required=True,
                    help="NAME=PATH, NAME in {cleaned, binance_futures}; repeatable")
    ap.add_argument("--catalog", default="data/catalog.json")
    ap.add_argument("--report", default="data/ingest_report.md")
    args = ap.parse_args(argv)

    scans = {}
    for spec in args.scan:
        name, _, p = spec.partition("=")
        scans[name.strip()] = Path(p.strip()).expanduser()
    catalog = build_catalog(scans)
    cat_path = Path(args.catalog)
    cat_path.parent.mkdir(parents=True, exist_ok=True)
    cat_path.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rep_path = Path(args.report)
    rep_path.parent.mkdir(parents=True, exist_ok=True)
    write_report(catalog, rep_path, scans)
    s = catalog["summary"]
    print(f"catalog: {s['registered']} registered, {s['rejected']} rejected, "
          f"{s['total_files']} total -> {cat_path} ; report -> {rep_path}")
    for e in catalog["rejects"]:
        print(f"  REJECT {e['file_name']}: {'; '.join(e.get('reject_reasons', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
