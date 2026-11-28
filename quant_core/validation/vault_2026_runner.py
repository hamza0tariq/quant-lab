"""
quant_core.validation.vault_2026_runner
Sealed Epoch Vault Runner with ledger-enforced governance (F-9).

Governance (all fail-closed, checked BEFORE any vault data is read):
- Freeze-hash verified: manifest hash recomputed; evaluated descriptor
  must match the frozen copy (audit Q7.2).
- Budget: epoch test_budget enforced via ledger vault_accesses count
  (VAULT_STARTED rows) + epochs.tests_consumed.
- No-reuse: same frozen hash may never touch the vault twice.
- Lineage block: a family that already touched the vault is closed for
  the epoch (derived variants cannot re-test).
- Exposure: caller flag OR ledger evidence of prior access.

Consumed-vault policy: quant_constants.yaml marks E1 CONSUMED, so a pass
is labelled FORWARD_TEST_PENDING, never QUALIFIED. QUALIFIED is only
emitted when the constants vault_status is not CONSUMED.

Decision table hurdles V1-V6 are all measured (V4 retention = vault mean
R / lab OOS mean R >= 0.50; missing lab mean => UNKNOWN => no pass).
Bootstrap uses the shared day-block/trade-block bootstrap (10k, spec seed).
"""

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

LAB_ROOT = Path(__file__).resolve().parents[2]
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from quant_core.data.loader import DataLoader
from quant_core.ledger.ledger_db import QuantLedgerDB
from quant_core.metrics.performance import PerformanceMetrics
from quant_core.validation.bootstrap import bootstrap_expectancy_ci
from quant_core.validation.freeze import StrategyFreezer
from quant_core.quant_constants import BOOTSTRAP_RESAMPLES, SEED, VAULT_STATUS

logger = logging.getLogger("Vault2026Runner")

# Below this many vault trades a pass label is statistically meaningless.
MIN_TRADES_FOR_PASS = 30


