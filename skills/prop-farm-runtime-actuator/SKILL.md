---
name: prop-farm-runtime-actuator
description: Live operations for the Prop Farm hub and MT5 terminals: canonical execution path, broker adaptation, order dispatch with idempotency, reconciliation, forward tracking, security basics, staged deployment with statistical graduation, monitoring and decay alarms. Use when building, reviewing or operating the live system.
---

# Prop Farm Runtime and Operations

## Canonical path
One production execution path (hub plus slave terminals, or native portfolio EAs, not both with different logic). Thresholds, sessions and risk rules are defined once in shared configuration; duplicates are defects.

## Broker adaptation
Never hardcode symbol names or contract values: query specs from each terminal at start and when they change (min lot, step, tick value and size, contract size, spread, trade mode, filling mode). Record that the data-feed broker and the execution brokers may differ (server time, spreads, symbol specs, commissions) and measure live fills against the model per account.

## Dispatch and reconciliation
1. Every order has a unique idempotency key (account, edge, bar time, direction) and request ID; the slave replies with an acknowledgment; the hub retries with the same key; a duplicate key never opens a second position.
2. Positions are reconciled from broker state on every heartbeat and at restart; unknown or unattributed positions raise an alert.
3. Closing records capture exit price, profit, commission and swap; a trade is never closed with a missing exit price or a zero default PnL.
4. Flatten and kill-switch commands are confirmed by the slave and retried; failures alert the operator.

## Security (non-optional)
1. Bind inter-process sockets and APIs to localhost unless a remote slave is explicitly needed; use authentication or encryption for any non-local link.
2. Control endpoints (halt, close-all, cluster edit, manual signal) require authentication and fail CLOSED when no secret is configured: refuse to start or return 503, with an explicit opt-in for development mode.
3. Restrict cross-origin access to the known frontend; protect WebSockets the same way; protect any tunnel with an access policy.
4. Secrets only in environment files outside version control; never print them in logs or reports.
5. Verify the effective runtime binding with a read-only socket listing after each restart; a changed default is not proof.

## Forward tracking
Virtual trades use the same signals, tick-level or bar-level stop/target logic stated explicitly, spread, slippage and swap models, and per-symbol contract specs; time exits are supported. Persist open and closed virtual trades; keep test rows out of production data. Classify every record: real broker, virtual forward, manual, test.

## Staged deployment with statistical graduation
1. Demo/virtual forward: at least `demo_min_weeks` AND `demo_min_trades_per_edge_for_graduation` trades per edge (edges that cannot reach it in time stay in forward testing, or are labeled low-frequency with capped weight). Compare live slippage and fills to the model (tolerance in constants).
2. Micro-risk stages 25%, 50%, 100% of target risk; advance only when the previous stage meets pre-set criteria (fills within tolerance, no rule violations, forward expectancy not significantly below the validated expectancy).
3. Any code or parameter change resets that edge to forward testing.

## Monitoring and decay
Rolling per-edge expectancy vs validated expectancy with a CUSUM-style alarm; slippage drift; data freshness per timeframe; rule re-verification dates; fleet-level exposure by family and by firm. Alarms reduce size automatically and notify.

## Operations hygiene
Tests use isolated data directories; production DB and logs are never touched by test runs; backups before changes; restart procedures documented; the machine and user context recorded.
