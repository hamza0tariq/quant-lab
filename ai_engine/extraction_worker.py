"""
ai_engine.extraction_worker
Worker that processes raw intake items from the 'extraction' queue,
invokes the Multi-Account AI Engine, produces validated StrategyDescriptors,
and pushes them to the 'validation' queue for quantitative backtesting.
Operates independently via CLI or as an autonomous worker loop.
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Optional, Dict, Any

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from ai_engine.account_manager import MultiAccountAIManager
from common.schemas import RawMediaItem, StrategyDescriptor
from common.queue_manager import QueueManager
from common.strategy_id_manager import get_next_strategy_id

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ExtractionWorker")


class ExtractionWorker:
    def __init__(self):
        self.queue_mgr = QueueManager()
        self.ai_manager = MultiAccountAIManager()

    def process_one(self) -> Optional[Dict[str, Any]]:
        """Dequeues one item from 'extraction', runs AI extraction, and enqueues to 'validation'."""
        task = self.queue_mgr.dequeue("extraction")
        if not task:
            logger.info("No pending tasks in extraction queue.")
            return None

        item_id = task["item_id"]
        payload = task["payload"]
        logger.info(f"Processing extraction for: {item_id} ({payload.get('title')})")

        raw_text = payload.get("raw_text", "")
        context = f"Source: {payload.get('source_type')} | Title: {payload.get('title')}"

        res = self.ai_manager.extract_strategy(raw_text, context=context)

        if not res["success"] or not res.get("descriptor"):
            err_msg = res.get("error") or "Unknown AI extraction failure"
            logger.error(f"Failed extraction for {item_id}: {err_msg}")
            
            # If retry count < 3, can retry, otherwise quarantine
            retry_count = task.get("retry_count", 0) + 1
            if retry_count < 3:
                task["retry_count"] = retry_count
                # re-enqueue
                self.queue_mgr.enqueue("extraction", item_id, payload)
            else:
                self.queue_mgr.mark_quarantined("extraction", item_id, reason=err_msg)
            return None

        descriptor_dict = res["descriptor"]
        strat_id = get_next_strategy_id()
        descriptor_dict["strategy_id"] = strat_id
        descriptor_dict["source_reference"] = item_id

        # Save candidate descriptor to strategies/candidate/
        cand_dir = LAB_ROOT / "strategies" / "candidate"
        cand_dir.mkdir(parents=True, exist_ok=True)
        cand_file = cand_dir / f"{strat_id}.json"
        with open(cand_file, "w", encoding="utf-8") as f:
            json.dump(descriptor_dict, f, indent=2, default=str)

        # Enqueue into validation stage
        self.queue_mgr.enqueue("validation", strat_id, descriptor_dict)
        self.queue_mgr.mark_completed("extraction", item_id)
        logger.info(f"Successfully extracted and enqueued {strat_id} into 'validation' queue!")

        return descriptor_dict


def main():
    parser = argparse.ArgumentParser(description="AI Strategy Extraction Worker")
    parser.add_argument("--process-one", action="store_true", help="Process one task from queue")
    args = parser.parse_args()

    worker = ExtractionWorker()
    if args.process_one:
        res = worker.process_one()
        if res:
            print("\n=== EXTRACTED STRATEGY DESCRIPTOR ===")
            print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main()
