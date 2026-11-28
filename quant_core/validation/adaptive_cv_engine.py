"""
quant_core.validation.adaptive_cv_engine
Stage 4: Adaptive Cross-Validation Topologies (T1, T2, T3) Engine.

Topology by expected trades/year: T1 >= 120, T2 60-120, T3 < 60.
(T3 is labelled CPCV-pooling in legacy docs; no CPCV/PBO is computed here —
the label only selects the low-frequency fold scheme in the pipeline.)

Pooled OOS hurdles (AND-gates, thresholds from quant_constants.yaml):
  * WFE = pooled OOS mean R / pooled IS mean R >= 0.50
  * OOS PF >= 1.15
  * Fold consistency >= 0.67 (constants; supersedes legacy 0.70)
  * Day-block bootstrap lower 90% CI of mean R > 0 (10k, spec seed)
  * Pooled OOS trades >= min_trades_promotion_oos (100) else LOW_N fail
"""

from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from quant_core.validation.bootstrap import bootstrap_expectancy_ci
from quant_core.quant_constants import (
    BOOTSTRAP_RESAMPLES,
    FOLD_POSITIVE_MIN,
    MIN_TRADES_PROMOTION_OOS,
    SEED,
    WFE_MIN,
)


class AdaptiveCVEngine:
    def __init__(
        self,
        t1_min_trades: int = 120,
        t2_min_trades: int = 60,
        oos_pf_min: float = 1.15,
        wfe_min: float = WFE_MIN,
        fold_consistency_min: float = FOLD_POSITIVE_MIN,
        min_oos_trades: int = MIN_TRADES_PROMOTION_OOS,
    ):
        self.t1_min_trades = t1_min_trades
        self.t2_min_trades = t2_min_trades
        self.oos_pf_min = oos_pf_min
        self.wfe_min = wfe_min
        self.fold_consistency_min = fold_consistency_min
        self.min_oos_trades = min_oos_trades

    def select_topology(self, expected_trades_per_year: float) -> str:
        """Chooses topology strictly based on trade frequency."""
        if expected_trades_per_year >= self.t1_min_trades:
            return "T1"
        elif expected_trades_per_year >= self.t2_min_trades:
            return "T2"
        else:
            return "T3"

    def evaluate_cv_results(
        self,
        topology: str,
        is_trades_R: np.ndarray,
        oos_trades_R: np.ndarray,
        fold_results: List[Dict[str, Any]],
        random_seed: int = SEED,
        oos_timestamps: Optional[Sequence[Any]] = None,
        bootstrap_runs: int = BOOTSTRAP_RESAMPLES,
    ) -> Dict[str, Any]:
        """Evaluates pooled out-of-sample hurdles across folds (AND-gates)."""
        is_trades_R = np.asarray(is_trades_R, dtype=float)
        oos_trades_R = np.asarray(oos_trades_R, dtype=float)
        n_is = len(is_trades_R)
        n_oos = len(oos_trades_R)
        reason_codes: List[str] = []

        mean_is = float(np.mean(is_trades_R)) if n_is > 0 else 0.0
        mean_oos = float(np.mean(oos_trades_R)) if n_oos > 0 else 0.0

        # Canonical WFE: pooled OOS mean R / pooled IS mean R
        wfe = (mean_oos / mean_is) if mean_is > 0 else 0.0
        if mean_is <= 0:
            reason_codes.append("WFE_UNKNOWN_NONPOSITIVE_IS_MEAN")
        elif wfe < self.wfe_min:
            reason_codes.append(f"WFE_{wfe:.2f}_LT_{self.wfe_min}")

        pos_sum = float(np.sum(oos_trades_R[oos_trades_R > 0])) if n_oos > 0 else 0.0
        neg_sum = float(np.abs(np.sum(oos_trades_R[oos_trades_R < 0]))) if n_oos > 0 else 0.0
        oos_pf = (pos_sum / neg_sum) if neg_sum > 0 else (999.0 if pos_sum > 0 else 0.0)

        if oos_pf < self.oos_pf_min:
            reason_codes.append(f"OOS_PF_{oos_pf:.2f}_LT_{self.oos_pf_min}")

        num_folds = len(fold_results)
        pos_folds = sum(1 for f in fold_results if f.get("oos_mean_R", 0.0) > 0)
        fold_consistency = pos_folds / num_folds if num_folds > 0 else 0.0

        if num_folds == 0:
            reason_codes.append("NO_FOLDS_EVALUATED")
        elif fold_consistency < self.fold_consistency_min:
            reason_codes.append(
                f"FOLD_CONSISTENCY_{fold_consistency:.2f}_LT_{self.fold_consistency_min}"
            )

        if n_oos < self.min_oos_trades:
            reason_codes.append(f"LOW_N_OOS_TRADES_{n_oos}_LT_{self.min_oos_trades}")

        boot = bootstrap_expectancy_ci(
            oos_trades_R,
            timestamps=oos_timestamps,
            n_resamples=bootstrap_runs,
            seed=random_seed,
            ci_level=0.90,
        )
        ci_lower = float(boot["ci_lower"])
        ci_upper = float(boot["ci_upper"])

        if ci_lower <= 0:
            reason_codes.append("OOS_BOOTSTRAP_CI_INCLUDES_ZERO")

        passed = len(reason_codes) == 0

        return {
            "passed": passed,
            "topology": topology,
            "total_is_trades": n_is,
            "total_oos_trades": n_oos,
            "is_mean_R": round(mean_is, 4),
            "oos_mean_R": round(mean_oos, 4),
            "wfe": round(wfe, 4),
            "oos_pf": round(oos_pf, 2),
            "fold_consistency": round(fold_consistency, 2),
            "ci_lower": round(ci_lower, 4),
            "ci_upper": round(ci_upper, 4),
            "bootstrap_method": boot["method"],
            "fold_results": fold_results,
            "reason_codes": reason_codes,
        }
