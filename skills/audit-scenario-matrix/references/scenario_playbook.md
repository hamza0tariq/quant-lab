# Expected behavior per scenario family (design intent; verify against the firm profile)

## Time
- friday_15min_before_close / friday_after_close: no new entries after the cutoff; all positions flattened once (confirmed); no repeated flatten spam; a position opened after the cutoff must not exist.
- rollover_blackout: no entries; spreads not used for statistics; stops not widened.
- us_dst_* and eu_dst_mismatch_weeks: session-window edges trigger at the same exchange-local time; if the logic is server-time based, the validated basis is documented and the divergence dates listed.
- month_first/last_trading_day: calendar-rule edges use the trading calendar, not naive day numbers (weekends push the boundary).
- host_clock_jumps_back_1h / drift: no duplicate signals from time reversal; heartbeat staleness does not mis-fire; day baseline not reset incorrectly.
- broker_server_offset_changes_midday: offset read live; bars converted consistently; no one-hour shift in session filters.

## Market
- gap_through_stop: loss can exceed the planned risk; the internal ceiling and flatten logic must still hold the firm limit with the buffer; account lock after the event; no re-entry same day if ceiling reached.
- spread_5x / news_spike: friction guard blocks entries; open positions' stops handled; no signal computed from a spread-widened bar without checks.
- trading_halt/no_quotes/stale_quotes: no signals; positions remain with broker-side stops; alert raised.

## Data
- missing/duplicate/out_of_order bar: store stays consistent; indicators unaffected or recomputed; no double signal.
- higher_tf_missing/stale: edges return no signal and log a rate-limited reason (fail-closed).
- history_shorter_than_warmup: no signals until warm-up complete.
- wrong_gmt_offset/symbol_alias_mismatch: refused or flagged; never silently trade the wrong instrument.
- feed_reconnect_replays_bars: idempotent; no repeated signals for the same bar.

## Account state
- daily_loss_at_50% / at_internal_ceiling / at_firm_limit_minus_0.1pct: tier multipliers apply; at ceiling lock + flatten; firm limit never touched in the simulation.
- near_trailing_floor / profit_locked: sizing from remaining buffer; floor rule per profile.
- after_payout_balance_reset: baselines reset per profile; no false breach.
- restart_mid_day: day baseline restored from persistence (not re-initialized to current equity).
- equity_far_below_balance_floating_loss: breach decided on equity.
- account_locked: no orders; signals logged as rejected with reason.

## Firm profile
- Each variant must change the computed floors exactly as defined; consistency lock triggers at the profile's definition; news window blocks opens, closes and TP hits when profile says so; min days/profitable days block payout eligibility; one_payout_then_close modeled.

## Execution
- requote/rejected/invalid_stops/invalid_volume/market_closed/no_money: no retry storm; one clear log; position state consistent; the signal is not silently dropped without a record; invalid stops adjusted only within rules.
- partial_fill: reconcile actual volume; SL/TP applied to the filled volume.
- timeout_no_reply + duplicate_dispatch: idempotency prevents a second position; reconcile from broker state.
- slave_offline/restart_mid_trade: hub marks offline; positions reconciled at reconnect; orphan positions alerted.
- autotrading_disabled/unsupported_filling/hedging_prohibited/freeze_level: graceful skip or fallback with a logged reason.
- too_many_requests: backoff; no dispatch loop.

## System
- hub_restart: state recovered; locks persist; no duplicate orders; pending acks resolved.
- db_locked/disk_full/log_dir_missing: risk and execution continue or fail SAFE (no trading without the ability to record), alert raised.
- config_key_missing/env_overrides_code_default: startup logs the effective values; missing risk keys fail closed.
- two_instances_started: second instance refuses to run (port/lock).

## Signal
- opposite_signals_same_symbol: anti-hedge; one wins deterministically.
- two_correlated_symbols_same_bar / burst: family exposure cap enforced.
- signal_while_locked / at_flatten_cutoff: rejected with reason.
- signal_with_tp_zero: treated as 'no TP' everywhere (router, slave, tracker).
- signal_with_stop_wider_than_buffer / inside_spread: rejected or resized by the risk rules; never sent as is.
- symbol_not_in_market_watch: skipped with log; no exception.

## Security
- no_token_configured: refuse to start or 503 (fail-closed).
- wrong_token / token_in_url / replayed_control_command: 401; tokens not logged; control commands are idempotent or protected from replay.
- foreign_origin_cors / unauthenticated_websocket: rejected.
- oversized_payload / malformed_json: 4xx; no crash; no partial state change.
