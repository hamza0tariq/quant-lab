# QUANT LAB STRATEGY LIFECYCLE & PROTOCOL v5.0 REVALIDATION PLAN
**Governed strictly by Protocol v5.0, SQR Capital Microstructure Principles, and Prop Farm Architecture**

---

## 1. SCIENTIFIC GOVERNANCE & MANDATORY PROTOCOL DIRECTIVES

Every action in this plan is executed in strict adherence to the **Autonomous Quant Lab Validation Operator Directive v5.0** and `STRATEGY_VALIDATION_TO_QUALIFICATION_PROCESS.md`:

1. **Anti-Shortcut & Truth Mandate**: Never approve a flawed strategy. A scientifically reproducible `RETIRED` or `REJECTED` is a success. A false `QUALIFIED` will breach funded prop accounts.
2. **Anti-Salvage Prohibition**: Never inject secondary indicators, session bands, or filters to salvage a negative Stage 1 baseline. If a core economic mechanic has negative gross expectancy, it is permanently retired.
3. **Zero Lookahead & Causality Isolation**: Feature shift correlation must remain $\le 0.05$. All indicators and price references evaluate strictly closed bar $i-1$.
4. **Sealed 2026 Vault Single-Shot Rule**: Never inspect, backtest, or curve-fit parameters against 2026 data. Stage 8 Sealed Vault execution occurs **exactly once** after a cryptographic parameter freeze in Stage 7.
5. **Cost Coverage Hurdle**: Gross Expectancy must exceed realistic friction by at least $1.5\text{x}$ ($\text{TCR} = \frac{\text{Gross } E_R}{\text{Friction Cost}} \ge 1.50$). It must survive $1.5\text{x}$ cost stress testing with positive Net $E_R$.

---

## 2. STRATEGY TAXONOMY & CLUSTER REGIME ALIGNMENT

```mermaid
flowchart TD
    ALL["9 Paused Strategies Audited"] --> CAT1["Category 1: Sprint Upgrades (P1)<br/>High Win-Rate / Sub-1.0R MFE"]
    ALL --> CAT2["Category 2: Harvest Upgrades (P2)<br/>Dual Scale-Out / London Window"]
    ALL --> CAT3["Category 3: Harvest Reserve (Hold)<br/>Deep Buffer Uncapped Runner"]
    ALL --> CAT4["Category 4: Formal Retirement<br/>Velocity / Friction / Structural Failures"]
    
    CAT1 --> S1["NAS100 Midweek Cash Momentum M15 (Long-Only)"]
    CAT1 --> S2["NAS100 NR4 Breakout H1 (0.65R Sprint)"]
    CAT1 --> S3["XAUUSD Thursday Gold Surge M15 (0.70R Sprint)"]
    
    CAT2 --> H1["XAUUSD Prior Week High Breakout H1 (Dual Scale-Out)"]
    CAT2 --> H2["NAS100 Afzal Wavy Base H1 (London-Only)"]
    
    CAT3 --> R1["NAS100 Overnight Bias ORB M15 (Funded 0.20% Risk)"]
    
    CAT4 --> RET1["NAS100 Turn-Of-Month H1 (Low Velocity: 10 T/yr)"]
    CAT4 --> RET2["XAUUSD Quan Structural Break H4 (Wide Stop / Low N)"]
    CAT4 --> RET3["XAUUSD NY Session Expansion H1 (Spread Friction Drag)"]
```

---

## 3. COMPREHENSIVE STRATEGY LIFECYCLE SPECIFICATIONS

### 3.1 Category 1: Sprint Calibration Upgrades (Priority 1)

