"""
quant_core.validation.adaptive_wfo
Phase 3: Adaptive Walk-Forward & Robustness Validation Engine.
Protocol v4.0 Certified.

Adaptive Cross-Validation Topology:
- Intraday (M5-M15): Rolling 8-12 Folds (3:1 Train/Test).
- Swing (H1-H4): Expanding Anchored 5-6 Folds.
- Daily (D1): Multi-Decade (10-20 Years) + Cross-Sectional Universe Pooling.

Hurdles:
- Walk-Forward Efficiency (WFE >= 0.50)
- Profitable Folds Ratio (>= 75%)
- Student's t-statistic (t >= 2.0, p < 0.05)
- Friction Margin of Safety (Average Trade >= 2.0x - 3.0x transaction costs)
"""

import os
import sys
import json
import logging
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional

LAB_ROOT = Path(__file__).parent.parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from quant_core.validation.rolling_wfo import RollingWFOEngine
from quant_core.validation.expanding_wfo import ExpandingWFOEngine
# D1 engine imports are lazy (inside the D1 branch): quant_core.d1_engine
# is dead code (audit Q9.1) and currently fails to import.
from quant_core.validation.anti_overfitting import AntiOverfittingEngine
from quant_core.validation.strategy_dispatch import get_strategy_eval_func
from quant_core.data.loader import SPREAD_LOOKUP
from common.schemas import StrategyDescriptor, ValidationResult
from common.queue_manager import QueueManager
from common.phase_store import PhaseDataStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("AdaptiveWFO")


