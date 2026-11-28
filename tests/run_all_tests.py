"""
Comprehensive Modular Test Suite for Quant Lab Upgraded
Exercises and validates all core modules across 7 distinct subsystems:
1. Common Subsystem (Schemas, Queues, PhaseStore, StrategyID, ClusterState, Watchdog)
2. AI Engine Subsystem (Account Pool, Quota Tracker, CLI Drivers)
3. Intake Subsystem (Intake Coordinator, Knowledge Indexer, PDF Extractor, YouTube Scraper)
4. Quant Core Subsystem (Anti-Overfitting, Adaptive WFO, D1 Engine, Regime Classifier, Prop Simulation)
5. Agent Subsystem (Quant Agent Core, Telegram Bot Interface)
6. Web Dashboard Subsystem (FastAPI Endpoints, Health Telemetry, Graph Stats)
7. Master Daemon Subsystem (MasterQuantDaemon instantiation & queue polling)
"""

import os
import sys
import json
import time
import unittest
from pathlib import Path

# Setup paths
LAB_ROOT = Path(__file__).parent.parent.resolve()
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

TEMP_TEST_DIR = LAB_ROOT / "temp" / "unit_test_run"
TEMP_TEST_DIR.mkdir(parents=True, exist_ok=True)


class Test01CommonSubsystem(unittest.TestCase):
    """Verifies Common Subsystem modules."""

    def test_schemas(self):
        from common.schemas import StrategyDescriptor, StrategyRules, RawMediaItem
        rules = StrategyRules(
            macro_regime_gate="Daily > 200 EMA",
            structural_level="Session Asian sweep",
            execution_trigger="M15 candle close below range",
            exit_architecture="1.5R target"
        )
        desc = StrategyDescriptor(
            strategy_id="TEST-001",
            strategy_name="Unit Test Strategy",
            archetype="breakout_range",
            primary_asset="XAUUSD",
            timeframe="M15",
            lookback_years=4,
            rules=rules
        )
        self.assertEqual(desc.strategy_id, "TEST-001")
        self.assertEqual(desc.rules.macro_regime_gate, "Daily > 200 EMA")

    def test_queue_manager(self):
        from common.queue_manager import QueueManager
        q_dir = TEMP_TEST_DIR / "queues"
        qm = QueueManager(base_dir=q_dir)
        item_id = "test_queue_item_1"
        saved = qm.enqueue("intake", item_id, {"msg": "hello", "val": 42})
        self.assertTrue(saved.exists())
        
        depths = qm.get_queue_depth()
        self.assertGreaterEqual(depths.get("intake", 0), 1)

        deq = qm.dequeue("intake")
        self.assertIsNotNone(deq)
        self.assertEqual(deq.get("payload", {}).get("val"), 42)

    def test_phase_store(self):
        from common.phase_store import PhaseDataStore
        ps = PhaseDataStore(base_dir=TEMP_TEST_DIR / "reports")
        saved = ps.save_phase_report("baseline", "TEST-002", {"ev": 0.35, "pass": True})
        self.assertTrue(saved.exists())
        
        rep = ps.get_phase_report("baseline", "TEST-002")
        self.assertIsNotNone(rep)
        self.assertEqual(rep.get("data", {}).get("ev"), 0.35)

        dossier = ps.get_strategy_full_dossier("TEST-002")
        self.assertIn("baseline", dossier)

    def test_strategy_id_manager(self):
        from common.strategy_id_manager import peek_current_strategy_id
        cid = peek_current_strategy_id()
        self.assertTrue(cid.startswith("STRAT-"))

    def test_cluster_state(self):
        from common.cluster_state import ClusterStateManager
        cs = ClusterStateManager(state_file=TEMP_TEST_DIR / "cluster_state.json")
        cs.set_state("WORKING", "TESTING", {"progress": 50})
        st = cs.get_state()
        self.assertEqual(st.get("state"), "WORKING")
        self.assertEqual(st.get("keyword"), "TESTING")
        cs.set_state("IDLE", "IDLE", None)
        st2 = cs.get_state()
        self.assertEqual(st2.get("state"), "IDLE")

    def test_watchdog(self):
        from common.watchdog import run_guarded_subprocess
        res = run_guarded_subprocess([sys.executable, "-c", "print('WATCHDOG_OK')"], timeout_seconds=5)
        self.assertTrue(res["success"])
        self.assertIn("WATCHDOG_OK", res["stdout"])


