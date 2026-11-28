# Execution scenario checklist (use with audit-scenario-matrix execution x signal x system x account_state)

For each: initial state, injected condition, expected observables, rule protected.
- Fill with price worse than deviation; requote then fill; requote then abort.
- Reject on first send, success on resend of the SAME idempotency key (must not double up).
- Slave processes order but reply lost; hub retries; slave must answer with the existing ticket.
- Hub crashes after dispatch before DB write; restart reconciles from broker positions.
- Terminal autotrading toggled off mid-day; re-enabled; queued signals expire (stale signal policy).
- Symbol disabled/close-only mid-session; market closed at weekend; holiday session.
- Stops closer than the broker minimum: order adjusted or skipped by policy, never widened beyond risk rules.
- Account lock set while an order is in flight: in-flight order handling defined.
- Two accounts, same broker, same signal: staggering policy compliant with the firm's multi-account rules.
- Manual trade by the operator on a managed account: detected, attributed as MANUAL, included in risk.
- Slave clock differs from hub; broker server time offset change.
- Flatten requested while a new entry is being dispatched; entry must lose.
