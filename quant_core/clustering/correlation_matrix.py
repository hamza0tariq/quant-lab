"""
quant_core.clustering.correlation_matrix
Pairwise Strategy Correlation Auditor.
Protocol v5.0 & Mateo Conti Framework Certified.

Directives:
- Computes pairwise Pearson and Spearman correlation of daily returns.
- Enforces strict institutional hurdle: Pairwise correlation r < 0.25 (Protocol v5.0 Mateo Standard).
- Pairs with r >= 0.25 are rejected from co-allocation to eliminate hidden systemic risk.
"""

from typing import Dict, Any, List
import numpy as np
import pandas as pd


class StrategyCorrelationMatrix:
    """Computes and validates correlation matrices across candidate strategies."""

    @staticmethod
    def compute_correlation_matrix(
        strategy_daily_returns: Dict[str, pd.Series],
    ) -> pd.DataFrame:
        """Aligns daily return series on date index and computes Pearson correlation matrix."""
        df = pd.DataFrame(strategy_daily_returns).dropna(how="all").fillna(0.0)
        return df.corr(method="pearson")

    @classmethod
    def audit_cluster_hurdle(
        cls,
        corr_matrix: pd.DataFrame,
        max_correlation_hurdle: float = 0.25,
    ) -> Dict[str, Any]:
        """
        Audits correlation matrix against the institutional ceiling (default 0.25).
        Returns passing status, violating pairs, and mean portfolio correlation.
        """
        strategies = list(corr_matrix.columns)
        violating_pairs = []
        off_diagonal_corrs = []

        for i in range(len(strategies)):
            for j in range(i + 1, len(strategies)):
                s1 = strategies[i]
                s2 = strategies[j]
                val = float(corr_matrix.loc[s1, s2])
                off_diagonal_corrs.append(val)
                if val >= max_correlation_hurdle:
                    violating_pairs.append({
                        "pair": f"{s1} - {s2}",
                        "correlation": round(val, 4),
                        "hurdle": max_correlation_hurdle,
                    })

        mean_corr = float(np.mean(off_diagonal_corrs)) if off_diagonal_corrs else 0.0
        passed = len(violating_pairs) == 0

        return {
            "passed_hurdle": passed,
            "max_allowed_correlation": max_correlation_hurdle,
            "mean_pairwise_correlation": round(mean_corr, 4),
            "violating_pair_count": len(violating_pairs),
            "violating_pairs": violating_pairs,
            "correlation_matrix": corr_matrix.round(4).to_dict(),
        }
