# Candidate Strategy Blueprint Specification

```yaml
schema_version: 5.0.0
strategy_id: CAND_STRAT_[NUM]_[ASSET]_[TF]_[NAME]
family_id: FAM_[NAME]
parent_id: null
symbol: NAS100 # or XAUUSD, US30, USDJPY, SPX500, etc.
asset_class: index_cfd # index_cfd, metals_cfd, fx_major, crypto_perp, equity_cash
timeframe: M15 # M5, M15, M30, H1, H4, D1
direction: BOTH # BOTH, LONG, SHORT (Declared ex-ante)
engine: momentum_breakout # momentum_breakout, mean_reversion, trend_pullback, calendar_flow
```

---

## 1. Economic Hypothesis & Market Driver
* **The Structural Inefficiency:** What structural institutional behavior creates this price distortion? (e.g. cash market open rebalancing, market maker inventory flush, pension month-end flow, liquidity sweep fade).
* **Counterparty Rationale:** Who is taking the losing side of this trade, and why are they forced to execute at disadvantageous prices?
* **Persistence Mechanism:** Why will this edge not be easily arbitraged away?

---

## 2. Ex-Ante Operational Domain (Domain Constraints)
* **Declared Session Window:** `[HH:MM to HH:MM UTC]` (e.g. `14:00 - 21:00 UTC` for US Cash Session, or `01:05 - 02:00 MT5` for Overnight Drift).
* **Rollover Blackout:** `21:45 - 22:30 UTC` (Mandatory exclusion).
* **Warmup Buffer:** Minimum 30 minutes / 6 bars after market open before entries can trigger.
* **Ex-Ante Macro Regime Driver:** `[VOL_EXPANSION | COMPRESSION | TRENDING | NONE]` (If the hypothesis explicitly demands a specific volatility or trend state).

---

## 3. Core Technical Rules & Entry Mechanics
* **Setup Trigger:** Define the exact bar-level condition using ONLY past and closed prices.
* **Entry Execution:** `[pending_stop | candle_close | market_limit]`.
* **Initial Stop Loss (SL):** Expressed in terms of ATR, swing extreme, or fixed points/pips.
* **Target Profit (TP):** Target Risk-to-Reward ratio (e.g. `2.0R`, `3.0R`, `4.0R`).
* **Directional Rules:** Explicit rules for Long vs. Short triggers.

---

## 4. Parameter Ranges for In-Fold Exploration
* Primary parameters with bounded, discrete search intervals (avoiding continuous overfitting).
* Plateau stability criteria: Minimum step size and expected parameter cluster width.