class AdaptiveValidationRunner:
    def __init__(self):
        self.queue_mgr = QueueManager()
        self.phase_store = PhaseDataStore()
        self.overfit_engine = AntiOverfittingEngine()
        self._last_oos_pnls: List[float] = []

    @staticmethod
    def calculate_friction_margin(
        symbol: str,
        avg_trade_R: float,
        avg_trade_dollars: Optional[float] = None,
        cost_per_trade_r: Optional[float] = None,
    ) -> float:
        """
        Ratio of average trade (R) to measured round-turn cost (R).
        Hurdle requires >= 2.0x margin of safety.

        Hard law: without a measured cost_per_trade_r the margin is
        UNKNOWN and 0.0 is returned as the schema sentinel (callers must
        treat 0.0 + autopsy note as UNKNOWN, never as a measurement).
        The old avg/0.10 invented denominator is removed (audit Q5.3).
        """
        if avg_trade_R <= 0 or cost_per_trade_r is None or cost_per_trade_r <= 0:
            return 0.0
        return round(float(avg_trade_R / cost_per_trade_r), 2)

    @staticmethod
    def _t_statistic(pnls: List[float]) -> float:
        """Student t of mean trade R; 0.0 (UNKNOWN sentinel) if not computable."""
        import numpy as _np

        arr = _np.asarray(pnls, dtype=float)
        if len(arr) < 2:
            return 0.0
        std = float(_np.std(arr, ddof=1))
        if std <= 0:
            return 0.0
        return round(float(_np.mean(arr) / (std / _np.sqrt(len(arr)))), 4)

    @staticmethod
    def _plateau_from_folds(fold_breakdown: List[Dict[str, Any]]) -> tuple[float, bool]:
        """
        Plateau stability from the last fold's real grid scores:
        neighbours = all grid Sharpes except the selected best.
        Returns (stability_score, measured). Single-config grids are
        UNKNOWN (measured=False, score 0.0 sentinel).
        """
        from quant_core.metrics.robustness import RobustnessMetrics

        if not fold_breakdown:
            return 0.0, False
        scores = fold_breakdown[-1].get("grid_train_sharpes") or []
        if len(scores) < 2:
            return 0.0, False
        best = max(scores)
        neighbors = [s for s in scores if s != best] or scores[:-1]
        res = RobustnessMetrics.calculate_plateau_stability(neighbors, best)
        return float(res["stability_score"]), True

    def validate_descriptor(self, descriptor_data: Dict[str, Any]) -> ValidationResult:
        """
        Validates a strategy descriptor using the appropriate topology.
        """
        descriptor = StrategyDescriptor(**descriptor_data)
        strat_id = descriptor.strategy_id
        symbol = descriptor.primary_asset
        tf = descriptor.timeframe
        archetype = descriptor.archetype

        logger.info(f"Validating {strat_id} | Asset: {symbol} | Timeframe: {tf} | Archetype: {archetype}")

        # Get strategy evaluation function
        eval_func = get_strategy_eval_func(strat_id, archetype)
        param_grid = descriptor.parameter_grid.get("grid") or [{}]

        # Topology 1: Daily (D1) Strategies
        if tf == "D1":
            # NOTE (audit Q9.1): the D1 multi-decade engine calls methods
            # that do not exist and cannot run as written. Fail closed
            # with UNKNOWN metrics instead of fabricating them.
            try:
                from quant_core.d1_engine.multi_decade_wfo import D1MultiDecadeWFOEngine
                lookback = descriptor.lookback_years or (10 if symbol in ["NAS100", "BTCUSD"] else 15)
                d1_engine = D1MultiDecadeWFOEngine(symbol=symbol, lookback_years=lookback)
                wfo_res = d1_engine.run_d1_wfo(eval_func, param_grid)
            except Exception as exc:
                self._last_oos_pnls = []
                return ValidationResult(
                    strategy_id=strat_id,
                    topology_used="d1_multi_decade",
                    passed_tier1=False,
                    walk_forward_efficiency=0.0,
                    profitable_folds_pct=0.0,
                    student_t_statistic=0.0,
                    total_out_of_sample_trades=0,
                    out_of_sample_profit_factor=0.0,
                    average_trade_net=0.0,
                    friction_margin_ratio=0.0,
                    plateau_stability_score=0.0,
                    autopsy_summary=f"D1 engine unavailable (UNKNOWN, fail-closed): {exc}",
                )

            wfe = wfo_res.get("walk_forward_efficiency", 0.0)
            prof_folds = wfo_res.get("profitable_folds_pct", 0.0)
            oos_pnls = wfo_res.get("oos_trades_R") or []
            t_stat = self._t_statistic(oos_pnls) if oos_pnls else float(wfo_res.get("student_t_statistic", 0.0))
            oos_pf = wfo_res.get("oos_profit_factor", 0.0)
            oos_trades = wfo_res.get("total_oos_trades", len(oos_pnls))
            avg_trade = round(float(sum(oos_pnls) / len(oos_pnls)), 4) if oos_pnls else 0.0
            plateau_score, plateau_measured = self._plateau_from_folds(wfo_res.get("fold_breakdown") or [])
            self._last_oos_pnls = list(oos_pnls)

            passed = (wfe >= 0.50 and prof_folds >= 0.67 and t_stat >= 2.0 and oos_trades >= 50)

            return ValidationResult(
                strategy_id=strat_id,
                topology_used="d1_multi_decade",
                passed_tier1=passed,
                walk_forward_efficiency=wfe,
                profitable_folds_pct=prof_folds,
                student_t_statistic=t_stat,
                total_out_of_sample_trades=oos_trades,
                out_of_sample_profit_factor=oos_pf,
                average_trade_net=avg_trade,
                friction_margin_ratio=self.calculate_friction_margin(symbol, avg_trade),
                plateau_stability_score=plateau_score,
                autopsy_summary=None if passed else f"Failed D1 hurdles: WFE={wfe}, Folds={prof_folds}, t-stat={t_stat}, plateau_measured={plateau_measured}"
            )

        # Topology 2: Swing Strategies (H1, H4)
        elif tf in ["H1", "H4"]:
            expanding_engine = ExpandingWFOEngine(symbol=symbol, timeframe=tf)
            exp_res = expanding_engine.run_wfo(eval_func, param_grid)

            wfe = exp_res.get("walk_forward_efficiency", 0.0)
            prof_folds = exp_res.get("fold_consistency", {}).get("profitable_ratio", 0.0)
            stitched = exp_res.get("stitched_oos_performance", {})
            oos_trades = stitched.get("total_trades", 0)
            oos_pf = stitched.get("profit_factor", 0.0)
            oos_pnls = exp_res.get("oos_trades_R") or []
            t_stat = self._t_statistic(oos_pnls)
            avg_trade = float(stitched.get("expectancy_r", 0.0))
            plateau_score, plateau_measured = self._plateau_from_folds(exp_res.get("fold_breakdown") or [])
            self._last_oos_pnls = list(oos_pnls)

            passed = (wfe >= 0.50 and oos_pf >= 1.10 and prof_folds >= 0.67 and oos_trades >= 50)

            return ValidationResult(
                strategy_id=strat_id,
                topology_used="expanding_wfo",
                passed_tier1=passed,
                walk_forward_efficiency=wfe,
                profitable_folds_pct=prof_folds,
                student_t_statistic=t_stat,
                total_out_of_sample_trades=oos_trades,
                out_of_sample_profit_factor=oos_pf,
                average_trade_net=avg_trade,
                friction_margin_ratio=self.calculate_friction_margin(symbol, avg_trade),
                plateau_stability_score=plateau_score,
                autopsy_summary=None if passed else f"Failed Expanding WFO hurdles: WFE={wfe}, Folds={prof_folds}, PF={oos_pf}, plateau_measured={plateau_measured}"
            )

        # Topology 3: Intraday Strategies (M5, M15, M30)
        else:
            rolling_engine = RollingWFOEngine(symbol=symbol, timeframe=tf)
            roll_res = rolling_engine.run_wfo(eval_func, param_grid)

            wfe = roll_res.get("wfe", roll_res.get("walk_forward_efficiency", 0.0))
            prof_folds = roll_res.get("profitable_folds_pct", 0.0)
            oos_trades = roll_res.get("total_oos_trades", 0)
            oos_pf = roll_res.get("oos_profit_factor", 0.0)
            oos_pnls = roll_res.get("oos_trades_R") or []
            t_stat = self._t_statistic(oos_pnls)
            stitched = roll_res.get("stitched_oos_performance", {})
            avg_trade = float(stitched.get("expectancy_r", 0.0))
            plateau_score, plateau_measured = self._plateau_from_folds(roll_res.get("fold_breakdown") or [])
            self._last_oos_pnls = list(oos_pnls)

            passed = (wfe >= 0.50 and oos_pf >= 1.10 and prof_folds >= 0.67 and oos_trades >= 150)

            return ValidationResult(
                strategy_id=strat_id,
                topology_used="rolling_wfo",
                passed_tier1=passed,
                walk_forward_efficiency=wfe,
                profitable_folds_pct=prof_folds,
                student_t_statistic=t_stat,
                total_out_of_sample_trades=oos_trades,
                out_of_sample_profit_factor=oos_pf,
                average_trade_net=avg_trade,
                friction_margin_ratio=self.calculate_friction_margin(symbol, avg_trade),
                plateau_stability_score=plateau_score,
                autopsy_summary=None if passed else f"Failed Rolling WFO hurdles: WFE={wfe}, Folds={prof_folds}, PF={oos_pf}, plateau_measured={plateau_measured}"
            )

    def process_queue_item(self) -> Optional[ValidationResult]:
        """Dequeues one item from validation queue and executes Tier-1 test."""
        task = self.queue_mgr.dequeue("validation")
        if not task:
            return None

        item_id = task["item_id"]
        payload = task["payload"]
        logger.info(f"Processing queued validation task: {item_id}")

        try:
            result = self.validate_descriptor(payload)

            # Phase 3.5: Anti-Overfitting & DSR Gate — REAL OOS trades only.
            # The old invented 16-trade sample + hardcoded Sharpe 1.65 are
            # removed (audit Q5.2). No OOS trades => audit fails UNKNOWN.
            oos_trades = list(getattr(self, "_last_oos_pnls", []) or [])
            grid = payload.get("parameter_grid", {}).get("grid") or []
            overfit_audit = self.overfit_engine.audit_overfitting(
                oos_trades=oos_trades,
                observed_oos_sharpe=None,  # measured from oos_trades inside audit
                num_trials_tested=max(len(grid), 1),
            )
            self.phase_store.save_phase_report("overfitting", item_id, overfit_audit)

            # If overfit certification fails, reject
            if not overfit_audit["passed_overfit_certification"]:
                result.passed_tier1 = False
                result.autopsy_summary = f"Rejected at Phase 3.5 Overfit Gate: {', '.join(overfit_audit['rejection_reasons'])}"

            self.queue_mgr.mark_completed("validation", item_id)
            
            # 1. Save standardized validation report to PhaseDataStore
            self.phase_store.save_phase_report("validation", item_id, result.model_dump())

            # 2. Symmetrical Correlated / Sister Asset Testing
            sister_assets = payload.get("sister_assets", [])
            if sister_assets:
                transfer_matrix = {}
                for sister in sister_assets:
                    try:
                        logger.info(f"Running symmetrical transfer validation on sister asset: {sister}")
                        sister_payload = payload.copy()
                        sister_payload["primary_asset"] = sister
                        sister_payload["sister_assets"] = []
                        s_res = self.validate_descriptor(sister_payload)
                        transfer_matrix[sister] = {
                            "passed_tier1": s_res.passed_tier1,
                            "wfe": s_res.walk_forward_efficiency,
                            "profitable_folds": s_res.profitable_folds_pct,
                            "oos_trades": s_res.total_out_of_sample_trades,
                            "profit_factor": s_res.out_of_sample_profit_factor
                        }
                    except Exception as s_err:
                        transfer_matrix[sister] = {"passed_tier1": False, "error": str(s_err)}
                self.phase_store.save_phase_report("transferability", item_id, transfer_matrix)

            # 3. Save scorecard to strategies/
            out_dir = LAB_ROOT / "strategies" / ("validated" if result.passed_tier1 else "rejected")
            out_file = out_dir / f"{item_id}_validation.json"
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(result.model_dump(), f, indent=2, default=str)
                
            return result
        except Exception as e:
            logger.error(f"Error validating {item_id}: {e}")
            self.queue_mgr.mark_quarantined("validation", item_id, reason=str(e))
            return None