class Vault2026Runner:
    EPOCH_E1 = {"id": "E1", "start": "2026-01-01", "end": "2026-10-31", "test_budget": 20}
    N_MIN_DEFAULT = 70

    def __init__(self, ledger_db: Optional[QuantLedgerDB] = None, vault_status: Optional[str] = None):
        self.ledger = ledger_db or QuantLedgerDB()
        self.reports_dir = LAB_ROOT / "reports" / "vault_2026"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        # Constants file wins (E1 = CONSUMED). Injectable for tests.
        self.vault_status = (vault_status or VAULT_STATUS).upper()
        self.ledger.ensure_epoch(
            self.EPOCH_E1["id"], self.EPOCH_E1["start"], self.EPOCH_E1["end"],
            self.EPOCH_E1["test_budget"], status="sealed",
        )

    def calculate_n_min(self, delta_r: float = 0.25, sigma_r: float = 1.0, alpha: float = 0.10, power: float = 0.80) -> int:
        z_alpha = 1.282
        z_beta = 0.842
        n = ((z_alpha + z_beta) * sigma_r / delta_r) ** 2
        return int(round(n))

    def _refuse(self, strat_id, family_id, desc_hash, epoch_id, label, reason, extra=None):
        verdict_res = {
            "strategy_id": strat_id,
            "epoch_id": epoch_id,
            "final_label": label,
            "reason_code": reason,
            "vault_unlocked": False,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if extra:
            verdict_res.update(extra)
        self.ledger.append_verdict(desc_hash, family_id, label, [reason])
        return verdict_res

    def run_vault_test(
        self,
        descriptor: Dict[str, Any],
        frozen_manifest: Dict[str, Any],
        eval_func,
        lab_trades_per_year: float = 120.0,
        is_exposed: bool = False,
        lab_oos_mean_r: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Executes the single-shot vault test under ledger governance."""
        strat_id = descriptor["strategy_id"]
        family_id = descriptor["family_id"]
        symbol = descriptor["target_asset"]
        tf = descriptor["base_timeframe"]
        desc_hash = frozen_manifest.get("frozen_hash", "")
        commit_hash = frozen_manifest.get("commit_hash", "")
        epoch = self.EPOCH_E1
        epoch_years = 10.0 / 12.0

        # --- Governance pre-checks (no vault data read) ---
        if not StrategyFreezer.verify(frozen_manifest):
            logger.warning(f"[{strat_id}] Freeze hash verification FAILED. Vault unlock refused.")
            return self._refuse(strat_id, family_id, desc_hash, epoch["id"], "INVALID", "FREEZE_HASH_MISMATCH")

        if not StrategyFreezer.descriptor_matches_frozen(descriptor, frozen_manifest):
            logger.warning(f"[{strat_id}] Descriptor does not match frozen manifest. Vault unlock refused.")
            return self._refuse(strat_id, family_id, desc_hash, epoch["id"], "INVALID", "DESCRIPTOR_NOT_FROZEN_COPY")

        if is_exposed or self.ledger.has_vault_access(desc_hash, epoch["id"]):
            logger.warning(f"[{strat_id}] EXPOSED / vault reuse detected. Vault unlock refused.")
            return self._refuse(strat_id, family_id, desc_hash, epoch["id"], "INCONCLUSIVE", "EXPOSED_E1_OR_REUSE")

        if self.ledger.family_has_vault_access(family_id, epoch["id"]):
            logger.warning(f"[{strat_id}] Family lineage already touched vault. Vault unlock refused.")
            return self._refuse(strat_id, family_id, desc_hash, epoch["id"], "INCONCLUSIVE", "VAULT_LINEAGE_BLOCKED")

        used = self.ledger.count_vault_accesses(epoch["id"])
        if used >= epoch["test_budget"]:
            logger.warning(f"[{strat_id}] Vault budget exhausted ({used}/{epoch['test_budget']}). Unlock refused.")
            return self._refuse(
                strat_id, family_id, desc_hash, epoch["id"], "INCONCLUSIVE",
                "VAULT_BUDGET_EXHAUSTED", {"vault_accesses_used": used, "vault_budget": epoch["test_budget"]},
            )

        # --- Frequency calibration + power check (still no vault data) ---
        is_track_b = (tf in ["D1", "H4", "W1"]) or (lab_trades_per_year < 60.0) or descriptor.get("track") == "TRACK_B"
        if is_track_b:
            n_min = max(12, int(round(lab_trades_per_year * epoch_years * 0.70)))
        else:
            n_min = self.N_MIN_DEFAULT

        expected_vault_trades = lab_trades_per_year * epoch_years
        if expected_vault_trades < n_min:
            logger.warning(f"[{strat_id}] Pre-vault power check FAILED: {expected_vault_trades:.1f} < {n_min}.")
            return self._refuse(
                strat_id, family_id, desc_hash, epoch["id"], "UNDERPOWERED",
                "PRE_VAULT_UNDERPOWERED",
                {"expected_vault_trades": expected_vault_trades, "n_min": n_min},
            )

        # --- Consume budget + log access BEFORE reading data ---
        self.ledger.append_vault_access(epoch["id"], desc_hash, commit_hash, True, "VAULT_STARTED")
        self.ledger.consume_vault_budget(epoch["id"])

        try:
            df_vault = DataLoader.load(symbol, tf, start_date="2025-06-01", end_date=epoch["end"], allow_vault=True)
            if df_vault is not None and not df_vault.empty:
                df_vault["_eval_active"] = (df_vault["time"] >= pd.to_datetime(epoch["start"]))
        except Exception as e:
            logger.error(f"Vault data load error: {e}")
            df_vault = None

        if df_vault is None or df_vault.empty or not df_vault["_eval_active"].any():
            verdict_res = {
                "strategy_id": strat_id,
                "epoch_id": epoch["id"],
                "final_label": "INVALID",
                "reason_code": "VAULT_DATA_UNAVAILABLE",
                "vault_unlocked": True,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            self.ledger.append_verdict(desc_hash, family_id, "INVALID", ["VAULT_DATA_UNAVAILABLE"])
            return verdict_res

        raw_res = eval_func(df_vault, descriptor["parameters"])
        trade_timestamps = None
        if isinstance(raw_res, list) and raw_res and isinstance(raw_res[0], dict):
            # Trade records: extract R + timestamps when available.
            cost_r = float(descriptor.get("cost_per_trade_r", 0.0))
            net_pnls = [round(float(r.get("r", 0.0)) - cost_r, 4) for r in raw_res]
            if all("time" in r or "entry_time" in r for r in raw_res):
                trade_timestamps = [r.get("time", r.get("entry_time")) for r in raw_res]
            perf = PerformanceMetrics.calculate_trade_metrics(net_pnls, risk_pct=0.50, timestamps=trade_timestamps)
            total_trades = perf["total_trades"]
            pf = perf["profit_factor"]
            win_rate = perf["win_rate"]
            net_profit_r = perf["net_profit_r"]
            max_dd_pct = perf["max_drawdown_pct"]
            vault_mean_r = perf["expectancy_r"]
            boot = bootstrap_expectancy_ci(
                net_pnls, timestamps=trade_timestamps,
                n_resamples=BOOTSTRAP_RESAMPLES, seed=SEED, ci_level=0.90,
            )
            lower_ci = float(boot["ci_lower"])
            boot_method = boot["method"]
        elif isinstance(raw_res, list):
            if "cost_per_trade_r" not in descriptor:
                verdict_res = {
                    "strategy_id": strat_id,
                    "epoch_id": epoch["id"],
                    "final_label": "INVALID",
                    "reason_code": "COST_PER_TRADE_R_UNKNOWN",
                    "vault_unlocked": True,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self.ledger.append_verdict(desc_hash, family_id, "INVALID", ["COST_PER_TRADE_R_UNKNOWN"])
                return verdict_res
            cost_r = float(descriptor["cost_per_trade_r"])
            net_pnls = [round(r - cost_r, 4) for r in raw_res]
            perf = PerformanceMetrics.calculate_trade_metrics(net_pnls, risk_pct=0.50)
            total_trades = perf["total_trades"]
            pf = perf["profit_factor"]
            win_rate = perf["win_rate"]
            net_profit_r = perf["net_profit_r"]
            max_dd_pct = perf["max_drawdown_pct"]
            vault_mean_r = perf["expectancy_r"]
            boot = bootstrap_expectancy_ci(
                net_pnls, timestamps=None,
                n_resamples=BOOTSTRAP_RESAMPLES, seed=SEED, ci_level=0.90,
            )
            lower_ci = float(boot["ci_lower"])
            boot_method = boot["method"]
        else:
            total_trades = raw_res.get("trades", len(raw_res.get("trade_list", [])))
            pf = raw_res.get("profit_factor", 0.0)
            win_rate = raw_res.get("win_rate", 0.0)
            net_profit_r = raw_res.get("net_profit_r", 0.0)
            max_dd_pct = raw_res.get("max_drawdown_pct", 0.0)
            lower_ci = raw_res.get("lower_ci_R", 0.0)
            vault_mean_r = (net_profit_r / total_trades) if total_trades else 0.0
            boot_method = "external_eval_dict"

        # --- Decision table: every hurdle measured ---
        if total_trades < n_min:
            label, reason = "INCONCLUSIVE", "V6_INSUFFICIENT_TRADES"
        elif total_trades < MIN_TRADES_FOR_PASS:
            label, reason = "INCONCLUSIVE", "LOW_N_INSUFFICIENT_FOR_PASS"
        elif net_profit_r <= 0 or pf < 1.00:
            label, reason = "REJECTED", "V1_V2_NEGATIVE_EXPECTANCY"
        else:
            v1_pass = net_profit_r > 0
            v2_pass = pf >= 1.10
            v3_pass = lower_ci > 0
            # V4 retention: vault mean R / lab OOS mean R >= 0.50 (measured,
            # never hardcoded True). Missing lab mean => UNKNOWN => fail.
            if lab_oos_mean_r is None or lab_oos_mean_r <= 0:
                v4_pass = False
                v4_reason = "V4_RETENTION_UNKNOWN_NO_LAB_MEAN"
            else:
                retention = vault_mean_r / lab_oos_mean_r
                v4_pass = retention >= 0.50
                v4_reason = None if v4_pass else f"V4_RETENTION_{retention:.2f}_LT_0.50"
            v5_pass = max_dd_pct <= 15.0
            v6_pass = total_trades >= n_min

            if v1_pass and v2_pass and v3_pass and v4_pass and v5_pass and v6_pass:
                if self.vault_status == "CONSUMED":
                    label, reason = "FORWARD_TEST_PENDING", "ALL_VAULT_HURDLES_PASSED_BUT_VAULT_CONSUMED"
                else:
                    label, reason = "QUALIFIED", "ALL_VAULT_HURDLES_PASSED"
            else:
                label = "RETIRED"
                failed = []
                if not v2_pass:
                    failed.append("V2_PF_BELOW_1_10")
                if not v3_pass:
                    failed.append("V3_CI_NEGATIVE")
                if not v4_pass:
                    failed.append(v4_reason)
                if not v5_pass:
                    failed.append("V5_EXCESSIVE_DD")
                reason = ",".join(failed)

        result = {
            "strategy_id": strat_id,
            "epoch_id": epoch["id"],
            "period": f"{epoch['start']} to {epoch['end']}",
            "frozen_hash": desc_hash,
            "commit_hash": commit_hash,
            "out_of_sample_profit_factor": round(float(pf), 2),
            "win_rate_pct": round(float(win_rate * 100), 1),
            "total_vault_trades": int(total_trades),
            "net_profit_r": round(float(net_profit_r), 2),
            "vault_mean_R": round(float(vault_mean_r), 4),
            "max_drawdown_pct": round(float(max_dd_pct), 2),
            "lower_90_bootstrap_bound_R": round(float(lower_ci), 4),
            "bootstrap_method": boot_method,
            "vault_status": self.vault_status,
            "final_label": label,
            "reason_code": reason,
            "vault_unlocked": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        self.ledger.append_vault_access(epoch["id"], desc_hash, commit_hash, True, f"VERDICT_{label}")
        self.ledger.append_verdict(desc_hash, family_id, label, [reason])

        report_file = self.reports_dir / f"{strat_id}_vault_{epoch['id']}_scorecard.json"
        with open(report_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2)

        logger.info(f"[{strat_id}] Epoch {epoch['id']} Result: Label = {label} | Reason = {reason} | PF = {pf}")
        return result
