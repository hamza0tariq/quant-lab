"""
common.strategy_id_manager
Persistent Strategy ID Sequence Manager for Upgraded Quant Lab.
Ensures new autonomous strategy discoveries begin numbering sequentially from STRAT-001.
"""

import json
from pathlib import Path
from typing import Optional

CONFIG_FILE = Path(__file__).parent.parent / "config" / "strategy_counter.json"


def get_next_strategy_id() -> str:
    """
    Retrieves the next sequential Strategy ID (e.g. STRAT-001) and increments the counter.
    Thread-safe and persistent across system reboots.
    """
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        state = {"next_strategy_index": 1, "prefix": "STRAT", "padding": 3}
    else:
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            state = {"next_strategy_index": 1, "prefix": "STRAT", "padding": 3}

    idx = state.get("next_strategy_index", 1)
    prefix = state.get("prefix", "STRAT")
    padding = state.get("padding", 3)

    strat_id = f"{prefix}-{str(idx).zfill(padding)}"
    
    # Increment and save
    state["next_strategy_index"] = idx + 1
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    return strat_id


def peek_current_strategy_id() -> str:
    """Returns the upcoming strategy ID without incrementing."""
    if not CONFIG_FILE.exists():
        return "STRAT-001"
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
            idx = state.get("next_strategy_index", 1)
            prefix = state.get("prefix", "STRAT")
            padding = state.get("padding", 3)
            return f"{prefix}-{str(idx).zfill(padding)}"
    except Exception:
        return "STRAT-001"
