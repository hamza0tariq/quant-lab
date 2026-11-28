"""
quant_core.prop_simulation.challenge_sim
Prop-Firm Evaluation & Funded Challenge Stopping-Time Multi-Path Simulator.
Protocol v5.0 & Mateo Conti Framework Certified.

Directives:
- Simulates 5,000 - 10,000 independent stopping-time challenge trajectories.
- Evaluates Target Profit (8.0% - 10.0%) under unlimited days (modern prop standard) or fixed calendar limit.
- Hard Ceilings: Daily DD <= 3.0% and Max DD <= 5.0%.
- Integrates DrawdownRiskThermostat to throttle exposure in drawdowns.
- Implements Intraday 1-Loss Day-Lock circuit breaker.
- Generates dynamic multi-account pass ladder (k in 1..8) with marginal boost and optimal fleet size.
"""

from typing import Dict, Any, List, Union, Optional
import numpy as np
from .risk_thermostat import DrawdownRiskThermostat


class PropChallengeSimulator:
    """Simulates multi-path prop firm challenge evaluations and multi-account stopping times."""

    def __init__(
        self,
        trade_pnls_r: Union[List[float], np.ndarray],
        account_size: float = 100000.0,
        target_profit_pct: float = 8.0,
        max_days: Optional[int] = None,
        avg_trades_per_month: int = 35,
        base_risk_pct: float = 0.40,
        daily_dd_limit_pct: float = 3.0,
        max_dd_limit_pct: float = 5.0,
        unlimited_days: bool = True,
        max_trades_horizon: int = 200,
    ):
        self.pnls_r = np.asarray(trade_pnls_r, dtype=float)
        self.account_size = account_size
        self.target_profit_pct = target_profit_pct
        self.max_days = max_days if max_days is not None else (30 if not unlimited_days else 100)
        self.unlimited_days = unlimited_days
        self.trades_per_month = avg_trades_per_month
        self.base_risk_pct = base_risk_pct
        self.daily_dd_limit_pct = daily_dd_limit_pct
        self.max_dd_limit_pct = max_dd_limit_pct
        self.max_trades_horizon = max_trades_horizon
        self.thermostat = DrawdownRiskThermostat(base_risk_pct=base_risk_pct)

    def simulate_paths(self, n_paths: int = 5000) -> Dict[str, Any]:
        """Executes stopping-time challenge trajectories with Day-Lock and multi-account ladders."""
        if len(self.pnls_r) < 10:
            return {"error": "Insufficient trade count (< 10)", "pass_rate_pct": 0.0}

        n_trades = len(self.pnls_r)
        passed_count = 0
        breached_daily_count = 0
        breached_max_count = 0
        days_to_pass: List[int] = []
        trades_to_pass: List[int] = []

        trades_per_day = max(1, self.trades_per_month // 20)

        for _ in range(n_paths):
            equity = self.account_size
            peak_equity = self.account_size
            target_equity = self.account_size * (1.0 + self.target_profit_pct / 100.0)

            day_start_equity = self.account_size
            cur_day = 1
            day_trades = 0
            day_locked = False
            total_trades_taken = 0

            # Bootstrap trade sequence up to horizon
            sampled_indices = np.random.choice(n_trades, size=self.max_trades_horizon, replace=True)
            sampled_r = self.pnls_r[sampled_indices]
            # Add execution slippage noise (mean 1.0, std 0.08)
            sampled_r = sampled_r * np.random.normal(1.0, 0.08, size=len(sampled_r))

            for r in sampled_r:
                if total_trades_taken >= self.max_trades_horizon:
                    break
                if not self.unlimited_days and cur_day > self.max_days:
                    break

                # If day is locked due to an intraday loss, roll to next day
                if day_locked or day_trades >= trades_per_day:
                    cur_day += 1
                    day_start_equity = equity
                    day_trades = 0
                    day_locked = False

                total_dd_pct = ((peak_equity - equity) / peak_equity) * 100.0 if peak_equity > 0 else 0.0
                daily_dd_pct = ((day_start_equity - equity) / day_start_equity) * 100.0 if day_start_equity > 0 else 0.0

                # Check breach hurdles
                if daily_dd_pct >= self.daily_dd_limit_pct:
                    breached_daily_count += 1
                    break
                if total_dd_pct >= self.max_dd_limit_pct:
                    breached_max_count += 1
                    break

                # Query risk thermostat
                risk_state = self.thermostat.get_current_risk(daily_dd_pct, total_dd_pct)
                if not risk_state["allow_trade"]:
                    continue

                trade_risk_dollars = self.account_size * (risk_state["risk_pct"] / 100.0)
                pnl_dollars = r * trade_risk_dollars
                equity += pnl_dollars
                day_trades += 1
                total_trades_taken += 1

                if equity > peak_equity:
                    peak_equity = equity

                # Day-Lock: lock out remainder of day if trade is a loss (Mateo circuit breaker)
                if pnl_dollars < 0:
                    day_locked = True

                # Check if profit target reached
                if equity >= target_equity:
                    passed_count += 1
                    days_to_pass.append(cur_day)
                    trades_to_pass.append(total_trades_taken)
                    break

        p1 = passed_count / n_paths
        f1 = (breached_daily_count + breached_max_count) / n_paths
        pass_rate = p1 * 100.0
        daily_breach_rate = (breached_daily_count / n_paths) * 100.0
        max_breach_rate = (breached_max_count / n_paths) * 100.0
        ruin_rate = f1 * 100.0

        median_days = int(np.median(days_to_pass)) if days_to_pass else self.max_days
        median_trades = int(np.median(trades_to_pass)) if trades_to_pass else self.max_trades_horizon

        # Compute Multi-Account Ladder (k in 1..8)
        ladder = []
        prev_pass_p = 0.0
        recommended_k = 1
        found_rec = False

        for k in range(1, 9):
            pk = 1.0 - ((1.0 - p1) ** k) if p1 < 1.0 else 1.0
            fk = f1 ** k
            marginal_boost = pk - prev_pass_p
            prev_pass_p = pk

            ladder.append({
                "account_count": k,
                "pass_probability_pct": round(pk * 100.0, 1),
                "break_risk_pct": round(fk * 100.0, 2),
                "marginal_boost_pct": round(marginal_boost * 100.0, 1),
            })

            # Institutional recommendation rule:
            # First k where pass probability >= 95% OR marginal boost < 2.0% (diminishing returns)
            if not found_rec and (pk >= 0.95 or marginal_boost < 0.02):
                recommended_k = k
                found_rec = True

        if not found_rec:
            recommended_k = min(4, 8)

        return {
            "total_paths_simulated": n_paths,
            "target_profit_pct": self.target_profit_pct,
            "account_size": self.account_size,
            "max_calendar_days": self.max_days,
            "pass_rate_pct": round(pass_rate, 2),
            "ruin_rate_pct": round(ruin_rate, 2),
            "daily_breach_rate_pct": round(daily_breach_rate, 2),
            "max_breach_rate_pct": round(max_breach_rate, 2),
            "median_days_to_target": median_days,
            "median_trades_to_target": median_trades,
            "passed_prop_simulation": (pass_rate >= 75.0) and (ruin_rate <= 1.0),
            "single_account_pass_probability": round(p1, 4),
            "single_account_break_risk": round(f1, 4),
            "recommended_accounts": recommended_k,
            "account_ladder": ladder,
        }