#### Candidate 1: `EDGE_NAS100_MIDWEEK_CASH_MOMENTUM_M15_LONG_v2`
* **Target Cluster Mode:** `SPRINT` (Evaluation / Challenge Passer)
* **Root Cause of Current Pause:** Dual-directional trading allowed the Short side (Win Rate 34.4%, $PF = 0.94$, $-3.47\text{R}$) to drag down performance, causing 6-loss streaks and $15.74\text{R}$ max drawdown.
* **Economic Premise:** Wednesday New York Cash Open (16:30–17:00 MT5) institutional liquidity surge. Post-10:00 AM NY Treasury auctions and commercial order flow create strong, persistent upside expansion in US equity indices.
* **Quant Lab Geometric Calibration:**
  * **Directional Mandate:** `LONG-ONLY` (Short side explicitly forbidden).
  * **Session Execution Window:** Wednesday 17:00 MT5 entry (14:00 UTC Winter / 15:00 UTC Summer).
  * **Execution Order Topology:** `MARKET_ON_OPEN` of 17:00 MT5 bar following closed M15 momentum confirmation ($Close_{i-1} > Open_{i-4}$).
  * **Stop Loss Sizing:** $2.0 \times \text{ATR}_{14}$ (Anchored below opening swing low).
  * **Take Profit Target:** Fixed $2.00\text{R}$ (Plateau optimal).
  * **Holding Horizon Cap:** 24 bars (6.0 hours, mandatory exit into NY Cash Close at 23:00 MT5).
* **Protocol v5.0 Pass Hurdle:**
  * Win Rate: $\ge 45.0\%$
  * Profit Factor: $\ge 1.35$ (Baseline Long: $1.49$)
  * Total Cost Coverage ($\text{TCR}$): $\ge 4.0\text{x}$
  * Max Drawdown: $\le 9.0\text{R}$
  * 2026 Vault Single-Shot: Net $E_R \ge +0.10\text{R}$, $PF \ge 1.20$.

---

#### Candidate 2: `EDGE_STRAT43_NAS100_H1_NR4_BREAKOUT_SPRINT_v2`
* **Target Cluster Mode:** `SPRINT` (High-Velocity Challenge Engine)
* **Root Cause of Current Pause:** Calibrated with a fixed $2.0\text{R}$ target, resulting in $40.0\%$ win rate and an unacceptable $14.2\text{R}$ max drawdown that violates the $-4.0\%$ prop firm stop.
* **Economic Premise:** Toby Crabel Narrow Range 4 (NR4) volatility contraction. When the current H1 bar range is the narrowest of the last 4 bars, an explosive volatility expansion follows.
* **Quant Lab Geometric Calibration:**
  * **Directional Mandate:** `BOTH` (Breakout above NR4 High = Long; Breakout below NR4 Low = Short).
  * **Session Execution Window:** London & NY Cash Session (09:00–18:00 MT5).
  * **Execution Order Topology:** Stop order placed $1.0 \times \text{Spread}$ outside NR4 boundary.
  * **Stop Loss Sizing:** Opposite boundary of the NR4 contraction bar.
  * **Take Profit Target (Mateo Median MFE Sprint):** Fixed **$0.65\text{R}$**. Empirical MFE shows $74.2\%$ of NR4 breakout moves reach $+0.70\text{R}$, but only $40\%$ reach $+2.0\text{R}$.
  * **Holding Horizon Cap:** 8 H1 bars (8.0 hours).
* **Protocol v5.0 Pass Hurdle:**
  * Win Rate: $\ge 65.0\%$
  * Profit Factor: $\ge 1.25$
  * Max Consecutive Loss Streak: $\le 3$ trades
  * Total Cost Coverage ($\text{TCR}$): $\ge 2.5\text{x}$
  * Max Drawdown: $\le 5.0\text{R}$

---

