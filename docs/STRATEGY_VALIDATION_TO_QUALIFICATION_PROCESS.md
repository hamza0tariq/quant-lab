# QUANT LAB: STRATEGY VALIDATION TO QUALIFICATION PROTOCOL v5.0

**Supersedes:** Protocol v4.0  
**Location:** `Quant Lab Upgraded/docs/STRATEGY_VALIDATION_TO_QUALIFICATION_PROCESS.md`  
**Scope:** Validation of statistical edge only. Production risk overlays are out of scope (Section 10).  
**Design goal:** Every rule is machine-evaluable. A daemon can run the whole funnel with no human judgement and produce a deterministic, auditable verdict.  

---

## 0. CHANGES FROM v4.0

| # | v4.0 problem | v5.0 fix |
|---|---|---|
| 1 | Stage 5 gate (PF >= 1.10, >= 15 trades) passes ~43-50% of zero-edge strategies by luck | Significance-based vault gate, power-based minimum trades, pre-vault power check (4.6) |
| 2 | Vault is a moving target ("Present") and is reused by every candidate | Sealed vault epochs with a test budget and a lineage rule (3.2) |
| 3 | "Single-shot" is a rule, not a mechanism | Technical vault guard: OS permissions, grant tokens, access ledger, crash-safe replay (8.3) |
| 4 | WFO topologies are defined but never wired into the 5 stages | Stages 1-4 run inside the CV engine; discovery happens in train folds only (Sections 4, 5) |
| 5 | Stage 2 and 3 choose windows and filters on the same data later used for OOS testing | Selection inside train folds only; every look is counted in a trial ledger |
| 6 | Anti-Salvage Law contradicts mandatory indicator gates in Stage 3 | Gates are ex-ante declared, tested as ablations, adopted only on fold-level evidence (4.3, 4.4) |
| 7 | Topology chosen by timeframe label | Chosen by expected independent trades per OOS window (5.1) |
| 8 | Different hurdles per topology; no significance test for T1/T2; T2 fold example inconsistent | One shared hurdle set plus topology minimums; WFE formally defined (5.5) |
| 9 | Pooled index basket treated as independent (SPX/NAS/US30/DAX are ~0.8-0.9 correlated) | Effective-N and date-clustered statistics (6.2) |
| 10 | PSS = mean(neighbours)/peak is undefined for negative values and rewards flat noise | Replaced by neighbour-positive fraction + plateau-centre selection (4.5) |
| 11 | Label gaps and overlaps (RETIRED PF 0.95-1.10 overlaps REJECTED "net loss"); `RETIRED` re-tested on the vault quarterly | Exhaustive decision table; re-tests only on new unseen data (Section 7) |
| 12 | No data-quality, look-ahead, timezone/DST or cost-realism controls | Stage 0 intake and causality tests; DST-aware sessions (4.1, 4.3) |
| 13 | No way to know whether the pipeline itself works | Canary strategies and null/power tests (Section 9) |
| 14 | Python validation vs MT5 execution gap ignored | Stage 6 parity check before allocation (4.7) |
| 15 | Thresholds hard-coded in prose | Versioned `protocol_thresholds.yaml` (Appendix A) |

---

## 1. GOVERNING PRINCIPLES

**P1. Pure edge first.** Validation tests whether an edge exists, free of prop-firm path constraints. A genuine edge can be stopped out by a 5% trailing rule purely from start-date luck. Prop rules are applied at allocation. *Qualification is not deployability:* Section 7.4 defines a non-gating deployability report so that a "QUALIFIED" strategy with a 40R natural drawdown is flagged before it reaches the fleet.

**P2. Pre-registration.** The strategy descriptor (logic, parameter bounds, grids, sessions, cost model, hypothesis text) is hashed at intake. Anything not declared in the descriptor cannot be introduced later in the funnel.

**P3. Causality.** No feature may use information unavailable at the decision timestamp. This is tested automatically (Stage 0), not assumed.

**P4. Every look is counted.** Every distinct variant or parameter set evaluated on Lab data is a *trial* and is written to the trial ledger. Trial counts feed the Deflated Sharpe Ratio (6.3).

**P5. The vault is single-shot and technically enforced.** Policy alone is not enough in an automated system (Section 8.3).

**P6. Effect size and significance.** A threshold on PF or net profit alone is not evidence. Every gate that decides pass/fail on a sample must account for sampling error.

**P7. Determinism and auditability.** Same descriptor + same code commit + same data snapshot + same seed = same verdict. All four are recorded in the scorecard.

**P8. Refined Anti-Salvage Law.** If the raw, pre-registered hypothesis (entry, exit, declared session) has net expectancy that is not statistically positive on the Lab (Stage 1), it is rejected. It cannot be rescued by:
* adding indicators or filters not declared ex ante in the descriptor, or
* re-registering a near-identical variant. Variants share a *family*, and the family trial count carries over.

