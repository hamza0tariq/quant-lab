"""
quant_core.regimes.volatility_target
Moreira-Muir Volatility Targeting Engine.
Protocol v3.0 Certified.

Directives:
- Scales portfolio exposure inversely with realized volatility:
  w_t = (c / sigma_t^2) or w_t = (sigma_target / sigma_realized)
- Stabilizes return distribution, trims tail drawdowns, and boosts Sharpe ratio.
- NEVER SIZE UP (audit D-05 / F-15): the multiplier is hard-clamped to
  [0.50, 1.00] per skills/_shared/quant_constants.yaml
  (risk.vol_scale_clamp / mateo.sizing.vol_scale_clamp). Caller-supplied
  bounds outside that interval are intersected with it, never honoured.
"""

from typing import Union
import numpy as np
import pandas as pd


class VolatilityTargetingEngine:
    """Computes dynamic position sizing scaling factor via Moreira-Muir volatility targeting."""

    # Hard law (audit D-05): never size up on a prop account.
    HARD_MIN_MULT = 0.50
    HARD_MAX_MULT = 1.00

    @staticmethod
    def calculate_sizing_multiplier(
        realized_vol: float,
        target_vol: float = 0.12,
        min_mult: float = 0.50,
        max_mult: float = 1.00,
    ) -> float:
        """
        Computes sizing scalar.
        multiplier = target_vol / realized_vol, bounded between min_mult and
        max_mult, and always hard-clamped to [0.50, 1.00] (never size up).
        Bounds supplied by a caller can only narrow the interval.
        """
        if realized_vol <= 1e-6:
            return 1.0

        lo = max(VolatilityTargetingEngine.HARD_MIN_MULT, float(min_mult))
        hi = min(VolatilityTargetingEngine.HARD_MAX_MULT, float(max_mult))
        if lo > hi:  # caller bounds disjoint from the hard interval: fail safe to no-size-up
            lo = hi = VolatilityTargetingEngine.HARD_MAX_MULT

        raw_mult = target_vol / realized_vol
        clipped_mult = max(lo, min(hi, raw_mult))
        return round(float(clipped_mult), 4)

    @staticmethod
    def calculate_rolling_annualized_vol(returns: Union[pd.Series, np.ndarray], window: int = 20) -> float:
        """Computes rolling annualized standard deviation of returns assuming 252 trading days."""
        returns = np.asarray(returns, dtype=float)
        if len(returns) < 2:
            return 0.12  # Fallback to default target vol

        recent = returns[-window:] if len(returns) >= window else returns
        daily_std = float(np.std(recent, ddof=1)) if len(recent) > 1 else 0.01
        annualized_vol = daily_std * np.sqrt(252)
        return round(annualized_vol, 4)
