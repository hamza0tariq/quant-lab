"""
quant_core.prop_simulation.risk_thermostat
Prop-Firm Drawdown Risk Thermostat.
Protocol v3.0 Certified.

Directives:
- Dynamically scales risk per trade based on current floating and daily drawdown:
  - Normal Peak (DD < 1.0%): 100% Risk Allocation (e.g. 0.40% - 0.50%)
  - Moderate DD (1.0% <= DD < 2.0%): 50% Risk Allocation (e.g. 0.20% - 0.25%)
  - Elevated DD (2.0% <= DD < 2.8%): 25% Risk Allocation (e.g. 0.10% - 0.12%)
  - Critical DD (Daily DD >= 3.0% OR Total DD >= 4.0%): 0% Risk (Hard Kill-Switch, terminal locked)
- 0% tolerance for Martingale, grid averaging, or loss-chasing.
"""

from typing import Dict, Any


class DrawdownRiskThermostat:
    """Dynamically regulates trade risk based on drawdown depth."""

    def __init__(
        self,
        base_risk_pct: float = 0.50,
        daily_dd_ceiling_pct: float = 3.0,
        max_dd_ceiling_pct: float = 5.0,
    ):
        self.base_risk = base_risk_pct
        self.daily_ceiling = daily_dd_ceiling_pct
        self.max_ceiling = max_dd_ceiling_pct

    def get_current_risk(
        self,
        current_daily_dd_pct: float,
        current_total_dd_pct: float,
    ) -> Dict[str, Any]:
        """Returns risk percentage to use on next trade and thermostat tier."""
        # Hard kill-switch check
        if current_daily_dd_pct >= self.daily_ceiling or current_total_dd_pct >= (self.max_ceiling - 1.0):
            return {
                "risk_pct": 0.0,
                "tier": "KILL_SWITCH_ACTIVE",
                "allow_trade": False,
                "reason": "Drawdown ceiling breached; terminal locked until next trading day.",
            }

        # Elevated DD
        if current_daily_dd_pct >= 2.0 or current_total_dd_pct >= 3.0:
            return {
                "risk_pct": round(self.base_risk * 0.25, 4),
                "tier": "ELEVATED_DRAWDOWN_25_PCT_RISK",
                "allow_trade": True,
                "reason": "Elevated drawdown detected; risk throttled to 25%.",
            }

        # Moderate DD
        if current_daily_dd_pct >= 1.0 or current_total_dd_pct >= 1.8:
            return {
                "risk_pct": round(self.base_risk * 0.50, 4),
                "tier": "MODERATE_DRAWDOWN_50_PCT_RISK",
                "allow_trade": True,
                "reason": "Moderate drawdown detected; risk throttled to 50%.",
            }

        # Normal Peak
        return {
            "risk_pct": self.base_risk,
            "tier": "NORMAL_PEAK_100_PCT_RISK",
            "allow_trade": True,
            "reason": "Normal operations; full risk allocation.",
        }
