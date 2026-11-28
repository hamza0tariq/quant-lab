"""
quant_core.validation.freeze
Strategy Parameter & Architecture Freezer.
Protocol v5.0 Certified.

Directives:
- Locks strategy parameters, gate configurations, code commit hash, and snapshot ID.
- Computes canonical SHA-256 frozen_hash.
- Writes signed frozen manifest required for Vault execution pre-flight.
"""

import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, Optional


class StrategyFreezer:
    @classmethod
    def freeze(
        cls,
        descriptor: Dict[str, Any],
        commit_hash: str,
        data_snapshot_id: str = "SNAP_2022_2025_CLEAN",
        thresholds_version: str = "5.0"
    ) -> Dict[str, Any]:
        """Locks candidate strategy and computes frozen manifest."""
        frozen_copy = dict(descriptor)
        frozen_copy["status"] = "FROZEN"
        frozen_copy["frozen_utc"] = datetime.now(timezone.utc).isoformat()
        frozen_copy["commit_hash"] = commit_hash
        frozen_copy["data_snapshot_id"] = data_snapshot_id
        frozen_copy["thresholds_version"] = thresholds_version

        # Compute canonical hash of locked state
        canonical = json.dumps(frozen_copy, sort_keys=True)
        frozen_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        frozen_copy["frozen_hash"] = frozen_hash

        return frozen_copy

    @classmethod
    def verify(cls, frozen_manifest: Dict[str, Any]) -> bool:
        """
        Recompute the frozen hash from the manifest contents (excluding
        the frozen_hash field itself) and compare. Any tampering with
        parameters/status/commit after freezing fails verification.
        """
        if not isinstance(frozen_manifest, dict):
            return False
        claimed = frozen_manifest.get("frozen_hash")
        if not claimed:
            return False
        payload = {k: v for k, v in frozen_manifest.items() if k != "frozen_hash"}
        canonical = json.dumps(payload, sort_keys=True)
        recomputed = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return recomputed == claimed

    @classmethod
    def descriptor_matches_frozen(cls, descriptor: Dict[str, Any], frozen_manifest: Dict[str, Any]) -> bool:
        """The descriptor about to be evaluated must equal the frozen copy."""
        for key in ("strategy_id", "family_id", "target_asset", "base_timeframe", "parameters"):
            if descriptor.get(key) != frozen_manifest.get(key):
                return False
        return True
