"""
quant_core.validation.mateo_gates
Three Mateo pipeline gates (audit A-4 / D-12 items 5-7; plan §26 A-4).

Gates:
  (a) anchor_prefilter        — candidate anchors must be physical
                                (CME midnight open / session VWAP /
                                0.30xATR noise envelope). Indicator-only
                                premises cannot carry `mateo_conformant`.
  (b) maker_taker_parity      — passive-limit (maker, TIF 2-3 bars) fill
                                model vs market (taker) cost comparison.
  (c) asymmetric_mfe_profile  — Sprint TP must sit at/below the empirical
                                median MFE with win rate >= 65%.

Contract (plan §21, fail-closed):
- Pure functions: typed inputs in, GateResult out. No file/network IO,
  no RNG, no hidden state. Same inputs => same result.
- Missing input (None, empty, non-finite) => status UNKNOWN. A gate
  NEVER default-passes. UNKNOWN is not PASS.
- Threshold defaults mirror skills/_shared/quant_constants.yaml `mateo:`
  block; callers may pass explicit thresholds (e.g. read from constants).
  Keep the two in sync when constants change.
- Binding scope: all three gates are binding for Sprint-labelled edges;
  reported (non-binding) for other edges. Non-Mateo edges may still
  validate — they simply do not earn the `mateo_conformant` tag.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

# --- Status vocabulary (single taxonomy; dossier renders UNKNOWN verbatim) ---
PASS = "PASS"
FAIL = "FAIL"
UNKNOWN = "UNKNOWN"

# --- Canonical values (quant_constants.yaml `mateo:` block) ---
PHYSICAL_ANCHORS = frozenset(
    {"cme_midnight_open", "session_vwap", "noise_envelope_0.30atr"}
)
# Aliases accepted at intake, normalised to the canonical anchor names.
_ANCHOR_ALIASES = {
    "cme_midnight": "cme_midnight_open",
    "midnight_open": "cme_midnight_open",
    "midnight_central_open": "cme_midnight_open",
    "vwap": "session_vwap",
    "noise_envelope": "noise_envelope_0.30atr",
    "noise_barrier_0.30atr": "noise_envelope_0.30atr",
    "atr_noise_envelope": "noise_envelope_0.30atr",
}
# Premise indicators that can never ground a Mateo anchor (Pillar 1).
BANNED_PREMISE_INDICATORS = frozenset(
    {"rsi", "macd", "stochastic", "ma_cross", "bollinger", "smc_ict"}
)

DEFAULT_SPRINT_WR_MIN = 0.65
DEFAULT_TIF_BARS = (2, 3)  # inclusive [min, max]
DEFAULT_HARVEST_R_BAND = (2.50, 3.00)


@dataclass(frozen=True)
class GateResult:
    """One gate outcome. `metrics` carries only numbers computed from inputs."""

    gate: str
    status: str  # PASS | FAIL | UNKNOWN
    reason: str
    metrics: Dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.status == PASS

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gate": self.gate,
            "status": self.status,
            "passed": self.passed,
            "reason": self.reason,
            "metrics": dict(self.metrics),
        }


def _unknown(gate: str, reason: str, metrics: Optional[Dict[str, Any]] = None) -> GateResult:
    return GateResult(gate=gate, status=UNKNOWN, reason=reason, metrics=metrics or {})


def _finite_floats(values: Optional[Sequence[float]]) -> Optional[List[float]]:
    """Return floats if the sequence is present, non-empty and all finite, else None."""
    if values is None:
        return None
    try:
        out = [float(v) for v in values]
    except (TypeError, ValueError):
        return None
    if not out or any(not math.isfinite(v) for v in out):
        return None
    return out


def _median(sorted_values: List[float]) -> float:
    n = len(sorted_values)
    mid = n // 2
    if n % 2 == 1:
        return sorted_values[mid]
    return (sorted_values[mid - 1] + sorted_values[mid]) / 2.0


def _normalise_anchor(name: str) -> str:
    key = str(name).strip().lower()
    return _ANCHOR_ALIASES.get(key, key)


# ---------------------------------------------------------------------------
# (a) Anchor pre-filter
# ---------------------------------------------------------------------------
def anchor_prefilter(
    anchors: Optional[Sequence[str]],
    premise_indicators: Optional[Sequence[str]] = None,
) -> GateResult:
    """Physical-anchor pre-filter for the `mateo_conformant` tag.

    PASS requires at least one declared physical anchor and no banned
    indicator carrying the premise. An indicator used only as a secondary
    gate (e.g. ADX>20 in the VWAP Pullback) must be declared via
    `premise_indicators` only if it *is* the premise; secondary gates are
    out of scope here and should not be listed.
    """
    gate = "mateo_anchor_prefilter"
    if anchors is None:
        return _unknown(gate, "anchors missing: cannot verify physical anchor (never default-pass)")
    declared = [_normalise_anchor(a) for a in anchors if str(a).strip()]
    if not declared:
        return _unknown(gate, "anchors empty: no anchor declared")

    physical = [a for a in declared if a in PHYSICAL_ANCHORS]
    non_physical = [a for a in declared if a not in PHYSICAL_ANCHORS]

    banned_hits: List[str] = []
    if premise_indicators is not None:
        for ind in premise_indicators:
            key = str(ind).strip().lower()
            if key in BANNED_PREMISE_INDICATORS:
                banned_hits.append(key)

    metrics: Dict[str, Any] = {
        "declared_anchors": declared,
        "physical_anchors": physical,
        "non_physical_anchors": non_physical,
        "banned_premise_indicators": banned_hits,
    }
    if banned_hits:
        return GateResult(
            gate, FAIL,
            f"indicator-only premise banned for mateo_conformant: {sorted(set(banned_hits))}",
            metrics,
        )
    if not physical:
        return GateResult(
            gate, FAIL,
            "no physical anchor declared (need cme_midnight_open / session_vwap / noise_envelope_0.30atr)",
            metrics,
        )
    if non_physical:
        return GateResult(
            gate, FAIL,
            f"non-physical anchor(s) declared alongside physical: {non_physical}; "
            "mateo_conformant requires physical anchors only",
            metrics,
        )
    return GateResult(gate, PASS, "physical anchor(s) only: " + ", ".join(sorted(set(physical))), metrics)


# ---------------------------------------------------------------------------
# (b) Maker-vs-taker parity
# ---------------------------------------------------------------------------
def maker_taker_parity(
    n_signals: Optional[int],
    n_fills_maker: Optional[int],
    maker_expectancy_r: Optional[float],
    taker_expectancy_r: Optional[float],
    tif_bars: Optional[int],
    tif_allowed: Sequence[int] = DEFAULT_TIF_BARS,
) -> GateResult:
    """Maker (passive limit, TIF 2-3 bars) vs taker (market) parity.

    Expectancies are net of each mode's own costs, per filled trade, in R.
    Unfilled maker signals earn 0R, so the maker mode is scored per signal:

        effective_maker_r = (n_fills_maker / n_signals) * maker_expectancy_r

    PASS requires TIF inside the allowed band AND effective maker
    expectancy >= taker expectancy. A maker mode that never fills FAILs;
    it is never rescued by assuming fills at untraded prices (plan §41).
    """
    gate = "maker_taker_parity"
    missing = [
        name
        for name, value in (
            ("n_signals", n_signals),
            ("n_fills_maker", n_fills_maker),
            ("maker_expectancy_r", maker_expectancy_r),
            ("taker_expectancy_r", taker_expectancy_r),
            ("tif_bars", tif_bars),
        )
        if value is None
    ]
    if missing:
        return _unknown(gate, f"missing input(s): {', '.join(missing)} (never default-pass)")
    assert n_signals is not None and n_fills_maker is not None
    assert maker_expectancy_r is not None and taker_expectancy_r is not None and tif_bars is not None
    if not (math.isfinite(float(maker_expectancy_r)) and math.isfinite(float(taker_expectancy_r))):
        return _unknown(gate, "non-finite expectancy input")
    if int(n_signals) <= 0:
        return _unknown(gate, "n_signals <= 0: no signals to score")
    if int(n_fills_maker) < 0 or int(n_fills_maker) > int(n_signals):
        return _unknown(gate, "n_fills_maker outside [0, n_signals]: inconsistent fill accounting")

    tif_lo, tif_hi = int(tif_allowed[0]), int(tif_allowed[1])
    fill_rate = int(n_fills_maker) / int(n_signals)
    effective_maker_r = fill_rate * float(maker_expectancy_r)
    metrics: Dict[str, Any] = {
        "n_signals": int(n_signals),
        "n_fills_maker": int(n_fills_maker),
        "fill_rate": round(fill_rate, 6),
        "tif_bars": int(tif_bars),
        "tif_allowed": [tif_lo, tif_hi],
        "maker_expectancy_r_per_fill": float(maker_expectancy_r),
        "effective_maker_r_per_signal": round(effective_maker_r, 6),
        "taker_expectancy_r_per_trade": float(taker_expectancy_r),
        "maker_minus_taker_r": round(effective_maker_r - float(taker_expectancy_r), 6),
    }
    if not (tif_lo <= int(tif_bars) <= tif_hi):
        return GateResult(gate, FAIL, f"TIF {int(tif_bars)} bars outside Mateo band [{tif_lo}, {tif_hi}]", metrics)
    if int(n_fills_maker) == 0:
        return GateResult(gate, FAIL, "maker mode never filled within TIF (no assumed fills)", metrics)
    if effective_maker_r >= float(taker_expectancy_r):
        return GateResult(gate, PASS, "maker effective expectancy >= taker expectancy", metrics)
    return GateResult(gate, FAIL, "maker effective expectancy < taker expectancy (fill-rate drag exceeds cost saving)", metrics)


# ---------------------------------------------------------------------------
# (c) Asymmetric MFE profile
# ---------------------------------------------------------------------------
def asymmetric_mfe_profile(
    mfe_r: Optional[Sequence[float]],
    tp_r: Optional[float],
    mae_r: Optional[Sequence[float]] = None,
    mode: str = "sprint",
    sprint_wr_min: float = DEFAULT_SPRINT_WR_MIN,
    harvest_r_band: Sequence[float] = DEFAULT_HARVEST_R_BAND,
) -> GateResult:
    """Asymmetric MFE profile gate.

    Sprint: PASS iff tp_r <= median(MFE) AND win rate at tp_r >= sprint_wr_min.
    A trade wins when MFE >= tp_r and (when MAE is supplied) MAE < 1.0R,
    matching quant_core.mfe_calibrator's convention. Without MAE the win
    test is MFE-only and the metric says so (`mae_supplied: false`).

    Harvest: PASS iff tp_r inside the Harvest band [2.50, 3.00]R (the
    median-MFE rule is a Sprint-geometry rule and is not applied here).
    """
    gate = "asymmetric_mfe_profile"
    mode_key = str(mode).strip().lower()
    if mode_key not in ("sprint", "harvest"):
        return _unknown(gate, f"unsupported mode {mode!r} (expected 'sprint' or 'harvest')")
    if tp_r is None or not math.isfinite(float(tp_r)):
        return _unknown(gate, "tp_r missing/non-finite (never default-pass)")
    tp = float(tp_r)
    if tp <= 0:
        return _unknown(gate, "tp_r <= 0: not a valid take-profit distance")

    mfe = _finite_floats(mfe_r)
    if mfe is None:
        return _unknown(gate, "mfe_r missing/empty/non-finite (never default-pass)")

    mae: Optional[List[float]] = None
    if mae_r is not None:
        mae = _finite_floats(mae_r)
        if mae is None:
            return _unknown(gate, "mae_r supplied but empty/non-finite")
        if len(mae) != len(mfe):
            return _unknown(gate, f"mae_r length {len(mae)} != mfe_r length {len(mfe)}")

    median_mfe = _median(sorted(mfe))
    if mae is not None:
        wins = sum(1 for m, a in zip(mfe, mae) if m >= tp and a < 1.0)
    else:
        wins = sum(1 for m in mfe if m >= tp)
    win_rate = wins / len(mfe)

    metrics: Dict[str, Any] = {
        "mode": mode_key,
        "n_trades": len(mfe),
        "tp_r": tp,
        "median_mfe_r": round(median_mfe, 6),
        "win_rate_at_tp": round(win_rate, 6),
        "mae_supplied": mae is not None,
    }

    if mode_key == "harvest":
        lo, hi = float(harvest_r_band[0]), float(harvest_r_band[1])
        metrics["harvest_r_band"] = [lo, hi]
        if lo <= tp <= hi:
            return GateResult(gate, PASS, f"Harvest TP {tp}R inside band [{lo}, {hi}]R", metrics)
        return GateResult(gate, FAIL, f"Harvest TP {tp}R outside band [{lo}, {hi}]R", metrics)

    metrics["sprint_wr_min"] = float(sprint_wr_min)
    metrics["tp_at_or_below_median_mfe"] = tp <= median_mfe
    if tp > median_mfe:
        return GateResult(
            gate, FAIL,
            f"Sprint TP {tp}R above median MFE {round(median_mfe, 6)}R (greed decay: TP must sit at/below median MFE)",
            metrics,
        )
    if win_rate < float(sprint_wr_min):
        return GateResult(
            gate, FAIL,
            f"win rate {round(win_rate, 6)} at TP {tp}R below Sprint floor {float(sprint_wr_min)}",
            metrics,
        )
    return GateResult(gate, PASS, "Sprint TP at/below median MFE with win rate >= floor", metrics)


# ---------------------------------------------------------------------------
# Conformance helper (G0 tag computation; orchestrator definition)
# ---------------------------------------------------------------------------
def mateo_conformant_tag(
    anchors: Optional[Sequence[str]],
    geometry_declared: Optional[bool],
    session_declared: Optional[bool],
    maker_tif_declared: Optional[bool],
    premise_indicators: Optional[Sequence[str]] = None,
) -> GateResult:
    """Compute the G0 `mateo_conformant` tag from declared candidate fields.

    PASS (tag = true) requires the anchor pre-filter to PASS and all three
    declarations (geometry, session-or-declared-exception, maker+TIF) to be
    explicitly True. Any missing declaration => UNKNOWN (tag undecided),
    never conformant by default. G6 re-checks cluster constraints
    separately (<=3 engines, rho <= 0.25, distinct drivers).
    """
    gate = "mateo_conformant_tag"
    anchor_result = anchor_prefilter(anchors, premise_indicators)
    if anchor_result.status == UNKNOWN:
        return _unknown(gate, f"anchor pre-filter UNKNOWN: {anchor_result.reason}", {"anchor_status": UNKNOWN})
    if anchor_result.status == FAIL:
        return GateResult(gate, FAIL, f"anchor pre-filter FAIL: {anchor_result.reason}", {"anchor_status": FAIL})

    declarations = {
        "geometry_declared": geometry_declared,
        "session_declared": session_declared,
        "maker_tif_declared": maker_tif_declared,
    }
    missing = [k for k, v in declarations.items() if v is None]
    if missing:
        return _unknown(gate, f"missing declaration(s): {', '.join(missing)}", {"anchor_status": PASS})
    false_decls = [k for k, v in declarations.items() if v is False]
    if false_decls:
        return GateResult(gate, FAIL, f"declared non-conformant: {', '.join(false_decls)}", {"anchor_status": PASS})
    return GateResult(gate, PASS, "mateo_conformant: physical anchors + geometry + session + maker/TIF declared", {"anchor_status": PASS})