class Test02AIEngineSubsystem(unittest.TestCase):
    """Verifies AI Engine modules."""

    def test_account_pool(self):
        from ai_engine.account_manager import MultiAccountAIManager
        ai_mgr = MultiAccountAIManager()
        rep = ai_mgr.get_status_report()
        self.assertGreaterEqual(rep.get("total_accounts", 0), 2)
        acc = ai_mgr.get_next_available_account()
        self.assertIsNotNone(acc)

    def test_quota_tracker(self):
        from ai_engine.quota_tracker import QuotaTracker
        tracker = QuotaTracker(default_cooldown_seconds=10)
        self.assertTrue(tracker.is_available("test_acc"))
        tracker.mark_rate_limited("test_acc")
        self.assertFalse(tracker.is_available("test_acc"))
        tracker.mark_success("test_acc")

    def test_drivers_instantiation(self):
        from ai_engine.gemini_cli_driver import GeminiCLIDriver
        from ai_engine.antigravity_driver import AntigravityDriver
        g_driver = GeminiCLIDriver()
        a_driver = AntigravityDriver()
        self.assertIsNotNone(g_driver)
        self.assertIsNotNone(a_driver)


class Test03IntakeSubsystem(unittest.TestCase):
    """Verifies Intake modules."""

    def test_intake_coordinator(self):
        from intake.intake_coordinator import IntakeCoordinator
        coord = IntakeCoordinator()
        ledger = coord._load_ledger()
        self.assertIn("items", ledger)

    def test_youtube_scraper_regex(self):
        from intake.scrapers.youtube_scraper import YouTubeScraper
        vid1 = YouTubeScraper.extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        vid2 = YouTubeScraper.extract_video_id("https://youtu.be/dQw4w9WgXcQ")
        vid3 = YouTubeScraper.extract_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ")
        self.assertEqual(vid1, "dQw4w9WgXcQ")
        self.assertEqual(vid2, "dQw4w9WgXcQ")
        self.assertEqual(vid3, "dQw4w9WgXcQ")

    def test_pdf_extractor_class(self):
        from intake.parsers.pdf_extractor import PDFExtractor
        ext = PDFExtractor()
        # Test nonexistent file handling
        res = ext.extract_text_from_pdf("nonexistent_dummy.pdf")
        self.assertFalse(res["success"])


class Test04QuantCoreSubsystem(unittest.TestCase):
    """Verifies Quant Core modules."""

    def test_anti_overfitting_engine(self):
        # Honest inputs only (F-5/F-10): measured Sharpe from the trades,
        # real neighbourhood scores, cross-trial Sharpes for Var[SR].
        # Missing inputs must yield UNKNOWN/fail, never fabricated passes.
        from quant_core.validation.anti_overfitting import AntiOverfittingEngine
        import numpy as np
        rng = np.random.default_rng(20261027)
        trades = list(rng.normal(0.10, 1.0, 200))
        engine = AntiOverfittingEngine()
        audit = engine.audit_overfitting(
            oos_trades=trades,
            observed_oos_sharpe=None,  # measured inside from trades
            num_trials_tested=8,
            optimal_score=0.12,
            neighborhood_scores=[0.11, 0.115, 0.105, 0.12],
            trial_sharpes=[0.05, 0.08, 0.02, 0.11, 0.07, 0.09, 0.04, 0.10],
        )
        self.assertIn("deflated_sharpe_ratio", audit)
        self.assertIn("passed_overfit_certification", audit)
        self.assertIsNotNone(audit["deflated_sharpe_ratio"])
        # Without cross-trial variance the DSR is UNKNOWN -> audit fails closed
        audit_unknown = engine.audit_overfitting(
            oos_trades=trades,
            num_trials_tested=8,
            optimal_score=0.12,
            neighborhood_scores=[0.11, 0.115, 0.105, 0.12],
        )
        self.assertIsNone(audit_unknown["deflated_sharpe_ratio"])
        self.assertFalse(audit_unknown["passed_overfit_certification"])

    def test_adaptive_wfo_runner_init(self):
        from quant_core.validation.adaptive_wfo import AdaptiveValidationRunner
        runner = AdaptiveValidationRunner()
        self.assertIsNotNone(runner.overfit_engine)

    def test_regime_classifier(self):
        from quant_core.regimes.classifier import MarketRegimeClassifier
        classifier = MarketRegimeClassifier()
        self.assertIsNotNone(classifier)

    def test_prop_simulation(self):
        from quant_core.prop_simulation.risk_thermostat import DrawdownRiskThermostat
        thermostat = DrawdownRiskThermostat(base_risk_pct=0.50)
        risk_info = thermostat.get_current_risk(current_daily_dd_pct=0.5, current_total_dd_pct=1.0)
        self.assertGreater(risk_info["risk_pct"], 0.0)


