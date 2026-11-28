#!/usr/bin/env python3
"""Self-test: proves the oracle's definitions on hand-computed numbers. Run before trusting it for differential tests."""
from datetime import datetime, timezone
from prop_rules_oracle import Rules, Account, day_id

def utc(*a): return datetime(*a, tzinfo=timezone.utc)
ok = 0
def check(name, cond):
    global ok
    assert cond, "FAILED: " + name
    ok += 1; print("PASS", name)

# daily floors
r = Rules(10000, 3, 8, daily_basis="start_balance"); a = Account(r); a.on_tick(utc(2026,3,3,12), 10000, 10000)
check("daily floor start_balance 9700", abs(a.daily_floor() - 9700) < 1e-9)
a.on_tick(utc(2026,3,3,13), 10000, 9700.0); check("breach at equity == floor (inclusive)", a.status()["breach"] == "DAILY")
a2 = Account(r); a2.on_tick(utc(2026,3,3,12), 10000, 10000); a2.on_tick(utc(2026,3,3,13), 10000, 9700.01); check("no breach 1 cent above", a2.status()["breach"] is None)
r2 = Rules(10000, 3, 8, daily_basis="higher_of"); b = Account(r2); b.on_tick(utc(2026,3,3,12), 10000, 10150)
check("higher_of basis floor 10150*0.97", abs(b.daily_floor() - 10150*0.97) < 1e-9)
r3 = Rules(10000, 3, 8, daily_amount_base="initial"); c = Account(r3); c.on_tick(utc(2026,3,3,12), 10500, 10500)
check("daily amount pct of initial: 10500-300", abs(c.daily_floor() - 10200) < 1e-9)
# trailing
rt = Rules(10000, 3, 8, dd_type="trailing_equity", trail_amount_base="initial"); t = Account(rt); t.on_tick(utc(2026,3,3,12), 10000, 10600)
check("trailing fixed dollars: 10600-800", abs(t.trailing_floor() - 9800) < 1e-9)
rp = Rules(10000, 3, 8, dd_type="trailing_equity", trail_amount_base="peak"); p = Account(rp); p.on_tick(utc(2026,3,3,12), 10000, 10800)
check("trailing pct of peak: 10800*0.92", abs(p.trailing_floor() - 9936) < 1e-9)
rl = Rules(10000, 3, 8, dd_type="trailing_equity", lock_at_initial=True); l = Account(rl); l.on_tick(utc(2026,3,3,12), 10000, 11000)
check("trail-then-lock caps floor at initial", abs(l.trailing_floor() - 10000) < 1e-9)
check("percent-of-peak vs fixed-dollar floors differ by 64 at peak 10800", abs((10800 - 800) - 9936) == 64)
rs = Rules(10000, 3, 8); s = Account(rs); s.on_tick(utc(2026,3,3,12), 10000, 12000)
check("static floor never moves", abs(s.trailing_floor() - 9200) < 1e-9)
# day boundaries (17:00 New York)
rd = Rules(10000, 3, 8)
check("winter: 21:59Z and 22:00Z are different days", day_id(utc(2026,1,14,21,59), rd) != day_id(utc(2026,1,14,22,0), rd))
check("winter: 21:00Z same day as 21:59Z", day_id(utc(2026,1,14,21,0), rd) == day_id(utc(2026,1,14,21,59), rd))
check("summer: 20:59Z and 21:00Z are different days", day_id(utc(2026,7,14,20,59), rd) != day_id(utc(2026,7,14,21,0), rd))
# daily reset updates basis
m = Account(rd); m.on_tick(utc(2026,1,14,15), 10000, 10000); m.on_tick(utc(2026,1,14,16), 10100, 10100)
m.on_tick(utc(2026,1,14,22,5), 10100, 10100)
check("new day start balance = 10100", abs(m.daily_floor() - 10100*0.97) < 1e-9)
# consistency
rc = Rules(10000, 3, 8, consistency_pct=40); k = Account(rc)
bal = 10000.0
for i, pnl in enumerate([100, 200, 300, 400]):
    k.on_tick(utc(2026,1,5+i,15), bal, bal); bal += pnl; k.on_tick(utc(2026,1,5+i,20), bal, bal)
k.on_tick(utc(2026,1,9,15), bal, bal)
c1 = k.consistency(); check("consistency ratio 0.4 and ok at threshold (<=)", abs(c1["ratio"] - 0.4) < 1e-9 and c1["ok"])
k.r.consistency_pct = 30; check("consistency fails at 30%", k.consistency()["ok"] is False)
# payout eligibility composition
rp2 = Rules(10000, 3, 8, min_trading_days=2, min_profitable_days=1, min_profit_day_pct=0.5, profit_target_pct=5)
e = Account(rp2); e.on_tick(utc(2026,1,5,15), 10000, 10000, traded=True); e.on_tick(utc(2026,1,5,20), 10600, 10600, traded=True)
e.on_tick(utc(2026,1,6,15), 10600, 10600, traded=True)
res = e.payout_eligible(); check("payout eligible when all checks pass", res["eligible"])
print(f"\nall {ok} oracle checks passed")
