"""
quant_core.monte_carlo.cvar_engine
Conditional Value at Risk (CVaR) & Expected Shortfall Engine.
Protocol v3.0 Certified.
"""

from typing import Dict, Any, List, Union
import numpy as np


class CVAREngine:
    """Calculates tail loss distributions, CVaR at 95%, 99%, and 99.9%."""

    @staticmethod
    def compute_tail_spectrum(losses_pct: Union[List[float], np.ndarray]) -> Dict[str, float]:
        losses = np.sort(np.asarray(losses_pct, dtype=float))
        n = len(losses)
        if n == 0:
            return {"var_95": 0.0, "cvar_95": 0.0, "var_99": 0.0, "cvar_99": 0.0, "var_99_9": 0.0, "cvar_99_9": 0.0}

        def _get_var_cvar(conf: float) -> (float, float):
            idx = min(int(np.floor(conf * n)), n - 1)
            var_val = float(losses[idx])
            tail = losses[idx:]
            cvar_val = float(np.mean(tail)) if len(tail) > 0 else var_val
            return var_val, cvar_val

        v95, cv95 = _get_var_cvar(0.95)
        v99, cv99 = _get_var_cvar(0.99)
        v999, cv999 = _get_var_cvar(0.999)

        return {
            "var_95": round(v95, 4),
            "cvar_95": round(cv95, 4),
            "var_99": round(v99, 4),
            "cvar_99": round(cv99, 4),
            "var_99_9": round(v999, 4),
            "cvar_99_9": round(cv999, 4),
        }
