"""
common.phase_store
Standardized Phase Data Store for Upgraded Quant Lab.
Persists structured intermediate artifacts across every phase:
- Phase 2: Baseline reports (reports/baseline/)
- Phase 3: Walk-Forward & Robustness reports (reports/validation/)
- Phase 4: Correlated pairs transferability matrix (reports/transferability/)
- Phase 9: Headless MT5 Strategy Tester parity reports (reports/parity/)

Provides instant query APIs for the Web Terminal and the Conversational Agent.
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger("PhaseStore")


class PhaseDataStore:
    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = base_dir or Path(__file__).parent.parent / "reports"
        self.stages = ["baseline", "validation", "transferability", "parity", "autopsies"]
        for s in self.stages:
            (self.base_dir / s).mkdir(parents=True, exist_ok=True)

    def save_phase_report(self, stage: str, strategy_id: str, data: Dict[str, Any]) -> Path:
        """Saves phase report JSON."""
        target_dir = self.base_dir / stage
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / f"{strategy_id}_{stage}.json"
        
        envelope = {
            "strategy_id": strategy_id,
            "stage": stage,
            "recorded_at": datetime.utcnow().isoformat(),
            "data": data
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(envelope, f, indent=2, default=str)
            
        logger.info(f"Saved {stage} report for {strategy_id} to {file_path.name}")
        return file_path

    def get_phase_report(self, stage: str, strategy_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves specific phase report."""
        file_path = self.base_dir / stage / f"{strategy_id}_{stage}.json"
        if not file_path.exists():
            return None
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to read report {file_path.name}: {e}")
            return None

    def get_strategy_full_dossier(self, strategy_id: str) -> Dict[str, Any]:
        """Gathers all phase reports for a strategy into a unified dossier."""
        dossier = {"strategy_id": strategy_id}
        for s in self.stages:
            rep = self.get_phase_report(s, strategy_id)
            dossier[s] = rep.get("data") if rep else None
        return dossier

    def list_all_reports(self, stage: str) -> List[Dict[str, Any]]:
        """Lists all reports for a specific stage."""
        stage_dir = self.base_dir / stage
        reports = []
        for f in stage_dir.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    reports.append(json.load(fp))
            except Exception:
                continue
        return reports
