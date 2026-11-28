"""
quant_core.validation.quant_constants (compatibility shim)
The canonical loader lives at quant_core.quant_constants (moved to avoid
a metrics <-> validation circular import). This module re-exports it.
"""

from quant_core.quant_constants import *  # noqa: F401,F403
from quant_core.quant_constants import (  # noqa: F401
    BOOTSTRAP_RESAMPLES,
    CI_LEVEL_PROMOTION,
    CI_LEVEL_SCREEN,
    DSR_MIN_PROBABILITY,
    FOLD_POSITIVE_MIN,
    LAB_ROOT,
    MIN_TRADES_BASELINE,
    MIN_TRADES_BASELINE_DAILY,
    MIN_TRADES_PROMOTION_OOS,
    PLATEAU_MIN_RATIO,
    PLATEAU_NEIGHBORHOOD,
    SEED,
    VAULT_STATUS,
    WFE_MIN,
    lab_root,
    load_constants,
)
