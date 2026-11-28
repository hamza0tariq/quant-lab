# Validated Strategy Institutional Dossier & Production Blueprint

```yaml
schema_version: 5.0.0
strategy_id: VAL_STRAT_[NUM]_[ASSET]_[TF]_[NAME]
family_id: FAM_[NAME]
parent_id: CAND_STRAT_[NUM]_[ASSET]_[TF]_[NAME]
symbol: NAS100
asset_class: index_cfd
timeframe: M15
direction: BOTH # or LONG / SHORT
validation_status: QUALIFIED_2026_VAULT
canonical_frozen_hash: "[SHA256_HASH]"
cluster_mode: SPRINT # SPRINT, HARVEST, ALL, TRACKING_ONLY
```

---

## 1. Executive Summary & Validated Performance Metrics

| Metric | Lab IS / WFO Baseline | 2026 Sealed Epoch Vault | Protocol v5.0 Hurdle | Validation Result |
| :--- | :---: | :---: | :---: | :---: |
| **Total Independent Trades** | [N] (~[N]/yr) | [N_vault] trades | $N_{eff} \ge 150$ | PASSED |
| **Win Rate** | [%]% | [%]% | N/A | STABLE |
| **Profit Factor (PF)** | [PF_IS] | [PF_Vault] | $\ge 1.15$ | PASSED |
| **Net Realized Expectancy ($E_R$)** | +[E_R] R | +[E_R_vault] R | $> 0.0$ R | PASSED |
| **Total Cost Coverage Ratio (TCR)** | [TCR]x | [TCR_vault]x | $\ge 1.50\times$ | PASSED |
| **Walk-Forward Efficiency (WFE)** | [WFE] | N/A | $\ge 0.50$ | PASSED |
| **Fold Consistency** | [%]% | N/A | $\ge 70\%$ | PASSED |
| **Historical Max Drawdown** | [DD_IS] R | [DD_vault] R | Prop Risk Limit | CONTROLLED |
| **Deflated Sharpe Ratio (DSR)** | [DSR] | N/A | $\ge 0.95$ | PASSED |

---

## 2. Multi-Exit Profile & Optimal Exit Architecture
* **Fixed RR Target:** `[X.XR]`
* **Dynamic Breakeven:** `[None / +1.0R]`
* **Trailing Stop Topology:** `[1.0R Continuous Trail / Bar-Based Swing Trail]`
* **Optimal MFE Horizon Cap:** `[X] bars` (Releases margin when trade stalls past T90).

---

## 3. Session & Temporal Profile
* **Approved Execution Window:** `[HH:MM to HH:MM UTC]`
* **Rollover Blackout:** `21:45 - 22:30 UTC` strictly enforced.
* **Warmup Buffer:** 30 minutes / 6 bars.

---

## 4. Macro Regime Gatekeepers
* **Volatility Regime:** `[VOL_EXPANSION (ATR >= 1.0x) | NONE]`
* **Macro Trend Filter:** `[H4 EMA 200 | NONE]`
* **Adoption Rationale:** Passed Protocol Section 4.4 Triple Adoption Gate with $\Delta R > 0$ across $>60\%$ of CV folds.

---

## 5. Prop Firm Fleet Deployability & Sizing
* **Target Cluster Mode:** `[SPRINT / HARVEST / ALL]`
* **Recommended Risk Per Trade:** `0.25% - 0.50%` of prop firm balance.
* **Correlated Fleet Pairs:** `[List of correlated strategies]`
* **Production Code Path:** `Prop Farm/system/backend/edges/cfd/[filename].py`
