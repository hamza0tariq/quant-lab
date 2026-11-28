"""
quant_core.validation.anti_overfitting
Anti-Curve-Fitting & Statistical Overfitting Validation Engine.

Implements (single canonical implementations live in dsr.py / bootstrap.py):
1. Deflated Sharpe Ratio (DSR >= 0.95 from constants) — Bailey & Lopez de
   Prado, fed the measured OOS Sharpe, cross-trial Var[SR], measured
   skew/kurtosis/T. Missing inputs => UNKNOWN => fail (never defaults).
2. Parameter Plateau Stability (neighbourhood median >= 0.85 of optimum,
   constants). Missing neighbourhood => UNKNOWN => fail.
3. Day-block bootstrap lower CI (10,000 resamples, spec seed).
4. Long / Short symmetry from REAL directional splits only. Missing split
   => UNKNOWN (the old positive/negative-trade tautology is removed).

PBO/CPCV are NOT implemented; no claim is made for them here.
"""

from typing import Any, Dict, List, Optional

import numpy as np
import scipy.stats as stats

from quant_core.validation.bootstrap import bootstrap_expectancy_ci
from quant_core.validation.dsr import (
    cross_trial_sharpe_variance,
    deflated_sharpe_ratio,
    sharpe_moments,
)
from quant_core.quant_constants import DSR_MIN_PROBABILITY, PLATEAU_MIN_RATIO