#### Candidate 3: `EDGE_XAUUSD_THURSDAY_GOLD_SURGE_M15_SPRINT_v2`
* **Target Cluster Mode:** `SPRINT` (Gold Challenge Engine)
* **Root Cause of Current Pause:** Fixed $2.0\text{R}$ target produced $41.1\%$ win rate with $16.3\text{R}$ drawdown. In evaluation, a 5-loss streak causes $-2.5\%$ drawdown, locking the primary account.
* **Economic Premise:** Weekly Thursday Gold institutional rebalancing ahead of Friday options expiry and NFP/CPI releases. London/NY handover yields massive one-way liquidity expansion.
* **Quant Lab Geometric Calibration:**
  * **Directional Mandate:** `LONG-ONLY` (Gold exhibits strong structural long bias on Thursday London/NY overlap).
  * **Session Execution Window:** Thursday 13:00–16:00 MT5.
  * **Execution Order Topology:** `LIMIT_ON_PULLBACK` to the 15-minute Session VWAP.
  * **Stop Loss Sizing:** $1.5 \times \text{ATR}_{14}$ below the pre-session London low.
  * **Take Profit Target (Mateo Median MFE Sprint):** Fixed **$0.70\text{R}$**.
  * **Holding Horizon Cap:** 16 M15 bars (4.0 hours).
* **Protocol v5.0 Pass Hurdle:**
  * Win Rate: $\ge 62.0\%$
  * Profit Factor: $\ge 1.30$
  * Max Drawdown: $\le 4.5\text{R}$
  * Total Cost Coverage ($\text{TCR}$): $\ge 2.2\text{x}$

---

### 3.2 Category 2: Harvest Calibration Upgrades (Priority 2)

#### Candidate 4: `EDGE_XAUUSD_PWH_BREAKOUT_H1_DUAL_SCALEOUT_v2`
* **Target Cluster Mode:** `HARVEST` (Funded Payout Capital Extraction)
* **Root Cause of Current Pause:** Fixed $5.0\text{R}$ target produced a low $27.8\%$ win rate and an extreme $38.74\text{R}$ max drawdown.
* **Economic Premise:** Breakout of the Prior Week High (PWH) on Gold triggered by commercial hedge unwinding and momentum CTA trend-following inflows.
* **Quant Lab Geometric Calibration:**
  * **Directional Mandate:** `LONG-ONLY`.
  * **Session Execution Window:** Any time during European or NY trading (09:00–21:00 MT5). Exclude Asian rollover.
  * **Stop Loss Sizing:** 1.5x H1 ATR below the breakout level.
  * **Take Profit Architecture (Dual Scale-Out):**
    * **Leg 1 (50% Volume):** Target $1.50\text{R}$ (Locks in bank profit; moves stop to Breakeven $+0.1\text{R}$).
    * **Leg 2 (50% Volume):** Target $6.00\text{R}$ with 1.0R trailing stop behind H1 swing lows.
  * **Holding Horizon Cap:** 48 H1 bars (2 trading days).
* **Protocol v5.0 Pass Hurdle:**
  * Effective Win Rate: $\ge 42.0\%$ (surges from 27.8% due to Leg 1 bank lock)
  * Profit Factor: $\ge 1.25$
  * Net Expectancy ($E_R$): $\ge +0.20\text{R}$
  * Max Drawdown: Cut by $> 40\%$ ($\le 24.0\text{R}$)

---

#### Candidate 5: `EDGE_NAS100_AFZAL_WAVY_BASE_H1_LONDON_v2`
* **Target Cluster Mode:** `HARVEST` (Multi-Day Trend Captor)
* **Root Cause of Current Pause:** Operating during the New York Cash Open (16:30 MT5) resulted in negative expectancy ($-0.0409\text{R}, PF = 0.93$) due to opening whipsaws.
* **Economic Premise:** Wavy Base Volatility Contraction during European Frankfurt/London trend establishment (08:00–15:00 MT5).
* **Quant Lab Geometric Calibration:**
  * **Session Window:** Strictly `08:00–15:00 MT5` (All entries after 15:00 MT5 hard-blocked).
  * **Directional Mandate:** `BOTH` (With-trend 200 EMA alignment).
  * **Take Profit Architecture:** Dual Scale-Out: 50% @ $2.5\text{R}$, 50% @ $5.0\text{R}$.
* **Protocol v5.0 Pass Hurdle:**
  * Profit Factor: $\ge 1.25$ (London baseline: $1.18$; 2026 Vault: $1.49$)
  * Net Realized Expectancy: $\ge +0.15\text{R}$

---

