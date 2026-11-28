"""
quant_core.data.loader
High-performance market data loader for cleaned Parquet and CSV files.
Strictly respects 2022-2025 Lab vs 2026 Vault data quarantine.
Includes precise US Cash Session and European trading window markers.
"""

import json
import os
from pathlib import Path
from typing import Optional, Dict
import pandas as pd
import numpy as np


def _repo_root() -> Path:
    """Repository root: QUANT_LAB_ROOT env, else relative to this file (F-3)."""
    env = os.environ.get("QUANT_LAB_ROOT")
    if env:
        return Path(env).expanduser()
    return Path(__file__).resolve().parent.parent.parent


def _resolve_data_dir() -> str:
    """Candle data dir: QUANT_LAB_DATA_DIR env, else <root>/data/cleaned.

    Candle payloads live outside Git (Drive / local sync); on a fresh clone
    data/cleaned/ is empty scaffolding, so workers point QUANT_LAB_DATA_DIR
    (or QUANT_LAB_DRIVE_ROOT, see catalog resolution) at the synced payloads.
    """
    env = os.environ.get("QUANT_LAB_DATA_DIR")
    if env:
        return str(Path(env).expanduser())
    cleaned = _repo_root() / "data" / "cleaned"
    if cleaned.exists():
        return str(cleaned)
    return str(_repo_root() / "data")


DATA_DIR = _resolve_data_dir()

_CATALOG_CACHE: Optional[list] = None


def _catalog_entries() -> list:
    """Registered datasets from data/catalog.json (plan \u00a711), [] if absent."""
    global _CATALOG_CACHE
    if _CATALOG_CACHE is not None:
        return _CATALOG_CACHE
    cat_path = Path(os.environ.get("QUANT_LAB_CATALOG", _repo_root() / "data" / "catalog.json"))
    entries = []
    try:
        if cat_path.exists():
            entries = json.loads(cat_path.read_text(encoding="utf-8")).get("datasets", [])
    except Exception:
        entries = []
    _CATALOG_CACHE = entries
    return entries


def _catalog_file_path(symbol: str, timeframe: str) -> Optional[str]:
    """Resolve symbol/timeframe via the catalog's drive_path, if on disk.

    Parquet entries win over CSV twins (matches the loader's historical
    candidate order).
    """
    drive_root = os.environ.get("QUANT_LAB_DRIVE_ROOT")
    entries = sorted(
        _catalog_entries(), key=lambda e: 0 if e.get("format") == "parquet" else 1
    )
    for entry in entries:
        if entry.get("symbol") != symbol or entry.get("timeframe") != timeframe:
            continue
        drive_path = entry.get("drive_path", "")
        candidates = [os.path.join(DATA_DIR, os.path.basename(drive_path))]
        if drive_root and drive_path:
            rel = drive_path[len("Quant Lab/"):] if drive_path.startswith("Quant Lab/") else drive_path
            candidates.insert(0, os.path.join(drive_root, rel))
        for cand in candidates:
            if os.path.exists(cand):
                return cand
    return None

SPREAD_LOOKUP: Dict[str, float] = {
    "XAUUSD": 0.25,
    "XAGUSD": 0.020,
    "EURUSD": 0.00012,
    "GBPUSD": 0.00015,
    "GBPJPY": 0.020,
    "USDJPY": 0.015,
    "EURJPY": 0.018,
    "USDCAD": 0.00018,
    "AUDUSD": 0.00014,
    "AUDCAD": 0.00020,
    "AUDJPY": 0.022,
    "NZDUSD": 0.00015,
    "EURAUD": 0.00018,
    "NAS100": 1.20,
    "US30": 2.50,
    "SPX500": 0.40,
    "GER40": 1.50,
    "BTCUSD": 12.0,
    "ETHUSD": 1.50,
}

COMMISSION_RATE: float = 0.0004  # 0.04% round-turn commission


class VaultQuarantineViolation(PermissionError):
    """Raised when an unauthorized query attempts to access Quarantined Vault data beyond lab_end."""
    pass