Declared filters (Stage 2, Stage 3) may only *refine timing and execution* of a baseline that already passed Stage 1. A family may register at most `max_variants_per_family` (default 3) variants.

---

## 2. CONVENTIONS (all stages must obey)

| Item | Definition |
|---|---|
| **R-multiple** | `R = trade P&L / initial risk`, with initial risk = declared stop distance x position size. If a strategy has no stop, descriptor must declare a risk unit (default: ATR(14) at entry). All expectancy, PF and drawdown statistics are computed in R and cumulated *without compounding*. |
| **Time** | Canonical timestamps are UTC. Broker server time (MT5 GMT+2/+3 with US-DST switching) is converted once in the data layer. Sessions are defined in IANA zones (`Europe/London`, `America/New_York`), never as fixed UTC offsets, so DST shifts are handled. |
| **Trade** | One round trip. Overlapping positions on the same instrument are flagged; statistics use date-clustered errors (6.2). |
| **Trial** | One distinct (variant, parameter vector, gate configuration) evaluated on any Lab or vault data. |
| **Costs** | Per-bar historical spread (not a constant), commission, slippage model (default 0.1 x ATR(14) / 10 on market orders, configurable), swap for overnight holds. Costs are applied in every stage. |
| **Causal features** | Percentiles, z-scores and normalisations use only expanding or rolling past windows. Higher-timeframe values come from the last *closed* HTF bar. |
| **Sizing during validation** | 1R fixed risk per trade, no compounding, one open position per instrument unless declared. |

---

## 3. DATA PARTITIONING AND VAULT GOVERNANCE

### 3.1 Partitions

```text
LAB (discovery, CV, robustness)                 | VAULT (sealed epochs)
2022-01-01 ------------------> 2025-12-31       | Epoch E1: 2026-01-01 -> 2026-10-31 (sealed)
                                                | Epoch E2: 2026-11-01 -> open (accruing)
```

* Lab extent may be longer for Topology 3 (Section 5.4), but never overlaps a vault epoch.
* The loader raises a hard error on any read beyond `lab_end` unless a vault grant token is presented.

### 3.2 Vault epochs

The v4.0 vault ("2026 to Present") grew over time, so candidates tested in March and candidates tested in November saw different data, and every candidate consumed the same sample.

* **Sealed epoch.** An epoch has a fixed `start`, fixed `end`, and a `test_budget` (default 20 vault evaluations). Once the budget is used or the epoch is superseded, the epoch is **burned**: its data is demoted to Lab for future research and a new epoch becomes the vault.
* **Lineage rule.** A strategy that has been evaluated on an epoch, and any variant derived from it (`parent_id` chain), is not vault-eligible again in that epoch.
* **Retests use new data only.** `RETIRED` and `INCONCLUSIVE` strategies may be re-evaluated, with identical frozen parameters, only on a later epoch they have never seen. Never on the same epoch.
* **Pre-existing exposure.** If any earlier protocol version, script or human looked at an epoch's data in connection with a candidate (for example the v3/v4 candidate queue), those candidates are marked `exposed` for that epoch and cannot be qualified on it. They are routed to the next clean epoch. The vault-access ledger (8.3) is the evidence; if no ledger existed, assume exposure.

### 3.3 Anti-contamination mandate

Any process that reads vault data outside the vault runner invalidates every strategy in that epoch's lineage that the process touched. The ledger records the breach; affected strategies receive status `INVALID` (reason `VAULT_BREACH`).

---

## 4. THE STAGED FUNNEL

```mermaid
flowchart LR
    S0["Stage 0<br/>Intake & Causality"] --> S1["Stage 1<br/>Raw Baseline"]
    S1 --> S2["Stage 2<br/>Temporal Gating"]
    S2 --> S3["Stage 3<br/>Regime Gates"]
    S3 --> S4["Stage 4<br/>Robustness & Plateau"]
    F["FREEZE<br/>(param hash)"]
    S4 --> F
    F --> P{"Power check"}
    P -->|"expected trades < N_min"| U["UNDERPOWERED"]
    P -->|ok| S5["Stage 5<br/>Vault Single Shot"]
    S5 --> Q["QUALIFIED"]
    S5 --> R["RETIRED"]
    S5 --> X["REJECTED"]
    S5 --> I["INCONCLUSIVE"]
    S0 -.->|integrity fail| INV["INVALID"]
    S1 -.-> X
    S2 -.-> X
    S3 -.-> X
    S4 -.-> X
    Q --> S6["Stage 6<br/>Execution Parity"]
```

Stages 1 to 4 are executed **inside the CV engine of Section 5**. Any parameter or gate that is *chosen* (window, threshold, filter on/off) is chosen using the train slice of each fold only, then applied frozen to that fold's test slice. Only pooled out-of-sample results are used for pass/fail.

