#!/usr/bin/env python3
"""Rule-exact bootstrap simulator for a prop account at DAILY granularity, built on prop_rules_oracle.
Purpose: independent sanity check of pass/breach/payout probabilities reported by the system, with uncertainty bounds.
Input CSV: one row per trading day with a column of daily PnL as percent of the account at the sizing basis (pnl_pct) OR dollars (pnl_usd) + --base-usd (deposit those dollars were earned on).
Usage:
  python prop_mc.py --daily daily_pnl.csv --col pnl_pct --window 30 --runs 20000 --target 8 --daily-limit 3 --max-dd 8 --dd-type trailing_equity --seed 1
  options: --risk-scale 1.0 (multiplies PnL), --block 5 (mean block length), --intraday-adverse-pct 0.3 (extra intraday dip as % of initial, a PROXY because daily data hides floating loss),
           --sizing fixed|compounding, --haircut 0.0 (shrink mean toward 0: 0.5 = halve expectancy; use when the edge was selected on its own data)
Output: probabilities with Wilson upper bounds (rule of three when zero events)."""
import argparse, csv, math, random, statistics
from datetime import datetime, timedelta, timezone
from prop_rules_oracle import Rules, Account

def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 1.0)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))

def upper(k, n):
    return 3.0 / n if k == 0 else wilson(k, n)[1]

def load(path, col, base_usd):
    xs = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        v = r.get(col)
        if v not in (None, ""):
            xs.append(float(v) if base_usd is None else float(v) / base_usd * 100.0)
    if not xs: raise SystemExit("no data in column " + col)
    return xs

def boot(xs, n, block, rnd):
    out = []; L = len(xs)
    while len(out) < n:
        i = rnd.randrange(L); b = max(1, int(rnd.expovariate(1.0 / block)) + 1) if block > 1 else 1
        for j in range(b):
            out.append(xs[(i + j) % L])
            if len(out) >= n: break
    return out

def run(a):
    xs = load(a.daily, a.col, a.base_usd)
    mu = statistics.mean(xs)
    xs = [x - a.haircut * mu for x in xs]            # shrink toward zero expectancy
    xs = [x * a.risk_scale for x in xs]
    rules = Rules(initial_balance=100.0, daily_loss_pct=a.daily_limit, max_dd_pct=a.max_dd, dd_type=a.dd_type,
                  trail_amount_base="initial", lock_at_initial=a.lock, profit_target_pct=a.target, reset_tz="UTC", reset_time="00:00")
    rnd = random.Random(a.seed); res = {"pass": 0, "daily": 0, "trail": 0, "timeout": 0}; days_to = []
    t0 = datetime(2026, 1, 5, tzinfo=timezone.utc)
    for _ in range(a.runs):
        acc = Account(rules); bal = 100.0; status = "timeout"
        for d, x in enumerate(boot(xs, a.window, a.block, rnd)):
            day = t0 + timedelta(days=d)
            pnl = (x / 100.0) * (bal if a.sizing == "compounding" else 100.0)
            low = bal + min(pnl, 0.0) - a.intraday_adverse_pct
            acc.on_tick(day.replace(hour=8), bal, bal)                      # day start
            st = acc.on_tick(day.replace(hour=12), bal, low)                # intraday dip proxy
            if st["breach"]:
                status = "daily" if st["breach"] == "DAILY" else "trail"; break
            bal += pnl
            st = acc.on_tick(day.replace(hour=20), bal, bal)
            if st["breach"]:
                status = "daily" if st["breach"] == "DAILY" else "trail"; break
            if bal - 100.0 >= a.target:
                status = "pass"; days_to.append(d + 1); break
        res[status] += 1
    n = a.runs
    print(f"input days={len(xs)} mean={mu:.4f}%/day (after haircut {statistics.mean(xs)/a.risk_scale:.4f}) runs={n} window={a.window}d proxy_adverse={a.intraday_adverse_pct}%")
    for k, label in (("pass", "P(target reached before breach)"), ("daily", "P(daily-limit breach)"), ("trail", "P(trailing/static-DD breach)"), ("timeout", "P(neither within window)")):
        lo, hi = wilson(res[k], n); print(f"{label:38s} {res[k]/n:7.3%}  95% CI [{lo:.3%}, {hi:.3%}]  upper bound {upper(res[k], n):.3%}")
    if days_to: print(f"median days to target: {statistics.median(days_to):.0f}  P90: {sorted(days_to)[int(0.9*len(days_to))-1]}")
    if res["daily"] + res["trail"] == 0: print(f"NOTE: zero breaches in {n} runs -> 95% upper bound ~ {3.0/n:.4%} (never report 'zero probability')")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--daily", required=True); ap.add_argument("--col", default="pnl_pct"); ap.add_argument("--base-usd", type=float, default=None)
    ap.add_argument("--window", type=int, default=30); ap.add_argument("--runs", type=int, default=20000)
    ap.add_argument("--target", type=float, default=8.0); ap.add_argument("--daily-limit", type=float, default=3.0); ap.add_argument("--max-dd", type=float, default=8.0)
    ap.add_argument("--dd-type", default="trailing_equity", choices=["static", "trailing_equity", "trailing_balance"]); ap.add_argument("--lock", action="store_true")
    ap.add_argument("--risk-scale", type=float, default=1.0); ap.add_argument("--block", type=float, default=5.0)
    ap.add_argument("--intraday-adverse-pct", type=float, default=0.0); ap.add_argument("--sizing", default="fixed", choices=["fixed", "compounding"])
    ap.add_argument("--haircut", type=float, default=0.0); ap.add_argument("--seed", type=int, default=1)
    run(ap.parse_args())
