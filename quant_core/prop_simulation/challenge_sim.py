"""
quant_core.prop_simulation.challenge_sim
Prop-Firm Evaluation & Funded Challenge Stopping-Time Multi-Path Simulator.
Protocol v5.0 & Mateo Conti Framework Certified.

Directives:
- Simulates independent stopping-time challenge trajectories (default 5,000 paths).
- FIRM-PROFILE-DRIVEN (audit D-06 / F-15): target, drawdown limits, trade
  horizon and sizing come from a firm profile, never from retail defaults.
  The old defaults (8.0% target, 200-trade horizon, % of nominal sizing)
  modelled the retail grind Mateo's doctrine condemns and are removed.
  Default profile is the Mateo Sprint profile (target +3.0%,
  buffer-fraction sizing, 60-trade simulation cap — a cap, not the
  4-12 trade doctrine velocity target, which is judged from the
  trades-to-pass distribution); firm examples (+3% AquaFunded,
  +4% Atmos Nova) live in the firm profile, per quant_constants.yaml
  mateo.lifecycle.eval_target = "firm_profile_driven".
- BUFFER-BASED SIZING (audit D-07 single spec): risk per trade =
  risk_fraction_of_buffer x remaining trailing buffer x thermostat tier.
  Legacy nominal sizing (% of account) remains available only when the
  caller explicitly passes base_risk_pct; it is never the default.
- SEEDED RNG (audit 3.1 / F-7): all randomness flows from
  numpy.random.default_rng(seed), seed default 20261027
  (quant_constants.yaml statistics.bootstrap_seed). Same inputs + same
  seed => identical output.
- Integrates DrawdownRiskThermostat to throttle exposure in drawdowns.
- Implements Intraday 1-Loss Day-Lock circuit breaker.
- Generates dynamic multi-account pass ladder (k in 1..8) with marginal
  boost and optimal fleet size, plus the trades-to-pass distribution.
- Scope note (plan §33): per-strategy simulation output is reported,
  non-gating evidence. Prop-firm pass/fail gates apply at cluster level.
"""

from typing import Dict, Any, List, Union, Optional
import numpy as np
from .risk_thermostat import DrawdownRiskThermostat


# Firm profiles. Values are EXAMPLES traced to audit part4 / doctrine doc;
# a production run must pass the verified firm profile for the actual firm
# (check last_verified, orchestrator session checklist). Unknown profile
# names fail closed (ValueError) rather than silently defaulting.
FIRM_PROFILES: Dict[str, Dict[str, Any]] = {
    "mateo_sprint": {
        "target_profit_pct": 3.0,          # AquaFunded example; Atmos Nova example is 4.0
        "daily_dd_limit_pct": 3.0,
        "max_dd_limit_pct": 5.0,
        # Simulation CAP, not the doctrine velocity target (4-12 trades,
        # quant_constants mateo.sprint.trades_to_target). Truncating paths
        # at 12 would hide the trades-to-pass distribution; velocity is
        # judged from that distribution against the [4, 12] band. Note:
        # at 8%-of-buffer sizing a 0.533R/70%WR edge needs ~38 median
        # trades to +3% (measured) — the D-07 sizing/velocity tension is
        # surfaced by this distribution, not hidden by the cap.
        "max_trades_horizon": 60,
        "risk_fraction_of_buffer": 0.08,   # quant_constants mateo.sizing Sprint
        "avg_trades_per_month": 20,        # -> 1 trade/day with DAY_LOCK
        "pass_hurdle_pct": 75.0,
        "ruin_hurdle_pct": 1.0,
    },
}

DEFAULT_FIRM_PROFILE = "mateo_sprint"
DEFAULT_SEED = 20261027  # quant_constants.yaml statistics.bootstrap_seed


def _resolve_profile(
    firm_profile: Optional[Union[str, Dict[str, Any]]],
    overrides: Dict[str, Any],
) -> Dict[str, Any]:
    """Resolve effective parameters: profile first, explicit overrides win."""
    if firm_profile is None:
        profile = dict(FIRM_PROFILES[DEFAULT_FIRM_PROFILE])
    elif isinstance(firm_profile, str):
        if firm_profile not in FIRM_PROFILES:
            raise ValueError(
                f"Unknown firm profile {firm_profile!r}; known: {sorted(FIRM_PROFILES)}. "
                "Pass a profile dict for a custom firm (fail-closed, no silent default)."
            )
        profile = dict(FIRM_PROFILES[firm_profile])
    elif isinstance(firm_profile, dict):
        profile = dict(FIRM_PROFILES[DEFAULT_FIRM_PROFILE])
        profile.update(firm_profile)
    else:
        raise ValueError(f"firm_profile must be str, dict or None, got {type(firm_profile).__name__}")
    for key, value in overrides.items():
        if value is not None:
            profile[key] = value
    return profile