### 4.1 Stage 0: Intake, Causality, Data Integrity (new)

Failure here yields `INVALID` (fixable), not `REJECTED` (statistical).

1. **Schema validation.** Descriptor must declare: instrument(s), timeframe, entry/exit/stop logic, strategy class (`trend | mean_reversion | breakout | carry | seasonal`), economic mechanism (who is on the other side and why the edge should persist), tunable parameters with bounds and grids, candidate sessions, cost model, expected trades per year.
2. **Truncation-invariance test.** Run the strategy on the full Lab and on `N=20` random truncation points. All signals and trades generated before each cut must be identical. Any difference is look-ahead.
3. **Shift test.** Delay all features by +1 bar. If performance *improves* by more than `shift_improvement_tol` (default 25%), flag a probable leak.
4. **HTF alignment check.** Confirm that multi-timeframe values come from closed bars.
5. **Data integrity.** Monotonic UTC timestamps, no duplicate bars, session bar completeness >= 99%, no unflagged gaps > 3 bars intraday, no returns beyond 10 sigma without a news/rollover flag, spread series present.
6. **Registration.** Write descriptor hash, family id, `parent_id`, git commit, data snapshot id and protocol version to the ledger. Detect near-duplicates (parameter-space overlap) and merge them into the existing family's trial count.

### 4.2 Stage 1: Raw Baseline (hypothesis test)

* **Inputs allowed:** OHLCV, time-of-day, and the *single declared* session. No indicators.
* **Tests (all required), on Lab data, net of full costs:**
  1. Net expectancy `E_R = mean(R) > 0`, with the one-sided lower bound of the stationary block-bootstrap confidence interval (level 0.90) above 0.
  2. Cost coverage ratio `CCR = mean gross profit per trade / mean round-trip cost >= 1.5`.
  3. `E_R > 0` still holds with all costs multiplied by 1.5.
  4. Trades `N >= stage1_min_trades` (default 100, pooled across declared sister assets if the descriptor allows it).
* **Gate:** any failure gives `REJECTED` with reason `S1_*`.

### 4.3 Stage 2: Temporal Architecture

* **Candidates are declared in the descriptor ex ante**, from a bounded set (for example `{Asia, London, NY_open, NY_PM}`), not mined freely.
* **Selection** occurs in train folds; the chosen window is applied to the test fold.
* **Warm-up** is expressed in minutes: `warmup = max(30 min, 6 bars)` after session open.
* **Blackouts (hard no-trade):** daily rollover 16:45 to 17:30 `America/New_York`; optionally high-impact news windows (+/- N minutes) if a news calendar is configured. News blackouts are a data dependency: if configured but the calendar is missing, Stage 0 fails.
* **Adoption rule:** the gate is adopted only if (a) pooled OOS expectancy improves, (b) it improves OOS expectancy in >= 60% of folds, and (c) it retains >= 40% of baseline trades (prevents over-thinning). Otherwise the strategy continues ungated, and still must pass all later hurdles.

### 4.4 Stage 3: Regime and Trend Gatekeepers

Gates are *evaluated* for every strategy but *adopted* only on evidence, and the direction depends on the declared strategy class (a mean-reversion strategy does not get a with-trend EMA gate).

1. **Macro trend gate.** Trade direction aligned with higher-timeframe bias (for example price vs EMA200 on last closed H1 bar).
2. **Volatility regime filter.** Rolling realised volatility (ATR percentile or Parkinson) must lie within the band chosen in the train fold. Percentiles are computed on rolling past windows only. Shock state: if ATR(5)/ATR(100) exceeds a train-fold-calibrated z-score threshold, enter NO-TRADE for `shock_cooldown_bars`. (This replaces the unmeasurable "high-kurtosis" rule.)
3. **Compression/expansion classifier.** Separates range regimes from expansion regimes.

Adoption rule is identical to 4.3. Each gate configuration tried is a trial.

### 4.4b Important separation: indicators in Stage 3 are *conditioning*, not rescue

Stage 1 already proved a positive raw edge. A gate is adopted only if it improves a *consistent* share of OOS folds. This is how P8 and Stage 3 coexist.

### 4.5 Stage 4: Robustness and Plateau

All of the following run on Lab data using the pooled OOS results and the full-Lab parameter surface.

1. **Plateau stability.**
   * Build the parameter grid (default: each continuous parameter +/- 30%, thresholds +/- 25%, at least 5 points per axis; cap dimensions at 4, else use random/Sobol sampling with >= 200 points).
   * Metric: net expectancy in R (not PF or raw P&L, which break on small samples).
   * **Neighbour-positive fraction** `NPF = share of neighbours with E_R > 0 >= 0.80`.
   * **Median ratio** `median(E_R of neighbours) / E_R(selected) >= 0.70`, where the selected point is the **centre of the best smoothed plateau**, not the arg-max.
   * Isolated spikes with negative neighbours are rejected as curve-fit.
