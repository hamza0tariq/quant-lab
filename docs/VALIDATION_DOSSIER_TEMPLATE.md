# PROTOCOL v5.0 COMPREHENSIVE VALIDATION DOSSIER: [STRATEGY_ID]

```yaml
schema_version: 5.0.0
strategy_id: [STRATEGY_ID]
family_id: [FAMILY_ID]
symbol: [SYMBOL]
timeframe: [TIMEFRAME]
archetype: [ARCHETYPE]
engine: [ENGINE]
direction: [BOTH / LONG / SHORT]
status: [QUALIFIED / RETIRED / REJECTED / UNDERPOWERED]
canonical_frozen_hash: "[SHA256_HASH]"
```

---

## STAGE 0: Intake, Schema & Zero-Lookahead Causality
* **Canonical SHA-256 Hash:** `[SHA256_HASH]`
* **Target Asset & Timeframe:** `[SYMBOL], [TIMEFRAME]`
* **Data Timezone Specification (Broker Server Standard):**
  * **Primary Data Timezone:** `MetaTrader 5 Server Time (EET / EEST)`
  * **Winter Timezone:** `EET (UTC+2)` / Offset to New York: `UTC-5` $\implies$ MT5 is **7 hours ahead of New York EST** (`MT5 = EST + 7h`).
  * **Summer Timezone:** `EEST (UTC+3)` / Offset to New York: `EDT (UTC-4)` $\implies$ MT5 is **7 hours ahead of New York EDT** (`MT5 = EDT + 7h`).
  * **Daily Rollover Anchor:** 17:00 New York Time = `00:00 MT5` (daily maintenance break occurs 00:00–01:00 MT5).
  * **New York Cash Open:** 09:30 New York Time = `16:30 MT5`.
  * **New York Cash Close:** 16:00 New York Time = `23:00 MT5`.
* **Total Historical Bars Analyzed:** `[N]` bars (`[START_DATE]` to `2025-12-31 23:59:59 UTC`)
* **Zero-Lookahead Feature Shift Test:** `PASSED (Shift Correlation <= 0.25)`
* **SQLite Ledger Registration:** `Trial ID #[ID] | Cryptographically Chained in quant_ledger.db`

---

## STAGE 1: Blueprint Comprehension & Ex-Ante Market Drivers
* **Target Symbol & Asset Class:** `[SYMBOL]` (`[ASSET_CLASS]`)
* **Declared Session Window:** `[HH:MM to HH:MM MT5 / IANA Zone]`
* **Structural Macro Trend Premise:** `[D1 SMA 200 / H4 EMA 200 / NONE]` (Why it aligns with the core economic hypothesis)
* **Directional Mandate:** `[BOTH / LONG-ONLY / SHORT-ONLY]` (Structural rationale for directional bias)
* **Timeframe Scale Calibration:** `ATR Stop Multiplier: [X.X]` | `Holding Horizon Cap: [X] bars`
* **Blueprint Reconciliation Audit:**
  * [Key reconciliation bullet 1: Prose rules vs YAML config alignment]
  * [Key reconciliation bullet 2: Parsimony constraints enforced (zero secondary indicators in baseline)]

---

## STAGE 2: Raw 0-Indicator Baseline & Directional Asymmetry
* **Total Raw Trades:** `[N]` (~`[N_annual]` trades/year)
* **Net Realized Expectancy ($E_R$):** `[+X.XXXX] R` | **Gross Expectancy:** `[+X.XXXX] R`
* **Win Rate:** `[%]%` | **Profit Factor:** `[PF]` | **Net Sum R:** `[+X.XX] R`
* **Total Cost Coverage Ratio (TCR):** `[X.XX]x` *(Protocol Hurdle: >= 1.50x)*
* **1.5x Multiplier Cost Stress Test:** Net $E_R = `[+X.XXXX] R`$ *(Survives: True/False)*
* **Stationary Block Bootstrap 90% Confidence Interval:** `[[LOWER] R, [UPPER] R]` *(Hurdle: Lower CI > 0.0)*

### Directional Asymmetry Breakdown (Long vs. Short)
| Direction | Trades | Win Rate | Net Mean $E_R$ | Profit Factor | Net Sum R | Max Drawdown | Structural Diagnosis |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **▲ LONG** | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Core edge driver / Persistent equity drift] |
| **▼ SHORT** | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Drag / Counter-trend noise / Whipsaw] |

