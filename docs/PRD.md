# PRODUCT REQUIREMENTS DOCUMENT (PRD)
## Upgraded 24/7 Autonomous Cloud Quant Lab (Tier-1 Strategy Factory)
**Document Version:** 1.0.0  
**Status:** Approved Architecture Draft  
**Target Platform:** Azure Linux VM (Ubuntu 24.04 LTS) via Tailscale ($0 Budget)  
**Execution Environment:** Headless Python 3.11+ / Wine 9.x + Xvfb / MetaTrader 5 Build 4000+  

---

## 1. Executive Summary & Purpose

The **Upgraded 24/7 Autonomous Quant Lab** is an institutional-grade, unattended quantitative research and strategy engine designed to operate continuously on a free-tier cloud virtual machine. 

### Core Mission & Scope
* **Primary Scope:** Continuous autonomous ingestion of market research, academic papers, and financial media $\rightarrow$ AI-driven strategy formulation $\rightarrow$ rigorous Phase 1–5 Tier-1 Single Strategy Expectancy Certification $\rightarrow$ cataloging into the validated strategy vault $\rightarrow$ real-time Telegram alerting.
* **Explicit Non-Scope (For Now):** The system will **NOT** assemble multi-asset portfolio clusters or produce live prop-firm portfolio EAs in this phase. It functions purely as a **Tier-1 Single Edge Factory & Knowledge Engine**.

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    subgraph Inputs ["Multi-Modal Intake & Channels"]
        IN_YT["YouTube / Shorts Channels (RSS & Scraping)"]
        IN_SSRN["SSRN / ArXiv Academic Papers"]
        IN_PDF["Uploaded PDF Research Documents"]
        IN_RAW["User Conversational Trading Ideas"]
    end

    subgraph Core_Agent ["Conversational Agent & Ingestion Engine"]
        IN_YT --> PARSER["Intake Parsers & Transcript Extractor"]
        IN_SSRN --> PARSER
        IN_PDF --> PARSER
        IN_RAW --> AGENT_CORE["Conversational AI Agent Core"]
        PARSER --> KB["Institutional Knowledgebase<br/>(11 Domains + Graphify-out)"]
        KB --> AGENT_CORE
    end

    subgraph AI_Engine ["Multi-Account Google AI Pool ($0 Spend)"]
        AGENT_CORE --> POOL["Round-Robin Account Pool Manager"]
        POOL --> ACC_A["Google Account A (AI Pro)"]
        POOL --> ACC_B["Google Account B (AI Pro)"]
        POOL --> ACC_C["Google Account C (AI Studio)"]
        POOL --> FAILOVER["Failover: Gemini CLI <--> Antigravity CLI"]
    end

    subgraph Tier1_Pipeline ["Tier-1 Scientific Validation Pipeline"]
        FAILOVER --> DESC["Protocol v4.0 Strategy Descriptor JSON"]
        DESC --> BSL{"Phase 2: Raw 0-Indicator Baseline<br/>(EV > 0 & Anti-Salvage Law)"}
        BSL -->|EV <= 0| REJ["Reject & Generate Autopsy Dossier"]
        BSL -->|EV > 0| ADAPTIVE{"Adaptive Topology Selector"}
        ADAPTIVE -->|Intraday M5-M15| ROLLING["8-12 Fold Rolling WFO"]
        ADAPTIVE -->|Swing H1-H4| EXPANDING["5-6 Fold Anchored WFO"]
        ADAPTIVE -->|Daily D1| D1_ENG["D1 Multi-Decade (10-20y) & Universe Pooling"]
        ROLLING --> HURDLES{"Statistical Significance & Friction Check<br/>(t-stat >= 2.0, WFE >= 0.50, Avg Trade >= 2-3x)"}
        EXPANDING --> HURDLES
        D1_ENG --> HURDLES
        HURDLES -->|Pass| MT5_PARITY["Phase 9: Headless MT5 Strategy Tester<br/>(Wine 9.x + Xvfb, Real Ticks, Correlation >= 98%)"]
        HURDLES -->|Fail| REJ
        MT5_PARITY -->|Pass| VAL["Promote to strategies/validated/"]
        MT5_PARITY -->|Fail| REJ
    end

    subgraph Interfaces ["24/7 Remote Interfaces & Monitoring"]
        VAL --> TG["Telegram Bot Dispatcher"]
        REJ -.->|Daily Digest| TG
        VAL --> DASH["Web Platform / Terminal (FastAPI + WebSocket)"]
        TG <--> USER[("Quantitative Researcher (You)")]
        DASH <--> USER
    end