2. **Cost stress.** `E_R > 0` at 1.5x costs (hard gate) and at 2.0x costs (reported).
3. **Execution delay.** Entry delayed by +1 bar: `E_R` must stay > 0.
4. **Random-entry permutation test.** Compare to >= 1000 random-entry strategies matched on trade frequency, holding time, session and direction mix. Require permutation `p <= 0.05`.
5. **Monte Carlo trade resampling** (block bootstrap, >= 5000 paths). Hard gate: 5th percentile of terminal R > 0. Reported only: 95th percentile max drawdown, longest losing streak.
6. **Family-wise control.** Compute Deflated Sharpe Ratio with the family and global trial counts (6.3). Gate: `DSR >= dsr_min` (default 0.90).
7. **Freeze.** On success, write the frozen parameter vector, gate configuration and its hash. Nothing may change after this point.

### 4.6 Stage 5: Sealed Vault Single-Shot

**Pre-checks (no vault data is read):**
1. Frozen hash matches ledger and current code commit.
2. Strategy is not exposed or lineage-blocked on the epoch (3.2).
3. Epoch test budget not exhausted.
4. **Power check.** Expected vault trades `N_exp = (Lab trades/year) x (epoch length in years) >= N_min`. Where
   `N_min = ((z_alpha + z_beta) x sigma_R / delta)^2`, default `alpha=0.10 (one-sided), power=0.80, delta=0.25R, sigma_R=1.0` giving `N_min ~ 70`.
   If `N_exp < N_min`, the status is `UNDERPOWERED` **without unlocking the vault**. The strategy waits for a larger or later epoch, or a declared pooled basket.

**Evaluation (single pass, frozen parameters):**

| # | Hurdle | Default |
|---|---|---|
| V1 | Net profit in R | > 0 |
| V2 | Profit Factor | >= 1.10 |
| V3 | One-sided lower 90% bootstrap bound of expectancy | > 0 |
| V4 | Retention: vault `E_R` / Lab-OOS `E_R` | >= 0.50 |
| V5 | Max drawdown | <= min(15% at validation unit risk, 1.25 x Lab Monte Carlo 95th-pct DD) |
| V6 | Vault trades | >= `N_min` |

### 4.7 Stage 6: Execution Parity (post-qualification, pre-allocation)

The validated object is the Python model; the deployed object is an MT5 EA.

* Replay the same period in the headless MT5 Strategy Tester using the same data and costs.
* Pass: trade count within +/- 5%, >= 95% of trades matched on entry bar and direction, net R difference <= 10%.
* Failure marks the strategy `QUALIFIED_PARITY_FAIL`, not deployable until the EA or model is fixed (the edge verdict itself is unchanged).

---

## 5. ADAPTIVE CROSS-VALIDATION

### 5.1 Topology selection by independent-trade budget

Timeframe is a prior; **expected trades per year from the Stage 1 baseline decides**. The rule targets >= 30 trades per OOS window.

| Expected trades/year | Topology | Why |
|---|---|---|
| >= 120 | **T1** Rolling WFO | 3-month test windows carry >= 30 trades |
| 60 to 120 | **T2** Anchored expanding WFO | 6-month test windows carry >= 30 trades |
| < 60 | **T3** CPCV with cross-sectional pooling | Single-asset folds cannot carry enough trades |

### 5.2 T1: Rolling WFO

* 9-month train, 3-month test, step 3 months over 2022-2025 gives **13 folds**, minus any dropped by purge/embargo (floor: 8).
* **Purge** = max feature lookback + max holding period; **embargo** = max holding period, applied between train and test, and after each test slice.

### 5.3 T2: Anchored expanding WFO

Training start fixed at 2022-01-01, 12-month minimum first train, **6-month contiguous test windows** (so all 36 months after the first train are out of sample):

| Fold | Train | Test |
|---|---|---|
| 1 | 2022.01 to 2022.12 | 2023 H1 |
| 2 | 2022.01 to 2023.06 | 2023 H2 |
| 3 | 2022.01 to 2023.12 | 2024 H1 |
| 4 | 2022.01 to 2024.06 | 2024 H2 |
| 5 | 2022.01 to 2024.12 | 2025 H1 |
| 6 | 2022.01 to 2025.06 | 2025 H2 |

### 5.4 T3: CPCV with cross-sectional pooling

