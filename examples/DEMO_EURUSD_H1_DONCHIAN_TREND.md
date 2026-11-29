---
schema_version: 6.0.0
strategy_id: DEMO_EURUSD_H1_DONCHIAN_TREND
family_id: FAM_DONCHIAN_BREAKOUT
parent_id: null
status: candidate
title: Demo — EURUSD H1 Donchian Channel Breakout
symbol: EURUSD
asset_class: fx_major
timeframe: H1
direction: BOTH
archetype: DONCHIAN_BREAKOUT
engine: donchian_trend
sister_assets: []
is_idiosyncratic: false
economic_premise: >-
  DEMO CANDIDATE (synthetic, ships with the public framework for
  documentation purposes — not a researched edge). Breakouts beyond the
  prior N-bar Donchian channel are hypothesised to capture trend
  initiation driven by stop-loss cascades and momentum-following flow.
source:
  type: book
  ref: 'Classic Donchian channel breakout (Turtle Trading rules, public domain literature)'
  kb_id: null
  verbatim_claim: null
edge_brief:
  mechanism: >-
    When price closes beyond the highest high (or lowest low) of the prior
    20 H1 bars, clustered stop orders and breakout systems trigger
    follow-through flow in the breakout direction.
  driver_class: intraday_momentum
  driver_other_text: null
  source_provenance:
    type: book
    ref: 'Classic Donchian channel breakout (Turtle Trading rules, public domain literature)'
    verbatim_claim: null
    verbatim_claim_present: false
  expected_signature: >-
    Positive drift in the breakout direction over the following 24-72 bars
    in trending regimes; flat-to-negative in ranging regimes.
    Falsification: no directional drift after costs across walk-forward
    folds, or drift fully explained by the friction model.
  fixed_vs_tunable:
    fixed:
    - anchor
    - session
    - direction
    tunable:
    - channel_bars
    - target_rr
  native_instrument: EURUSD
  lab_instrument: EURUSD
  native_timeframe: H1
rules:
  anchor: donchian_channel
  entry_trigger: close beyond prior 20-bar Donchian channel extreme
  entry_execution: market_next_open
  tif_bars: null
  stop:
    mode: atr_mult
    atr_mult: 2.0
    atr_period: 14
  target:
    mode: rr
    rr: 2.0
  max_holding_bars: 120
  flat_time: null
  max_trades_per_day: 2
  max_losses_per_day: 2
parameters:
  channel_bars:
    value: 20
    grid: [10, 20, 40]
    unit: bars
  target_rr:
    value: 2.0
    grid: [1.5, 2.0, 3.0]
    unit: R
filters: {}
sessions:
  window:
    start: '00:00'
    end: '23:00'
    tz: UTC
  rollover_blackout:
    start: '21:45'
    end: '22:30'
    tz: UTC
  warmup_bars: 40
  overnight: true
  overnight_justification: >-
    H1 trend following holds positions across sessions by design; swap is
    modelled in the cost model.
data:
  catalog_id: EURUSD_H1_DEMO
  lab_range:
  - '2020-01-01'
  - '2025-12-31'
  holdout_epoch: E1_2026
cost_model:
  firm_profile: generic_cfd_v1
  spread:
    source: per_bar
    percentile: 75
  commission_pct: 0.006
  swap:
    enabled: true
    triple_wednesday: true
  slippage:
    gap_through_stop: true
    latency_ms: 250
mateo:
  conformant: false
  mode: null
  anchors_physical: null
  post_discovery_window: null
  orb_exception: null
  maker_tif: null
  mfe_target_r: null
  sizing_basis: null
  risk_pct_of_buffer: null
  cluster: null
  payout_sim: null
sprint:
  target_rr: 0.6
  stop: null
  max_holding_bars: null
  flat_time: null
  source: null
  derived: true
  risk_pct_of_buffer: 8.0
  provenance: 'demo: derived from framework geometry defaults'
harvest:
  target_rr: 2.75
  stop: null
  max_holding_bars: null
  flat_time: null
  source: null
  derived: true
  risk_pct_of_buffer: 5.0
  provenance: 'demo: derived from framework geometry defaults'
trial:
  descriptor_hash: sha256:0000000000000000000000000000000000000000000000000000000000000000
  family_k_at_registration: null
  k_uncertainty: lower_bound
  registered_at: '2026-11-29T00:00:00Z'
  registered_by: examples (public framework demo)
  code_commit: null
  data_checksum: null
  seed: 20261027
assumptions:
- 'DEMO ONLY: synthetic candidate shipped with the public framework so the
  validator and pipeline can be exercised end-to-end. Not a researched edge;
  no verdict is claimed or implied.'
- 'data.catalog_id EURUSD_H1_DEMO is a placeholder — register your own
  EURUSD H1 dataset with tools/ingest_catalog.py before running validation.'
legacy:
  prior_status: null
  prior_path: null
  prior_paths: []
  prior_verdict_trusted: false
  conversion: demo
---

## 1. Economic hypothesis

Demo candidate. Breakouts beyond the prior 20-bar Donchian channel on
EURUSD H1 are hypothesised to capture trend initiation from stop cascades
and momentum flow. This file exists so you can run the schema validator
and see a complete, well-formed CandidateSpec v6 document.

## 2. Rules (narrative mirror of frontmatter — frontmatter wins on conflict)

- **entry_trigger:** H1 close beyond the prior 20-bar channel extreme
- **entry_execution:** `market_next_open`
- **stop:** `2.0 x ATR(14)`
- **target:** `2.0R`
- **max_holding_bars:** `120`

## 3. Source (verbatim)

- **Type:** book
- **Ref:** Classic Donchian channel breakout (Turtle Trading rules, public
  domain literature)
- **Verbatim claim:** _No verbatim claim present in source._

## 4. Assumptions & open questions

- Demo only — see frontmatter `assumptions`.

## 5. Links

- Framework quickstart: `README.md`
- Candidate template: `docs/CANDIDATE_STRATEGY_TEMPLATE.md`