```

---

## 3. Subsystem Functional Requirements

### 3.1. Subsystem 1: Multi-Modal Intake & Ledger Engine (`intake/`)
* **FR-1.1 YouTube Watcher:** Polling engine that queries YouTube channel RSS feeds (`feeds/videos.xml?channel_id=...`) every 60 minutes for configured channels in `config/channels.json`. Employs `youtube_transcript_api` and `yt-dlp` fallback to download full captions/subtitles without rate-limit blocking.
* **FR-1.2 SSRN / Academic Miner:** Scrapes academic paper abstracts, methodology sections, and tables from SSRN, arXiv, and quant finance blogs given a URL.
* **FR-1.3 PDF Document Ingestion:** Uses `markitdown` and `pdfplumber` to extract structured Markdown text from uploaded research papers, books, or strategy PDF documents.
* **FR-1.4 Deduplication Ledger (`intake/ledger/ingestion_ledger.json`):** Tracks content hashes, video IDs, and paper DOIs to guarantee zero redundant processing.
* **FR-1.5 Research Dossier Builder:** Automatically compiles extracted insights into structured dossiers and saves them in `knowledgebase/dossiers/`.

### 3.2. Subsystem 2: Multi-Account Google AI Pro Rotation Pool (`ai_engine/`)
* **FR-2.1 Zero-Cost CLI-Only Operations:** Operates 100% free with zero paid API subscriptions. STRICTLY uses **Gemini CLI** (`gemini`) or **Antigravity CLI** (`agy`) executed via secure subprocesses. No external paid APIs or direct cloud billing credentials permitted.
* **FR-2.2 Multi-Account Pool:** Maintains authenticated profiles for Account A, Account B, Account C, etc., in `config/accounts.json`.
* **FR-2.3 Automatic Round-Robin & Quota Tracking:** Distributes extraction tasks across accounts. Monitors output streams for HTTP 429 (rate-limit / quota exhaustion). When an account hits its limit, it is placed on temporary cooldown, and the pending job automatically switches to the next available account.
* **FR-2.4 Dual-CLI Engine Driver:** Provides unified subprocess execution abstraction:
  * Primary Driver: **Gemini CLI** (`gemini -m gemini-2.5-flash ...` authenticated with Google AI Pro).
  * Secondary Fallback Driver: **Antigravity CLI** (`agy ...`).
* **FR-2.5 Parsimonious Rule Extraction & Filter Parameter Grids:** Enforces the Rule Parsimony Principle: strategies avoid excessive indicator bloat (typically 3 to 5 rules maximum, accommodating multi-stage execution like `STRAT-138`). The AI extracts both core structural mechanics and candidate filter parameter grids (e.g. ADX trend strength, RSI exhaustion, or ATR volatility thresholds) along with correlated sister assets.

### 3.3. Subsystem 3: Adaptive Tier-1 Quantitative Validation (`quant_core/`)
* **FR-3.1 Phase 2 Raw 0-Indicator Baseline Evaluator:** Tests the raw economic phenomenon without technical indicators.
  * *The Anti-Salvage Law:* If raw Expected Value $EV \le 0$, the strategy is immediately rejected and archived with an autopsy record.
* **FR-3.2 Indicator Optimization & Broad Plateau Stability:**
  * When candidate filters (e.g. ADX, RSI, ATR ratio) are evaluated during Walk-Forward In-Sample training, the engine performs **Plateau Stability Analysis**.
  * Filters must show positive expectancy across broad parameter neighborhoods (e.g. ADX 18–26), strictly rejecting sharp, isolated curve-fit spikes.
  * *OOS Verification:* A filter is retained only if it increases Out-of-Sample Walk-Forward Efficiency ($\text{WFE} \ge 0.50$); otherwise, the filter is pruned.
* **FR-3.3 Adaptive Cross-Validation Topology:**
  * **Intraday (M5–M15):** 8 to 12 rolling walk-forward folds (3:1 train/test ratio, mandatory purge & embargo dead zones).
  * **Swing (H1–H4):** 5 to 6 expanding anchored walk-forward folds with $\ge 6$-month out-of-sample blocks.
  * **Daily (D1 Engine):**
    * *Regime-Aligned Lookback:* 10 years for Crypto/Tech (NAS100), 15 years for Equities/Metals (US30, XAUUSD), 20 years for Major Forex (EURUSD, GBPUSD).
    * *Cross-Sectional Universe Pooling:* Evaluates the D1 rule across a 15–20 asset macro basket to pool $\ge 300 - 1,000$ trades.
    * *Long-Horizon WFO:* 5-Year Train / 2-Year Test folds.
    * *Stationary Block Bootstrap:* 1,000 resampled paths preserving autocorrelation.
* **FR-3.4 Dynamic Statistical Significance Gate:**
  * Replaces rigid static trade counts with Student's $t$-statistic hurdle: $t = \frac{\mu}{\sigma} \sqrt{N} \ge 2.0$ ($p < 0.05$).
  * Minimum trade floors: $N \ge 180$ for intraday; $N \ge 80$ for swing; $N \ge 250$ for pooled D1 baskets.
* **FR-3.5 Robustness Hurdles:**
  * Walk-Forward Efficiency $\text{WFE} \ge 0.50$.
  * Out-of-Sample Profitable Folds $\ge 75\%$.
  * Parameter Surface Plateau: Search grids must show broad, continuous performance plateaus.
  * Average Trade Friction Margin: $\text{Average Trade Expectancy} \ge 2\times - 3\times$ round-turn transaction friction (spread + commissions).
* **FR-3.6 AI-Directed Correlated Asset Validation:** When correlated pairs are selected by the AI, each correlated pair undergoes the **identical complete Phase 2 Baseline + Phase 3 Walk-Forward Validation pipeline** as the primary pair. Passing across correlated pairs confirms the edge is an institutional market reality, not an isolated curve-fit.
* **FR-3.7 Dedicated Phase 3.5 Overfitting & Statistical Significance Gate:** Executes the `AntiOverfittingEngine` before promotion:
  * **Deflated Sharpe Ratio (DSR $\ge 0.90$):** Adjusts for multiple-testing trial count ($K$) and return skewness/kurtosis, proving the Sharpe is not a selection fluke.
  * **Stationary Block Bootstrap 95% Confidence Lower Bound:** 1,000 block resamples ensuring the lower bound of net trade expectancy is strictly $> 0$.
  * **Parameter Plateau Stability ($\ge 85\%$):** Requires the $\pm 20\%$ parameter neighborhood median to be $\ge 0.85$ of the optimum, eliminating isolated curve-fit spikes.
  * **Long/Short Symmetry Decomposition:** Confirms the edge functions symmetrically without one side secretly hiding catastrophic losses.
* **FR-3.8 Standardized Phase Data Store (`reports/`):** Every validation phase writes structured JSON reports (`reports/baseline/`, `reports/validation/`, `reports/overfitting/`, `reports/transferability/`, `reports/parity/`) capturing fold-by-fold equity curves, parameter choices, and autopsy logs. These files are directly consumed by the Web Terminal and the Conversational Agent.

### 3.4. Subsystem 4: Headless MT5 Execution & Parity Auditor (`quant_core/mt5_headless/`)
* **FR-4.1 Headless Linux Execution:** Uses Wine 9.x + Xvfb on Ubuntu Linux to run MetaTrader 5 `terminal64.exe` completely headless without a GUI desktop.
* **FR-4.2 Automated Batch Tester Configuration:** Dynamically generates `tester.ini` batch files specifying real-tick mode (`Model=2`), symbol specs, spreads, swaps, and commissions.
* **FR-4.3 1:1 Parity Auditor:** Parses MT5 `.htm` / `.xml` test reports and compares daily equity curves, trade timestamps, and trade counts against the Python backtest. Requires $\ge 98\%$ correlation before strategy promotion.

### 3.5. Subsystem 5: Autonomous "Head Quant" Conversational Agent (`agent/`)
* **FR-5.1 Dedicated Lab Manager Persona:** The agent acts as your autonomous Head Quantitative Architect with full operational control. It knows the exact live state of all pipelines, explains any notification in depth, diagnoses failed folds, queries the 11 knowledgebase domains, and triggers manual re-tests on command.
* **FR-5.2 Deep Notification Reasoning:** When a notification is dispatched (e.g., "STRAT-42 failed Fold 6"), the researcher can ask "Why did it fail Fold 6?" in natural language. The agent reads `reports/validation/STRAT-42.json`, analyzes the autopsy metrics, and returns a detailed structural explanation (e.g., regime shift, compression whipsaw, spread friction).
* **FR-5.3 Multi-Modal Chat Input:**
  * Plain text trading concepts $\rightarrow$ auto-formalized and queued.
  * YouTube / Shorts URLs $\rightarrow$ downloaded, transcribed, extracted, and queued.
  * SSRN / Web links $\rightarrow$ scraped and ingested.
  * PDF documents sent in chat $\rightarrow$ parsed via `markitdown` and processed.
* **FR-5.4 Operational Command Authority:** The agent can execute commands on your behalf:
  * Re-running baselines with modified parameters.
  * Querying fold-by-fold WFO metrics and parameter heatmaps.
  * Adding or pausing YouTube channels.
  * Switching active accounts or checking quota cooldowns.
* **FR-5.5 Proactive Alerting & Notifications:**
  * *Instant Qualification Alert:* Dispatches immediate rich scorecard when a strategy passes Tier 1.
  * *Immediate Incident Alert:* Sends instant notice when an unexpected error or timeout occurs.
  * *Daily Heartbeat (08:00 UTC):* Reports server health (CPU/RAM/Disk), scan counts, and validation metrics.
* **FR-5.4 Telegram Command Palette:**
  * `/status` $\rightarrow$ Live server health, queue state, and active jobs.
  * `/last` $\rightarrow$ Displays scorecard of the most recently qualified strategy.
  * `/queue` $\rightarrow$ Lists pending hypotheses awaiting validation.
  * `/add_channel <url>` $\rightarrow$ Registers a new YouTube channel to the 24/7 watch registry.
  * `/scan_now` $\rightarrow$ Triggers an immediate media scrape cycle.

### 3.6. Subsystem 6: Web Dashboard & Tailscale Remote Terminal (`web_dashboard/`)
* **FR-6.1 Zero-Port Security (Tailscale):** Hosted on private Tailscale IP (e.g. `http://100.x.y.z:8000`). All Azure public inbound firewall ports closed. Accessible securely from phone or PC.
* **FR-6.2 FastAPI Backend:** Lightweight asynchronous server consuming $< 45\text{ MB}$ RAM.
* **FR-6.3 Real-Time WebSocket Log Streamer:** Streams terminal output and pipeline progress directly to the browser.
* **FR-6.4 Web Interface Capabilities:**
  * Quick intake form for URLs, text, and PDF drag-and-drop.
  * Live pipeline queue monitor.
  * Strategy Catalog viewer with interactive equity curves and parameter heatmaps.