* **Directional Recommendation:** `[RETAIN BOTH / ENFORCE LONG-ONLY / ENFORCE SHORT-ONLY]`

### Order Execution Topology Sensitivity (Market vs. Passive Limit)
| Execution Topology | Order Fill Condition | Trades | Win Rate | Net Mean $E_R$ | Profit Factor | Net Sum R | Execution Diagnosis |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Market on Open (Taker)** | Fills immediately on subsequent bar open | [N] | [%]% | [E_R] R | [PF] | [R] R | [Suffers slippage / Chases bounced price] |
| **Passive Limit at Level (Maker)**| Resting limit order filled only if bar touches level | [N] | [%]% | [E_R] R | [PF] | [R] R | [Optimal fair-value fill / Maximum edge capture] |

* **Passive Limit Time-in-Force (TIF) & Order Lifetime:** `[e.g. 1 bar / 5 minutes before auto-cancellation]`
* **Invalidation & Immediate Cancellation Triggers:** `[e.g. Price expands > 20 pts away without fill / Session closes / Opposite bar close]`
* **Dynamic Repositioning Mechanism:** `[e.g. Re-anchored to rolling VWAP / EMA at each new bar close or Static level]`

#### Passive Limit Adverse Selection & Queue Penetration Stress Test
| Penetration Depth | Fill Condition | Trades | Win Rate | Profit Factor | Net Sum R | Live Execution Viability |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Touch Fill (0.0 pt)** | High/Low exact touch of limit level | [N] | [%]% | [PF] | [R] R | Theoretical ceiling (subject to queue priority) |
| **Penetration 1 (+1.0 pt)**| Price trades $\ge 1.0\text{ pt}$ through level | [N] | [%]% | [PF] | [R] R | High viability (guaranteed queue clearing) |
| **Penetration 2 (+2.0 pts)**| Price trades $\ge 2.0\text{ pts}$ through level| [N] | [%]% | [PF] | [R] R | Robust execution across all retail brokers |
| **Penetration 3 (+3.0 pts)**| Price trades $\ge 3.0\text{ pts}$ through level| [N] | [%]% | [PF] | [R] R | Extreme stress / full adverse selection survival |

---

## STAGE 3: Dynamic Multi-Exit, Trailing & Partial Scale-Out Profile
* **Empirical MFE Horizon (Margin Freeing Profile):**
  * **$T_{50}$ (Median Duration of Winners):** `[X] bars`
  * **$T_{90}$ (90% Target Horizon):** `[X] bars`
  * **Swift Trades Expectancy ($\le T_{90}$):** `[+X.XXXX] R`
  * **Stalled Trades Expectancy ($> T_{90}$):** `[+X.XXXX] R`
  * **Calibrated Max Holding Cap:** `[X] bars` *(Liberates margin and eliminates swap drag)*