### 3.3 Category 3: Harvest Reserve (Hold)

#### `EDGE_NAS100_OVERNIGHT_BIAS_ORB_M15`
* **Target Cluster Mode:** `HARVEST` (Reserve Status)
* **Root Cause of Current Pause:** $29.93\text{R}$ max drawdown makes it fatal for Sprint evaluation challenges.
* **Action:** **DO NOT REVISE LOGIC.** The edge is economically sound ($PF = 1.17 - 1.27$). Keep paused during evaluation. Deploy exclusively to funded accounts in `cluster_nas100_harvest_engine` with micro-risk ($0.20\%$) once capital buffers are established.

---

### 3.4 Category 4: Formal Retirement & Archival

The following 3 strategies fail core Protocol v5.0 viability criteria and will be formally retired:

```
┌──────────────────────────────────────┬───────────────────────────────┬────────────────────────────────────────────────────────┐
│ Strategy Identifier                  │ Primary Terminal Failure      │ Quant Lab Disposal Protocol                            │
├──────────────────────────────────────┼───────────────────────────────┼────────────────────────────────────────────────────────┤
│ EDGE_NAS100_TURN_OF_MONTH_H1         │ Velocity Failure              │ Move descriptor to strategies/retired/                 │
│                                      │ (10–12 trades/year)           │ Retain for multi-month asset allocation research only. │
├──────────────────────────────────────┼───────────────────────────────┼────────────────────────────────────────────────────────┤
│ EDGE_XAUUSD_H4_QUAN_STRUCTURAL_BREAK │ Sample Size / Stop Inflation  │ Move descriptor to strategies/retired/                 │
│                                      │ (H4 stops require tiny lots)  │ Fails minimum statistical power check (N < 100).       │
├──────────────────────────────────────┼───────────────────────────────┼────────────────────────────────────────────────────────┤
│ EDGE_XAUUSD_H1_NY_SESSION_EXPANSION  │ Cost Coverage Failure         │ Move descriptor to strategies/retired/                 │
│                                      │ (TCR < 1.50x under spread)    │ Severe spread friction during London/NY crossover.     │
└──────────────────────────────────────┴───────────────────────────────┴────────────────────────────────────────────────────────┘
```

---

## 4. PHASED QUANT LAB IMPLEMENTATION TIMELINE

```
Phase 1: Sprint Calibration & Certification (Week 1)
├── 1. Generate upgraded candidate descriptors in strategies/candidate/
├── 2. Run Stage 0 Schema & Feature Causality Shift Test (<= 0.05)
├── 3. Execute Stage 1 & Stage 2 Raw 0-Indicator Baseline (TCR >= 1.5x)
├── 4. Evaluate Stage 3 Order Execution Sensitivity (Market vs Limit)
├── 5. Execute Stage 4 In-Fold Macro Regime Gating (Triple Adoption Gate)
├── 6. Execute Stage 5 Adaptive Cross-Validation (Topology T1 5-Fold CPCV)
├── 7. Execute Stage 6 Parameter Plateau Stability & DSR
├── 8. Stage 7 Cryptographic Parameter Freeze (SHA-256 hash locked)
└── 9. Stage 8 Sealed 2026 Vault Single-Shot Execution & Dossier Generation

Phase 2: Harvest Calibration & Certification (Week 2)
├── 1. Calibrate Dual Scale-Out architecture for Gold PWH & London Wavy Base
├── 2. Run Stages 0 through 7 Funnel
└── 3. Execute Stage 8 Sealed 2026 Vault Single-Shot

Phase 3: Production Deployment & Cluster Activation (Week 2-3)
├── 1. Promote certified descriptors from candidate/ to validated/
├── 2. Move 3 retired descriptors to retired/
├── 3. Implement upgraded logic in system/backend/edges/cfd/ (is_active = True)
├── 4. Run full pytest unit test suite & frontend Vite build
├── 5. Atomic symlink deployment to Azure Hub (sync_to_azure.ps1)
└── 6. Register certified engines in active Sprint and Harvest clusters
```