### 3.7. Subsystem 7: 5-Layer Fault-Tolerant Watchdog & Queue Manager
* **FR-7.1 Hard Process Timeouts:**
  * Scrapers: 60s hard timeout.
  * AI Extraction: 90s hard timeout.
  * Python WFO: 120s hard timeout.
  * Headless MT5 Strategy Tester: 300s hard timeout.
  * Enforced via non-blocking `subprocess.run(timeout=...)` with SIGKILL tree cleanup.
* **FR-7.2 Circuit Breaker & Quarantine:** Any item failing 3 consecutive times is marked `QUARANTINED` in the ledger and skipped to prevent infinite hangs.
* **FR-7.3 Zombie Process Reaper:** Background daemon scans and terminates orphaned Wine or Python processes.
* **FR-7.4 Single-Worker FIFO Queue:** Ensures only one heavy compute task runs at a time to prevent Out-Of-Memory (OOM) errors on 1GB RAM instances.

---

## 4. Hardware & Infrastructure Specifications

### 4.1. Azure Virtual Machine Sizing ($0 Free Tier)
* **Target VM SKU:** Azure Free Eligible `Standard_B1s` (1 vCPU, 1 GB RAM) or `Standard_B2s` (2 vCPU, 4 GB RAM via promo/credits).
* **OS Disk:** 32 GB to 64 GB Standard SSD.
* **Swap Configuration:** Mandatory **6 GB high-speed swapfile** configured on OS SSD (`/swapfile`).
* **Operating System:** Ubuntu 24.04 LTS (x64 Server Minimal).
* **Network:** Private Tailscale Mesh Interface (`tailscale0`). Public IP disabled or dynamic.

