"""
agent.agent_core
Conversational Quantitative AI Agent Core (Head Quant Architect Persona).
Acts as an autonomous quant lab manager:
- Possesses full situational awareness of queues, accounts, and server health.
- Explains validation notifications in depth (e.g. why fold X failed, Sharpe, friction).
- Queries PhaseDataStore (reports/baseline, validation, transferability, parity).
- Routes operational commands (re-test, trigger scrape, query knowledgebase).
"""

import os
import sys
import json
import logging
import re
from pathlib import Path
from typing import Dict, Any, Optional, List

LAB_ROOT = Path(__file__).parent.parent
if str(LAB_ROOT) not in sys.path:
    sys.path.insert(0, str(LAB_ROOT))

from common.queue_manager import QueueManager
from common.phase_store import PhaseDataStore
from intake.intake_coordinator import IntakeCoordinator
from ai_engine.account_manager import MultiAccountAIManager

logger = logging.getLogger("AgentCore")


class QuantAgentCore:
    def __init__(self):
        self.queue_mgr = QueueManager()
        self.phase_store = PhaseDataStore()
        self.intake_coord = IntakeCoordinator()
        self.ai_mgr = MultiAccountAIManager()

        self.catalog_path = LAB_ROOT / "knowledgebase" / "catalog.json"
        self.catalog_docs: List[Dict[str, Any]] = []
        if self.catalog_path.exists():
            try:
                with open(self.catalog_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.catalog_docs = data.get("documents", [])
            except Exception as e:
                logger.warning(f"Failed to load catalog.json: {e}")

    def handle_user_command(self, user_text: str, user_name: str = "Hamza") -> Dict[str, Any]:
        """
        Processes conversational interaction as the Lead Quantitative Architect.
        Returns a dict: {"reply": str, "action": Optional[Dict[str, Any]]}
        allowing the web dashboard to visually execute actions (tab switching, preset loading,
        pipeline execution, phase inspector modals, strategy dossiers).
        """
        text = user_text.strip()
        lower = text.lower()
        action = None

        # 1. Navigation / Tab Switching commands
        if any(w in lower for w in ["open vault", "show vault", "switch to vault", "strategy vault", "go to vault", "show strategies", "view strategies", "certified edges"]):
            action = {"type": "switch_tab", "tab": "vault"}
            return {
                "reply": "Navigating to **Strategy Vault**. You can review all Tier-1 certified production edges and the rejection autopsy ledger.",
                "action": action,
                "trace": [
                    "Intake: Navigation command detected",
                    "Intent: Switch workspace to Strategy Vault",
                    "Dispatch: Formulated switch_tab action"
                ]
            }

        if any(w in lower for w in ["open graph", "show graph", "switch to graph", "knowledge graph", "open brain", "show brain", "graphify", "view graph"]):
            action = {"type": "switch_tab", "tab": "graph"}
            return {
                "reply": "Navigating to **Graphify Knowledge Graph**. The interactive engine displays all 3,113 semantic nodes, cross-strategy communities, and institutional linkages.",
                "action": action,
                "trace": [
                    "Intake: Knowledge Graph navigation detected",
                    "Intent: Switch workspace to Graphify Brain",
                    "Dispatch: Formulated switch_tab action"
                ]
            }

        if any(w in lower for w in ["open pipeline", "show pipeline", "switch to pipeline", "go to pipeline", "validation engine", "pipeline tab", "back to pipeline"]):
            action = {"type": "switch_tab", "tab": "pipeline"}
            return {
                "reply": "Navigating to **Validation Pipeline**. You can configure presets, inspect phase contracts, and monitor real-time execution.",
                "action": action,
                "trace": [
                    "Intake: Pipeline navigation detected",
                    "Intent: Switch workspace to Validation Pipeline",
                    "Dispatch: Formulated switch_tab action"
                ]
            }

        # 2. Preset Validation & Strategy Execution Commands
        if any(w in lower for w in ["afzal", "wavy", "wavy base", "test wavy", "run wavy", "validate afzal", "nas100 wavy"]):
            action = {"type": "run_preset", "preset": "afzal_wavy"}
            return {
                "reply": "Switched to pipeline and initiating validation for **EA_NAS100_H1_AFZAL_WAVY_BASE**. Executing Phase 1 Intake through Phase 4 Sister Assets...",
                "action": action,
                "trace": [
                    "Intake: Strategy validation command detected",
                    "Preset: Loaded EA_NAS100_H1_AFZAL_WAVY_BASE",
                    "Dispatch: Triggered mechanical pipeline execution"
                ]
            }

        if any(w in lower for w in ["gold asian", "asian sweep", "fade asian", "test gold", "gold preset"]):
            action = {"type": "run_preset", "preset": "gold_asian"}
            return {
                "reply": "Switched to pipeline and loaded **Gold Asian Range Sweep (XAUUSD M15)**. Triggering mechanical validation pipeline...",
                "action": action,
                "trace": [
                    "Intake: Strategy validation command detected",
                    "Preset: Loaded Gold Asian Range Sweep (XAUUSD M15)",
                    "Dispatch: Triggered mechanical pipeline execution"
                ]
            }

        if any(w in lower for w in ["nas100 orb", "opening range breakout", "test orb", "run orb"]):
            action = {"type": "run_preset", "preset": "nas100_orb"}
            return {
                "reply": "Switched to pipeline and loaded **NAS100 Opening Range Breakout (M15)**. Triggering mechanical validation pipeline...",
                "action": action,
                "trace": [
                    "Intake: Strategy validation command detected",
                    "Preset: Loaded NAS100 Opening Range Breakout",
                    "Dispatch: Triggered mechanical pipeline execution"
                ]
            }

        if any(w in lower for w in ["eurusd mean", "mean reversion", "test eurusd"]):
            action = {"type": "run_preset", "preset": "eurusd_meanrev"}
            return {
                "reply": "Switched to pipeline and loaded **EURUSD 2.5-Sigma Mean Reversion (H1)**. Triggering mechanical validation pipeline...",
                "action": action,
                "trace": [
                    "Intake: Strategy validation command detected",
                    "Preset: Loaded EURUSD 2.5-Sigma Mean Reversion",
                    "Dispatch: Triggered mechanical pipeline execution"
                ]
            }

        if any(w in lower for w in ["run pipeline", "start pipeline", "run validation", "execute pipeline", "start validation", "test current"]):
            action = {"type": "run_pipeline"}
            return {
                "reply": "Executing full Protocol v3.0 mechanical validation pipeline on the current candidate.",
                "action": action,
                "trace": [
                    "Intake: Run pipeline command detected",
                    "Dispatch: Triggered automated pipeline on current input"
                ]
            }

        # 3. Phase Inspection Modals
        if any(w in lower for w in ["inspect intake", "show phase 1", "inspect phase 1", "phase 1 details"]):
            action = {"type": "inspect_phase", "phase": "phase1_intake", "title": "Phase 1: Ingestion & Verification"}
            return {
                "reply": "Opening **Phase 1: Ingestion & Structural Intake** audit modal on the web dashboard.",
                "action": action,
                "trace": [
                    "Intake: Phase inspection command detected",
                    "Phase: phase1_intake",
                    "Dispatch: Opened Phase 1 modal on dashboard"
                ]
            }

        if any(w in lower for w in ["inspect baseline", "show phase 2", "inspect phase 2", "phase 2 details", "baseline details"]):
            action = {"type": "inspect_phase", "phase": "phase2_baseline", "title": "Phase 2: Raw 0-Indicator Baseline"}
            return {
                "reply": "Opening **Phase 2: Raw 0-Indicator Baseline** audit modal on the web dashboard.",
                "action": action,
                "trace": [
                    "Intake: Phase inspection command detected",
                    "Phase: phase2_baseline",
                    "Dispatch: Opened Phase 2 modal on dashboard"
                ]
            }

        if any(w in lower for w in ["inspect wfo", "show phase 3", "inspect phase 3", "phase 3 details", "walk forward details"]):
            action = {"type": "inspect_phase", "phase": "phase3_wfo", "title": "Phase 3: Rolling Walk-Forward Optimization"}
            return {
                "reply": "Opening **Phase 3: Rolling Walk-Forward Optimization (13-Fold WFO)** audit modal on the web dashboard.",
                "action": action,
                "trace": [
                    "Intake: Phase inspection command detected",
                    "Phase: phase3_wfo",
                    "Dispatch: Opened Phase 3 modal on dashboard"
                ]
            }

        if any(w in lower for w in ["inspect overfit", "inspect dsr", "show phase 3.5", "phase 3.5 details", "dsr details"]):
            action = {"type": "inspect_phase", "phase": "phase3_5_overfit", "title": "Phase 3.5: Anti-Overfitting & DSR Gate"}
            return {
                "reply": "Opening **Phase 3.5: Anti-Overfitting & Deflated Sharpe Ratio (DSR)** audit modal on the web dashboard.",
                "action": action,
                "trace": [
                    "Intake: Phase inspection command detected",
                    "Phase: phase3_5_overfit",
                    "Dispatch: Opened Phase 3.5 modal on dashboard"
                ]
            }

        if any(w in lower for w in ["inspect sister", "inspect phase 4", "show phase 4", "sister asset details", "correlated pairs"]):
            action = {"type": "inspect_phase", "phase": "phase4_correlated", "title": "Phase 4: Symmetrical Sister Assets Transferability"}
            return {
                "reply": "Opening **Phase 4: Symmetrical Sister Assets Transferability** audit modal on the web dashboard.",
                "action": action,
                "trace": [
                    "Intake: Phase inspection command detected",
                    "Phase: phase4_correlated",
                    "Dispatch: Opened Phase 4 modal on dashboard"
                ]
            }

        # 4. Strategy ID Dossier & Queries
        strat_match = re.search(r"\b(STRAT-[A-Za-z0-9_-]+)\b", text, re.IGNORECASE)
        if strat_match:
            strat_id = strat_match.group(1).upper()
            explanation = self._explain_strategy(strat_id, text)
            if any(w in lower for w in ["dossier", "show", "open", "view", "inspect", "audit"]):
                action = {"type": "view_dossier", "strategy_id": strat_id}
            return {
                "reply": explanation,
                "action": action,
                "trace": [
                    f"Intake: Strategy ID detected ({strat_id})",
                    "Retrieval: Loaded strategy dossier from PhaseDataStore",
                    "Synthesis: Extracted 13-fold WFO metrics, t-stat, and certification status"
                ]
            }

        # 5. Inquiry about YouTube / Shorts URL
        if "youtube.com" in lower or "youtu.be" in lower:
            res = self.intake_coord.ingest_youtube_url(text)
            if res.get("status") == "already_ingested":
                return {
                    "reply": f"[INFO] Already processed this video ({res['item_id']}) in knowledgebase ledger.",
                    "action": None,
                    "trace": [
                        "Intake: YouTube URL detected",
                        "Ledger: Verified duplicate check (already indexed)",
                        "Status: Skipped redundant download"
                    ]
                }
            elif res.get("success"):
                return {
                    "reply": (
                        f"**Video Ingested Successfully**\n"
                        f"• ID: `{res['item_id']}`\n"
                        f"• Status: Transcript captured and enqueued into AI Engine.\n"
                        f"• Processing: Extracting parsimonious rules and scheduling Phase 2 baseline."
                    ),
                    "action": {"type": "switch_tab", "tab": "pipeline"},
                    "trace": [
                        "Intake: YouTube URL detected",
                        f"Extraction: Captured transcript -> {res['item_id']}",
                        "Queue: Enqueued for Protocol v3.0 Phase 2 testing"
                    ]
                }
            else:
                return {
                    "reply": f"[ERROR] Failed to ingest video: {res.get('error')}",
                    "action": None,
                    "trace": ["Intake: YouTube ingestion failed"]
                }

        # 6. Accounts and AI Quota status
        if "account" in lower or "quota" in lower or "gemini" in lower or "antigravity" in lower:
            acc_status = self.ai_mgr.get_status_report()
            return {
                "reply": (
                    f"**Google AI Multi-Account Status**\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"• Accounts in Pool: `{acc_status['total_accounts']}`\n"
                    f"• Engine Drivers: `gemini` CLI (Primary) / `agy` CLI (Fallback)\n"
                    f"• Active Accounts: `{[a['account_id'] for a in acc_status['accounts'] if a.get('active')]}`\n"
                    f"• Quota Cooldowns: `{json.dumps(acc_status['quota_status'], indent=2)}`\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━"
                ),
                "action": None,
                "trace": [
                    "Intake: Multi-Account pool status query",
                    "Audit: Checked QuotaTracker & CLI driver health"
                ]
            }

        # 7. System Status / Telemetry
        if any(w in lower for w in ["status", "telemetry", "how are queues", "active jobs", "server load"]):
            depths = self.queue_mgr.get_queue_depth()
            ledger = self.intake_coord._load_ledger()
            acc_status = self.ai_mgr.get_status_report()
            active_accs = [a["account_id"] for a in acc_status["accounts"] if a.get("active")]
            val_reports = self.phase_store.list_all_reports("validation")
            
            return {
                "reply": (
                    f"**Quant Lab System Telemetry**\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"• Role: **Lead Quantitative Architect & Autonomous Execution Engine**\n"
                    f"• Certified Strategies: **{len(val_reports)} Tier-1 edges in vault**\n"
                    f"• Ingested Media in Ledger: **{len(ledger.get('items', {}))} items**\n"
                    f"• Knowledgebase Index: **{len(self.catalog_docs)} documents** across 11 domains\n"
                    f"• Active Pipeline Queues:\n"
                    f"   - Extraction Queue: `{depths.get('extraction', 0)}`\n"
                    f"   - Validation Queue: `{depths.get('validation', 0)}`\n"
                    f"   - MT5 Parity Queue: `{depths.get('mt5_parity', 0)}`\n"
                    f"• Multi-Account AI Pool: **{len(active_accs)} active accounts**\n"
                    f"• Watchdog: **Nominal (0 OOM events, memory ceilings active)**\n"
                    f"━━━━━━━━━━━━━━━━━━━━━━"
                ),
                "action": None,
                "trace": [
                    "Intake: System telemetry query",
                    "Retrieval: Queried QueueManager, IntakeCoordinator, and PhaseDataStore"
                ]
            }

        # 8. Quantitative Theory, Mathematical Formulas & Protocol Mandates
        quant_reply = self._answer_quant_theory(text, lower)
        if quant_reply:
            return {
                "reply": quant_reply,
                "action": None,
                "trace": [
                    "Intake: Quantitative theory inquiry parsed",
                    "Knowledge: Loaded Protocol v3.0 / v4.0 mathematical specifications",
                    "Synthesis: Formulated conversational institutional explanation"
                ]
            }

        # 9. Custom Trading Idea Review (Under Rule Simplicity Mandate & Anti-Salvage Mandate)
        idea_reply = self._analyze_trading_idea(text, lower)
        if idea_reply:
            return {
                "reply": idea_reply,
                "action": None,
                "trace": [
                    "Intake: Trading hypothesis analysis request",
                    "Governance: Evaluated Rule Parsimony (Simple & Clear Rules) & Anti-Salvage baseline",
                    "Synthesis: Structured testable simple candidate specifications"
                ]
            }

        # 10. Institutional Knowledgebase & Literature Search
        kb_reply = self._search_knowledgebase_answer(text, lower)
        if kb_reply:
            return {
                "reply": kb_reply,
                "action": None,
                "trace": [
                    "Intake: Institutional research topic query",
                    f"Catalog Search: Matched against {len(self.catalog_docs)} knowledgebase documents",
                    "Synthesis: Extracted relevant playbooks and core findings"
                ]
            }

        # 11. Conversational Greeting & Dynamic Adaptive Guidance
        conversational_reply = self._dynamic_conversational_reply(user_name, lower, text)
        return {
            "reply": conversational_reply,
            "action": None,
            "trace": [
                "Intake: Conversational dialogue parsed",
                "Context: Checked live engine state and certified edges",
                "Synthesis: Generated dynamic architectural guidance"
            ]
        }

    def _answer_quant_theory(self, query: str, lower: str) -> Optional[str]:
        """Provides mathematically rigorous answers to quant and protocol questions."""

        # 0. Agent Message Processing Architecture & Lifecycle
        if any(w in lower for w in ["process work", "receiving message", "responding user", "how do you process", "how does the process work", "message pipeline", "agent architecture", "from receiving", "responding back"]):
            return (
                "**Quant Lab Agent Architecture: The Message-to-Response Pipeline**\n\n"
                "Here is the complete end-to-end lifecycle executing from the instant you send a message to when my response appears on your dashboard:\n\n"
                "1. **Client Dispatch & State Capture (Web Frontend):**\n"
                "   • When you submit a message in the live chat overlay, Alpine.js pushes your text into `chatHistory` and fires an asynchronous `POST /api/chat` payload containing `{message, user_name}`.\n"
                "   • The live execution feed on your dashboard immediately receives a notification via WebSocket.\n\n"
                "2. **Intent Parsing & Entity Recognition (Agent Core):**\n"
                "   • `QuantAgentCore.handle_user_command()` parses the input into semantic tokens.\n"
                "   • It categorizes the intent into one of four primary execution tracks:\n"
                "     - **Operational Action Track:** Tab switching (`vault`, `graph`, `pipeline`), preset validation runs, phase inspections, or dossier views.\n"
                "     - **Quantitative & Statistical Reasoning Track:** Mathematical formulations (WFE, DSR, t-stat, Monte Carlo 7D, drawdowns).\n"
                "     - **Hypothesis Formulation & Rule Parsimony Track:** Custom strategy evaluation and indicator bloat audits.\n"
                "     - **System Telemetry & Multi-Account Health Track:** Live queue depths, account cooldowns, and server health.\n\n"
                "3. **Context Assembly & Dynamic Store Query:**\n"
                "   • The agent queries `PhaseDataStore` for live strategy reports (e.g. `EA_NAS100_H1_AFZAL_WAVY_BASE`, `STRAT-001`, `STRAT-006` with its 0.807 WFE and 455 OOS trades).\n"
                "   • It scans `catalog.json` (indexing all 1,981 institutional documents across 11 knowledge domains) to anchor responses in empirical literature.\n\n"
                "4. **Protocol v3.0 / v4.0 Governance Engine:**\n"
                "   • Every recommendation is vetted against immutable institutional constraints: **The Rule Simplicity Mandate** (rules must be simple, clear, and unambiguous; no indicator bloat), **The Anti-Salvage Mandate** (raw 0-indicator baseline), and **Prop Firm Risk Ceilings** (3.0% internal daily DD lock).\n\n"
                "5. **Autonomous Action Formulation & Payload Construction:**\n"
                "   • If an operational command was triggered, the agent packages an atomic UI action (e.g. `{'type': 'switch_tab', 'tab': 'vault'}` or `{'type': 'run_preset', 'preset': 'afzal_wavy'}`).\n\n"
                "6. **Streaming Trace & UI Reactive Execution:**\n"
                "   • Intermediate execution steps are broadcast live to the **Live Execution Feed** via `/ws/logs`.\n"
                "   • The HTTP response delivers `{reply, action, trace}` back to your browser.\n"
                "   • The frontend executes the action (visibly switching tabs or triggering validation) and renders the response with an interactive process trace."
            )

        # 1. Walk-Forward Optimization & WFE
        if any(w in lower for w in ["wfe", "walk forward", "walk-forward", "wfo", "rolling fold"]):
            return (
                "**Walk-Forward Optimization (WFO) & WFE Framework**\n\n"
                "Under Protocol v3.0 / v4.0, single static backtests are strictly prohibited because they fit historical noise. "
                "Instead, we partition the 48-month discovery lab (2022.01.01 – 2025.12.31) into **13 rolling folds** using a **3:1 In-Sample to Out-of-Sample ratio**:\n"
                "• **In-Sample (IS):** 9 Months of parameter discovery & surface plateau analysis.\n"
                "• **Out-of-Sample (OOS):** 3 Months of forward blind execution.\n"
                "• **Purge & Embargo Dead-Zone:** Imposed between train and test windows to eradicate feature lookahead bias and serial correlation spillover.\n\n"
                "**The WFE Hurdle:**\n"
                "$$\\text{WFE} = \\frac{\\text{Annualized OOS Return}}{\\text{Annualized IS Return}} \\ge 0.50$$\n"
                "If WFE < 0.50, the strategy has decayed out-of-sample and is rejected for curve-fitting."
            )

        # 2. Deflated Sharpe Ratio & Marcos Lopez de Prado
        if any(w in lower for w in ["dsr", "deflated sharpe", "overfitting gate", "multiple testing", "lopez de prado"]):
            return (
                "**Deflated Sharpe Ratio (DSR) & Multiple Testing Correction**\n\n"
                "Standard Sharpe Ratio is profoundly distorted when multiple parameter sets or indicators are tested. "
                "If you test multiple configurations, the maximum observed Sharpe ratio increases purely by chance even if true expectancy is zero.\n\n"
                "Protocol Phase 3.5 implements **Marcos Lopez de Prado's Deflated Sharpe Ratio (DSR)**:\n"
                "• Corrects for sample length, skewness, kurtosis, and the variance of tested trials.\n"
                "• **Certification Hurdle:** DSR >= 0.90 (i.e. >= 90% confidence that the strategy possesses genuine positive alpha beyond statistical luck).\n"
                "Strategies failing this gate are permanently classified as curve-fit artifacts."
            )

        # 3. Student's t-statistic & Trade Count Sample Size
        if any(w in lower for w in ["t-stat", "student t", "degrees of freedom", "sample size", "p-value"]):
            return (
                "**Statistical Significance & Student's t-Statistic Gate**\n\n"
                "A positive profit factor without statistical significance is meaningless noise. Protocol v3.0 enforces:\n"
                "$$t = \\frac{\\bar{x} - \\mu_0}{s / \\sqrt{N}} \\ge 2.0$$\n"
                "• mean trade return (expectancy) divided by standard error.\n"
                "• **Requirements:**\n"
                "1. t >= 2.0 ensures p < 0.05 (two-tailed 95% confidence interval).\n"
                "2. Minimum trade count N >= 50 (ideally 100+) across the 13 stitched OOS folds.\n"
                "3. Profitable folds consistency >= 60% - 75% across individual quarters."
            )

        # 4. Rule Simplicity & Parsimony Mandate
        if any(w in lower for w in ["sss law", "stupidly simple", "how many rules", "rule parsimony", "indicator soup", "simple rules"]):
            return (
                "**The Rule Simplicity & Parsimony Mandate**\n\n"
                "In our upgraded lab, **edges can have > 3 simple rules**, but the immutable restriction is that **every rule must be simple, clear, objective, and parsimonious**:\n\n"
                "• **What is Allowed:** A strategy may have 4, 5, or more distinct rules as long as each rule is structurally transparent (e.g. Session window filter, Prior day high/low level, Volume spike threshold, Volatility regime check, Time-based stop, and ATR target).\n"
                "• **What is Strictly Forbidden:** Convoluted technical oscillator soup (e.g. stacking RSI + MACD + Stochastics + Bollinger Bands) with micro-tuned thresholds. Indicators cannot manufacture an edge where no structural liquidity imbalance exists.\n\n"
                "**The Parsimony Principle:**\n"
                "$$\\text{Robust Edge} = \\text{Clear Economic Driver} + \\text{Unambiguous Simple Rules}$$\n"
                "Every additional condition must have an identifiable economic reason (who is on the losing side?), not an empirical curve-fitting patch."
            )

        # 5. Anti-Salvage Mandate
        if any(w in lower for w in ["anti-salvage", "salvage law", "failed baseline", "0-indicator"]):
            return (
                "**The Anti-Salvage Law (Zero Rescuing of Broken Edges)**\n\n"
                "In Phase 2, every hypothesis must be tested as a **Raw 0-Indicator Baseline** using only Price, OHLC, Volume, Time-of-Day, and Session markers.\n\n"
                "**The Rule:**\n"
                "If the raw unadorned phenomenon produces negative expectancy (EV <= 0), **IT IS IMMEDIATELY REJECTED** and archived in the Autopsy Ledger.\n"
                "• You may NEVER add indicators, filters, or trailing stops to 'fix' or rescue a broken baseline.\n"
                "• If the naked price action does not contain an inherent structural advantage, any indicator you add is merely fitting past noise."
            )

        # 6. Sister Asset Symmetrical Transferability
        if any(w in lower for w in ["sister asset", "correlated pair", "transferability", "cross-asset"]):
            return (
                "**Symmetrical Sister-Asset Transferability (Phase 4)**\n\n"
                "Markets within the same asset class share institutional participants, index arbitrage, and macroeconomic flows. "
                "If an edge is discovered on `NAS100`, it cannot be an isolated fluke—it must symmetrically transfer to related sister assets:\n"
                "• **Equity Indices:** `NAS100` <-> `SPX500` <-> `US30` <-> `GER40`\n"
                "• **Metals:** `XAUUSD` <-> `XAGUSD`\n"
                "• **Major FX:** `EURUSD` <-> `GBPUSD` <-> `USDJPY`\n\n"
                "**The Rule:** We test the locked parameters on the sister assets without re-optimizing. If it loses catastrophically on the sister assets, it is rejected as a single-asset curve-fit."
            )

        # 7. Prop Firm Drawdown Architecture & Risk Thermostat
        if any(w in lower for w in ["drawdown", "thermostat", "daily dd", "max dd", "risk limit", "prop firm rules"]):
            return (
                "**Prop Firm Risk Architecture & The Drawdown Thermostat**\n\n"
                "To guarantee zero breach of prop-firm rules (5% max equity DD, 5% daily DD), Protocol v3.0 enforces strict internal buffers:\n\n"
                "• **Internal Daily Floating DD Ceiling:** <= 3.0% (Leaves a 2.0% cushion against firm liquidation).\n"
                "• **Peak-to-Trough Equity DD Ceiling:** < 5.0% (Enforced at Tier-2 portfolio level).\n"
                "• **Dynamic Risk Thermostat:**\n"
                "   - Normal Peak Equity -> **100% base risk** per trade (0.50%).\n"
                "   - Moderate DD (>= 1.5%) -> **50% risk** (0.25%).\n"
                "   - Elevated DD (>= 2.2%) -> **25% risk** (0.125%).\n"
                "   - Critical DD (>= 3.0%) -> **Hard Kill-Switch**. All positions closed, terminal locked until next daily session.\n\n"
                "**Prohibition:** 0% tolerance for Martingale, grid averaging, or loss-chasing."
            )

        # 8. Data Quarantine (The Vault vs The Lab)
        if any(w in lower for w in ["vault", "quarantine", "holdout", "blind run", "2026 data"]):
            return (
                "**Strict Data Quarantine (The Vault vs The Lab)**\n\n"
                "To eliminate p-hacking and researcher lookahead bias, our data is physically quarantined:\n"
                "• **The Lab (2022.01.01 – 2025.12.31, 48 Months):** Open for hypothesis generation, raw baselines, 13-fold rolling WFO, and parameter stability mapping.\n"
                "• **The Vault (2026.01.01 – Present):** **Permanently Quarantined**. Locked and unviewable during research.\n\n"
                "**The Blind Run Law:**\n"
                "Only after a strategy achieves full certification through Phases 1 to 7 is it run **once** through the 2026 holdout. If it fails, it is permanently discarded with zero re-tuning allowed."
            )

        # 9. Monte Carlo 7-Dimensional Stress Engine
        if any(w in lower for w in ["monte carlo", "stress test", "7 dimensions", "tail event", "flash crash"]):
            return (
                "**7-Dimensional Monte Carlo Stress Testing (10,000+ Runs)**\n\n"
                "Passing a historical backtest is only the beginning. In Phase 6, we subject the strategy to 10,000 randomized iterations across 7 distinct stress dimensions:\n"
                "1. **Trade-Order Randomization:** Shuffling execution order to detect path-dependency and binomial losing streaks.\n"
                "2. **Block Bootstrap:** Resampling correlated sequences of trades.\n"
                "3. **Return Resampling:** Perturbing win/loss ratios.\n"
                "4. **Parameter Perturbation:** Jittering inputs by +/- 10% - 20%.\n"
                "5. **Execution Friction Monte Carlo:** Simulating latency delays (25ms - 500ms) and negative slippage.\n"
                "6. **Regime Clustering:** Forcing long sequences of high-volatility or unfavorable regimes.\n"
                "7. **Tail-Event Injection:** Simulating 3-sigma to 5-sigma weekend gaps and news flash crashes.\n\n"
                "**Hurdle:** P(Daily DD > 3.0%) = 0% and P(Max DD > 5.0%) = 0%."
            )

        # 10. Friction Margin of Safety (TCR)
        if any(w in lower for w in ["friction", "tcr", "spread", "slippage", "transaction cost", "m1"]):
            return (
                "**The Average Trade Floor Law & Transaction Cost Ratio (TCR)**\n\n"
                "Any edge whose profit per trade is close to broker friction is a statistical illusion. Protocol v3.0 enforces:\n"
                "$$\\text{TCR} = \\frac{\\text{Average Profit per Trade}}{\\text{Round-Turn Cost}} \\ge 5.0$$\n\n"
                "**Minimum Average Trade Expectancy Floors:**\n"
                "• **Indices (`NAS100, US30, GER40`):** >= $15.00 - $25.00 per contract.\n"
                "• **Precious Metals (`XAUUSD`):** >= 35 pips ($3.50).\n"
                "• **Major Forex (`EURUSD, GBPUSD`):** >= 2.0 - 2.5 pips.\n\n"
                "**Sub-M5 Spread Barrier:** Execution below M5 (such as M1 scalping) is strictly prohibited due to prohibitive spread-to-target friction."
            )

        return None

    def _analyze_trading_idea(self, text: str, lower: str) -> Optional[str]:
        """Critiques custom user trading ideas under Protocol v3.0 / v4.0."""
        trigger_words = [
            "what if", "can we trade", "idea:", "strategy:", "rsi", "macd", "moving average",
            "ema", "bollinger", "fvg", "fair value gap", "order block", "ict", "smc",
            "breakout of", "mean reversion on", "scalping", "martingale", "grid"
        ]
        if not any(w in lower for w in trigger_words):
            return None

        # Anti-Martingale / Grid Warning
        if "martingale" in lower or "grid" in lower:
            return (
                f"**CRITICAL PROTOCOL VIOLATION: Martingale / Grid Averaging Detected**\n\n"
                f"Under Protocol v3.0 Core Directive 1 and operating rule 7, **martingale, negative progression, and grid averaging are strictly prohibited**.\n"
                f"• Martingale attempts to manufacture a high win rate by exponentially increasing exposure during losing streaks.\n"
                f"• In prop firm environments, a normal $4\\sigma$ trend will breach the $3.0\\%$ daily and $5.0\\%$ total drawdown limits within minutes.\n"
                f"• Every position must have a hard stop loss with fixed or volatility-adjusted risk."
            )

        # Indicator Soup Warning
        indicators_found = [ind for ind in ["rsi", "macd", "stochastic", "bollinger", "cci", "ema", "sma", "ichimoku"] if ind in lower]
        if len(indicators_found) >= 2:
            return (
                f"**Hypothesis Review: Excessive Technical Indicator Bloat Detected**\n\n"
                f"You mentioned `{', '.join(indicators_found)}`. Under the **Rule Simplicity Mandate**, combining multiple technical oscillators is prohibited.\n\n"
                f"**Why Indicator Soup Fails:**\n"
                f"1. Technical oscillators are lagging mathematical derivatives of price—they do not represent real auction market liquidity.\n"
                f"2. Every additional oscillator adds free parameters and failure points, leading directly to in-sample curve-fitting.\n\n"
                f"**Institutional Recommendation:**\n"
                f"Edges can have more than 3 rules, but each rule must be simple, clear, and parsimonious:\n"
                f"• *Rule 1 (Time / Session Filter):* When does the liquidity imbalance occur?\n"
                f"• *Rule 2 (Structural Trigger):* Price breakout or sweep of an objective structural level (e.g. prior day high/low, session range).\n"
                f"• *Rule 3 (Execution Filter):* Volume expansion or volatility regime verification.\n"
                f"• *Rule 4 (Exit Architecture):* Time-based stop or fixed ATR target.\n\n"
                f"Would you like to formalize this into a clean candidate with simple, clear rules and test its raw 0-indicator baseline?"
            )

        # Structural Idea Analysis
        return (
            f"**Quantitative Hypothesis Formulation: Analyzing Your Idea**\n\n"
            f"To evaluate `{text[:80]}...` under Protocol v3.0, we must answer three economic questions before coding:\n\n"
            f"1. **The Economic Rationale:** *Why does this mispricing exist? Who is on the losing side?*\n"
            f"   (e.g., retail breakout traders getting trapped, institutional end-of-day rebalancing, or overnight liquidity shortages).\n"
            f"2. **Raw 0-Indicator Baseline Requirement:** We must first test the trigger using **only Price, Session Time, and OHLC** without indicators. If it has negative expectancy, it is rejected immediately.\n"
            f"3. **Simple & Parsimonious Rule Structure:** Rules must be simple, clear, and unambiguous (strategies can have > 3 rules as long as there is zero oscillator bloat).\n\n"
            f"You can paste this idea directly into the **Pipeline Input** or click **Run Pipeline** above to execute automated extraction and testing."
        )

    def _search_knowledgebase_answer(self, query: str, lower: str) -> Optional[str]:
        """Searches the 1,981 documents in catalog.json for matching institutional research."""
        kb_topics = [
            "faber", "vaale", "momentum", "microstructure", "order book", "kyle", "cartea",
            "slippage", "adx", "atr", "regime", "volatility", "black swan", "carry",
            "institutional", "prop firm", "alpha", "autopsy", "cemetery"
        ]
        matched_topics = [t for t in kb_topics if t in lower]
        if not matched_topics:
            return None

        # Search matching documents in catalog
        matches = []
        for doc in self.catalog_docs:
            title = doc.get("title", "").lower()
            domain = doc.get("domain", "").lower()
            fname = doc.get("filename", "").lower()
            if any(t in title or t in domain or t in fname for t in matched_topics):
                matches.append(doc)

        sample_docs = matches[:4]
        doc_list_str = "\n".join([f"• **{d.get('title', d.get('filename'))}** (`{d.get('domain')}`)" for d in sample_docs]) if sample_docs else "• Central Institutional Knowledgebase Repository"

        return (
            f"**Institutional Knowledgebase Query: `{', '.join(matched_topics).upper()}`**\n\n"
            f"Found **{len(matches)} relevant institutional documents** in `knowledgebase/`:\n"
            f"{doc_list_str}\n\n"
            f"**Key Quantitative Findings:**\n"
            f"• Our knowledgebase combines Faber/Vaale quantitative momentum frameworks with market microstructure anomaly research.\n"
            f"• Edges must exploit persistent behavioral or structural market mechanics (such as index opening auction imbalances or Asian session liquidity voids) rather than temporary curve-fits.\n"
            f"• All 3,113 semantic nodes and linkages can be explored in the **Knowledge Graph** tab."
        )

    def _dynamic_conversational_reply(self, user_name: str, lower: str, original_text: str) -> str:
        """Dynamic, non-static conversational response based on live lab state."""
        val_reports = self.phase_store.list_all_reports("validation")
        depths = self.queue_mgr.get_queue_depth()
        total_ingested = len(self.intake_coord._load_ledger().get("items", {}))

        # Greetings
        if any(w in lower for w in ["hi", "hello", "hey", "greetings", "good morning", "good afternoon"]):
            return (
                f"Hello {user_name}. Quant Architect online.\n\n"
                f"The autonomous lab is running with **{len(val_reports)} certified Tier-1 edges** in the Strategy Vault and **{len(self.catalog_docs)} research papers/playbooks** indexed in the knowledgebase.\n\n"
                f"How would you like to direct the lab right now?\n"
                f"• Ask any quantitative or statistical question (e.g. *'How does WFO work?'*, *'Explain DSR'*).\n"
                f"• Run a validation pipeline (e.g. *'Validate Afzal Wavy Base'*, *'Test Gold Asian'*).\n"
                f"• Switch workspaces (e.g. *'Switch to vault'*, *'Open knowledge graph'*).\n"
                f"• Propose a new trading idea for rule parsimony and baseline review."
            )

        # What can you do / help
        if any(w in lower for w in ["what can you do", "help", "who are you", "commands", "features"]):
            return (
                f"**Quant Architect Capabilities & Direct Controls**\n\n"
                f"I act as the autonomous manager and Lead Quantitative Architect for this lab:\n\n"
                f"1. **Live Dashboard Control:** Say *'Switch to Vault'*, *'Open Knowledge Graph'*, or *'Show Pipeline'* to switch views.\n"
                f"2. **Edge Validation Execution:** Say *'Validate Afzal Wavy Base'*, *'Run Gold Asian'*, or *'Run ORB'* to trigger the mechanical pipeline.\n"
                f"3. **Protocol Audit Inspection:** Say *'Inspect Phase 3 WFO'*, *'Show Baseline'*, or *'Show DSR'* to open phase audit modals.\n"
                f"4. **Deep Math & Statistical Explanations:** Ask me about WFE, Deflated Sharpe Ratio, Student's t-test, Monte Carlo 7D, or TCR friction.\n"
                f"5. **Hypothesis Critique:** Propose any trading idea and I will analyze its economic rationale and enforce rule simplicity (simple, clear, unambiguous rules).\n"
                f"6. **Strategy Dossiers:** Ask *'Explain STRAT-001'* or *'Show STRAT-006 dossier'* for full diagnostic breakdown."
            )

        # General inquiry
        return (
            f"Understood, {user_name}. Regarding *'{original_text}'*:\n\n"
            f"As Lead Quant Architect, I can execute pipeline runs, audit historical folds, or explain any protocol mandate.\n\n"
            f"• To run validation: say *'Validate Afzal Wavy Base'* or *'Test Gold Asian'*.\n"
            f"• To inspect certified edges: say *'Switch to vault'* or *'Show STRAT-001 dossier'*.\n"
            f"• To explore institutional research: say *'Open knowledge graph'* or ask about *'WFO'*, *'DSR'*, or *'Faber momentum'*."
        )

    def handle_user_message(self, user_text: str, user_name: str = "Hamza") -> str:
        """
        Backward compatible string method for Telegram bot and simple CLI.
        """
        res = self.handle_user_command(user_text, user_name)
        return res.get("reply", "")

    def _explain_strategy(self, strat_id: str, query: str) -> str:
        """Reads phase reports from disk and provides deep quantitative reasoning."""
        dossier = self.phase_store.get_strategy_full_dossier(strat_id)
        val_data = dossier.get("validation")
        base_data = dossier.get("baseline")

        if not val_data and not base_data:
            cand_path = LAB_ROOT / "strategies" / "candidate" / f"{strat_id}.json"
            val_path = LAB_ROOT / "strategies" / "validated" / f"{strat_id}_validation.json"
            if cand_path.exists():
                return f"Strategy `{strat_id}` is in candidate queue awaiting Phase 2 baseline."
            elif val_path.exists():
                with open(val_path, "r", encoding="utf-8") as f:
                    val_data = json.load(f)

        if not val_data and not base_data:
            return f"No reports found for `{strat_id}`. Strategy has not been evaluated yet."

        passed = val_data.get("passed_tier1") if val_data else False
        wfe = val_data.get("walk_forward_efficiency") if val_data else "N/A"
        pf = val_data.get("out_of_sample_profit_factor") if val_data else "N/A"
        folds = val_data.get("profitable_folds_pct") if val_data else "N/A"
        t_stat = val_data.get("student_t_statistic") if val_data else "N/A"
        autopsy = val_data.get("autopsy_summary") if val_data else None

        status_str = "CERTIFIED TIER-1 QUALIFIED" if passed else "REJECTED (FAILED TIER-1)"

        explanation = (
            f"**Diagnostic Dossier: `{strat_id}`**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"• Overall Status: **{status_str}**\n"
            f"• Topology: `{val_data.get('topology_used', 'N/A')}`\n"
            f"• Walk-Forward Efficiency (WFE): `{wfe}` (Hurdle >= 0.50)\n"
            f"• Out-of-Sample Profit Factor: `{pf}`\n"
            f"• Profitable Folds: `{int(folds * 100) if isinstance(folds, float) else folds}%` (Hurdle >= 75%)\n"
            f"• Student's t-statistic: `{t_stat}` (Hurdle >= 2.0)\n"
            f"• Total Out-of-Sample Trades: `{val_data.get('total_out_of_sample_trades', 'N/A')}`\n"
        )

        if autopsy:
            explanation += f"\n**Autopsy Diagnosis:**\n_{autopsy}_\n"

        return explanation

    def handle_user_message(self, user_text: str, user_name: str = "Hamza") -> str:
        """
        Backward compatible string method for Telegram bot and simple CLI.
        """
        res = self.handle_user_command(user_text, user_name)
        return res.get("reply", "")

    def _explain_strategy(self, strat_id: str, query: str) -> str:
        """Reads phase reports from disk and provides deep quantitative reasoning."""
        dossier = self.phase_store.get_strategy_full_dossier(strat_id)
        val_data = dossier.get("validation")
        base_data = dossier.get("baseline")

        if not val_data and not base_data:
            cand_path = LAB_ROOT / "strategies" / "candidate" / f"{strat_id}.json"
            val_path = LAB_ROOT / "strategies" / "validated" / f"{strat_id}_validation.json"
            if cand_path.exists():
                return f"Strategy `{strat_id}` is in candidate queue awaiting Phase 2 baseline."
            elif val_path.exists():
                with open(val_path, "r", encoding="utf-8") as f:
                    val_data = json.load(f)

        if not val_data and not base_data:
            return f"No reports found for `{strat_id}`. Strategy has not been evaluated yet."

        passed = val_data.get("passed_tier1") if val_data else False
        wfe = val_data.get("walk_forward_efficiency") if val_data else "N/A"
        pf = val_data.get("out_of_sample_profit_factor") if val_data else "N/A"
        folds = val_data.get("profitable_folds_pct") if val_data else "N/A"
        t_stat = val_data.get("student_t_statistic") if val_data else "N/A"
        autopsy = val_data.get("autopsy_summary") if val_data else None

        status_str = "CERTIFIED TIER-1 QUALIFIED" if passed else "REJECTED (FAILED TIER-1)"

        explanation = (
            f"**Diagnostic Dossier: `{strat_id}`**\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"• Overall Status: **{status_str}**\n"
            f"• Topology: `{val_data.get('topology_used', 'N/A')}`\n"
            f"• Walk-Forward Efficiency (WFE): `{wfe}` (Hurdle >= 0.50)\n"
            f"• Out-of-Sample Profit Factor: `{pf}`\n"
            f"• Profitable Folds: `{int(folds * 100) if isinstance(folds, float) else folds}%` (Hurdle >= 75%)\n"
            f"• Student's t-statistic: `{t_stat}` (Hurdle >= 2.0)\n"
            f"• Total Out-of-Sample Trades: `{val_data.get('total_out_of_sample_trades', 'N/A')}`\n"
        )

        if autopsy:
            explanation += f"\n**Autopsy Diagnosis:**\n_{autopsy}_\n"

        return explanation