* Combinatorial Purged CV: `N=10` groups, `k=2` test groups gives 45 splits and 9 backtest paths, with purge and embargo.
* Report **PBO** (probability of backtest overfitting) from the CPCV rank distribution. Gate: `PBO <= 0.30`.
* **Pooling.** Pool trades across the declared basket. Index baskets are highly correlated, so statistics use **effective N** and **date-clustered errors** (6.2); the gate is on those, not on raw pooled trade counts.
* **Extended history** (for example 2005-2025) is allowed only if the data snapshot covers all basket members with a consistent feed; otherwise use 2022-2025 and rely on pooling. Extended history never overlaps a vault epoch.

### 5.5 Shared hurdles (all topologies; thresholds in YAML)

Computed on the **pooled out-of-sample** trades:

| Metric | Definition | Default hurdle |
|---|---|---|
| OOS expectancy CI | Stationary block-bootstrap lower 90% bound of mean R | > 0 |
| OOS PF | Gross win R / gross loss R | >= 1.15 |
| WFE | `pooled OOS E_R / pooled IS E_R` (pooled, not mean of fold ratios; undefined if IS `E_R <= 0`; for parameter-free strategies replaced by "OOS `E_R` CI > 0") | >= 0.50 |
| Fold consistency | Share of folds/paths with `E_R > 0` | >= 75% (T1), >= 70% (T2/T3) |
| OOS trades (effective) | `N_eff`, see 6.2 | T1 >= 150, T2 >= 60, T3 >= 100 |
| Annualised net Sharpe | Daily-return based, net of costs | >= 0.7 (T3 only, with `t >= 2.0`) |
| PBO | T3 only | <= 0.30 |

---

### 5.6 Comprehensive Adaptation Matrix: Handling Any Strategy Nature and Timeframe

The **core statistical hurdles and validation logic never change**. What adapts deterministically is the cost model, calendar, session mechanics, trade definition, and which sensitivity tests are physically meaningful.

#### 5.6.1 By Asset Class

| Asset Class | Cost Model & Friction Requirements | Calendar, Sessions & Timezone Rules | Critical Pitfalls & Enforcement |
|---|---|---|---|
| **FX Majors & Minors** | Variable spread, commission ($0.04% / $5-7 per lot round turn), overnight swap (including 3x Wednesday rollover). | 24/5 trading week. Sessions locked in IANA timezones (`America/New_York`, `Europe/London`, `Asia/Tokyo`). Daily rollover blackout (17:00 NY). | Spread widening at NY close/rollover and tier-1 macro news; broker server time DST shifts. |
| **Metals / Gold (CFD)** | Wider, dynamically expanding spreads; slippage scales non-linearly with volatility; overnight financing. | 23h daily session with 1-hour maintenance break. London fix and NY open market hours. | Tick spikes, broker contract sizing (100 oz vs 10 oz); gap risk over weekend and market breaks. |
| **Indices (CFD)** | Spread, commission, overnight financing, dividend adjustments. | Cash-open and cash-close gaps; exchange holiday calendars; early closes. | Opening cash gaps make nominal stop-loss unfillable at stated price; must simulate gap slippage; futures roll distortion. |
| **Crypto (Spot & Perp)** | Exchange fee tiers (maker/taker), floating spread, **perpetual funding rates** (applied every 8h), liquidity-adjusted slippage. | 24/7 continuous trading. UTC session boundaries; weekend low-liquidity flag. | Exchange downtime/outages; wick anomalies across exchanges; survivorship bias on altcoin universes; funding rate drift. |
| **Equities & ETFs** | Commission, borrow cost for short legs, variable bid-ask spread. | Strict exchange hours, pre/post-market auctions, market holidays. | Corporate actions (splits, reverse splits, special dividends); delisting survivorship bias; adjusted vs unadjusted price splits. |
| **Commodities & Energy** | Spread, contract roll costs. | Roll calendars; weekly inventory release events (EIA). | Roll gaps in continuous price feeds must be back-adjusted or trade entries embargoed during roll week. |

#### 5.6.2 By Timeframe and Execution Frequency

| Frequency Tier | Typical Trades/Year | Applicable CV Topology | Execution Constraints & Mandates |
|---|---|---|---|
| **Sub-minute / Tick / Micro-Scalp** | > 3,000 | Topology T1 | **Mandatory Tick / 1-Second Data:** Bar-close testing is strictly prohibited for scalping. If only bar data is available, mark `data_fidelity: insufficient` and return `INVALID`. Stage 0 +1 bar latency delay and variable spread stress are gating. |
| **M1 to M15 Intraday** | 200 to 3,000 | Topology T1 | Standard rolling WFO (9m train / 3m test). Warm-up bar buffers and strict IANA session alignment enforced. |
| **M30 to H4 Multi-Hour** | 60 to 300 | Topology T1 or T2 | If expected trades >= 120/yr -> T1. If 60 to 120/yr -> T2 (Anchored Expanding WFO, 6m test). Overnight swap must be accurately modeled. |
| **D1 / W1 Daily & Swing** | 5 to 60 per asset | Topology T3 (CPCV + Pooling) | Single-asset WFO is invalid due to trade depletion. Must use Combinatorial Purged CV across pooled asset baskets to reach effective $N_{	ext{eff}} \ge 100$. Pre-vault power check enforces $N_{	ext{exp}} \ge N_{	ext{min}}$. |
| **Event-Driven / Macro News** | Low / Irregular | Topology T3 / Event-Clustering | Count independent macro events, not bars. Temporal embargo must span the entire event volatility window. |

