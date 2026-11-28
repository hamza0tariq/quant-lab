"""
ai_engine.account_manager
Central Multi-Account Google AI Pro Pool & Failover Manager.
Rotates through multiple Google accounts, tracks 429 quota exhaustion,
and provides seamless dual-engine failover (Gemini CLI <-> Antigravity CLI).
Operates independently via CLI or as an imported module.
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from ai_engine.quota_tracker import QuotaTracker
from ai_engine.gemini_cli_driver import GeminiCLIDriver
from ai_engine.antigravity_driver import AntigravityDriver
from common.schemas import StrategyDescriptor

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("AccountManager")


class MultiAccountAIManager:
    def __init__(self, config_path: Optional[Path] = None):
        self.config_path = config_path or LAB_ROOT / "config" / "accounts.json"
        self.quota_tracker = QuotaTracker(default_cooldown_seconds=300)
        self.gemini_driver = GeminiCLIDriver()
        self.antigravity_driver = AntigravityDriver()
        self.accounts: List[Dict[str, Any]] = self._load_accounts()
        self._current_idx = 0

    def _load_accounts(self) -> List[Dict[str, Any]]:
        """Loads configured Google accounts from JSON."""
        if not self.config_path.exists():
            default_accounts = [
                {"account_id": "google_account_1", "email": "primary@example.com", "tier": "ai_pro", "active": True},
                {"account_id": "google_account_2", "email": "secondary@example.com", "tier": "ai_pro", "active": True}
            ]
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(default_accounts, f, indent=2)
            return default_accounts

        with open(self.config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def get_next_available_account(self) -> Optional[Dict[str, Any]]:
        """Round-robin search for the next available, non-cooldown account."""
        active_accounts = [a for a in self.accounts if a.get("active", True)]
        if not active_accounts:
            return None

        total = len(active_accounts)
        for _ in range(total):
            account = active_accounts[self._current_idx % total]
            self._current_idx += 1
            if self.quota_tracker.is_available(account["account_id"]):
                return account

        logger.warning("All accounts in pool are currently in cooldown/rate-limited!")
        return None

    def extract_strategy(self, text: str, context: Optional[str] = None) -> Dict[str, Any]:
        """
        Extracts Strategy Descriptor using active account pool and dual-engine failover.
        1. Tries Gemini CLI on active account.
        2. If 429 / quota error, marks account cooldown, switches account.
        3. If Gemini fails across accounts, fails over to Antigravity CLI.
        """
        account = self.get_next_available_account()
        acc_id = account["account_id"] if account else "fallback_local"

        logger.info(f"Dispatching extraction via account: {acc_id} (Engine: Gemini CLI)")
        result = self.gemini_driver.extract_strategy(text, context)

        if result["success"]:
            self.quota_tracker.mark_success(acc_id)
            return result

        # Check if rate-limited
        if result["rate_limited"]:
            logger.warning(f"Engine 1 (Gemini) hit rate limit on account {acc_id}. Marking cooldown...")
            self.quota_tracker.mark_rate_limited(acc_id, cooldown_seconds=300)

            # Try secondary account with Gemini
            next_acc = self.get_next_available_account()
            if next_acc:
                logger.info(f"Retrying Gemini extraction on secondary account: {next_acc['account_id']}")
                retry_res = self.gemini_driver.extract_strategy(text, context)
                if retry_res["success"]:
                    self.quota_tracker.mark_success(next_acc["account_id"])
                    return retry_res

        # Failover to Engine 2 (Antigravity CLI)
        logger.info("Failing over to Engine 2: Antigravity CLI...")
        agy_result = self.antigravity_driver.extract_strategy(text, context)
        return agy_result

    def get_status_report(self) -> Dict[str, Any]:
        """Returns diagnostic report of accounts and engines."""
        return {
            "total_accounts": len(self.accounts),
            "accounts": self.accounts,
            "quota_status": self.quota_tracker.get_status()
        }


def main():
    parser = argparse.ArgumentParser(description="Multi-Account AI Engine Manager")
    parser.add_argument("--status", action="store_true", help="Print account pool & quota status")
    parser.add_argument("--test", action="store_true", help="Run test extraction on sample text")
    args = parser.parse_args()

    manager = MultiAccountAIManager()

    if args.status:
        status = manager.get_status_report()
        print("\n=== GOOGLE AI MULTI-ACCOUNT POOL STATUS ===")
        print(json.dumps(status, indent=2))
        return

    if args.test:
        sample_text = (
            "In this video we trade XAUUSD gold on the M15 timeframe. "
            "We wait for the Asian session high or low to be swept between 07:00 and 09:00 GMT. "
            "Before entering, we check that H1 ADX(14) is above 20 to confirm trend strength. "
            "Once a 15m candle closes back inside the range after sweeping liquidity, we enter in the opposite direction. "
            "Stop loss is 1 ATR, Take profit is 1.5x ATR, and we exit at London market close."
        )
        print("\n--- Running AI Strategy Extraction Test ---")
        res = manager.extract_strategy(sample_text, context="Sample YouTube Video")
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
