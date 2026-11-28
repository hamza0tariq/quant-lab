"""
quant_core.quant_constants
Single loader for numeric policy constants.

Source of truth: skills/_shared/quant_constants.yaml (its header states it
wins over any SKILL.md on conflict). Values are read from that file when it
exists; the fallbacks below mirror the file as of version 2026-10-27 and are
used only when the file cannot be found/parsed. No gate threshold may be
hardcoded elsewhere in quant_core — import from here.

Lab root resolution (F-3): QUANT_LAB_ROOT env var, else the repository root
derived from this file's location. Never a hardcoded user profile path.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict


def lab_root() -> Path:
    """Resolve the quant lab root: $QUANT_LAB_ROOT or repo root from __file__."""
    env = os.environ.get("QUANT_LAB_ROOT")
    if env:
        return Path(env).expanduser()
    # quant_core/quant_constants.py -> parents[1] is repo root
    return Path(__file__).resolve().parents[1]


LAB_ROOT: Path = lab_root()

# Fallbacks mirror skills/_shared/quant_constants.yaml @ 2026-10-27.
_FALLBACK: Dict[str, Any] = {
    "statistics": {
        "min_trades_baseline": 100,
        "min_trades_baseline_daily_tf": 40,
        "min_trades_promotion_oos": 100,
        "ci_level_screen": 0.90,
        "ci_level_promotion": 0.95,
        "dsr_min_probability": 0.95,
        "bootstrap_resamples": 10000,
        "bootstrap_seed": 20261027,
        "wfo_wfe_min": 0.50,
        "wfo_min_positive_folds_fraction": 0.67,
        "plateau_neighborhood": 0.20,
        "plateau_min_ratio": 0.85,
    },
    "data_governance": {
        "lab_start": "2022-01-01",
        "lab_end": "2025-12-31",
        "vault_status": "CONSUMED",
    },
    "monte_carlo": {
        "runs_tail": 100000,
        "edge_haircut_selection_bias": 0.50,
        "stress_correlation_floor_same_asset_class": 0.70,
    },
}

_cache: Dict[str, Any] | None = None


def load_constants() -> Dict[str, Any]:
    """Load quant_constants.yaml (cached). Falls back to mirrored defaults."""
    global _cache
    if _cache is not None:
        return _cache
    data: Dict[str, Any] = {}
    path = LAB_ROOT / "skills" / "_shared" / "quant_constants.yaml"
    if path.exists():
        try:
            import yaml  # PyYAML is a declared dependency

            with open(path, "r", encoding="utf-8") as fh:
                loaded = yaml.safe_load(fh)
            if isinstance(loaded, dict):
                data = loaded
        except Exception:
            data = {}
    # Deep-merge fallbacks under file values (file wins).
    merged: Dict[str, Any] = {}
    for section, defaults in _FALLBACK.items():
        section_vals = dict(defaults)
        if isinstance(data.get(section), dict):
            section_vals.update(data[section])
        merged[section] = section_vals
    for key, val in data.items():
        if key not in merged:
            merged[key] = val
    _cache = merged
    return merged


def _stat(key: str) -> Any:
    return load_constants()["statistics"][key]


# --- Canonical policy values (constants file wins over protocol_thresholds.yaml) ---
SEED: int = int(_stat("bootstrap_seed"))  # 20261027
BOOTSTRAP_RESAMPLES: int = int(_stat("bootstrap_resamples"))  # 10000
DSR_MIN_PROBABILITY: float = float(_stat("dsr_min_probability"))  # 0.95
PLATEAU_MIN_RATIO: float = float(_stat("plateau_min_ratio"))  # 0.85
PLATEAU_NEIGHBORHOOD: float = float(_stat("plateau_neighborhood"))  # 0.20
WFE_MIN: float = float(_stat("wfo_wfe_min"))  # 0.50
FOLD_POSITIVE_MIN: float = float(_stat("wfo_min_positive_folds_fraction"))  # 0.67
CI_LEVEL_SCREEN: float = float(_stat("ci_level_screen"))  # 0.90
CI_LEVEL_PROMOTION: float = float(_stat("ci_level_promotion"))  # 0.95
MIN_TRADES_BASELINE: int = int(_stat("min_trades_baseline"))  # 100
MIN_TRADES_BASELINE_DAILY: int = int(_stat("min_trades_baseline_daily_tf"))  # 40
MIN_TRADES_PROMOTION_OOS: int = int(_stat("min_trades_promotion_oos"))  # 100

VAULT_STATUS: str = str(load_constants()["data_governance"].get("vault_status", "CONSUMED"))
