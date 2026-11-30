---
name: pinescript
description: Use when developing, debugging, converting, or optimizing TradingView Pine Script v6 indicators and strategies, analyzing trading videos, or setting up automated TradersPost webhooks.
---

# Pine Script v6 Development & Automation Suite

## Overview
A comprehensive TradingView Pine Script v6 development environment powered by specialized modular agents. Enables designing, writing, debugging, backtesting, and publishing production-grade TradingView indicators and strategies, analyzing YouTube trading videos, and setting up automated broker execution via TradersPost webhooks.

> **Pine Script Suite Root:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\`  
> **Reference Documentation:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\docs\`  
> **Templates Library:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\templates\`  
> **Chart Patterns Encyclopedia:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\thepatternsite\`

---

## Specialized Pine Script Sub-Skills

This suite is decomposed into 7 specialized capabilities that automatically activate based on the task:

| Sub-Skill | When It Activates | Primary Output |
| :--- | :--- | :--- |
| **`pine-developer`** | "write", "create", "implement", "code", "convert to Pine Script" | Clean, production-grade Pine Script v6 code with inputs, plots, and alerts. |
| **`pine-debugger`** | "fix error", "repainting", "not working", "compiler error" | Diagnostic inspection, variable monitoring tables, and repainting elimination. |
| **`pine-visualizer`** | "break down this idea", "analyze video", YouTube URLs | Architecture specifications, component breakdown, and pattern classification. |
| **`pine-backtester`** | "add metrics", "backtest", "win rate", "equity curve", "profit factor" | Pine-native statistical tables, execution simulation, and performance metrics. |
| **`pine-optimizer`** | "optimize", "reduce lag", "clean up settings", "faster" | Memory-efficient arrays/matrices, scope reductions, and polished UX inputs. |
| **`pine-manager`** | "complete trading system", multi-indicator strategy | Full project scaffolding, multi-phase roadmap, and component orchestration. |
| **`pine-publisher`** | "publish", "release notes", "TradingView description" | Markdown descriptions, user guides, tooltips, and TV community compliance checks. |

---

## Local Tooling & Execution

### 1. YouTube Video Strategy Extractor
Extract transcripts and decompose strategies directly from YouTube videos:
```powershell
python "C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\tools\video-analyzer.py" "<YOUTUBE_URL>"
```

### 2. TradersPost Webhook Integration
Generate TradersPost automated execution webhook payloads for TradingView alerts:
```powershell
python "C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\tools\traderspost-to-pine.py"
```

### 3. Bulkowski Chart & Candlestick Patterns
Consult verified statistical performance ranks, failure rates, and confirmation rules:
- Located at: `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\thepatternsite\`

---

## Pine Script v6 Core Standards

All code generated must strictly follow the latest Pine Script v6 specification:

1. **Version Declaration:** Always start with `//@version=6`.
2. **Dynamic Loops:** Prefer `for...in` for arrays, matrices, and maps (`for [index, elem] in myArray`). In traditional `for` loops, boundaries are re-evaluated dynamically on each iteration—cache the boundary if needed.
3. **Flexible Indentation:** Parentheses wrap allows flexible indentation (no mandatory non-multiple-of-4 restriction inside parentheses).
4. **Conditional Inputs:** Use the `active` parameter on inputs to conditionally show/hide settings (`input.int(20, "Period", active=useMA)`).
5. **Anti-Repainting Mandate:** Never use future leaks in historical calculations. In `request.security()`, always specify `barmerge.gaps_off` and `barmerge.lookahead_off` (or lookahead on closed bars `[1]` only).