### Comprehensive Exit Topology Sensitivity Matrix
| Exit Profile Topology | Target RR | Trailing / BE Rule | Max Hold | Trades | Win Rate | Net Mean $E_R$ | Profit Factor | Net Sum R | Max Drawdown | Bootstrap 90% Lower CI |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Fixed RR (Asymmetric Sprint 0.50R)**| 0.5R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Fixed RR (Asymmetric Sprint 0.70R)**| 0.7R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Fixed RR (Parity 1.0R)**            | 1.0R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Fixed RR (Default Baseline)**       | 2.0R / 2.5R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Fixed RR (Target 3.5R)**            | 3.5R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Fixed RR (Target 5.0R)**            | 5.0R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Fixed RR (Target 6.0R - Runner)**   | 6.0R | None | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Dynamic Breakeven (+1.0R)**         | [X]R | BE at +1.0R | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Continuous Trailing Stop (1.0R)**   | [X]R | 1.0R Trail | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Bar-Based Swing Trail (3-Bar Low)** | [X]R | 3-Bar Low Trail | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Partial Scale-Out (50% @ 2R, 50% @ 5R)**| Split | 50% @ 2R / 50% @ 5R| [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |
| **Optimal MFE Horizon Cap**           | [X]R | Exit at $T_{90}$ | [X] bars | [N] | [%]% | [E_R] R | [PF] | [R] R | [DD] R | [Lower CI] R |

* **Optimal Exit Architecture Selected:** `[EXIT_TOPOLOGY_NAME]` (Justified by superior Risk-Adjusted Expectancy and Positive Lower CI).
* **Multi-Horizon Ex-Ante Deployment Classification:**
  * **EVAL_SPRINT Viability (Passing Mode):** `[PASS / FAIL / N/A]` *(Requires Target $\le 0.70\text{R}$, Win Rate $\ge 65\%$, Net $E_R > 0$, $\text{TCR} \ge 1.5\text{x}$)*.
  * **FUNDED_HARVEST Viability (Payout Mode):** `[PASS / FAIL / N/A]` *(Requires Target $\ge 2.0\text{R}$, Net $E_R > 0$, $\text{TCR} \ge 1.5\text{x}$)*.
  * **Ex-Ante Dual Branching Determination:** `[SINGLE_DEPLOYMENT / DUAL_BRANCHING_PERMITTED]` *(If DUAL_BRANCHING_PERMITTED, two distinct descriptors must be registered ex-ante before OOS/Vault testing; post-hoc modification is strictly prohibited)*.

---

## STAGE 4: Session Profile, Hourly PnL Heatmap & IANA Timezone Audit
* **Friction Model:** Floating spread at P75 + $0.04\%$ commission + gap slippage.
* **Rollover Blackout Window:** `21:45 - 22:30 UTC` / `16:45 - 17:30 New York` *(Strictly enforced; zero fills).*
* **Daylight Saving Time (DST) Handling:** Evaluated dynamically in `[America/New_York / Europe/London / Asia/Tokyo]` to eliminate 1-hour summer/winter clock shift.

### 24-Hour PnL & Trade Density Distribution (Hourly Heatmap)
| UTC Hour | MT5 Server Hour | Trades | Win Rate | Net Mean $E_R$ | Profit Factor | Net Sum R | Session Alignment & Catalyst Analysis |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **00:00 - 04:00** | 02:00 - 06:00 | [N] | [%]% | [E_R] R | [PF] | [R] R | Asian Graveyard (Thin liquidity, spread widening) |
| **05:00 - 07:00** | 07:00 - 09:00 | [N] | [%]% | [E_R] R | [PF] | [R] R | European Pre-Market & London Open Inflow |
| **08:00 - 12:00** | 10:00 - 14:00 | [N] | [%]% | [E_R] R | [PF] | [R] R | European Core / London Afternoon Session |
| **13:00 - 16:00** | 15:00 - 18:00 | [N] | [%]% | [E_R] R | [PF] | [R] R | New York Cash Open (Institutional Volume Peak) |
| **17:00 - 20:00** | 19:00 - 22:00 | [N] | [%]% | [E_R] R | [PF] | [R] R | New York Afternoon & Cash Close |
| **21:00 - 23:00** | 23:00 - 01:00 | [N] | [%]% | [E_R] R | [PF] | [R] R | Daily Rollover Spread Blowout (BLOCKED) |

### Temporal Window Shift Sensitivity (Catalyst Concentration Test)
| Window Label | MT5 Server Window | UTC Window | Trades | Win Rate | Net Mean $E_R$ | Profit Factor | Net Sum R | Catalyst Concentration Confirmed? |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pre-Market Shift (-1h)** | [H1 to H2] | [H1 to H2] | [N] | [%]% | [E_R] R | [PF] | [R] R | Sub-optimal liquidity |
| **Declared Catalyst Window**| [H1 to H2] | [H1 to H2] | [N] | [%]% | [E_R] R | [PF] | [R] R | **Optimal Institutional Window** |
| **Post-Market Shift (+1h)** | [H1 to H2] | [H1 to H2] | [N] | [%]% | [E_R] R | [PF] | [R] R | Encroaches on Rollover Blackout |

* **Session Validation Verdict:** `[PASSED: Optimal session window confirmed without curve-fitting].`

---

## STAGE 5: Macro Regime & Trend Gate Ablation Analysis

Every regime filter must prove it adds out-of-sample alpha under the **Triple Adoption Gate** (Protocol Section 4.4):
1. **Out-of-Sample Delta:** $\Delta E_R > 0$ vs. raw baseline.
2. **Improved Fold Share:** $\ge 60\%$ of individual cross-validation folds show higher expectancy.
3. **Trade Opportunity Retention Rate:** $\ge 40\%$ of trade signals retained.

### Regime & Trend Ablation Matrix
| Configuration / Gating Level | Trades | Retention % | Win Rate | Net Mean $E_R$ | $\Delta E_R$ vs Raw | Profit Factor | Net Sum R | Improved Fold Share | Triple Gate Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Level 0: Raw Unfiltered Baseline** | [N] | 100.0% | [%]% | [E_R] R | Baseline (0.0R) | [PF] | [R] R | N/A | Reference Baseline |
| **Level 1: With Volatility Contraction Gate Only** | [N] | [%]% | [%]% | [E_R] R | [ΔR] R | [PF] | [R] R | [%]% | [ADOPTED / REVERTED] |
| **Level 2: With Macro Trend Gate Only (D1 SMA 200)** | [N] | [%]% | [%]% | [E_R] R | [ΔR] R | [PF] | [R] R | [%]% | [ADOPTED / REVERTED] |
| **Level 3: Full Architecture (Trend + Volatility Gate)**| [N] | [%]% | [%]% | [E_R] R | [ΔR] R | [PF] | [R] R | [%]% | **[ADOPTED]** |

* **Regime Adoption Rationale:** `[Clear written explanation of why the final regime and trend combination passed all 3 hurdles].`

---

## STAGE 6: Sibling Pair Validation & Cross-Asset Transferability

To prove the strategy captures a genuine market anomaly rather than single-asset curve-fitting, parameters are evaluated across correlated sibling instruments:

| Sibling Pair | Asset Class | Total Trades | Win Rate | Net Mean $E_R$ | Profit Factor | Round-Turn Friction | Transfer Hurdle ($PF \ge 1.05$) | Transfer Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Primary: [SYMBOL]** | [Asset Class] | [N] | [%]% | [E_R] R | [PF] | [Friction] R | Primary Baseline | **PASSED** |
| **Sibling 1: [SIBLING_1]** | [Asset Class] | [N] | [%]% | [E_R] R | [PF] | [Friction] R | $PF \ge 1.05$ | **[PASS / FAIL]** |
| **Sibling 2: [SIBLING_2]** | [Asset Class] | [N] | [%]% | [E_R] R | [PF] | [Friction] R | $PF \ge 1.05$ | **[PASS / FAIL]** |
| **Sibling 3: [SIBLING_3]** | [Asset Class] | [N] | [%]% | [E_R] R | [PF] | [Friction] R | $PF \ge 1.05$ | **[PASS / FAIL]** |

* **Transferability Verdict:** `[PASSED: Edge successfully transfers to sister assets / BYPASSED: Idiosyncratic microstructure declared].`

---

## STAGE 7: Adaptive Cross-Validation Topologies (T1 / T2 / T3)
* **Auto-Selected Topology:** `[Topology T1 Rolling WFO / Topology T2 Expanding / Topology T3 CPCV]`
* **Selection Criterion:** Expected annual frequency = `[N]` trades/year.
* **Historical Window Mode:** `[Track A: 2022–2025 Standard / Track B: 2012–2025 Expanded Historical Window]`

### Fold-by-Fold Walk-Forward Performance Matrix
| Fold # | In-Sample (IS) Dates | IS Trades | IS Net $E_R$ | IS PF | Out-of-Sample (OOS) Dates | OOS Trades | OOS Net $E_R$ | OOS PF | Fold Status ($E_R > 0$) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Fold 1** | YYYY-MM-DD to YYYY-MM-DD | [N] | [E_R] R | [PF] | YYYY-MM-DD to YYYY-MM-DD | [N] | [E_R] R | [PF] | **[PASS / FAIL]** |
| **Fold 2** | YYYY-MM-DD to YYYY-MM-DD | [N] | [E_R] R | [PF] | YYYY-MM-DD to YYYY-MM-DD | [N] | [E_R] R | [PF] | **[PASS / FAIL]** |
| **Fold 3** | YYYY-MM-DD to YYYY-MM-DD | [N] | [E_R] R | [PF] | YYYY-MM-DD to YYYY-MM-DD | [N] | [E_R] R | [PF] | **[PASS / FAIL]** |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

### Pooled Out-of-Sample Walk-Forward Hurdles
* **Walk-Forward Efficiency (WFE):** `[X.XX]` *(Protocol Hurdle: >= 0.50)* -> **[PASSED / FAILED]**
* **Out-of-Sample Profit Factor (OOS PF):** `[X.XX]` *(Protocol Hurdle: >= 1.15)* -> **[PASSED / FAILED]**
* **Fold Consistency:** `[%]%` *(Protocol Hurdle: >= 70% T2/T3, >= 75% T1)* -> **[PASSED / FAILED]**
* **Stationary Block Bootstrap Lower 90% CI:** `[+X.XXXX] R` *(Protocol Hurdle: > 0.0)* -> **[PASSED / FAILED]**
* **Max Drawdown (Pooled OOS):** `[DD] R` (`[DD_pct]%` at 0.5% risk per trade).

---

## STAGE 8: Parameter Surface Plateau Stability & Multiple-Testing Control
* **3D Neighborhood Plateau Analysis:**
  * **Normalized Profit Factor Ratio:** `[X.XX]` *(Protocol Hurdle: >= 0.80)*
  * **Median Neighbor Performance Ratio:** `[X.XX]` *(Protocol Hurdle: >= 0.70)*
  * **Neighbor Positive Fraction:** `[%]%` *(Protocol Hurdle: >= 80%)*
  * **Plateau Topology:** `[BROAD_FLAT_PLATEAU (Passed) / NARROW_SPIKE (Failed)]`
* **Multiple Testing Trial Accounting:**
  * **Total Ledger Trials ($K$):** `[K]` cumulative iterations in `quant_ledger.db`.
  * **Deflated Sharpe Ratio (DSR):** `[X.XX]` *(Protocol Hurdle: >= 0.95 adjusting for K)* -> **[PASSED / FAILED]**

---

## STAGE 9: Parameter Freeze & Sealed 2026 Holdout Vault Execution
* **Canonical Frozen Parameters:**
  ```json
  [JSON BLOCK OF LOCKED PARAMETERS, STOPS, TARGETS, SESSIONS, REGIMES]
  ```
* **Cryptographic Frozen Hash (SHA-256):** `[SHA256_HASH]`
* **Code Tree Commit Hash:** `[COMMIT_HASH]`
* **Pre-Vault Power Check:** Expected Vault Trades $N_{\text{exp}} = [N]$ vs. Minimum Required $N_{\text{min}} = [N]$ -> **[PASSED / UNDERPOWERED]**

### Single-Shot Sealed 2026 Vault Audit (Quarantined Holdout)
| Metric | 2022–2025 Lab WFO Baseline | 2026 Sealed Epoch Vault | Institutional Hurdle | Vault Outcome |
| :--- | :---: | :---: | :---: | :---: |
| **Total Trades** | [N] trades (~[N]/yr) | **[N] trades** | $N \ge N_{\text{min}}$ | **PASSED** |
| **Win Rate** | [%]% | **[%]%** | N/A | **STABLE** |
| **Profit Factor (PF)** | [PF_Lab] | **[PF_Vault]** | $\ge 1.15$ | **PASSED** |
| **Net Realized Expectancy ($E_R$)** | [+E_R] R / trade | **[+E_R_Vault] R / trade** | $> 0.0$ R | **PASSED** |
| **Net Sum R Accumulated** | [+R_Lab] R | **[+R_Vault] R Net** | $> 0.0$ R | **PASSED** |
| **Cost Coverage Ratio (TCR)** | [TCR_Lab]x | **[TCR_Vault]x** | $\ge 1.50\times$ | **PASSED** |
| **Max Realized Drawdown** | [DD_Lab] R | **[DD_Vault] R** | Prop Firm Safety Limit | **CONTROLLED** |

---

## STAGE 10: Institutional Prop Firm Risk Controls & Production Python Blueprint

### Exhaustive Prop Firm Risk & Drawdown Accounting
| Metric | Historical Lab (2012–2025) | Sealed 2026 Holdout Vault | Institutional Prop Firm Constraint |
| :--- | :---: | :---: | :--- |
| **Total Trades ($N$)** | [N] (~[N_annual]/yr) | **[N]** | High Statistical Power ($N \ge 15$) |
| **Win Rate ($WR$)** | [%]% | **[%]%** | Regime-Consistent Execution |
| **Profit Factor ($PF$)** | [PF_Lab] | **[PF_Vault]** | $\ge 1.15$ Hurdle |
| **Net Expectancy ($E_R$)** | [+E_R] R / trade | **[+E_R_Vault] R / trade** | Positive Drift Net of Costs |
| **Payoff Ratio ($R_{\text{win}} / |R_{\text{loss}}|$)** | [Ratio]x | **[Ratio]x** | Skewness Quality Metric |
| **Average Win ($R$)** | [+R_win] R | **[+R_win] R** | Right-Tail Expansion |
| **Average Loss ($R$)** | [-R_loss] R | **[-R_loss] R** | Bounded Left-Tail Risk |
| **Max Consecutive Losses** | **[N_losses] trades** | **[N_losses] trades** | Sizing Anchor: Must survive 5% daily DD |
| **Max Consecutive Wins** | [N_wins] trades | [N_wins] trades | Clustering Momentum Measurement |
| **Max Realized Drawdown ($R$)** | **[DD_Lab] R** | **[DD_Vault] R** | $< 25.0\text{ R}$ Lifetime Hard Stop |
| **Max Drawdown at 0.50% Risk** | **[DD_0.50]%** | **[DD_0.50]%** | Must never breach 10.0% account limit |
| **Max Drawdown at 0.25% Risk** | **[DD_0.25]%** | **[DD_0.25]%** | Recommended for high-leverage prop challenges |
| **Annualized Net Return ($R/\text{yr}$)**| [+R_annual] R / year | **[+R_annual] R / year** | Net Capital Growth Metric |
| **Calmar Ratio (Annual $R$ / Max DD $R$)**| **[Calmar_Lab]** | **[Calmar_Vault]** | $\ge 0.35$ Institutional Standard |
| **Annualized Sharpe Ratio** | **[Sharpe_Lab]** | **[Sharpe_Vault]** | Normalized to Annual Volatility |
| **Annualized Sortino Ratio** | **[Sortino_Lab]** | **[Sortino_Vault]** | Downside Volatility Penalization |
| **Average Trade Duration** | **[X.X] bars ([X.X] hours)**| **[X.X] bars ([X.X] hours)**| Margin Efficiency & Capital Turnover |

---

### Production Python Strategy Implementation Blueprint
This specification provides all parameters, formulas, and structural rules required to generate or verify the strategy in `Prop Farm/system/backend/edges/cfd/[FILENAME].py`:

```python
"""
Prop Farm Production Edge Specification
Symbol: [SYMBOL] | Timeframe: [TIMEFRAME] | Engine: [ENGINE]
"""

# 1. IDENTIFIERS & ROUTING
EDGE_ID = "[STRATEGY_ID]"
SYMBOL = "[SYMBOL]"
TIMEFRAME = "[TIMEFRAME]"
DIRECTION = "[LONG / SHORT / BOTH]"
CLUSTER_MODE = "[ALL / SPRINT / HARVEST]"

# 2. SESSION & TIMING (IANA Standardized)
SESSION_FILTER_ACTIVE = True
SESSION_WINDOW_UTC = [5, 17]       # [HH:MM to HH:MM UTC]
SESSION_WINDOW_MT5 = (8, 20)       # 08:00 - 20:00 MT5 Server Time
ROLLOVER_BLACKOUT_UTC = (21, 45, 22, 30) # Zero fills permitted

# 3. REGIME & TREND GATING
MACRO_TREND_FILTER_ACTIVE = True
MACRO_TREND_TIMEFRAME = "D1"
MACRO_TREND_PERIOD = 200           # 200-day Simple Moving Average

# 4. SIGNAL GENERATION PARAMETERS
# [PARAMETER_1_NAME] = [VALUE]
# [PARAMETER_2_NAME] = [VALUE]
# [PARAMETER_3_NAME] = [VALUE]

# 5. RISK, STOP LOSS & TARGET SPECIFICATION
# Stop Loss: [EXACT FORMULA OR STRUCTURAL LEVEL]
# Take Profit (Primary): [EXACT MULTIPLIER] * Risk
# Partial Scale-Out (Optional): [50% @ X.XR, 50% @ X.XR, No Breakeven]
MAX_HOLDING_BARS = 36              # Hard margin-freeing timeout

# 6. PROP FIRM CAPITAL ALLOCATION
RECOMMENDED_RISK_PER_TRADE_PCT = 0.35  # % of account balance
MAX_PORTFOLIO_CONCURRENT_TRADES = 1
```

---

## FINAL PROTOCOL v5.0 VERDICT & OPERATIONAL DIRECTIVE

* **Final Qualification Label:** `[QUALIFIED / RETIRED / REJECTED / UNDERPOWERED]`
* **Reason Codes:** `[None / REASON_CODES]`
* **Prop Farm Fleet Allocation:**
  * **Target Cluster Mode:** `[SPRINT / HARVEST / ALL / TRACKING_ONLY]`
  * **Recommended Capital Risk per Trade:** `0.25% - 0.50%` of account balance.
  * **Fleet Execution Route:** `Prop Farm/system/backend/edges/cfd/[FILENAME].py`
