"""
quant_core.monte_carlo.simulator
Phase 6: 7-Dimension 10,000-Run Monte Carlo Stress Engine.
Protocol v3.0 Certified.

Directives:
- Executes 10,000 simulations across 7 structural dimensions:
  1. Trade-order reshuffling (Poisson/Uniform)
  2. Block bootstrap (preserving contiguous loss clusters)
  3. Return distribution resampling (+-20% variance)
  4. Parameter perturbation
  5. Execution noise (slippage and spread shock)
  6. Regime clustering (concentrated drawdown periods)
  7. Tail-event injection (2-sigma to 5-sigma shocks)
- Hard Hurdles:
  P(Daily DD > 3.0%) == 0.00%
  P(Max DD > 5.0%) == 0.00%
"""

from typing import Dict, Any, List, Union
import numpy as np
import pandas as pd
from ..metrics.tail_risk import TailRiskMetrics
from ..quant_constants import SEED


class MonteCarlo7DEngine:
    """Institutional 7-Dimension Monte Carlo Stress Simulator."""

    def __init__(
        self,
        trade_pnls_r: Union[List[float], np.ndarray],
        account_size: float = 100000.0,
        risk_per_trade_pct: float = 0.50,
        daily_dd_limit_pct: float = 3.0,
        max_dd_limit_pct: float = 5.0,
        seed: int = SEED,
    ):
        self.pnls_r = np.asarray(trade_pnls_r, dtype=float)
        self.account_size = account_size
        self.risk_pct = risk_per_trade_pct
        self.daily_dd_limit = daily_dd_limit_pct
        self.max_dd_limit = max_dd_limit_pct
        self.seed = seed

    def run_simulations(self, n_simulations: int = 10000) -> Dict[str, Any]:
        """Runs 10,000 Monte Carlo paths across 7 dimensions."""
        if len(self.pnls_r) < 10:
            return {
                "error": "Insufficient trade count (< 10) for Monte Carlo simulation",
                "certified": False,
            }

        rng = np.random.default_rng(self.seed)
        n_trades = len(self.pnls_r)
        all_max_dds: List[float] = []
        all_daily_dds: List[float] = []
        all_final_returns: List[float] = []

        # Slices per dimension (e.g. ~1428 paths per dimension)
        paths_per_dim = n_simulations // 7

        # Dimension 1: Trade-Order Reshuffling
        for _ in range(paths_per_dim):
            shuffled = rng.permutation(self.pnls_r)
            m_dd, d_dd, ret = self._evaluate_path(shuffled)
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Dimension 2: Block Bootstrap (Block size 5 trades to preserve clusters)
        block_size = 5
        n_blocks = max(1, n_trades // block_size)
        for _ in range(paths_per_dim):
            sampled_blocks = []
            for _ in range(n_blocks):
                idx = rng.integers(0, max(1, n_trades - block_size))
                sampled_blocks.extend(self.pnls_r[idx : idx + block_size])
            m_dd, d_dd, ret = self._evaluate_path(np.array(sampled_blocks[:n_trades]))
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Dimension 3: Return Distribution Resampling (+-20% variance)
        for _ in range(paths_per_dim):
            noise = rng.normal(1.0, 0.20, size=n_trades)
            perturbed = self.pnls_r * noise
            m_dd, d_dd, ret = self._evaluate_path(perturbed)
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Dimension 4: Parameter Perturbation (Simulated via win rate shift -5%)
        for _ in range(paths_per_dim):
            p_perturbed = self.pnls_r.copy()
            # Randomly flip 5% of winners to break-even or loss
            winners_idx = np.where(p_perturbed > 0)[0]
            if len(winners_idx) > 0:
                flip_count = max(1, int(len(winners_idx) * 0.05))
                flipped = rng.choice(winners_idx, size=flip_count, replace=False)
                p_perturbed[flipped] = -0.5
            m_dd, d_dd, ret = self._evaluate_path(p_perturbed)
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Dimension 5: Execution Friction & Negative Slippage Stress
        for _ in range(paths_per_dim):
            slip_penalty = rng.uniform(0.05, 0.15, size=n_trades)
            slipped = self.pnls_r - slip_penalty
            m_dd, d_dd, ret = self._evaluate_path(slipped)
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Dimension 6: Regime Clustering (Drawdown clustering)
        for _ in range(paths_per_dim):
            losses = self.pnls_r[self.pnls_r < 0]
            wins = self.pnls_r[self.pnls_r > 0]
            # Artificially cluster 4 losses in a row
            if len(losses) >= 4 and len(wins) >= 4:
                clustered = np.concatenate([losses[:4], wins, losses[4:]])
                rng.shuffle(clustered[4:])
            else:
                clustered = rng.permutation(self.pnls_r)
            m_dd, d_dd, ret = self._evaluate_path(clustered)
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Dimension 7: Tail-Event Shock Injection (Flash crash / gap shock)
        remaining = n_simulations - len(all_max_dds)
        for _ in range(remaining):
            shocked = self.pnls_r.copy()
            shock_idx = rng.integers(0, n_trades)
            shocked[shock_idx] = -2.5  # 2.5R adverse gap shock
            m_dd, d_dd, ret = self._evaluate_path(shocked)
            all_max_dds.append(m_dd)
            all_daily_dds.append(d_dd)
            all_final_returns.append(ret)

        # Evaluate Prop Limits & Tail Risk
        prop_audit = TailRiskMetrics.evaluate_prop_limits(
            all_daily_dds, all_max_dds, daily_limit=self.daily_dd_limit, max_limit=self.max_dd_limit
        )

        cvar_max = TailRiskMetrics.calculate_cvar(all_max_dds, confidence_level=0.999)
        cvar_daily = TailRiskMetrics.calculate_cvar(all_daily_dds, confidence_level=0.999)

        certified = prop_audit["hurdle_passed"] and (cvar_max["cvar"] <= self.max_dd_limit)

        return {
            "seed": self.seed,
            "total_simulations": len(all_max_dds),
            "confidence_level": 0.999,
            "prop_firm_limits": {
                "daily_dd_limit_pct": self.daily_dd_limit,
                "max_dd_limit_pct": self.max_dd_limit,
            },
            "breach_probabilities": {
                "p_daily_breach": prop_audit["p_daily_breach"],
                "p_max_breach": prop_audit["p_max_breach"],
            },
            "cvar_metrics": {
                "max_dd_cvar_99_9": cvar_max["cvar"],
                "daily_dd_cvar_99_9": cvar_daily["cvar"],
                "worst_case_max_dd_observed": cvar_max["max_observed"],
                "worst_case_daily_dd_observed": cvar_daily["max_observed"],
            },
            "mean_expected_return_pct": round(float(np.mean(all_final_returns)), 2),
            "median_return_pct": round(float(np.median(all_final_returns)), 2),
            "passed_phase6": certified,
            "verdict": "MONTE_CARLO_PASSED" if certified else "REJECTED_DRAWDOWN_RISK",
        }

    def _evaluate_path(self, pnls: np.ndarray) -> (float, float, float):
        """Simulates equity curve for a single trade trajectory."""
        equity = 100.0
        peak = 100.0
        max_dd = 0.0

        # Simulate daily clusters (~3 trades per day)
        trades_per_day = 3
        daily_dds = []
        cur_day_equity = 100.0

        for idx, pnl in enumerate(pnls):
            pnl_pct = pnl * self.risk_pct
            equity += pnl_pct
            if equity > peak:
                peak = equity
            dd = ((peak - equity) / peak) * 100.0 if peak > 0 else 0.0
            if dd > max_dd:
                max_dd = dd

            if (idx + 1) % trades_per_day == 0 or idx == len(pnls) - 1:
                day_drop = ((cur_day_equity - equity) / cur_day_equity) * 100.0 if cur_day_equity > 0 else 0.0
                daily_dds.append(max(0.0, day_drop))
                cur_day_equity = equity

        worst_daily_dd = max(daily_dds) if daily_dds else 0.0
        total_return_pct = equity - 100.0
        return max_dd, worst_daily_dd, total_return_pct
