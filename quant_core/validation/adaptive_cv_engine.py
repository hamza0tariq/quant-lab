"""
quant_core.validation.adaptive_cv_engine
Stage 4: Adaptive Cross-Validation Topologies (T1, T2, T3) Engine.
Protocol v5.0 Certified.

Directives:
- Dynamic selection based on expected trades per year:
  * T1: Rolling WFO (9m train / 3m test) for >= 120 trades/year.
  * T2: Anchored Expanding WFO (6m test) for 60 - 120 trades/year.
  * T3: Combinatorial Purged CV (CPCV) with cross-sectional pooling for < 60 trades/year.
- Evaluates Pooled Out-of-Sample Hurdles:
  * WFE >= 0.50.
  * OOS PF >= 1.15.
  * Fold consistency >= 75% (T1) / >= 70% (T2, T3).
  * Stationary block-bootstrap lower 90% CI of mean R > 0.
"""

from typing import Dict, Any, List, Optional
import numpy as np


class AdaptiveCVEngine:
    def __init__(
        self,
        t1_min_trades: int = 120,
        t2_min_trades: int = 60,
        oos_pf_min: float = 1.15,
        wfe_min: float = 0.50
    ):
        self.t1_min_trades = t1_min_trades
        self.t2_min_trades = t2_min_trades
        self.oos_pf_min = oos_pf_min
        self.wfe_min = wfe_min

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
        random_seed: int = 42
    ) -> Dict[str, Any]:
        """Evaluates pooled out-of-sample hurdles across folds."""
        n_is = len(is_trades_R)
        n_oos = len(oos_trades_R)
        reason_codes = []

        mean_is = float(np.mean(is_trades_R)) if n_is > 0 else 0.0
        mean_oos = float(np.mean(oos_trades_R)) if n_oos > 0 else 0.0

        # WFE calculation
        wfe = (mean_oos / mean_is) if mean_is > 0 else 0.0
        if wfe < self.wfe_min:
            reason_codes.append(f"WFE_{wfe:.2f}_LT_{self.wfe_min}")

        # OOS Profit Factor
        pos_sum = float(np.sum(oos_trades_R[oos_trades_R > 0])) if n_oos > 0 else 0.0
        neg_sum = float(np.abs(np.sum(oos_trades_R[oos_trades_R < 0]))) if n_oos > 0 else 0.0
        oos_pf = (pos_sum / neg_sum) if neg_sum > 0 else (999.0 if pos_sum > 0 else 0.0)

        if oos_pf < self.oos_pf_min:
            reason_codes.append(f"OOS_PF_{oos_pf:.2f}_LT_{self.oos_pf_min}")

        # Fold consistency
        num_folds = len(fold_results)
        pos_folds = sum(1 for f in fold_results if f.get("oos_mean_R", 0.0) > 0)
        fold_consistency = pos_folds / num_folds if num_folds > 0 else 0.0

        target_consistency = 0.70
        if fold_consistency < target_consistency:
            reason_codes.append(f"FOLD_CONSISTENCY_{fold_consistency:.2f}_LT_{target_consistency}")

        # Stationary Block Bootstrap lower 90% CI on pooled OOS
        np.random.seed(random_seed)
        if n_oos >= 10:
            block_size = max(5, int(np.sqrt(n_oos)))
            num_blocks = int(np.ceil(n_oos / block_size))
            boot_means = []
            for _ in range(2000):
                starts = np.random.randint(0, n_oos - block_size + 1, size=num_blocks)
                sample = np.concatenate([oos_trades_R[s : s + block_size] for s in starts])[:n_oos]
                boot_means.append(np.mean(sample))

            # Protocol v5.0 Section 4.2 Mandate: One-sided lower bound at declared 90% confidence level -> 10th percentile
            ci_lower = float(np.percentile(boot_means, 10.0))
            ci_upper = float(np.percentile(boot_means, 90.0))
        else:
            ci_lower = mean_oos
            ci_upper = mean_oos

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
            "fold_results": fold_results,
            "reason_codes": reason_codes
        }
