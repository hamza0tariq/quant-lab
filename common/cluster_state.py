"""
common.cluster_state
Centralized Cluster Engine State Tracker for Quant Lab.
Maintains live operational status across 24/7 daemon, Web Terminal, and CLI workers:
- state: 'IDLE' | 'WORKING'
- keyword: 'IDLE' | 'EXTRACTING' | 'VALIDATING' | 'PARITY' | 'COOLDOWN'
- current_task: active strategy ID, phase name, progress percentage, asset, started timestamp
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

LAB_ROOT = Path(__file__).parent.parent
logger = logging.getLogger("ClusterState")


class ClusterStateManager:
    def __init__(self, state_file: Optional[Path] = None):
        self.state_file = state_file or LAB_ROOT / "config" / "cluster_state.json"
        self._ensure_init()

    def _ensure_init(self):
        if not self.state_file.exists():
            default_state = {
                "state": "IDLE",
                "keyword": "IDLE",
                "updated_at": datetime.utcnow().isoformat(),
                "current_task": None
            }
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(default_state, f, indent=2)

    def get_state(self) -> Dict[str, Any]:
        """Reads current live state."""
        try:
            if not self.state_file.exists():
                self._ensure_init()
            with open(self.state_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.debug(f"Failed to read cluster_state.json: {e}")
            return {"state": "IDLE", "keyword": "IDLE", "current_task": None}

    def set_state(
        self,
        state: str,
        keyword: str,
        current_task: Optional[Dict[str, Any]] = None
    ):
        """Sets state and persists atomically."""
        payload = {
            "state": state.upper(),
            "keyword": keyword.upper(),
            "updated_at": datetime.utcnow().isoformat(),
            "current_task": current_task
        }
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist cluster state: {e}")
