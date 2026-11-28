# PRE-VALIDATION PROTOCOL v5.0 MASTER CHECKLIST
**Mandatory Pre-Flight Execution Check for Every Strategy Candidate**

Before executing the validation pipeline on any candidate strategy, the operator and agent MUST verify and report each of the 8 mandatory stages:

---

### [ ] 1. Stage 0 & 0b: Intake, Schema & AST Alignment
- [ ] **Prose Zone vs Config Zone AST Isolation:** Candidate human text (Title, Premise, Rules) must be parsed independently of the YAML block.
- [ ] **Engine Reconciliation:** Spec engine must align with the true economic mechanism (e.g., `pwh_macro_breakout`, `ema_rsi_momentum`, `liquidity_sweep_fade`).
- [ ] **Explicit Rule Precedence:** Explicit written RR targets, EMA periods, and stop distances take absolute precedence over template defaults.
- [ ] **Directional Mandate:** Test BOTH directions (▲ LONG and ▼ SHORT) for structural asymmetry even if the setup is declared unidirectional.
- [ ] **Zero-Lookahead Feature Shift Test:** Canonical feature shift correlation $\le 0.25$.
- [ ] **Cryptographic Ledger Registration:** Trial registered in `quant_ledger.db`.

---

### [ ] 2. Stage 1: Raw 0-Indicator Baseline & Multi-Exit Topology Grid
- [ ] **Parsimony Mandate:** Zero secondary lagging indicators in baseline.
- [ ] **Sample Size Hurdle:** $N \ge 100$ independent trades ($N \ge 40$ for D1/W1).
- [ ] **Net Expectancy Hurdle:** Net $E_R > 0.00\text{ R}$ after full friction (spread + commission + slippage).
- [ ] **Cost Coverage Ratio:** $\text{TCR} = \frac{\text{Gross } E_R}{\text{Friction Cost}} \ge 1.50\text{x}$.
- [ ] **1.5x Cost Stress Test:** Net $E_R$ must remain positive under $1.5\text{x}$ friction.
- [ ] **Stationary Block Bootstrap:** Lower $90\%$ Confidence Interval bound $> 0.00\text{ R}$.
- [ ] **Directional Asymmetry Breakdown:** Must report separate LONG and SHORT performance tables.
- [ ] **Empirical MFE Horizon Profile:** Compute $T_{50}$, $T_{90}$, and calibrated holding cap.
- [ ] **Multi-Exit Topology Grid:** Must evaluate across 6 standard topologies:
  1. Fixed RR (Baseline Target)
  2. Fixed RR (Target 1.5R)
  3. Fixed RR (Target 2.5R to 6.0R Expanded Targets)
  4. Dynamic Breakeven (+1.0R Threshold)
  5. Continuous Trailing Stop (1.0R / ATR Trail behind Peak MFE)
  6. Optimal MFE Horizon Cap ($T_{90}$ Bars)
- [ ] **Anti-Salvage Prohibition:** If Net $E_R \le 0$ or TCR $< 1.5\text{x}$, **HALT AND EMIT REJECTED IMMEDIATELY**. Zero secondary indicator salvage allowed.

---

### [ ] 3. Stage 2: Execution Realism & Session Gating
- [ ] **Execution Mode:** `candle_close` vs `pending_stop` verified against mechanics.
- [ ] **Broker Friction Modeling:** Symbol-specific spread + $0.04\%$ commission + gap slippage.
- [ ] **Daily Rollover Blackout:** 21:45 to 22:30 UTC strictly enforced.
- [ ] **Temporal Window Sensitivity & Catalyst Matrix:** Shift -1h, Declared Window, Shift +1h, Catalyst Core. Confirm catalyst concentration.

---

### [ ] 4. Stage 3: Macro Regime & Volatility Conditioning
- [ ] **Bounded Menu:** Only ex-ante macro trend (EMA) or volatility expansion (ATR).
- [ ] **Triple Adoption Gate Check:**
  1. Out-of-sample Delta $\Delta E_R \ge +0.05\text{ R}$.
  2. Improved Fold Share $\ge 60\%$.
  3. Trade Retention Rate $\ge 40\%$.
  *(If gate fails, revert to raw baseline).*

---

### [ ] 5. Stage 4: Adaptive Cross-Validation Topologies & Robustness
- [ ] **Topology Selection:** T1 Rolling ($\ge 120\text{ trades/yr}$), T2 Expanding ($60\text{--}120\text{ trades/yr}$), T3 CPCV ($< 60\text{ trades/yr}$).
- [ ] **Purge & Embargo:** Applied between all folds; zero cold-start warmup artifacts.
- [ ] **Hurdles:** $\text{WFE} \ge 0.50$, $\text{OOS PF} \ge 1.15$, Fold Consistency $\ge 70\%$ ($\ge 75\%$ for T1), Bootstrap Lower $90\%\text{ CI} > 0$.
- [ ] **Sister Asset Transferability (Stage 4c):** Mandatory test on sibling pairs without parameter retraining (Hurdle: $\text{PF} \ge 1.05$ on at least 1 sibling).
- [ ] **Drawdown Profile:** Report Max Drawdown in R and in % at $1.0\%$, $0.5\%$, and $0.25\%$ risk.

---

### [ ] 6. Stage 4b: Parameter Plateau Stability & Deflated Sharpe Ratio
- [ ] **Neighborhood Plateau Stability:** Normalized Profit Factor $\ge 0.80$, Median Ratio $\ge 0.70$.
- [ ] **Deflated Sharpe Ratio (DSR):** Adjusted for total family trials $K$ from ledger.

---

### [ ] 7. Stage 5: Parameter Freeze & Single-Shot 2026 Vault Execution
- [ ] **Parameter Freeze Manifest:** SHA-256 hash locked and signed.
- [ ] **Pre-Vault Power Check:** Expected 2026 trades $N_{\text{exp}} \ge N_{\text{min}} \approx 70$.
- [ ] **Vault Quarantine:** 2026 data sealed and untouched unless frozen.

---

### [ ] 8. File Disposition & Clean Separation
- [ ] Validated strategies $\to$ `strategies/validated/<STRAT_DIR>/`.
- [ ] Retired/Underpowered strategies $\to$ `strategies/retired/<STRAT_DIR>/`.
- [ ] Rejected strategies $\to$ `strategies/rejected/<STRAT_DIR>/`.
- [ ] Zero duplicate files left in `strategies/candidate/`.
