---
name: audit-static-code-scan
description: Static analysis of Python (and text/config/MQL5/TS files) for trading-system bugs: silent exception swallowing, fail-open guards, hour/minute comparison bugs, hardcoded time bases, wall-clock use, naive timestamps, binds and CORS, secrets, SQL string building, blocking calls in async code, TP=0 handling, hardcoded user paths. Use at the start of every audit and after every fix.
---

# Static Code Scan

## Run
`python scripts/scan_code.py --root "$PROP_FARM_ROOT" --out evidence/findings_static.csv`
(Use `--exclude` for generated folders. Add `--include-ext .mq5 .mqh` to scan EA sources.) The scanner is read-only and masks secrets.

## Triage procedure (mandatory)
1. Sort by severity then rule. For each lead open the cited lines and the surrounding function.
2. Decide: CONFIRMED (explain the failure scenario and its payout impact), REFUTED (explain why it is safe), or UNVERIFIABLE.
3. Group related leads into one finding (for example five silent excepts in the router path).
4. R005 (hardcoded hour/day comparisons) is an inventory: build the time-basis table from it with columns file, line, rule, basis (UTC/broker/exchange-local), DST-aware, validated basis.
5. R020 (random in execution) is a policy lead: check whether it randomizes size or timing across accounts and compare with the firm's multi-account policy; never recommend disguising prohibited activity.

## What the scanner cannot see (review manually)
Use `references/rule_catalog.md`: shared mutable state in async code, ordering of state updates (peak update before breach check), float rounding of lots and prices, units mismatch (points vs price vs ticks), off-by-one in bar indexing (open vs close time), implicit defaults from `.get(key, default)` for risk keys, retries without idempotency, exception handlers that log and continue after partial state change, comparison of timezone-aware and naive datetimes, DB operations without transactions across multiple tables.

## Focus areas (read these files fully, not just the hits)
Risk engine, router/dispatcher, slave EA entry gates, trade tracker/reconciliation, feature store/resampler, session/time helpers, the Friday/weekend guard, auth middleware, config loader, edge registry. Any file that touches limits, sizing, order sending or time deserves a line-by-line read.

## Outputs
`findings_static.csv` (raw leads), triage table (lead -> verdict), findings added to the audit `findings.csv`, time-basis table.
