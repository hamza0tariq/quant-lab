# QUANT LAB UPGRADED: 24/7 AUTONOMOUS STRATEGY ENGINE
## Protocol v4.0 Headless Multi-Account Cloud Architecture

---

### 1. Directory Tree & Architecture

```text
C:\Users\Hamza\Desktop\Quant Lab Upgraded\
├── agent/                          # Conversational AI Agent Core
│   ├── agent_core.py               # Main agent reasoning loop (natural language interface)
│   ├── telegram_bot.py             # Telegram interface (chat, voice, PDFs, URLs, alerts)
│   ├── command_router.py           # Routes conversational requests to internal tools/skills
│   └── prompt_templates.py         # Institutional extraction & quantitative review prompts
│
├── ai_engine/                      # Multi-Account Google AI Pool & Failover
│   ├── account_manager.py          # Round-robin rotation across multiple Google accounts
│   ├── gemini_cli_driver.py        # Subprocess driver for Gemini CLI (OAuth / AI Pro)
│   ├── antigravity_driver.py       # Subprocess driver for Antigravity CLI / fallback engine
│   └── quota_tracker.py            # Tracks 429s, token rates, cooldown periods, & failover
│
├── intake/                         # Multi-Modal Research & Ingestion Pipeline
│   ├── scrapers/
│   │   ├── youtube_watcher.py      # RSS feed watcher for YouTube channels/shorts
│   │   ├── ssrn_scraper.py         # Scrapes academic papers & abstracts (SSRN, arXiv)
│   │   └── web_scraper.py          # General quantitative finance blog/article scraper
│   ├── parsers/
│   │   ├── transcript_parser.py    # Downloads and cleans video subtitles via youtube_transcript_api
│   │   ├── pdf_extractor.py        # Extracts structured text from uploaded research PDFs (markitdown)
│   │   └── rule_synthesizer.py     # Prepares sanitized text dossiers for AI strategy extraction
│   └── ledger/
│       └── ingestion_ledger.json   # Persistent hash-deduplicated registry of ingested media/papers
│
├── quant_core/                     # Scientific Quantitative & Backtesting Engine
│   ├── baseline/
│   │   └── raw_evaluator.py        # Phase 2: Raw 0-indicator economic baseline ($EV > 0 check)
│   ├── validation/
│   │   ├── adaptive_wfo.py         # Dynamic cross-validation topology selector (Rolling vs Expanding)
│   │   ├── statistical_tests.py    # Dynamic sample size, t-statistic (t >= 2.0), & p-value hurdle
│   │   └── friction_auditor.py     # Friction margin of safety (Average Trade >= 2x-3x spread+comm)
│   ├── d1_engine/
│   │   ├── multi_decade_wfo.py     # 20+ year multi-decade WFO (2000-2025) for D1 daily bars
│   │   ├── basket_evaluator.py     # Cross-sectional universe pooling (multi-asset macro validation)
│   │   └── block_bootstrap.py     # Stationary block bootstrap resampling for D1 returns
│   └── mt5_headless/
│       ├── wine_runner.py          # Headless Wine 9.x + Xvfb process orchestrator on Linux
│       ├── ini_generator.py        # Generates tester.ini configs for 100% real tick execution
│       └── parity_auditor.py       # Compares MT5 Strategy Tester report 1:1 with Python metrics
│
├── strategies/                     # Strategy Lifecycle Repository
│   ├── candidate/                  # Newly extracted JSON strategy descriptors awaiting testing
│   ├── validated/                  # TIER-1 QUALIFIED strategies (production-ready dossiers)
│   └── rejected/                   # FAILED strategies with full autopsy cards & failure reasons
│
├── knowledgebase/                  # Permanent Long-Term Quant Memory
│   ├── transcripts/                # Raw and formatted transcripts from video intake
│   ├── papers/                     # Downloaded SSRN/arXiv research papers (PDFs & extracted text)
│   └── dossiers/                   # Formatted Markdown dossiers with mathematical formulas
│
├── web_dashboard/                  # Tailscale-Secured Web Control Center
│   ├── backend/
│   │   ├── server.py               # FastAPI server (REST API + WebSocket log streamer)
│   │   └── routes.py               # Endpoints for intake, queue status, logs, & strategy cards
│   └── frontend/
│       ├── index.html              # Modern, ultra-lightweight responsive dashboard (Alpine.js/Tailwind)
│       └── app.js                  # Real-time WebSocket connection to backend runner
│
├── config/                         # System Configurations
│   ├── channels.json               # Monitored YouTube channels, playlists, & check intervals
│   ├── accounts.json               # Google accounts pool registry & auth profiles
│   ├── telegram.json               # Bot token, authorized chat IDs, & notification flags
│   └── lab_config.json             # Protocol thresholds (EV, WFE, Sharpe, t-stat, friction)
│
├── deploy/                         # Azure Cloud Deployment Scripts
│   ├── azure/
│   │   ├── setup_ubuntu.sh         # One-click Ubuntu 24.04 setup (Python, Wine 9.x, Xvfb, MT5)
│   │   ├── setup_tailscale.sh      # Headless Tailscale setup script ($0 secure mesh access)
│   │   └── quantlab.service        # Systemd daemon service unit for 24/7 background execution
│   └── docker/                     # Optional containerized headless testing environment
│
└── temp/                           # Protocol-mandated scratch directory for intermediate runs
```

---

### 2. Local Windows Control & Launch Tools

To run, test, and manage Quant Lab Upgraded locally on Windows:

- **`launch_quant_lab.bat`**: Universal master launcher with interactive terminal menu or CLI mode.
  - Interactive menu: Double-click or execute `.\launch_quant_lab.bat`
  - Direct CLI launch:
    - `.\launch_quant_lab.bat web` - Starts FastAPI Web Dashboard (`http://localhost:8000`) and opens browser automatically.
    - `.\launch_quant_lab.bat test` - Runs the full 20-test subsystem verification suite.
    - `.\launch_quant_lab.bat daemon` - Boots the 24/7 autonomous Master Daemon.
    - `.\launch_quant_lab.bat bot` - Starts the standalone Telegram Bot handler.
    - `.\launch_quant_lab.bat status` - Displays instant cluster health, keyword status, and AI accounts pool.
    - `.\launch_quant_lab.bat reset` - Resets strategy counter to `STRAT-001` and cleans temp scratch files.

- **`test_quant_lab.bat`**: 1-click test launcher for fast regression checks.
  - Verifies Common, AI Engine, Intake, Quant Core, Agent, Web Dashboard, and Master Daemon.
  - Total test suite: 20/20 unit and integration tests passing.

- **Diagnostic Tools (`tools/`):**
  - `python tools/status.py`: Quick formatted terminal telemetry readout.
  - `python tools/reset.py`: Zero-state re-initializer.
