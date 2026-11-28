---
name: audit-execution-and-security
description: Audits order dispatch, MT5 execution behavior, reconciliation, retcode handling, idempotency, restarts and failures, plus the control plane (REST, WebSocket, ZeroMQ, Telegram, tunnels): authentication fail-open, binds, CORS, secrets. Use when verifying that orders are never lost, duplicated or mis-sized and that nobody unauthorized can control trading.
---

# Execution Resilience and Security Audit

## Security scan
`python scripts/security_scan.py --root "$PROP_FARM_ROOT" --out evidence/security_findings.csv [--netstat evidence/netstat.txt --ports 5556 5557 8000 5173]`
- Routes and websockets with no visible auth dependency; sensitive-named routes (halt, close-all, cluster edit, toggle, manual signal, settings) rate higher.
- Auth helpers that allow access when the secret is unset (fail-open). The correct behavior is refuse to start or return 503 unless an explicit insecure-development flag is set.
- Binds to all interfaces, CORS wildcards, tunnel configs, empty tokens, `.env` not ignored by git.
- Runtime binding proof: capture `netstat -ano` while the system is RUNNING (read-only), save it, and pass it with `--netstat`. A capture taken while the system is down proves nothing; the scanner says so. A changed default is not proof if an environment file overrides it.
- Dynamic check with the test client and temporary environment: token unset, wrong token, token in URL, foreign origin, unauthenticated websocket, oversized/malformed body, replayed control command. Record status codes.
- Secrets: masked scan; check logs and reports for accidental printing; Telegram commands accepted only from the configured chat ID; unauthorized sender gets no effect.

## Execution scenarios (see `references/execution_scenarios.md` and `references/mt5_retcodes.md`)
Build a fake slave/broker that returns scripted retcodes and delays, and drive the hub with it on temporary data:
1. Happy path: dispatch, fill, result frame, DB row, log, notification.
2. Each retcode class: requote, reject, invalid stops/volume/price, market closed, no money, trade disabled, too many requests, filling unsupported, hedging prohibited, connection lost. Expected: no retry storm, a logged reason, consistent state, the signal not lost without a record.
3. Timeout with no reply, then a late reply after the retry: exactly one position results (idempotency).
4. Duplicate dispatch of the same key; two signals within the jitter window; opposite signals on one symbol.
5. Partial fill: actual volume reconciled; SL/TP set for the filled volume.
6. Hub restart between dispatch and result; slave restart mid-trade: positions reconciled from broker state; orphans alerted; no duplicate orders after restart.
7. Flatten and kill-switch: command confirmed, retried on failure, alert on failure, fire-once; account lock persisted.
8. Request ID construction (account, edge, bar time, direction + monotonic counter); collisions impossible.
9. Order parameters: SL/TP normalized to tick size and digits; stop level and freeze level respected; volume step/min/max; deviation; filling mode fallback; comment length; magic mapping.
10. Closed-trade capture: exit price, profit, commission, swap always recorded; a CLOSED row with NULL exit or 0.0 PnL is a defect (query the DB copy).
11. Position reconciliation: broker vs DB after crash, manual trades, partial closes, external closes (SL/TP hit while hub down).
12. Backpressure and flooding: queue limits, dropped messages counted, heartbeat starvation.

## Slave EA review (MQL5)
Read the entry gates and result path: lock check, trade-mode check, autotrading permissions, quote availability, filling-mode resolution, volume normalization, stops vs minimum distance, retcode handling, retries, reply framing, behavior on `OnInit` failure/reconnect, handling of unknown commands. Never recompile or replace `.ex5`; deliver patched `.mq5` as proposals.

## Outputs
security_findings.csv with triage, dynamic auth test table, execution scenario results (expected vs actual), reconciliation test results, DB integrity queries, findings.
