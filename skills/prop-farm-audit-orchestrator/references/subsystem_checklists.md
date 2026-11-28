# Bug-hunting checklists by subsystem (use with the scenario catalog)

## Feed and ingestion
- Bars published only when closed? duplicate/out-of-order/replayed bars on reconnect? gaps after weekend/holiday? tick volume zero?
- Offsets: broker offset read live; what if it is 0 or missing? symbol alias mapping collisions (two broker symbols to one canonical)?
- Backpressure: queue high-water marks, dropped messages counted? heartbeat staleness threshold vs timeframe length?

## Feature store and indicators
- Buffer depth vs longest lookback; warm-up behavior on cold start and after a gap; EMA/ATR seeding identical to the validated implementation?
- Higher timeframes built or fetched? when refreshed? stale detection? what is returned when not ready (None vs partial)?
- Thread/async races on shared buffers; mutation of arrays being iterated; float equality.

## Edges
- Closed-bar only; no future data; deterministic; one signal per bar; fail-closed on missing data; time basis explicit; TP/SL sanity (SL on the correct side, SL wider than spread, TP=0 meaning); parameters count; confluence score computed not constant.
- Direction handling for shorts; symbol-specific tick size rounding; stops inside broker stop level/freeze level.

## Risk engine
- Floating vs closed equity; day baseline persistence across restarts; day boundary in the firm's time zone; trailing high-water mark update order (before/after check); breach at equality; negative or zero equity; division by zero in lot size; min-lot behavior; spread/commission included; leverage/margin check; max positions per account and per fleet; same-symbol and correlated-symbol aggregation.
- Locks: set, persisted, released on the right event only; what if the lock write fails? Is the flatten confirmed?
- Precedence of limits (env vs cluster vs default) and the effective value logged at startup.

## Rule engine (per firm profile)
- Every field read by runtime code? consistency measured as the firm defines it? news windows applied to opens, closes and TP hits? min days/profitable days/inactivity? payout lock semantics? post-payout reset modeled?

## Router, dispatch and slaves
- Eligibility filters order; idempotency key; ack; retries; ordering with jitter; what if slave replies after the retry window; what if two signals arrive within the jitter delay; hedging disabled accounts; netting vs hedging account type.
- Order parameters: deviation, filling mode, magic, comment length limit, SL/TP normalization to tick size and digits, volume step rounding, stop level.

## Reconciliation and persistence
- Positions from broker vs DB after restart/crash/partial close/manual trade; orphan positions; closed trade capture (exit price, profit, commission, swap); WAL, transactions, busy timeout, disk full, migration of schema, DB file in a synced/antivirus-scanned folder.

## API, UI, Telegram
- Auth on every mutating route and websocket; CORS; rate limits; input validation (types, ranges, size); error responses leaking paths/secrets; UI state vs backend truth; Telegram authorization by chat ID, command injection, flood.

## Operations and Windows/MT5 specifics
- Process supervision and restart order (feed, hub, slaves); portable terminal profiles; autotrading toggles; terminal updates/restarts; time sync (NTP); sleep/hibernate; scheduled reboots; asyncio event-loop policy on Windows; ZeroMQ socket linger/HWM; log rotation and disk growth; long path names; file locks; antivirus quarantining EA files; different user profile paths.

## Testing and evidence
- Production isolation; golden tests for protected behavior; tests derive expected values from rules not outputs; coverage of boundaries; reproducibility (seeds); evidence files kept.