#### 5.6.3 By Strategy Nature

| Strategy Nature | Unique Failure Mode & Risk | Specialized Protocol Handling & Verification |
|---|---|---|
| **Trend / Momentum** | Lumpy returns; fat right tail (5% of trades generate 80% of profit); prolonged drawdowns in choppy regimes. | Macro trend filter is optional; test volatility expansion gate. Must compute and report the percentage of total R derived from top 5% of trades. Natural drawdown is documented in deployability report without gating. |
| **Mean Reversion** | "Picking up pennies in front of a steamroller"; severe tail risk in runaway trends. High gross PF collapses under realistic spreads. | Never apply with-trend gates. Mandatory 1.5x cost stress test and +1 bar execution delay. Full Maximum Adverse Excursion (MAE) and loss distribution audit required. |
| **Breakout / Opening Range** | False breakouts on session open; severe slippage on trigger bars. | Ex-ante declaration of session and breakout window. Warm-up bar integrity verification. Spread modeled at P90 of session open. |
| **Carry / Swap-Driven** | Negative rate regime shifts; tail events during monetary policy shifts. | Test edge with and without swap credits. Stress against interest rate regime shifts. |
| **Statistical Arbitrage / Pairs** | Asynchronous execution across legs; cointegration breakdown; look-ahead in hedge ratio $eta$. | Validate portfolio/spread P&L net of double transaction costs. Hedge ratio $eta$ must be estimated strictly in-fold (expanding window in train only). |
| **Machine Learning / Predictive Models** | Data snooping, feature look-ahead, scaling leakage, hyperparameter overfitting. | Strict nested validation: all preprocessing, feature selection, scaling, and hyperparameter tuning performed strictly inside train folds. Retraining schedule codified in descriptor. Purge/embargo spans prediction horizon. |
| **Grid / Martingale / DCA / Averaging** | Infinite tail risk; apparent high win rate masking ultimate account wipeout. | Ill-defined R-multiples: risk unit MUST be defined as the declared Maximum Adverse Excursion (MAE) ceiling. Unbounded averaging is auto-rejected (`INVALID`). Stress test with 2x costs and ruin analysis. |
| **High Win-Rate / Small R** | Vulnerable to spread widening and negative slippage. | Cost Coverage Ratio ($E_R / 	ext{Cost}_R$) must exceed 3.0. Fails if net expectancy goes negative at 1.5x costs. |
| **Discretionary / Hybrid** | Subjective, unrepeatable rules. | Cannot be validated by the deterministic daemon. Marked `INVALID` (`NOT_CODIFIABLE`) unless reduced to deterministic mathematical code. |
| **Portfolio / Multi-Edge Ensembles** | Diversification illusion; correlated systemic shocks. | Validate the combined ensemble P&L as a new strategy descriptor. Component weights fixed ex ante. Diversification benefit must be demonstrated out-of-sample. |

---

## 6. STATISTICAL STANDARDS

### 6.1 Never pass on point estimates
Every pass/fail on a sample uses a confidence bound or a permutation p-value, plus an effect-size floor.

### 6.2 Dependence and effective sample size
* Compute t-statistics with Newey-West or date-clustered standard errors.
* For pooled baskets, `N_eff = N / (1 + (k-1) x rho_bar)`, where `k` is the number of instruments and `rho_bar` the mean pairwise correlation of per-day trade returns. Four assets at `rho=0.85` give `N_eff ~ 0.28 x N`.
* Overlapping positions are merged for DD and significance calculations.

### 6.3 Multiple testing
* **Deflated Sharpe Ratio** using `N_trials` (family and global) from the ledger.
* **Vault budget.** Expected false qualifications per epoch is approximately `test_budget x alpha x P(zero-edge candidate reaches the vault)`. This is reported in the epoch summary.

### 6.4 Power honesty
An 11-month epoch cannot confirm a small edge on a low-frequency strategy. The correct outcome is `UNDERPOWERED`/`INCONCLUSIVE`, not a lowered bar.

---

## 7. VERDICTS (deterministic and exhaustive)

### 7.1 Labels

`QUALIFIED`, `RETIRED`, `REJECTED`, `INCONCLUSIVE`, `UNDERPOWERED`, `INVALID`. Each carries one or more machine-readable reason codes.

### 7.2 Decision table