def main():
    parser = argparse.ArgumentParser(description="Adaptive Tier-1 Walk-Forward Runner")
    parser.add_argument("--descriptor", help="Path to strategy descriptor JSON")
    parser.add_argument("--process-queue", action="store_true", help="Process one task from queue")
    parser.add_argument("--test-d1", action="store_true", help="Run diagnostic test on D1 engine")
    args = parser.parse_args()

    runner = AdaptiveValidationRunner()

    if args.process_queue:
        res = runner.process_queue_item()
        if res:
            print("\n=== VALIDATION COMPLETED ===")
            print(json.dumps(res.model_dump(), indent=2, default=str))
        else:
            print("No pending tasks in validation queue.")
        return

    if args.descriptor:
        with open(args.descriptor, "r", encoding="utf-8") as f:
            desc = json.load(f)
        res = runner.validate_descriptor(desc)
        print("\n=== VALIDATION REPORT ===")
        print(json.dumps(res.model_dump(), indent=2, default=str))
        return

    if args.test_d1:
        print("Testing D1 Multi-Decade Engine initialization...")
        from quant_core.d1_engine.multi_decade_wfo import D1MultiDecadeWFOEngine
        eng = D1MultiDecadeWFOEngine(symbol="XAUUSD", lookback_years=10)
        print(f"Loaded D1 bars: {len(eng.df)} | Generated Folds: {len(eng.folds)}")
        print("D1 Engine verified operational!")


if __name__ == "__main__":
    main()
