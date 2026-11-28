"""
common.queue_manager
Lightweight, Zero-RAM File-Backed Queue Manager for Upgraded Quant Lab.
Enables completely decoupled, asynchronous data flow between modules.
Survives system reboots, requires zero external broker (no Redis/RabbitMQ),
and allows each module to run 100% independently via CLI or daemon.
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

logger = logging.getLogger("QueueManager")


class QueueManager:
    """Manages isolated disk queues for each stage of the pipeline."""

    def __init__(self, base_dir: Optional[Path] = None):
        self.base_dir = base_dir or Path(__file__).parent.parent / "queue"
        self.stages = ["intake", "extraction", "validation", "mt5_parity", "notifications"]
        for stage in self.stages:
            (self.base_dir / stage).mkdir(parents=True, exist_ok=True)
            (self.base_dir / stage / "processing").mkdir(parents=True, exist_ok=True)
            (self.base_dir / stage / "completed").mkdir(parents=True, exist_ok=True)
            (self.base_dir / stage / "quarantined").mkdir(parents=True, exist_ok=True)

    def enqueue(self, stage: str, item_id: str, payload: Dict[str, Any]) -> Path:
        """Pushes a new typed JSON task into the target stage queue."""
        stage_dir = self.base_dir / stage
        if not stage_dir.exists():
            stage_dir.mkdir(parents=True, exist_ok=True)
            
        file_path = stage_dir / f"{item_id}.json"
        envelope = {
            "item_id": item_id,
            "enqueued_at": datetime.utcnow().isoformat(),
            "retry_count": 0,
            "payload": payload
        }
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(envelope, f, indent=2, default=str)
            
        logger.info(f"Enqueued {item_id} into stage '{stage}'")
        return file_path

    def dequeue(self, stage: str) -> Optional[Dict[str, Any]]:
        """Pops the oldest pending task from the target stage queue (FIFO)."""
        stage_dir = self.base_dir / stage
        pending_files = sorted(
            [f for f in stage_dir.glob("*.json") if f.is_file()],
            key=lambda x: x.stat().st_mtime
        )
        if not pending_files:
            return None

        target_file = pending_files[0]
        processing_dir = stage_dir / "processing"
        processing_file = processing_dir / target_file.name

        try:
            # Atomic move to processing (using replace for cross-platform overwrite)
            target_file.replace(processing_file)
            with open(processing_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["_filepath"] = str(processing_file)
            return data
        except Exception as e:
            logger.error(f"Failed to dequeue {target_file.name}: {e}")
            return None

    def mark_completed(self, stage: str, item_id: str):
        """Moves task from processing to completed archive."""
        proc_file = self.base_dir / stage / "processing" / f"{item_id}.json"
        comp_file = self.base_dir / stage / "completed" / f"{item_id}.json"
        if proc_file.exists():
            proc_file.rename(comp_file)

    def mark_quarantined(self, stage: str, item_id: str, reason: str):
        """Moves task to quarantined directory to prevent infinite retry loops."""
        proc_file = self.base_dir / stage / "processing" / f"{item_id}.json"
        quar_file = self.base_dir / stage / "quarantined" / f"{item_id}.json"
        if proc_file.exists():
            with open(proc_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["quarantined_at"] = datetime.utcnow().isoformat()
            data["quarantine_reason"] = reason
            with open(quar_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            proc_file.unlink()
            logger.warning(f"Quarantined {item_id} in stage '{stage}': {reason}")

    def get_queue_depth(self) -> Dict[str, int]:
        """Returns the number of pending tasks in each stage."""
        depths = {}
        for stage in self.stages:
            stage_dir = self.base_dir / stage
            depths[stage] = len([f for f in stage_dir.glob("*.json") if f.is_file()])
        return depths
