# MT5 trade server return codes (verify against the MQL5 reference when needed)

| Code | Name | Expected system behavior |
| :--- | :--- | :--- |
| 10004 | REQUOTE | bounded retry with fresh price within deviation, else abort with log |
| 10006 | REJECT | log reason; no blind retry |
| 10007 | CANCEL | treat as not placed; reconcile |
| 10008 | PLACED | pending order placed (not used for market) |
| 10009 | DONE | filled; record ticket, price, volume |
| 10010 | DONE_PARTIAL | reconcile partial volume; set SL/TP for filled part |
| 10011 | ERROR | log; reconcile before any retry |
| 10012 | TIMEOUT | reconcile from broker state before retry (idempotency) |
| 10013 | INVALID | request malformed: bug lead |
| 10014 | INVALID_VOLUME | resize within step/min/max or skip with log |
| 10015 | INVALID_PRICE | refresh quote; bounded retry |
| 10016 | INVALID_STOPS | respect stop level/freeze level; do not widen risk silently |
| 10017 | TRADE_DISABLED | symbol/account trading disabled: skip, alert |
| 10018 | MARKET_CLOSED | skip; no retry loop; flatten logic must know about it |
| 10019 | NO_MONEY | margin problem: lock sizing, alert |
| 10020 | PRICE_CHANGED | bounded retry |
| 10021 | PRICE_OFF | no quotes: skip |
| 10024 | TOO_MANY_REQUESTS | backoff |
| 10027 | CLIENT_DISABLES_AT | autotrading off in terminal: alert |
| 10028 | LOCKED | request locked for processing: wait/reconcile |
| 10029 | FROZEN | order/position frozen near market: do not hammer |
| 10030 | INVALID_FILL | fallback to supported filling mode |
| 10031 | CONNECTION | disconnect: reconcile at reconnect |
| 10034 | LIMIT_VOLUME | volume limit reached |
| 10036 | POSITION_CLOSED | position already closed: reconcile |
| 10040 | LIMIT_POSITIONS | open-position limit reached |
| 10044 | CLOSE_ONLY | only closing allowed: skip opens |
| 10045 | FIFO_CLOSE | close in FIFO order (US rule accounts) |
| 10046 | HEDGE_PROHIBITED | account is netting/no-hedge: anti-hedge logic and symbol exposure rules |