class DataLoader:
    """Institutional Data Loader with Strict Protocol v5.0 Data Quarantine Compliance."""

    @classmethod
    def resolve_symbol_alias(cls, symbol: str) -> str:
        s = symbol.upper()
        if s in ["NQ", "INDEX", "USTEC", "INDEX_FUTURES"]:
            return "NAS100"
        elif s in ["ES", "EQUITIES", "US500", "INDEX"]:
            return "SPX500"
        elif s in ["GOLD", "METALS", "GC"]:
            return "XAUUSD"
        elif s in ["SILVER", "SI"]:
            return "XAGUSD"
        elif s in ["DOW", "YM"]:
            return "US30"
        elif s in ["DAX", "DE40"]:
            return "GER40"
        elif s in ["FOREX", "USD_PAIRS"]:
            return "EURUSD"
        return s

    @classmethod
    def get_file_path(cls, symbol: str, timeframe: str) -> str:
        sym = cls.resolve_symbol_alias(symbol)
        tf = timeframe.upper()
        
        # Primary candidates
        tf_candidates = [tf]
        if tf in ["M1", "M2", "200S", "RANGE40"]:
            tf_candidates.append("M5")
        elif tf in ["M10", "M20"]:
            tf_candidates.append("M15")

        for cur_tf in tf_candidates:
            via_catalog = _catalog_file_path(sym, cur_tf)
            if via_catalog:
                return via_catalog
            candidates = [
                os.path.join(DATA_DIR, f"{sym}_{cur_tf}_2022_2026.parquet"),
                os.path.join(DATA_DIR, f"{sym}_{cur_tf}_clean.parquet"),
                os.path.join(DATA_DIR, f"{sym}_{cur_tf}.parquet"),
                os.path.join(DATA_DIR, f"{sym}_{cur_tf}_2022_2026.csv"),
                os.path.join(DATA_DIR, f"{sym}_{cur_tf}.csv"),
            ]
            for p in candidates:
                if os.path.exists(p):
                    return p

        raise FileNotFoundError(
            f"Market data for {symbol} ({sym}) {timeframe} not found in {DATA_DIR} "
            f"(catalog: {_repo_root() / 'data' / 'catalog.json'}; "
            f"set QUANT_LAB_DATA_DIR or QUANT_LAB_DRIVE_ROOT to the synced candle payloads)"
        )

    @classmethod
    def load(
        cls,
        symbol: str,
        timeframe: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = "2025-12-31 23:59:59",
        allow_vault: bool = False,
    ) -> pd.DataFrame:
        """
        Loads and standardizes market data adaptively across any timeframe.
        - If start_date is None, utilizes all available historical data up to end_date.
        - If allow_vault is False, dates beyond lab_end (2025-12-31 23:59:59) are strictly blocked.
        """
        effective_end = end_date or "2025-12-31 23:59:59"
        if not allow_vault and pd.to_datetime(effective_end) > pd.to_datetime("2025-12-31 23:59:59"):
            raise VaultQuarantineViolation(
                f"Vault Quarantine Violation (Protocol v5.0): Access to dates beyond lab_end (2025-12-31 23:59:59) is quarantined. Requested: {effective_end}"
            )

        filepath = cls.get_file_path(symbol, timeframe)
        if filepath.endswith(".parquet"):
            df = pd.read_parquet(filepath)
        else:
            df = pd.read_csv(filepath)

        # Standardize timestamp column
        if isinstance(df.index, pd.DatetimeIndex):
            df["time"] = df.index
        elif "time" in df.columns and pd.api.types.is_integer_dtype(df["time"].dtype):
            df["time"] = pd.to_datetime(df["time"], unit="s")
        elif "time" in df.columns:
            df["time"] = pd.to_datetime(df["time"])
        elif "datetime" in df.columns:
            df["time"] = pd.to_datetime(df["datetime"])
        elif "Date" in df.columns and "Time" in df.columns:
            df["time"] = pd.to_datetime(df["Date"] + " " + df["Time"])
        elif "Date" in df.columns:
            df["time"] = pd.to_datetime(df["Date"])
        else:
            raise KeyError(f"Unable to find timestamp column in {filepath}")

        # Standardize to True UTC
        # MT5 Forex Broker feeds follow the New York 5 PM daily close convention (America/New_York + 7 hours)
        # For intraday timeframes, converting from MT5 broker time to True UTC aligns London (08:00 UTC)
        # and New York (13:30/14:30 UTC) cash market sessions with exact historical wall-clock accuracy.
        t_series = pd.to_datetime(df["time"]).dt.tz_localize(None)
        if timeframe.upper() in ["M1", "M2", "M5", "M15", "M30", "H1", "H2", "H4"]:
            # §34: ambiguous fall-back -> first (EDT) occurrence (distinct UTC
            # instants); nonexistent spring-forward -> gap (phantom rows dropped,
            # never shifted/duplicated). Fail-closed: conversion errors raise.
            from quant_core.data.tzconv import broker_naive_to_utc
            utc_t, _n_amb, _n_non = broker_naive_to_utc(t_series)
            df["time"] = utc_t.dt.tz_localize(None)
            df = df[df["time"].notna()].copy()
        else:
            df["time"] = t_series

        # Lowercase column names
        df.columns = [c.lower() for c in df.columns]

        # Verify OHLC exists
        required = ["open", "high", "low", "close"]
        for col in required:
            if col not in df.columns:
                raise KeyError(f"Missing required price column '{col}' in {filepath}")

        # Volume fallback
        if "tick_volume" in df.columns and "volume" not in df.columns:
            df["volume"] = df["tick_volume"]
        elif "volume" not in df.columns:
            df["volume"] = 1.0

        # Sort and filter adaptively
        df = df.sort_values("time").reset_index(drop=True)

        # Automatic Vault Extension: If vault data is requested but higher timeframe file is truncated at 2025,
        # dynamically resample the missing 2026 bars from verified M15/M5 cleaned data.
        if allow_vault and pd.to_datetime(effective_end) > pd.to_datetime("2025-12-31 23:59:59"):
            if not df.empty and df["time"].max() <= pd.to_datetime("2025-12-31 23:59:59"):
                tf_rule = {"H1": "1h", "H4": "4h", "D1": "1D", "M30": "30min"}.get(timeframe.upper())
                if tf_rule:
                    try:
                        filepath_m15 = cls.get_file_path(symbol, "M15")
                        df_sub = pd.read_parquet(filepath_m15) if filepath_m15.endswith(".parquet") else pd.read_csv(filepath_m15)
                        if "time" in df_sub.columns and pd.api.types.is_integer_dtype(df_sub["time"].dtype):
                            df_sub["time"] = pd.to_datetime(df_sub["time"], unit="s")
                        elif "time" in df_sub.columns:
                            df_sub["time"] = pd.to_datetime(df_sub["time"])
                        df_sub["time"] = df_sub["time"].dt.tz_localize(None)
                        df_sub.columns = [c.lower() for c in df_sub.columns]
                        sub_2026 = df_sub[df_sub["time"] >= "2026-01-01 00:00:00"].copy()
                        if not sub_2026.empty:
                            sub_2026 = sub_2026.set_index("time")
                            resampled = sub_2026.resample(tf_rule).agg({
                                "open": "first",
                                "high": "max",
                                "low": "min",
                                "close": "last",
                                "tick_volume": "sum" if "tick_volume" in sub_2026.columns else "count",
                                "spread": "mean" if "spread" in sub_2026.columns else "first",
                                "real_volume": "sum" if "real_volume" in sub_2026.columns else "count"
                            }).dropna(subset=["open", "close"]).reset_index()
                            resampled["volume"] = resampled["tick_volume"] if "tick_volume" in resampled.columns else 1.0
                            df = pd.concat([df, resampled], ignore_index=True).drop_duplicates(subset=["time"]).sort_values("time").reset_index(drop=True)
                    except Exception:
                        pass

        if start_date is not None:
            df = df.loc[df["time"] >= pd.to_datetime(start_date)]
        if effective_end is not None:
            df = df.loc[df["time"] <= pd.to_datetime(effective_end)]
        df = df.reset_index(drop=True)

        return df

    @classmethod
    def add_session_markers(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Appends precise session and time-of-day markers to dataframe.
        Assumes standard broker time (UTC+2 / UTC+3 DST) or UTC.
        """
        df = df.copy()
        t = pd.to_datetime(df["time"])
        hours = t.dt.hour

        # Session Flags (GMT / UTC approx standard)
        df["is_asian"] = (hours >= 0) & (hours <= 6)
        df["is_london"] = (hours >= 7) & (hours <= 11)
        # US Cash Session (09:30 - 16:00 EST -> ~14:30 - 21:00 UTC)
        df["is_us_open_auction"] = (hours == 14) | (hours == 15)  # 09:30 - 10:30 EST
        df["is_us_morning_drift"] = (hours >= 15) & (hours <= 16) # 10:00 - 11:00 EST peak drift window
        df["is_us_cash_close"] = (hours >= 20) & (hours <= 21)    # 16:00 EST overnight entry window

        return df

    @classmethod
    def get_spread(cls, symbol: str) -> float:
        return SPREAD_LOOKUP.get(symbol, 0.0002)

    @classmethod
    def get_commission_rate(cls) -> float:
        return COMMISSION_RATE

    @classmethod
    def load_binance_futures(
        cls,
        symbol: str = "XAUUSDT",
        timeframe: str = "1m",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        Loads Binance USDⓈ-M Futures historical data with full order flow features
        (volume, taker_buy_volume, taker_sell_volume, volume_delta, cvd, taker_buy_ratio).
        """
        fname = f"{symbol.upper()}_{timeframe.lower()}.parquet"
        candidates = []
        env_dir = os.environ.get("QUANT_LAB_BINANCE_DIR")
        if env_dir:
            candidates.append(os.path.join(env_dir, fname))
        drive_root = os.environ.get("QUANT_LAB_DRIVE_ROOT")
        if drive_root:
            candidates.append(os.path.join(drive_root, "data", "binance_futures", fname))
        candidates.append(str(_repo_root() / "data" / "binance_futures" / fname))
        candidates.append(os.path.join(os.path.dirname(DATA_DIR), "binance_futures", fname))
        path = next((c for c in candidates if os.path.exists(c)), candidates[0])
        if not os.path.exists(path):
            raise FileNotFoundError(f"Binance Futures data file not found: {path}")

        df = pd.read_parquet(path)
        if start_date:
            df = df[df.index >= pd.to_datetime(start_date, utc=True)]
        if end_date:
            df = df[df.index <= pd.to_datetime(end_date, utc=True)]
        return df