class Test05AgentSubsystem(unittest.TestCase):
    """Verifies Agent modules."""

    def test_agent_core(self):
        from agent.agent_core import QuantAgentCore
        agent = QuantAgentCore()
        status_reply = agent.handle_user_message("status")
        self.assertIn("Quant Lab", status_reply)

    def test_telegram_bot_init(self):
        from agent.telegram_bot import TelegramBot
        bot = TelegramBot()
        self.assertIsNotNone(bot.token)


class Test06WebDashboardSubsystem(unittest.TestCase):
    """Verifies Web Dashboard FastAPI Backend."""

    def test_fastapi_endpoints(self):
        from fastapi.testclient import TestClient
        from web_dashboard.backend.server import app
        client = TestClient(app)

        # 1. Homepage
        r_home = client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn("Quant Lab", r_home.text)

        # 2. Status
        r_status = client.get("/api/status")
        self.assertEqual(r_status.status_code, 200)
        data = r_status.json()
        self.assertIn("engine_state", data)
        self.assertIn("next_strategy_id", data)

        # 3. Graph Stats
        r_graph = client.get("/api/graph/stats")
        self.assertEqual(r_graph.status_code, 200)
        self.assertEqual(r_graph.json().get("nodes"), 3113)

        # 4. Validated Strategies
        r_val = client.get("/api/strategies/validated")
        self.assertEqual(r_val.status_code, 200)

        # 5. Rejected Strategies
        r_rej = client.get("/api/strategies/rejected")
        self.assertEqual(r_rej.status_code, 200)


class Test07MasterDaemonSubsystem(unittest.TestCase):
    """Verifies Master Daemon instantiation."""

    def test_daemon_init(self):
        from daemon.master_daemon import MasterQuantDaemon
        daemon = MasterQuantDaemon()
        self.assertTrue(daemon.is_running)
        self.assertIsNotNone(daemon.queue_mgr)


def cleanup():
    """Removes temporary test files."""
    import shutil
    if TEMP_TEST_DIR.exists():
        try:
            shutil.rmtree(TEMP_TEST_DIR)
        except Exception:
            pass


if __name__ == "__main__":
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    suite.addTests(loader.loadTestsFromTestCase(Test01CommonSubsystem))
    suite.addTests(loader.loadTestsFromTestCase(Test02AIEngineSubsystem))
    suite.addTests(loader.loadTestsFromTestCase(Test03IntakeSubsystem))
    suite.addTests(loader.loadTestsFromTestCase(Test04QuantCoreSubsystem))
    suite.addTests(loader.loadTestsFromTestCase(Test05AgentSubsystem))
    suite.addTests(loader.loadTestsFromTestCase(Test06WebDashboardSubsystem))
    suite.addTests(loader.loadTestsFromTestCase(Test07MasterDaemonSubsystem))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    cleanup()
    sys.exit(0 if result.wasSuccessful() else 1)
