---
name: prop-firm-rulebook-compliance
description: Models each CFD prop firm product as a verified machine-readable profile (limits, drawdown type, consistency, news, payout mechanics, fees, strategy and multi-account policy) and checks strategies, clusters and account fleets against it. Use whenever choosing a firm or product, configuring clusters, estimating payout economics, or designing multi-account operation.
---

# Prop Firm Rulebook and Compliance

## Principle
A strategy has no value in isolation: it is worth the expected payouts it can collect under a specific written rule set. Never assume rules from memory or from third-party review sites. Read the firm's official rules, record the URL and the date in the profile, and re-verify at least monthly and before any funded deployment. Rules change.

## Profile schema (one file per product, `config/firm_profiles/<firm>_<product>.yaml`)
```
firm, product, account_size, currency, source_url, last_verified (date), verified_by
type: evaluation_1step | evaluation_2step | instant_funding
fees: {evaluation, reset, refundable (Y/N and conditions)}
profit_target_pct (per phase), time_limit_days (or none), min_trading_days, min_profitable_days (+ min profit per day)
daily_loss: {pct, basis: start_balance | start_equity | higher_of_balance_equity | initial_balance,
             includes_floating, includes_commission_swap, reset_tz_and_time}
max_drawdown: {pct, type: static | trailing_equity | trailing_balance | trails_until_lock, lock_level, basis_equity_or_balance, intraday_or_eod}
consistency: {rule_text, definition (largest_day/total_profit or best_day/target), threshold_pct, applies_to: evaluation | payout | both}
news: {window_minutes, blocked_actions (open/close/tp_hit), instruments, applies_to_phases, penalty (void profit / breach)}
holding: {overnight_allowed, weekend_allowed, max_hold_or_min_hold_seconds}
strategy_policy: {eas_allowed, hft_or_latency_rules, martingale_grid_banned, copy_trading_policy_text, multi_account_policy_text,
                  same_strategy_across_own_accounts (allowed | restricted | banned | UNKNOWN)}
leverage_and_limits: {max_leverage_by_asset, max_lots, max_open_trades, stop_loss_required, floating_loss_autoclose_pct}
payout: {first_payout_after_days, cycle_days, min_amount, split_schedule, cap_pct_of_balance_or_profit, requires_consistency,
         post_payout_balance_and_drawdown_reset, one_payout_then_close (Y/N), kyc, inactivity_days}
counterparty_notes: {age, payout_history_evidence (sourced), complaints (sourced)}
```
Unknown fields are `UNKNOWN`, not guessed. A strategy cannot be assigned to a profile with unresolved fields that affect it (for example news rules when the edge trades the open).

## Compliance checks (run per edge x profile)
1. Drawdown headroom: simulate with the profile's exact daily and trailing definitions (see `quant-worst-case-monte-carlo`).
2. Consistency: largest-day share of total profit under the profile's definition; add a day-profit lock if needed.
3. Minimum days and frequency: trades/month and active days vs `min_trading_days` and `min_profitable_days`.
4. News: edge entries and exits, including TP/SL hits, against the blackout calendar and window.
5. Holding: weekend and overnight exposure vs permission; weekly flatten timing in New York time.
6. Instruments, leverage, lot caps, stop-loss requirement, floating-loss auto-close vs the sizing and stop placement.
7. Strategy policy: EA type, hold-time minimums, martingale/grid bans.

## Multi-account operation
1. Read the firm's multi-account and copy-trading text. Do not infer permission. If the policy is `UNKNOWN`, ask the owner and do not run identical trades across that firm's accounts until resolved.
2. Never add jitter, lot dithering or timing changes whose purpose is to disguise prohibited copying or duplicate activity. Where identical trading across accounts is banned or restricted, run genuinely different strategies per account or do not use multiple accounts at that firm. Where it is allowed, do not disguise it.
3. Identical signals on N accounts are one risk, not N: they breach together. Budget fees and ruin at fleet level (see `prop-firm-payout-arbitrage`).
4. Execution account broker may differ from the data/feed broker: record spreads, specs and server time of each and measure slippage against the model.

## Verification routine
1. Quote the official rule text in the profile (short excerpt) with URL and date.
2. Diff against the previous version on each re-verification and log changes in the ledger.
3. If a rule cannot be verified from an official source, mark `UNVERIFIED` and block live use of that field.

## Outputs
Profile file(s); compliance matrix per edge/cluster x profile with PASS/FAIL/UNKNOWN and reason; list of unresolved fields; fleet policy statement per firm.
