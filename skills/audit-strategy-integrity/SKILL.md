---
name: audit-strategy-integrity
description: Behavioral audit of every trading edge (live Python and tester EA): lookahead, determinism, liveness, fail-closed behavior on missing data, time-basis sensitivity, parity with the validated implementation, exits and costs, parameter count and signal sanity. Use for each edge before and after promotion, after any code change, and whenever an edge's live behavior may differ from its validated behavior.
---

# Strategy Integrity Audit

## 1. Per-edge static review (read the code and the validated EA)
Checklist per edge: closed-bar decision only; time basis of each time rule; direction handling (long and short symmetric unless justified); stop on the correct side and wider than spread; TP semantics (0 means none; consumers agree); exits (time exit implemented live?); calendar rules on trading days; indicator seeding matches the validated implementation; free-parameter count; confluence score computed not constant; behavior on missing data; one signal per bar; no dependence on wall clock; symbol/tick-size rounding.
Compare three versions when available: live Python, validated tester EA, catalog/dossier. Quote lines. Where the EA source is unavailable write `EA SOURCE NOT AVAILABLE` and mark parity `UNVERIFIABLE`; do not "fix" Python to match a document.

## 2. Behavioral probes (`scripts/edge_probe.py`)
Write a small adapter per repo (contract in the script header and `references/adapter_example.py`) that builds the live edge's context from recorded bars and returns its signal. Then:
`python scripts/edge_probe.py --path <adapter dir> --adapter <module> --bars primary.csv --htf-csv H4=h4.csv D1=d1.csv --probes lookahead determinism liveness failclosed timeshift --samples 300`
- lookahead: perturbs all FUTURE bars; the decision at index i must not change. FAIL = the edge reads the future (or the forming bar) in this path.
- determinism: same input, same output.
- liveness: counts signals over the history; zero signals = `NEVER FIRES IN TEST` (find why: unavailable timeframe, impossible conditions, warm-up deeper than the buffer).
- failclosed: with each higher-timeframe series empty or truncated, the edge must return no signal; any signal = fail-open.
- timeshift: shifts time by +-1h; many changed signals show hour-dependent logic, so time basis must be explicit and validated.
Run on at least two years of data including a daylight-saving year and a high-volatility period. Exit code 1 means a probe failed.

## 3. Parity with the validated implementation
1. Obtain the validated trade list (tester) for the same period and bars.
2. Replay the live edge over the same bars (adapter) and match trades by entry time and direction within tolerance (state it); compare stop distance and exit reason.
3. Report: entry match rate, extra live signals, missing live signals, stop-distance difference, exit-type differences. Below 90% entry match = `PARITY_UNVERIFIED`; the edge is excluded from "qualified" clusters.
4. Do not use equity-curve correlation as the parity metric.

## 4. Exits, costs and friction
- Exit logic in live code equals validated exit logic (TP/SL/time exit/trailing). A validated runner exit replaced by a fixed 2R target is a different strategy.
- Spread/commission/swap used in validation vs the execution broker; slippage model vs measured.
- Overnight/weekend holds vs firm rules and the weekend flatten logic (flatten truncating a validated multi-day edge changes its results).

## 5. Signal sanity at run time
SL on correct side; distance >= broker stop level and > spread; TP consistent; volume feasible; correlated simultaneous signals; signals during lock or cutoff are rejected with a reason; signals for symbols not in market watch skipped; duplicate bar signals suppressed.

## 6. Statistical standing (summary, details in `audit-performance-evidence`)
Trades N, CI of expectancy, t-stat, concentration, K and holdout use, LOW_N label. An edge with fewer than 30 validation trades or an interval containing zero must not receive more than a capped risk weight.

## 7. Family view
Group edges by symbol and session; compute entry overlap and same-direction concurrency; the family risk budget must hold even when every edge in the family signals at once.

## Outputs
Per-edge table: lookahead, determinism, liveness (signals per month), fail-closed, time-shift sensitivity, parity match rate, exit equality, N and CI, status (`OK`, `PARITY_UNVERIFIED`, `TIME_BASIS_UNVERIFIED`, `FAIL_OPEN`, `NEVER_FIRES`, `LOW_N`), findings, adapter files and probe outputs.
