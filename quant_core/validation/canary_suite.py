"""
quant_core.validation.canary_suite
Pipeline Self-Validation & Canary Suite.

- Null Canaries: random-entry strategies must pass Stage 4 at <= 2% rate.
- Power Canaries: synthetic +0.25R edge at realistic sigma_R=1.0 must
  achieve >= 80% Stage-1 pass rate.
- Leak Canary: 1-bar lookahead feature generator must be caught at Stage 0.

All randomness uses seeded numpy Generators (spec seed 20261027) — never
the global RNG (F-7).
"""

import numpy as np
import pandas as pd
from typing import Any, Dict

from quant_core.validation.intake_validator import CausalityLeakException, FeatureCausalityTester
from quant_core.quant_constants import SEED
from quant_core.validation.raw_baseline_engine import RawBaselineEngine
from quant_core.validation.adaptive_cv_engine import AdaptiveCVEngine


class CanarySuite:
    def __init__(self, random_seed: int = SEED):
        self.random_seed = random_seed

    def run_leak_canary(self) -> bool:
        """Verifies that Stage 0 catches lookahead leaks."""
        rng = np.random.default_rng(self.random_seed)
        dates = pd.date_range("2024-01-01", periods=100, freq="15min")
        prices = 100.0 + np.cumsum(rng.normal(0, 1, 100))
        df = pd.DataFrame({
            "time": dates,
            "open": prices,
            "high": prices + 1.0,
            "low": prices - 1.0,
            "close": prices + rng.normal(0, 0.5, 100),
            "volume": 100.0,
        })

        def leaky_signals(data):
            next_ret = data["close"].shift(-1) - data["close"]
            return (next_ret > 0).astype(int)

        try:
            FeatureCausalityTester.test_feature_shift(df, leaky_signals, shift_tol=0.25)
            return False  # Failed to catch leak
        except CausalityLeakException:
            return True  # Successfully caught leak

    def run_null_canaries(self, n_strategies: int = 200) -> Dict[str, Any]:
        """
        Random-entry zero-edge strategies through Stage 1 & Stage 4.
        Hurdle: Stage-4 pass rate <= 2% (Type I error control).
        """
        passed_stage1 = 0
        passed_stage4 = 0

        stage1_engine = RawBaselineEngine(min_trades=100)
        cv_engine = AdaptiveCVEngine()

        for i in range(n_strategies):
            rng = np.random.default_rng(self.random_seed + i)
            trade_returns = rng.normal(0.0, 1.0, 150)
            costs = np.full(150, 0.05)

            s1_res = stage1_engine.evaluate(trade_returns, costs)
            if s1_res.passed:
                passed_stage1 += 1
                is_trades = trade_returns[:100] - costs[:100]
                oos_trades = trade_returns[100:] - costs[100:]
                fold_res = [{"oos_mean_R": float(np.mean(oos_trades[j:j + 10]))} for j in range(0, 50, 10)]
                cv_res = cv_engine.evaluate_cv_results(
                    "T1", is_trades, oos_trades, fold_res, random_seed=self.random_seed + i
                )
                if cv_res["passed"]:
                    passed_stage4 += 1

        stage4_pass_rate = passed_stage4 / n_strategies
        return {
            "total_null_strategies": n_strategies,
            "passed_stage1": passed_stage1,
            "passed_stage4": passed_stage4,
            "stage4_pass_rate": round(stage4_pass_rate, 4),
            "hurdle_met": stage4_pass_rate <= 0.02,
        }

    def run_power_canaries(self, n_strategies: int = 50, injected_edge_r: float = 0.25) -> Dict[str, Any]:
        """
        Synthetic strategies with a realistic +0.25R edge at sigma_R = 1.0
        (the old sigma=0.40 made power trivially high — audit Q10.5).
        Hurdle: Stage-1 pass rate >= 80%.
        """
        passed_count = 0
        stage1_engine = RawBaselineEngine(min_trades=100)

        for i in range(n_strategies):
            rng = np.random.default_rng(self.random_seed + 1000 + i)
            trade_returns = rng.normal(injected_edge_r + 0.05, 1.0, 150)
            costs = np.full(150, 0.05)
            res = stage1_engine.evaluate(trade_returns, costs)
            if res.passed:
                passed_count += 1

        power_rate = passed_count / n_strategies
        return {
            "total_power_strategies": n_strategies,
            "passed_count": passed_count,
            "power_rate": round(power_rate, 4),
            "hurdle_met": power_rate >= 0.80,
        }

    def execute_all(self) -> Dict[str, Any]:
        leak_caught = self.run_leak_canary()
        null_res = self.run_null_canaries(n_strategies=200)
        power_res = self.run_power_canaries(n_strategies=50)

        all_passed = leak_caught and null_res["hurdle_met"] and power_res["hurdle_met"]

        return {
            "all_canaries_passed": all_passed,
            "leak_canary_caught_100pct": leak_caught,
            "null_canary": null_res,
            "power_canary": power_res,
        }


if __name__ == "__main__":
    suite = CanarySuite()
    print("Executing Protocol v5.0 Canary Suite...")
    results = suite.execute_all()
    import json

    print(json.dumps(results, indent=2))