class AntiOverfittingEngine:
    def __init__(self, dsr_min: float = DSR_MIN_PROBABILITY, plateau_min_ratio: float = PLATEAU_MIN_RATIO):
        self.dsr_min = dsr_min
        self.plateau_min_ratio = plateau_min_ratio

    @staticmethod
    def calculate_deflated_sharpe_ratio(
        observed_sr: float,
        returns: List[float],
        num_trials: int = 20,
        benchmark_sr: float = 0.0,
        var_sr_trials: Optional[float] = None,
        trial_sharpes: Optional[List[float]] = None,
    ) -> float:
        """
        Canonical DSR (see dsr.py). Cross-trial Var[SR] must be supplied
        directly or derived from trial_sharpes; if neither is available
        this raises ValueError (DSR UNKNOWN) instead of inventing a
        variance from the winner's own returns (the old bug, Q2.2).
        """
        moments = sharpe_moments(returns)
        if var_sr_trials is None:
            if trial_sharpes is None:
                raise ValueError(
                    "DSR UNKNOWN: cross-trial Var[SR] not supplied "
                    "(pass var_sr_trials or trial_sharpes from the registry)"
                )
            var_sr_trials = cross_trial_sharpe_variance(trial_sharpes)
        return round(
            deflated_sharpe_ratio(
                observed_sr=observed_sr,
                num_trials=num_trials,
                var_sr_trials=var_sr_trials,
                skewness=moments["skewness"],
                kurtosis=moments["kurtosis"],
                n_obs=moments["n_obs"],
                benchmark_sr=benchmark_sr,
            ),
            4,
        )

    def calculate_plateau_stability(
        self,
        optimal_score: float,
        neighborhood_scores: Optional[List[float]],
    ) -> Dict[str, Any]:
        """Neighbourhood median >= 0.85 x optimum (constants) and > 0."""
        if not neighborhood_scores:
            return {
                "passed": False,
                "plateau_ratio": None,
                "reason": "PLATEAU_UNKNOWN_NO_NEIGHBORHOOD_DATA",
            }
        if optimal_score is None or optimal_score <= 0:
            return {
                "passed": False,
                "plateau_ratio": None,
                "reason": "PLATEAU_UNKNOWN_NONPOSITIVE_OPTIMUM",
            }
        median_neighborhood = float(np.median(neighborhood_scores))
        ratio = round(median_neighborhood / optimal_score, 4)
        passed = bool(ratio >= self.plateau_min_ratio and median_neighborhood > 0)
        return {
            "passed": passed,
            "optimal_score": round(float(optimal_score), 4),
            "neighborhood_median": round(median_neighborhood, 4),
            "plateau_ratio": ratio,
            "reason": None if passed else f"Plateau ratio {ratio} < {self.plateau_min_ratio} hurdle (isolated spike)",
        }

    @staticmethod
    def calculate_bootstrap_expectancy_ci(
        trades_pnl: List[float],
        num_resamples: Optional[int] = None,
        confidence_level: float = 0.95,
        timestamps: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """Day-block bootstrap (10k, spec seed) via the shared bootstrap module."""
        from quant_core.quant_constants import BOOTSTRAP_RESAMPLES

        res = bootstrap_expectancy_ci(
            trades_pnl,
            timestamps=timestamps,
            n_resamples=num_resamples or BOOTSTRAP_RESAMPLES,
            ci_level=confidence_level,
        )
        return {
            "passed": res["passed"],
            "method": res["method"],
            "mean_expectancy": round(res["mean"], 4),
            "lower_bound_95": round(res["ci_lower"], 4),
            "reason": res["reason"],
        }

    @staticmethod
    def evaluate_long_short_symmetry(
        long_trades: Optional[List[float]],
        short_trades: Optional[List[float]],
    ) -> Dict[str, Any]:
        """
        Directional decomposition from real long/short trade lists.
        If either side was not supplied the result is UNKNOWN — trades are
        never split by sign as a proxy for direction (old tautology, Q5.2).
        """
        if long_trades is None or short_trades is None:
            return {
                "status": "UNKNOWN",
                "long_trades": None if long_trades is None else len(long_trades),
                "short_trades": None if short_trades is None else len(short_trades),
                "long_net_R": None,
                "short_net_R": None,
                "both_sides_profitable": None,
                "reason": "DIRECTIONAL_SPLIT_NOT_SUPPLIED",
            }
        long_profit = float(sum(long_trades)) if long_trades else 0.0
        short_profit = float(sum(short_trades)) if short_trades else 0.0
        return {
            "status": "MEASURED",
            "long_trades": len(long_trades),
            "short_trades": len(short_trades),
            "long_net_R": round(long_profit, 4),
            "short_net_R": round(short_profit, 4),
            "both_sides_profitable": bool(long_profit >= 0 and short_profit >= 0),
        }

    def audit_overfitting(
        self,
        oos_trades: List[float],
        observed_oos_sharpe: Optional[float] = None,
        num_trials_tested: int = 15,
        optimal_score: Optional[float] = None,
        neighborhood_scores: Optional[List[float]] = None,
        long_trades: Optional[List[float]] = None,
        short_trades: Optional[List[float]] = None,
        var_sr_trials: Optional[float] = None,
        trial_sharpes: Optional[List[float]] = None,
        timestamps: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """
        Unified overfitting audit. Every gate needs measured inputs;
        anything missing is UNKNOWN and fails the audit (fail-closed).
        observed_oos_sharpe defaults to the measured per-trade Sharpe of
        oos_trades when not supplied.
        """
        reasons: List[str] = []

        # DSR
        dsr: Optional[float] = None
        try:
            if observed_oos_sharpe is None:
                observed_oos_sharpe = sharpe_moments(oos_trades)["sharpe_per_trade"]
            dsr = self.calculate_deflated_sharpe_ratio(
                observed_sr=observed_oos_sharpe,
                returns=oos_trades,
                num_trials=num_trials_tested,
                var_sr_trials=var_sr_trials,
                trial_sharpes=trial_sharpes,
            )
            if dsr < self.dsr_min:
                reasons.append(f"DSR {dsr} < {self.dsr_min}")
        except ValueError as exc:
            reasons.append(f"DSR_UNKNOWN: {exc}")

        bootstrap = self.calculate_bootstrap_expectancy_ci(
            trades_pnl=oos_trades, timestamps=timestamps
        )
        if not bootstrap["passed"]:
            reasons.append(bootstrap.get("reason") or "BOOTSTRAP_FAILED")

        if optimal_score is None:
            plateau = {
                "passed": False,
                "plateau_ratio": None,
                "reason": "PLATEAU_UNKNOWN_NO_OPTIMUM_SCORE",
            }
        else:
            plateau = self.calculate_plateau_stability(
                optimal_score=optimal_score,
                neighborhood_scores=neighborhood_scores,
            )
        if not plateau["passed"]:
            reasons.append(plateau.get("reason") or "PLATEAU_FAILED")

        symmetry = self.evaluate_long_short_symmetry(
            long_trades=long_trades, short_trades=short_trades
        )

        passed_all = bool(
            dsr is not None and dsr >= self.dsr_min and bootstrap["passed"] and plateau["passed"]
        )

        return {
            "passed_overfit_certification": passed_all,
            "deflated_sharpe_ratio": dsr,
            "dsr_hurdle": self.dsr_min,
            "dsr_hurdle_passed": bool(dsr is not None and dsr >= self.dsr_min),
            "bootstrap_confidence": bootstrap,
            "plateau_stability": plateau,
            "long_short_symmetry": symmetry,
            "rejection_reasons": reasons,
        }