| Condition (evaluated in order) | Label |
|---|---|
| Stage 0 integrity, causality, ledger or vault-breach failure | `INVALID` |
| Any Stage 1 to 4 hurdle fails | `REJECTED` (reason = first failing hurdle) |
| Pre-vault power check fails | `UNDERPOWERED` (vault not touched) |
| Vault executed, trades < `N_min` | `INCONCLUSIVE` (eligible for next clean epoch, same frozen params) |
| Vault net profit <= 0 or PF < 1.00 | `REJECTED` (`V1`/`V2`) |
| Vault net > 0 and all V1 to V6 pass | `QUALIFIED` |
| Vault net > 0 and at least one of V2 to V5 fails | `RETIRED` (reason codes list failed hurdles) |

### 7.3 Immutability

A verdict is a **record**, not a state. It is tied to (protocol version, code commit, data snapshot, epoch). Re-validation under a new protocol version or a new epoch **adds** a record; it never edits the old one. Live decay of a `QUALIFIED` strategy is handled by the production monitor, not by changing the validation record.

### 7.4 Deployability report (non-gating, attached to every QUALIFIED scorecard)

Return/max-DD (MAR), Monte Carlo drawdown percentiles, longest losing streak (R and days), trades per month, probability of breaching a 3% daily / 5% trailing DD at a candidate risk per trade, correlation to the existing fleet. Not used for pass/fail; consumed by the allocation layer.

---

## 8. AUTOMATION ARCHITECTURE

### 8.1 Components

| Component | Responsibility |
|---|---|
| **Intake service** | Validates descriptors, runs Stage 0, registers hash/family/lineage |
| **Data service** | Content-addressed data snapshots, UTC normalisation, DST tables, per-bar spread, enforces `lab_end` |
| **CV engine** | Generates folds/paths with purge and embargo |
| **Backtest core** | Deterministic Python engine (vectorised), cost model, R-multiple accounting |
| **Stage evaluators** | One pure function per stage: `(inputs, thresholds) -> StageResult` |
| **Trial ledger** | Append-only DB (SQLite/Postgres): trials, stage results, vault accesses, verdicts |
| **Vault guard / runner** | Only component with vault access (8.3) |
| **Orchestrator** | Queue, state machine, retries, scheduling |
| **Reporter** | `scorecard.json`, `scorecard.md`, autopsy, plots, notifications |

### 8.2 Job state machine

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> S0
    S0 --> S1 : pass
    S0 --> INVALID : fail
    S1 --> S2 : pass
    S1 --> REJECTED : fail
    S2 --> S3
    S3 --> S4
    S2 --> REJECTED : fail
    S3 --> REJECTED : fail
    S4 --> FROZEN : pass
    S4 --> REJECTED : fail
    FROZEN --> UNDERPOWERED : power check fails
    FROZEN --> VAULT_STARTED : power ok
    VAULT_STARTED --> QUALIFIED
    VAULT_STARTED --> RETIRED
    VAULT_STARTED --> REJECTED
    VAULT_STARTED --> INCONCLUSIVE
    QUALIFIED --> PARITY_OK
    QUALIFIED --> PARITY_FAIL
```

### 8.3 Vault guard (mechanism for "single shot")

1. **Storage.** Vault files reside in a dedicated path with access restricted via OS permissions or HMAC-signed tokens.
2. **Loader.** The general data loader asserts `max_ts <= lab_end`. Only the vault runner, started with a signed grant token for `(strategy_id, frozen_hash, epoch_id)`, can read vault data.
3. **Ledger write first.** Before reading data, the runner commits a `VAULT_STARTED` row. After evaluation, the result row and the final verdict are committed in one transaction.
4. **Crash recovery.** `VAULT_STARTED` without a result means the run crashed. Replay is allowed **only** with identical hash, commit, data snapshot and seed, and the new result must be deterministic. Anything else gives `INVALID`.
5. **Access ledger.** Every read of vault files (path, user, process, timestamp) is logged. A read from any other process is a breach (3.3).
6. **Epoch accounting.** Increment the epoch's used-budget counter in the same transaction as `VAULT_STARTED`.

### 8.4 Determinism and provenance

Pin dependencies, set all random seeds from the job id, store the git commit, data snapshot hash, thresholds-file hash and protocol version in every scorecard.

### 8.5 Outputs per job

* `scorecard.json` (machine) and `scorecard.md` (human): verdict, reason codes, every stage metric with CI, trial counts, hashes.
* `autopsy.md` for `REJECTED`, `RETIRED` and `INVALID`: exact stage, metric, threshold, observed value.
* Plots: OOS equity per fold, parameter surface heatmap, Monte Carlo fan.
* Notifications (email/Telegram) on terminal verdicts, `INVALID`, vault breaches and daemon health failures.

---

## 9. PIPELINE SELF-VALIDATION (canaries)

Canaries run on synthetic or block-shuffled Lab data and a synthetic pseudo-vault, never the real vault.

| Canary | Expectation | Cadence |
|---|---|---|
| **Null (no edge):** >= 200 random-entry strategies matched to realistic frequency and costs | Pass rate through Stage 4 <= 2%; pseudo-vault qualification <= 5% | Every protocol or code release |
| **Power (injected edge):** known +0.25R/trade on synthetic data | Qualification rate >= 80% | Every release |
| **Leak canary:** strategy peeking one bar ahead | Caught at Stage 0 (100%) | Every release |
| **Regression set:** a frozen list of historical strategies with known verdicts | Verdicts unchanged unless the protocol version changed | Every release |

---

## 10. VALIDATION VS PRODUCTION RISK OVERLAYS

| Dimension | Validation (this protocol) | Production fleet staging |
|---|---|---|
| Objective | Certify statistical edge (`E_R > 0`, significant) | Maximise payout probability and avoid firm breach |
| Position sizing | 1R fixed, no compounding | Volatility targeting (Moreira-Muir), per-cluster risk |
| Drawdown rules | Natural curve, reported not gated (7.4) | Daily/trailing kill-switches per firm rule set |
| Prop rules | None | Applied per cluster |
| Execution | Pure Python core | Headless MT5 tester and live bridge |
| Reconciliation | **Stage 6 parity required before allocation** | Live-vs-model slippage monitoring |
| Asset universe | Declared instrument plus sister assets | Multi-asset clusters (`r < 0.30`) |

---

## 11. COMMANDS

```powershell
# Stage 0 to 4, then FREEZE
python -m quant_core.validation.run_funnel --descriptor "strategies/candidate/CAND_STRAT_139.json"