### 4.2. Memory Budget Guarantee (1 GB Physical RAM)
* Linux Kernel + System Daemons: $\sim 160\text{ MB}$
* Telegram Agent + FastAPI Web Server: $\sim 85\text{ MB}$
* Active Single-Worker Pipeline (WFO or Wine MT5): $\sim 450 - 500\text{ MB}$
* Total Peak Usage: $\approx 745\text{ MB}$ (leaves $> 250\text{ MB}$ physical headroom; swap absorbs any outlier spikes).

---

## 5. Verification & Ground-Truth Calibration Protocol

Before deploying the 24/7 autonomous loop, the upgraded lab must prove **1:1 numerical parity** against known benchmark production strategies that have already proven profitable across all phases:
1. **Benchmark Production Strategies:**
   * **Intraday Scalp Benchmark:** `STRAT_138` (Institutional Session Discount Absorption on `XAUUSD` M5). Has a verified production record, proven profitability, and complete Phase 1–5 certification.
   * **Swing / H1 Trend Benchmark:** `EA_XAUUSD_H1_PHASE4_022_v1` (London Momentum Breakout on `XAUUSD` H1, validated with $PF = 2.13$, 53.3% WR through 2026 Vault).
2. **Calibration Targets:**
   * Trade Count ($N$): Within $\pm 1$ trade over the validation horizon.
   * Total Net Profit & Profit Factor: $\ge 98\%$ correlation with historical baseline.
   * Max Drawdown: Identical dollar and percentage profile within $\pm 0.2\%$.
