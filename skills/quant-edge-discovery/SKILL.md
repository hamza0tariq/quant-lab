---
name: quant-edge-discovery
description: Governs hypothesis creation, holdout governance and the raw time/price baseline for new trading edges on CFD data. Use before any code is written for a new idea, when deciding which data may be touched, and when judging whether a raw phenomenon is real after costs.
---

# Edge Discovery and Raw Baseline

## 1. Data governance
- Lab: 2022-01-01 to 2025-12-31 (training and walk-forward only).
- Vault: 2026 data. Many candidates were pass/fail tested on it, so it is CONSUMED: it no longer measures out-of-sample skill for the survivors (selection effect). Do not use it to choose, tune or rank anything.
- Forward: data after a candidate's pre-registration timestamp is the only clean holdout. Demo and virtual tracking count; backfilled data does not.
- Rule: each holdout read is logged (candidate, date, result); every candidate tested on a shared holdout is counted in K. A "single-shot" test per candidate still selects when many candidates are tested.
- If any parameter, filter or exit changes after a holdout read, the candidate is a new candidate with a new registry entry; its old holdout result is void.

## 2. Hypothesis template (answer before coding)
1. Mispricing and mechanism: why does the distortion exist and persist?
2. Counterparty: who loses and why must they trade?
3. Duration: over what window does it decay?
4. Testable on CFD data? Only OHLC, tick volume, spread and calendar are available. Order-book (L2/L3) and single-stock fundamental anomalies are out of scope unless the data exists.
5. Expected sign, rough size and cost sensitivity before testing.
6. Source and prior: peer-reviewed with replication, practitioner claim, or own observation. Literature numbers are claims to replicate, not facts; expect decay after publication.
Register the hypothesis in the trial registry before running a single test.

## 3. Raw baseline (time and price only)
Allowed: OHLC, tick volume, spread, time of day in exchange-local time, calendar dates, fixed hard time exits, fixed-percentage or fixed-point stops. Not allowed: moving averages, oscillators, volatility scaling, regime filters. Indicators such as ATR for stops are introduced at validation, not to rescue a baseline.
Costs included from the start: median spread plus a stress spread, commission, swap for overnight holds (index and FX CFDs charge financing that can erase overnight premia).

Gates (all required; constants in `_shared/quant_constants.yaml`):
1. Trades N >= 100 (>= 40 on D1), counted as trades not deals.
2. Net expectancy after costs > 0 with the bootstrap 90% interval lower bound > 0 (screen). A positive point estimate with an interval containing zero is not a pass.
3. Placebo tests: shift entry times by random offsets, or flip direction, or use random days with the same frequency; the real edge must beat the placebo distribution (p < 0.05 before correction).
4. Stability: positive in at least two thirds of calendar years in the Lab; no single year or trade cluster supplying most of the profit (report top-3 trade share).
5. Multiple testing: record K; apply Holm or Benjamini-Hochberg across the hypothesis family, or the deflated Sharpe at promotion.

## 4. Anti-salvage
If the raw baseline fails, reject. Do not add indicators, filters or exits to make a failing idea pass. A genuine refinement is a new hypothesis with its own mechanism and registry entry.

## 5. Outputs
Hypothesis card, registry entries, baseline report with N, expectancy, CI, placebo result, yearly table, top-3 share, cost sensitivity, and the status `REJECT` or `PROCEED TO VALIDATION`.