# Vault single-shot (guarded; refuses if not FROZEN, exposed, over budget or underpowered)
python -m quant_core.validation.vault_runner --strategy "CAND_STRAT_139" --epoch E1

# Stage 6 parity
python -m quant_core.validation.mt5_parity --strategy "CAND_STRAT_139"

# Drain the candidate queue (serial vault, parallel Stages 0-4)
python -m daemon.master_daemon --drain-queue

# Pipeline self-test
python -m quant_core.validation.canaries --suite all
```

---

## APPENDIX A: `protocol_thresholds.yaml`

```yaml
protocol_version: "5.0"
data:
  lab: {start: "2022-01-01", end: "2025-12-31"}
  vault_epochs:
    - {id: E1, start: "2026-01-01", end: "2026-10-31", test_budget: 20, status: sealed}
    - {id: E2, start: "2026-11-01", end: null, test_budget: 20, status: accruing}
stage0:
  truncation_points: 20
  shift_improvement_tol: 0.25
  min_session_completeness: 0.99
stage1:
  min_trades: 100
  ci_level: 0.90
  cost_coverage_ratio_min: 1.5
  cost_stress_mult: 1.5
stage23:
  fold_win_share_min: 0.60
  trade_retention_min: 0.40
  warmup_minutes_min: 30
  warmup_bars_min: 6
  max_variants_per_family: 3
stage4:
  neighbour_range_pct: 0.30
  npf_min: 0.80
  median_ratio_min: 0.70
  permutation_runs: 1000
  permutation_p_max: 0.05
  mc_paths: 5000
  dsr_min: 0.90
cv:
  t1_min_trades_per_year: 120
  t2_min_trades_per_year: 60
  oos_pf_min: 1.15
  wfe_min: 0.50
  fold_consistency: {t1: 0.75, t2: 0.70, t3: 0.70}
  oos_trades_eff_min: {t1: 150, t2: 60, t3: 100}
  t3: {groups: 10, test_groups: 2, pbo_max: 0.30, sharpe_min: 0.7, t_min: 2.0}
vault:
  alpha: 0.10
  power: 0.80
  delta_R: 0.25
  n_min: 70
  pf_min: 1.10
  retention_min: 0.50
  max_dd_abs_pct: 15.0
  max_dd_vs_mc95: 1.25
parity:
  trade_count_tol: 0.05
  match_rate_min: 0.95
  net_R_tol: 0.10
```

## APPENDIX B: KNOWN LIMITATIONS

* **CFD data fidelity.** Broker historical feeds have modelled spreads, no real order-book depth and index dividend/roll quirks. Costs are the largest source of backtest-to-live error.
* **Regime coverage.** 2022-2025 contains one rate-hiking cycle; some regimes (zero-rate, crisis liquidity) are absent for intraday strategies.
* **Vault size.** One epoch of ~10 months supports only strong or high-frequency edges; this is intentional and surfaced as `UNDERPOWERED`.
* **Multiple-testing is mitigated, not eliminated.** The vault budget and DSR reduce, but do not remove, false qualifications. Qualified strategies should still pass incubation in the production monitor before receiving full allocation.