3. **Acceptance Gate:** Only upon passing this calibration test will the autonomous intake and validation pipeline be switched to production mode.

---

## 6. Implementation Phases & Roadmap

```mermaid
flowchart LR
    P1["Phase 1: Config & Multi-Account AI Engine"] --> P2["Phase 2: Multi-Modal Intake & Parsers"]
    P2 --> P3["Phase 3: Adaptive Validation & D1 Engine"]
    P3 --> P4["Phase 4: Headless MT5 & Calibration"]
    P4 --> P5["Phase 5: Telegram Conversational Agent"]
    P5 --> P6["Phase 6: Web Dashboard & Tailscale Deploy"]
    P6 --> P7["Phase 7: Systemd 24/7 Cloud Launch"]
```

* **Phase 1: Configuration & Multi-Account AI Engine (`ai_engine/`)**
  * Implement `account_manager.py`, `gemini_cli_driver.py`, `antigravity_driver.py`, and `quota_tracker.py`.
  * Verify round-robin rotation, 429 error interception, and SSS prompt formatting.
* **Phase 2: Multi-Modal Intake & Parsing Pipeline (`intake/`)**
  * Implement YouTube RSS watcher, transcript extractor, SSRN scraper, and PDF parser.
  * Set up deduplication ledger and auto-dossier generation in `knowledgebase/`.
* **Phase 3: Adaptive Validation & D1 Engine (`quant_core/`)**
  * Implement `adaptive_wfo.py`, `statistical_tests.py` ($t$-stat hurdle), and `friction_auditor.py`.
  * Build `d1_engine/` (10/15/20-year lookback, cross-sectional universe pooling, and block bootstrap).
* **Phase 4: Headless MT5 Wine Runner & Benchmark Calibration (`quant_core/mt5_headless/`)**
  * Build `wine_runner.py` and `ini_generator.py`.
  * Run calibration audit on `STRAT-21` and verify $\ge 98\%$ parity.
* **Phase 5: Conversational AI Agent Core & Telegram Bot (`agent/`)**
  * Implement `telegram_bot.py`, `agent_core.py`, and `command_router.py`.
  * Enable multi-modal chat (text ideas, PDF attachments, URLs, qualification alerts, daily heartbeats).
* **Phase 6: Web Dashboard & Terminal (`web_dashboard/`)**
  * Build FastAPI server, WebSocket log streamer, and lightweight dashboard UI.
  * Configure Tailscale private access.
* **Phase 7: Cloud Deployment & 24/7 Systemd Daemonization (`deploy/azure/`)**
  * Build automated Ubuntu 24.04 provisioning scripts (`setup_ubuntu.sh`, `setup_tailscale.sh`).
  * Install `quantlab.service` systemd unit with auto-restart and watchdog supervision.
  * Go live on Azure Free VM.

---

## 7. Approval & Sign-Off

This document constitutes the binding architectural and engineering specification for the **Upgraded 24/7 Autonomous Quant Lab**. All subsequent code files and execution stages will strictly follow the interfaces and constraints set forth in this PRD.
