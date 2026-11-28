# Adapter guide: wiring production to the oracle

## Skeleton
```python
# adapter.py (lives in the audit work folder, imports production modules from PROP_FARM_ROOT on sys.path)
from datetime import datetime, timezone
from prop_rules_oracle import Rules, Account

class OracleSide:
    def __init__(self, rules): self.acc = Account(rules)
    def step(self, ts, balance, equity, traded=False):
        st = self.acc.on_tick(ts, balance, equity, traded)
        return {"daily_floor": st["daily_floor"], "trailing_floor": st["trailing_floor"], "breach": st["breach"]}

class ProductionSide:
    def __init__(self, ...):            # construct the production risk engine with a TEMP database and the test cluster config
        ...
    def step(self, ts, balance, equity, traded=False):
        # push the same event through production the way heartbeats do (account row update, equity snapshot, risk evaluation)
        # return the same dict keys read from production's own computed values (floors, breach/lock decision)
        ...
```
## Comparison loop
```python
for ev in events:
    o = oracle.step(*ev); p = prod.step(*ev)
    for k in ("daily_floor", "trailing_floor"):
        assert abs(o[k]-p[k]) <= 1e-6*max(1,abs(o[k])), (ev, k, o[k], p[k])
    assert (o["breach"] is not None) == p["breach"], (ev, o, p)
```
## Rules
- Mock the clock; production must never read the real time during the test.
- Use temporary copies of DB/config (hash guard on production files).
- If production computes a different (but documented) definition, record the difference, then decide which matches the firm's official rule text.
- If production exposes only a risk function for NEW orders (not a floor), derive the observable decision (allowed/blocked/size multiplier) and compare that with the oracle's headroom-based expectation.
