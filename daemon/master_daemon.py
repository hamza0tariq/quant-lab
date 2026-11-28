"""
daemon.master_daemon
Master 24/7 Autonomous Orchestrator Daemon for Quant Lab.
Coordinates Intake, Multi-Account AI Extraction, Adaptive Tier-1 Validation,
and Telegram Alerting in a continuous, non-blocking single-worker event loop.
Protected by the 5-Layer Watchdog to ensure zero hangs and zero OOM crashes.
"""

import os
import sys
import time
import logging
from pathlib import Path
from datetime import datetime

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from common.queue_manager import QueueManager
from common.cluster_state import ClusterStateManager
from ai_engine.extraction_worker import ExtractionWorker
from quant_core.validation.adaptive_wfo import AdaptiveValidationRunner
from agent.telegram_bot import TelegramBot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LAB_ROOT / "temp" / "master_daemon.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("MasterDaemon")


class MasterQuantDaemon:
    def __init__(self):
        self.queue_mgr = QueueManager()
        self.cluster_state = ClusterStateManager()
        self.extraction_worker = ExtractionWorker()
        self.validation_runner = AdaptiveValidationRunner()
        self.telegram_bot = TelegramBot()
        self.is_running = True

    def process_cycle(self):
        """Single non-blocking execution cycle."""
        # 1. Process one extraction job if pending
        if self.queue_mgr.get_queue_depth().get("extraction", 0) > 0:
            logger.info("Draining extraction queue...")
            self.cluster_state.set_state("WORKING", "EXTRACTING", {
                "phase": "AI Deduction & Rule Parsimony Extraction",
                "phase_key": "extraction",
                "progress_pct": 25,
                "started_at": datetime.utcnow().isoformat()
            })
            try:
                self.extraction_worker.process_one()
            finally:
                self.cluster_state.set_state("IDLE", "IDLE", None)

        # 2. Process one validation job if pending
        if self.queue_mgr.get_queue_depth().get("validation", 0) > 0:
            logger.info("Draining validation queue...")
            self.cluster_state.set_state("WORKING", "VALIDATING", {
                "phase": "Adaptive Walk-Forward Optimization & Anti-Overfitting Gate",
                "phase_key": "validation",
                "progress_pct": 65,
                "started_at": datetime.utcnow().isoformat()
            })
            try:
                val_res = self.validation_runner.process_queue_item()
                if val_res and val_res.passed_tier1:
                    alert_text = (
                        f"🎉 *STRATEGY QUALIFIED TIER-1!* 🎉\n"
                        f"• Strategy ID: `{val_res.strategy_id}`\n"
                        f"• Topology: `{val_res.topology_used}`\n"
                        f"• WFE: `{val_res.walk_forward_efficiency}` (Target >= 0.50)\n"
                        f"• Profitable Folds: `{int(val_res.profitable_folds_pct * 100)}%` (Target >= 75%)\n"
                        f"• Student's t-stat: `{val_res.student_t_statistic}` (Target >= 2.0)\n"
                        f"• OOS Trades: `{val_res.total_out_of_sample_trades}`\n"
                        f"• Out-of-Sample PF: `{val_res.out_of_sample_profit_factor}`\n"
                        f"Saved in: `strategies/validated/`"
                    )
                    self.queue_mgr.enqueue("notifications", f"NOTIF-{val_res.strategy_id}", {
                        "title": "TIER-1 STRATEGY CERTIFIED",
                        "message_text": alert_text
                    })
            finally:
                self.cluster_state.set_state("IDLE", "IDLE", None)

        # 3. Dispatch any pending Telegram notifications
        self.telegram_bot.dispatch_pending_notifications()

    def run_forever(self):
        """24/7 Daemon loop."""
        logger.info("🚀 Master Quant Daemon started 24/7 autonomous loop.")
        while self.is_running:
            try:
                self.process_cycle()
                time.sleep(2)  # 2-second polling tick
            except KeyboardInterrupt:
                logger.info("Master Quant Daemon shutdown requested by user.")
                self.is_running = False
                break
            except Exception as e:
                logger.error(f"Error in master daemon loop: {e}", exc_info=True)
                time.sleep(5)


if __name__ == "__main__":
    daemon = MasterQuantDaemon()
    daemon.run_forever()
