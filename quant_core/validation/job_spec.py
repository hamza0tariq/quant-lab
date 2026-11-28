"""
quant_core.validation.job_spec
Plan v12 / section 41 first-class job-spec fields.

Every validation job declares, as first-class fields (not buried params):
- target_rr: declared R geometry. ANY value is accepted — there is NO
  band constraint (edges are judged on robustness/profitability, not on
  membership in a 0.7R-2R band).
- direction_mode: "long" | "short" | "both", with per-direction reporting.
- order_type: "limit" (maker; limit_tif_bars is a TESTABLE parameter —
  any positive int accepted per owner ruling 2026-11-29; TIF outside the
  Mateo 2-3 bar band is accepted but flagged as a Mateo deviation
  (D-14b), never silently; non-fills reported) or "market" (spread +
  slippage + latency charged).
- sibling_instruments: pre-declared sibling set for transfer validation.

Every evaluated variant (geometry x direction x order x sibling) counts
toward honest K. variants() enumerates the declared variant space;
variant_count() is its size. Only variants actually evaluated should be
registered in the ledger (the pipeline registers each real evaluation).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
from typing import Any, Dict, List, Optional

DIRECTIONS = ("long", "short")
ORDER_TYPES = ("market", "limit")


@dataclass
class JobSpec:
    strategy_id: str
    family_id: str
    symbol: str
    timeframe: str
    target_rr: Optional[float] = None  # any declared R; None = strategy default
    direction_mode: str = "both"  # long | short | both
    order_type: str = "market"  # market | limit
    limit_tif_bars: int = 3  # testable param; Mateo canonical 2-3 (outside = D-14b deviation)
    sibling_instruments: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    parameter_grid: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        mode = str(self.direction_mode).strip().lower()
        if mode not in ("long", "short", "both"):
            raise ValueError(f"direction_mode must be long|short|both, got {self.direction_mode!r}")
        self.direction_mode = mode
        ot = str(self.order_type).strip().lower()
        if ot not in ORDER_TYPES:
            raise ValueError(f"order_type must be market|limit, got {self.order_type!r}")
        self.order_type = ot
        # TIF is a testable parameter (owner ruling 2026-11-29): any
        # positive int is accepted; outside Mateo's 2-3 band it is
        # recorded as a deviation (see mateo_tif_deviation), not rejected.
        if int(self.limit_tif_bars) < 1:
            raise ValueError("limit_tif_bars must be a positive int")
        self.limit_tif_bars = int(self.limit_tif_bars)
        # target_rr: deliberately NO band check (section 41).
        if self.target_rr is not None:
            self.target_rr = float(self.target_rr)

    @classmethod
    def from_descriptor(cls, descriptor: Dict[str, Any]) -> "JobSpec":
        """Build a JobSpec from a pipeline descriptor dict (backward-compatible)."""
        params = dict(descriptor.get("parameters", {}) or {})
        target_rr = descriptor.get("target_rr", params.get("target_rr", params.get("risk_reward_ratio")))
        direction_mode = descriptor.get("direction_mode") or params.get("direction_mode") or params.get("direction", "both")
        siblings = (
            descriptor.get("sibling_instruments")
            or descriptor.get("sister_assets")
            or params.get("sibling_instruments")
            or []
        )
        grid = descriptor.get("parameter_grid") or params.get("parameter_grid") or []
        if isinstance(grid, dict):
            grid = grid.get("grid") or []
        return cls(
            strategy_id=descriptor.get("strategy_id", "UNKNOWN"),
            family_id=descriptor.get("family_id", "UNKNOWN"),
            symbol=descriptor.get("target_asset") or descriptor.get("symbol", "UNKNOWN"),
            timeframe=descriptor.get("base_timeframe") or descriptor.get("timeframe", "UNKNOWN"),
            target_rr=float(target_rr) if target_rr is not None else None,
            direction_mode=str(direction_mode),
            order_type=str(descriptor.get("order_type") or params.get("order_type", "market")),
            limit_tif_bars=int(descriptor.get("limit_tif_bars") or params.get("limit_tif_bars", 3)),
            sibling_instruments=list(siblings),
            parameters=params,
            parameter_grid=list(grid),
        )

    @property
    def mateo_tif_deviation(self) -> bool:
        """True when a limit job's TIF is outside Mateo's 2-3 bar band (D-14b)."""
        return self.order_type == "limit" and not (2 <= int(self.limit_tif_bars) <= 3)

    def mateo_deviations(self) -> List[str]:
        devs: List[str] = []
        if self.mateo_tif_deviation:
            devs.append(
                f"D-14b: limit_tif_bars={int(self.limit_tif_bars)} outside Mateo "
                "maker TIF band [2, 3] (accepted as testable parameter, owner "
                "ruling 2026-11-29; flagged, not conformant)"
            )
        return devs

    def directions(self) -> List[str]:
        return list(DIRECTIONS) if self.direction_mode == "both" else [self.direction_mode]

    def variants(self) -> List[Dict[str, Any]]:
        """
        Declared variant space: geometry (declared target_rr values from
        grid, else the single declared geometry) x direction x order x
        instrument (primary + siblings). Each dict is one countable
        variant for K accounting.
        """
        geometries: List[Optional[float]] = []
        for g in self.parameter_grid:
            val = g.get("target_rr", g.get("risk_reward_ratio"))
            if val is not None and float(val) not in geometries:
                geometries.append(float(val))
        if not geometries:
            geometries = [self.target_rr]
        instruments = [self.symbol] + [s for s in self.sibling_instruments if s != self.symbol]
        out = []
        for geo, direction, instrument in product(geometries, self.directions(), instruments):
            out.append(
                {
                    "target_rr": geo,
                    "direction": direction,
                    "order_type": self.order_type,
                    "instrument": instrument,
                }
            )
        return out

    def variant_count(self) -> int:
        return len(self.variants())

    def grid_or_default(self) -> List[Dict[str, Any]]:
        """Parameter grid for nested selection; defaults to the single declared config."""
        if self.parameter_grid:
            return [dict(g) for g in self.parameter_grid]
        base = dict(self.parameters)
        if self.target_rr is not None:
            base.setdefault("target_rr", self.target_rr)
            base.setdefault("risk_reward_ratio", self.target_rr)
        return [base]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "strategy_id": self.strategy_id,
            "family_id": self.family_id,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "target_rr": self.target_rr,
            "direction_mode": self.direction_mode,
            "order_type": self.order_type,
            "limit_tif_bars": self.limit_tif_bars,
            "mateo_tif_deviation": self.mateo_tif_deviation,
            "mateo_deviations": self.mateo_deviations(),
            "sibling_instruments": list(self.sibling_instruments),
            "variant_count": self.variant_count(),
        }


def evaluate_limit_fill(
    bar_highs,
    bar_lows,
    limit_price: float,
    direction: int,
    tif_bars: int,
    start_bar: int = 0,
) -> Dict[str, Any]:
    """
    Maker limit fill model: a long limit (buy at/below limit) fills when a
    bar's low trades at or through the limit within the TIF window; a
    short limit fills when a bar's high trades at or through it.
    Non-fills are reported explicitly (filled=False) — never assumed filled.
    """
    import numpy as np

    highs = np.asarray(bar_highs, dtype=float)
    lows = np.asarray(bar_lows, dtype=float)
    end = min(len(highs), start_bar + int(tif_bars))
    for i in range(start_bar, end):
        if direction > 0 and lows[i] <= limit_price:
            return {"filled": True, "fill_bar": int(i), "fill_price": float(limit_price), "bars_waited": int(i - start_bar)}
        if direction < 0 and highs[i] >= limit_price:
            return {"filled": True, "fill_bar": int(i), "fill_price": float(limit_price), "bars_waited": int(i - start_bar)}
    return {"filled": False, "fill_bar": None, "fill_price": None, "bars_waited": int(tif_bars)}