class PropChallengeSimulator:
    """Simulates multi-path prop firm challenge evaluations and multi-account stopping times."""

    def __init__(
        self,
        trade_pnls_r: Union[List[float], np.ndarray],
        account_size: float = 100000.0,
        firm_profile: Optional[Union[str, Dict[str, Any]]] = None,
        seed: int = DEFAULT_SEED,
        # Profile-driven parameters (None = take from firm profile).
        target_profit_pct: Optional[float] = None,
        daily_dd_limit_pct: Optional[float] = None,
        max_dd_limit_pct: Optional[float] = None,
        max_trades_horizon: Optional[int] = None,
        risk_fraction_of_buffer: Optional[float] = None,
        avg_trades_per_month: Optional[int] = None,
        # Legacy nominal sizing (% of account). Explicit opt-in only.
        base_risk_pct: Optional[float] = None,
        max_days: Optional[int] = None,
        unlimited_days: bool = True,
    ):
        profile = _resolve_profile(
            firm_profile,
            {
                "target_profit_pct": target_profit_pct,
                "daily_dd_limit_pct": daily_dd_limit_pct,
                "max_dd_limit_pct": max_dd_limit_pct,
                "max_trades_horizon": max_trades_horizon,
                "risk_fraction_of_buffer": risk_fraction_of_buffer,
                "avg_trades_per_month": avg_trades_per_month,
            },
        )
        self.pnls_r = np.asarray(trade_pnls_r, dtype=float)
        self.account_size = account_size
        self.firm_profile = profile
        self.seed = int(seed)
        self.target_profit_pct = float(profile["target_profit_pct"])
        self.daily_dd_limit_pct = float(profile["daily_dd_limit_pct"])
        self.max_dd_limit_pct = float(profile["max_dd_limit_pct"])
        self.max_trades_horizon = int(profile["max_trades_horizon"])
        self.risk_fraction_of_buffer = float(profile["risk_fraction_of_buffer"])
        self.trades_per_month = int(profile["avg_trades_per_month"])
        self.max_days = max_days if max_days is not None else (30 if not unlimited_days else 100)
        self.unlimited_days = unlimited_days
        # Sizing mode: buffer-fraction (canonical) unless legacy nominal requested.
        self.base_risk_pct = base_risk_pct
        self.sizing_mode = "nominal_legacy" if base_risk_pct is not None else "buffer_fraction"
        # Thermostat base is a pure tier scaler in buffer mode (100 -> risk_pct == tier x 100).
        thermostat_base = float(base_risk_pct) if base_risk_pct is not None else 100.0
        self.thermostat = DrawdownRiskThermostat(base_risk_pct=thermostat_base)
        self._thermostat_base = thermostat_base

    def _trade_risk_dollars(self, equity: float, peak_equity: float, risk_state: Dict[str, Any]) -> float:
        """Risk dollars for the next trade under the active sizing mode."""
        if self.sizing_mode == "nominal_legacy":
            return self.account_size * (float(risk_state["risk_pct"]) / 100.0)
        tier_multiplier = float(risk_state["risk_pct"]) / self._thermostat_base if self._thermostat_base else 0.0
        trailing_floor = peak_equity * (1.0 - self.max_dd_limit_pct / 100.0)
        remaining_buffer = max(0.0, equity - trailing_floor)
        return remaining_buffer * self.risk_fraction_of_buffer * tier_multiplier

    def simulate_paths(self, n_paths: int = 5000) -> Dict[str, Any]:
        """Executes stopping-time challenge trajectories with Day-Lock and multi-account ladders."""
        if len(self.pnls_r) < 10:
            return {"error": "Insufficient trade count (< 10)", "pass_rate_pct": 0.0}

        rng = np.random.default_rng(self.seed)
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

            # Bootstrap trade sequence up to horizon (seeded, reproducible)
            sampled_indices = rng.integers(0, n_trades, size=self.max_trades_horizon)
            sampled_r = self.pnls_r[sampled_indices]
            # Add execution slippage noise (mean 1.0, std 0.08)
            sampled_r = sampled_r * rng.normal(1.0, 0.08, size=len(sampled_r))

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

                trade_risk_dollars = self._trade_risk_dollars(equity, peak_equity, risk_state)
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
        p90_trades = int(np.percentile(trades_to_pass, 90)) if trades_to_pass else self.max_trades_horizon
        p90_days = int(np.percentile(days_to_pass, 90)) if days_to_pass else self.max_days
        mean_trades = round(float(np.mean(trades_to_pass)), 2) if trades_to_pass else float(self.max_trades_horizon)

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

        pass_hurdle = float(self.firm_profile.get("pass_hurdle_pct", 75.0))
        ruin_hurdle = float(self.firm_profile.get("ruin_hurdle_pct", 1.0))

        return {
            "total_paths_simulated": n_paths,
            "seed": self.seed,
            "sizing_mode": self.sizing_mode,
            "risk_fraction_of_buffer": self.risk_fraction_of_buffer,
            "max_trades_horizon": self.max_trades_horizon,
            "target_profit_pct": self.target_profit_pct,
            "account_size": self.account_size,
            "max_calendar_days": self.max_days,
            "pass_rate_pct": round(pass_rate, 2),
            "ruin_rate_pct": round(ruin_rate, 2),
            "daily_breach_rate_pct": round(daily_breach_rate, 2),
            "max_breach_rate_pct": round(max_breach_rate, 2),
            "median_days_to_target": median_days,
            "median_trades_to_target": median_trades,
            "mean_trades_to_target": mean_trades,
            "p90_trades_to_target": p90_trades,
            "p90_days_to_target": p90_days,
            "trades_to_pass_distribution": {
                "median": median_trades,
                "mean": mean_trades,
                "p90": p90_trades,
                "n_passed_paths": passed_count,
            },
            "passed_prop_simulation": (pass_rate >= pass_hurdle) and (ruin_rate <= ruin_hurdle),
            "pass_hurdle_pct": pass_hurdle,
            "ruin_hurdle_pct": ruin_hurdle,
            "single_account_pass_probability": round(p1, 4),
            "single_account_break_risk": round(f1, 4),
            "recommended_accounts": recommended_k,
            "account_ladder": ladder,
        }
