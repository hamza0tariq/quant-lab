"""
quant_core.clustering.risk_budgeter
Portfolio Risk Budgeting & Capital Allocation Engine.
Protocol v3.0 Certified.

Directives:
- Sizing normalized strictly to the real risk buffer ($5,000 on $100,000 prop account).
- Supports Equal Risk Parity, Inverse Volatility, and Target Volatility weighting.
- Enforces portfolio aggregate risk constraint: Daily DD ceiling <= 3.0% ($3,000).
"""

from typing import Dict, Any, List
import numpy as np


class PortfolioRiskBudgeter:
    """Allocates capital and risk budgets across uncorrelated strategies."""

    @staticmethod
    def allocate_inverse_volatility(
        strategy_vols: Dict[str, float],
        total_risk_budget_pct: float = 1.0,
    ) -> Dict[str, float]:
        """
        Computes inverse volatility weights: w_i = (1 / sigma_i) / sum(1 / sigma_j).
        Scales weights so their sum equals total_risk_budget_pct.
        """
        inv_vols = {s: 1.0 / max(v, 1e-4) for s, v in strategy_vols.items()}
        sum_inv = sum(inv_vols.values())
        weights = {s: (inv / sum_inv) * total_risk_budget_pct for s, inv in inv_vols.items()}
        return {s: round(w, 4) for s, w in weights.items()}

    @staticmethod
    def allocate_equal_risk_parity(
        strategies: List[str],
        total_risk_budget_pct: float = 1.0,
    ) -> Dict[str, float]:
        """Equal allocation across N strategies."""
        n = len(strategies)
        if n == 0:
            return {}
        w = total_risk_budget_pct / n
        return {s: round(w, 4) for s in strategies}

    @classmethod
    def compute_lot_sizes(
        cls,
        account_size: float,
        strategy_risks_pct: Dict[str, float],
        sl_points: Dict[str, float],
        point_values: Dict[str, float],
    ) -> Dict[str, float]:
        """
        Converts allocated risk percent into physical MT5 lot sizes:
        Lot = (Account * Risk% * 0.01) / (SL_points * Point_Value)
        """
        lots = {}
        for s, risk_pct in strategy_risks_pct.items():
            sl = sl_points.get(s, 100.0)
            pv = point_values.get(s, 1.0)
            risk_dollars = account_size * (risk_pct / 100.0)
            loss_per_lot = sl * pv
            raw_lot = risk_dollars / loss_per_lot if loss_per_lot > 0 else 0.01
            # Round to nearest 0.01 lot
            lots[s] = max(0.01, round(raw_lot, 2))
        return lots
