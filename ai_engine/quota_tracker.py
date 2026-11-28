"""
ai_engine.quota_tracker
Tracks rate-limits, HTTP 429 quota exhaustion, and account cooldowns.
"""

import time
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("QuotaTracker")


class QuotaTracker:
    def __init__(self, default_cooldown_seconds: int = 300):
        self.default_cooldown = default_cooldown_seconds
        # account_id -> cooldown_until_timestamp
        self.cooldowns: Dict[str, float] = {}
        # account_id -> total_calls, failed_calls
        self.stats: Dict[str, Dict[str, int]] = {}

    def is_available(self, account_id: str) -> bool:
        """Checks if an account is currently active and not in cooldown."""
        cooldown_until = self.cooldowns.get(account_id, 0.0)
        return time.time() >= cooldown_until

    def mark_success(self, account_id: str):
        """Records a successful request."""
        if account_id not in self.stats:
            self.stats[account_id] = {"success": 0, "429_hits": 0}
        self.stats[account_id]["success"] += 1

    def mark_rate_limited(self, account_id: str, cooldown_seconds: Optional[int] = None):
        """Places an account into cooldown after hitting quota/429."""
        cd = cooldown_seconds or self.default_cooldown
        until = time.time() + cd
        self.cooldowns[account_id] = until
        if account_id not in self.stats:
            self.stats[account_id] = {"success": 0, "429_hits": 0}
        self.stats[account_id]["429_hits"] += 1
        logger.warning(f"Account '{account_id}' marked as RATE-LIMITED. In cooldown for {cd}s (until {time.ctime(until)})")

    def get_status(self) -> Dict[str, Any]:
        """Returns live status of all accounts in the pool."""
        now = time.time()
        status = {}
        for acc_id, until in self.cooldowns.items():
            remaining = max(0, int(until - now))
            status[acc_id] = {
                "available": remaining == 0,
                "cooldown_remaining_sec": remaining,
                "stats": self.stats.get(acc_id, {"success": 0, "429_hits": 0})
            }
        return status
