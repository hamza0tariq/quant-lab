"""
quant_core.friction.costs
Single commission / swap / spread / gap-fill cost module (F-12).

Rules:
- Commission comes from ONE schedule (this module). Other modules delegate.
- Spread is read from the per-bar `spread` column when present, summarised
  as the P75 within the entry session (audit Q6.1). The static table in
  spread_model.py is only a labelled fallback when the column is absent.
- Swap is charged per night held, triple on Wednesday. Rates must be
  supplied by the caller (firm profile / broker table); a missing rate is
  UNKNOWN and raises — a swap rate is never invented here.
- Gap-through-stop fills at the worse of stop price and bar open.
- Latency slippage is wired in via LatencySlippageEngine.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from quant_core.friction.latency_engine import LatencySlippageEngine

INDEX_SYMBOLS = {"NAS100", "SPX500", "US30", "GER40", "UK100", "DE40"}

# MT5 exports the per-bar `spread` column in broker POINTS, not price units
# (e.g. NAS100 spread=197 means 1.97 price points at 2-decimal quoting).
# point_size = 10^-digits for the symbol's quote precision. The data catalog
# (data/catalog.json, `point_size` per dataset) is the primary source; this
# table is the labelled fallback for symbols verified from lab data files.
POINT_SIZE_BY_SYMBOL = {
    "NAS100": 0.01,
    "US30": 0.1,
    "SPX500": 0.1,
    "GER40": 0.1,
    "DE40": 0.1,
    "UK100": 0.1,
    "XAUUSD": 0.01,
    "XAGUSD": 0.001,
    "BTCUSD": 0.01,
    "ETHUSD": 0.01,
    "USDJPY": 0.001,
    "EURUSD": 0.00001,
    "GBPUSD": 0.00001,
    "AUDUSD": 0.00001,
    "USDCAD": 0.00001,
    "USDCHF": 0.00001,
    "NZDUSD": 0.00001,
}

_CATALOG_POINT_SIZE_CACHE: Optional[Dict[str, float]] = None


def catalog_point_size(symbol: str) -> Optional[float]:
    """Point size for `symbol` from data/catalog.json (`point_size` field).

    Returns None when the catalog has no entry/field for the symbol —
    callers must then fall back explicitly (never silently assume 1.0 for
    MT5 point-denominated spreads without labelling the source).
    """
    global _CATALOG_POINT_SIZE_CACHE
    if _CATALOG_POINT_SIZE_CACHE is None:
        _CATALOG_POINT_SIZE_CACHE = {}
        try:
            import json
            from pathlib import Path

            cat_path = Path(__file__).resolve().parents[2] / "data" / "catalog.json"
            cat = json.loads(cat_path.read_text())
            for entry in cat.get("datasets", []):
                ps = entry.get("point_size")
                sym = str(entry.get("symbol") or "").upper()
                if sym and ps:
                    # Broker point = finest quote increment for the symbol;
                    # coarser exports round prices but spread stays in
                    # broker points, so take the minimum across datasets.
                    cur = _CATALOG_POINT_SIZE_CACHE.get(sym)
                    _CATALOG_POINT_SIZE_CACHE[sym] = float(ps) if cur is None else min(cur, float(ps))
        except Exception:
            _CATALOG_POINT_SIZE_CACHE = {}
    return _CATALOG_POINT_SIZE_CACHE.get(str(symbol).upper())


def resolve_point_size(symbol: str) -> tuple:
    """(point_size, source_label) — catalog first, symbol table fallback.

    Returns (1.0, "assumed_price_units") only when neither source knows the
    symbol; the label makes the assumption visible in cost details.
    """
    ps = catalog_point_size(symbol)
    if ps:
        return float(ps), "catalog_point_size"
    ps = POINT_SIZE_BY_SYMBOL.get(str(symbol).upper())
    if ps:
        return float(ps), "symbol_table_point_size"
    return 1.0, "assumed_price_units"


def commission_price(symbol: str, entry_price: float, firm_profile: Optional[Dict[str, Any]] = None) -> float:
    """
    Round-turn commission in price units — the single schedule.

    firm_profile may override with {"commission_price": float} or
    {"commission_pct_of_price": float}. Defaults (prop CFD schedule):
    indices $0 (spread-only), metals 0.02 price units, FX 0.00004
    (~0.4 pips), crypto 0.04% of price.
    """
    sym = symbol.upper()
    if firm_profile:
        if "commission_price" in firm_profile:
            return float(firm_profile["commission_price"])
        if "commission_pct_of_price" in firm_profile:
            return float(entry_price) * float(firm_profile["commission_pct_of_price"])
    if sym in ("BTCUSD", "ETHUSD"):
        return float(entry_price) * 0.0004
    if sym in INDEX_SYMBOLS or "100" in sym or "500" in sym or sym.endswith("30"):
        return 0.0
    if "XAU" in sym or "GOLD" in sym or "XAG" in sym:
        return 0.02
    return 0.00004


def per_bar_spread_p75(
    df: pd.DataFrame,
    session_mask: Optional[pd.Series] = None,
    percentile: float = 75.0,
    point_size: float = 1.0,
) -> Optional[float]:
    """
    P75 of the per-bar `spread` column IN PRICE UNITS, restricted to
    entry-session bars when a mask is given. MT5 exports spread in broker
    points, so callers pass the symbol's `point_size` (see
    resolve_point_size) to convert points -> price units. Returns None
    (UNKNOWN) when the column is absent or has no finite values — callers
    must not silently substitute a static spread without labelling the
    source.
    """
    if df is None or "spread" not in df.columns:
        return None
    spreads = pd.to_numeric(df["spread"], errors="coerce")
    if session_mask is not None:
        spreads = spreads[session_mask]
    spreads = spreads.dropna()
    spreads = spreads[spreads > 0]
    if len(spreads) == 0:
        return None
    return float(np.percentile(spreads.to_numpy(dtype=float), percentile)) * float(point_size)


def nights_held(entry_time: Any, exit_time: Any) -> list:
    """Calendar dates on which a position is held overnight (entry..exit-1)."""
    start = pd.to_datetime(entry_time).normalize()
    end = pd.to_datetime(exit_time).normalize()
    if end <= start:
        return []
    return list(pd.date_range(start, end - pd.Timedelta(days=1), freq="D"))


def swap_cost_price(
    symbol: str,
    direction: int,
    entry_time: Any,
    exit_time: Any,
    swap_table: Dict[str, Dict[str, float]],
) -> float:
    """
    Total swap in price units for one trade. swap_table[symbol] must give
    {"long": rate_per_night, "short": rate_per_night} in price units
    (negative = cost to the trader; this returns the COST as a positive
    number to subtract: cost = -sum(swap credits)). Wednesday nights are
    charged x3. Missing symbol/direction raises ValueError (UNKNOWN).
    """
    sym = symbol.upper()
    if swap_table is None or sym not in swap_table:
        raise ValueError(f"swap rate UNKNOWN for {sym}: supply swap_table from firm profile")
    side = "long" if direction > 0 else "short"
    if side not in swap_table[sym]:
        raise ValueError(f"swap rate UNKNOWN for {sym}/{side}")
    rate = float(swap_table[sym][side])
    total_credit = 0.0
    for night in nights_held(entry_time, exit_time):
        mult = 3.0 if night.weekday() == 2 else 1.0  # Wednesday = 2
        total_credit += rate * mult
    return -total_credit  # positive => cost


def stop_fill_price(bar_open: float, stop_price: float, direction: int) -> float:
    """
    Gap-through-stop fill: worse of stop price and the bar open.
    Long (direction=+1, stop below): fill = min(stop, open) when the bar
    opens through the stop. Short: fill = max(stop, open).
    """
    if direction > 0:
        return float(min(stop_price, bar_open))
    return float(max(stop_price, bar_open))


def cost_per_trade_r(
    symbol: str,
    entry_price: float,
    risk_distance_price: float,
    spread_price: float,
    latency_ms: int = 250,
    firm_profile: Optional[Dict[str, Any]] = None,
    swap_price: float = 0.0,
) -> Dict[str, float]:
    """
    Total per-trade friction in R: (spread + commission + latency slippage
    + swap) / risk distance. No clamping — extreme friction is reported,
    never capped into plausibility.
    """
    if risk_distance_price <= 0:
        raise ValueError("risk_distance_price must be > 0")
    comm = commission_price(symbol, entry_price, firm_profile)
    slip = LatencySlippageEngine.calculate_slippage(spread_price, latency_ms)
    total_price = float(spread_price) + comm + slip + float(swap_price)
    return {
        "spread_price": float(spread_price),
        "commission_price": float(comm),
        "latency_slippage_price": float(slip),
        "swap_price": float(swap_price),
        "total_friction_price": float(total_price),
        "cost_r": float(total_price / risk_distance_price),
        "latency_ms": int(latency_ms),
    }
